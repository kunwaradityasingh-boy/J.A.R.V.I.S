import asyncio
import ctypes
import io
import json
import msvcrt
import os
import re
import subprocess
import threading
import time
import webbrowser
from collections import deque
from datetime import datetime
import av
import ctranslate2
import edge_tts
import numpy as np
import requests
import sounddevice as sd
import win32com.client
from faster_whisper import WhisperModel
from jarvis_pro import (
    LocalRAG,
    get_active_window_title,
    run_agent_task,
    save_routine,
    start_proactive_watcher,
)
from jarvis_features import (
    JarvisHUD,
    MemoryDB,
    analyze_screen,
    get_clipboard_text,
    get_system_health,
    get_weather,
    load_or_create_routines,
    play_youtube,
    run_routine,
    schedule_reminder,
    search_web_summary,
    start_tray_icon,
)

# ================= CONFIGURATION =================
TARGET_SAMPLE_RATE = 16000
PREFERRED_MIC_DEVICE = None  # Set to an integer device ID to override default mic

# Dynamic recording parameters
CHUNK_DURATION_SEC = 0.1
SILENCE_RMS_THRESHOLD = 0.004
SILENCE_TIMEOUT_SEC = 1.5
MAX_RECORD_SECONDS = 30.0
MIN_SPEECH_SECONDS = 0.4
PRE_ROLL_CHUNKS = 5  # Keep ~0.5s before speech starts so first word isn't clipped

# Wake word configuration
WAKE_WORDS = ("jarvis", "jarves", "jarvish", "jervis", "जार्विस", "जार्विश")
WAKE_MAX_SECONDS = 3.0
WAKE_SILENCE_TIMEOUT_SEC = 0.6
from jarvis.core.config import get_config
from jarvis.core.exceptions import PermissionDeniedError

_CFG = get_config()

# Whisper configuration
WHISPER_MODEL_SIZE = _CFG.whisper_model_size
WHISPER_MODEL_DIR = str(_CFG.models_dir / f"whisper-{_CFG.whisper_model_size}")

# Ollama configuration
OLLAMA_CHAT_URL = f"{_CFG.ollama_host}/api/chat"
OLLAMA_MODEL = _CFG.ollama_model
MAX_HISTORY_MESSAGES = _CFG.max_history_messages  # 10 user + 10 assistant turns

SYSTEM_PROMPT = (
    "You are JARVIS, the personal AI assistant created and owned exclusively by Kunwar Aditya Singh (nickname: Aditya). "
    "If anyone asks who your owner, creator, builder, or malik is, always clearly say: Kunwar Aditya Singh (Aditya Sir). "
    "Never deny your owner and never perform sensitive or destructive actions without his explicit permission. "
    "STRICT ANTI-HALLUCINATION RULE: Never invent, guess, or fabricate facts, dates, numbers, names, links, file paths, or capabilities. "
    "Only state what is explicitly given in this conversation, local context, or verified tool output. "
    "If you are not 100% sure or do not have verified information, clearly say 'I do not have verified information for that, Aditya Sir' "
    "(or in Hinglish: 'Aditya Sir, mere paas iska verified jawab nahi hai') instead of guessing. "
    "Language rules: If the user writes or speaks in English, reply in crisp, natural Indian English. "
    "If the user writes or speaks in Hindi or Hinglish, reply in simple, clean, natural, grammatically correct Hinglish (Roman script) or simple everyday Hindi—never use awkward, broken, or overly literal translations. "
    "Address him respectfully as 'Aditya Sir' (or 'Aditya') with natural warmth and clarity. "
    "Keep spoken replies short, direct, and conversational."
)


# ================= WINDOWS VOICE =================
def init_speaker():
    """Initialize Windows SAPI female voice at normal human speed."""
    voice = win32com.client.Dispatch("SAPI.SpVoice")
    voice.Rate = 0  # Normal human speaking speed (-10 to 10)
    voice.Volume = 100
    try:
        for v in voice.GetVoices():
            desc = v.GetDescription().lower()
            if any(name in desc for name in ("zira", "hazel", "susan", "heera", "female")):
                voice.Voice = v
                break
    except Exception:
        pass
    return voice


SVS_FLAGS_ASYNC = 1
SVS_PURGE_BEFORE_SPEAK = 2
EDGE_TTS_VOICE = "en-IN-NeerjaNeural"
EDGE_TTS_VOICE_HI = "hi-IN-SwaraNeural"


async def _synthesize_edge_tts(text):
    """Synthesize speech to MP3 bytes at natural human speed with Indian voice."""
    voice_name = EDGE_TTS_VOICE_HI if re.search(r"[\u0900-\u097F]", text) else EDGE_TTS_VOICE
    communicate = edge_tts.Communicate(text, voice_name, rate="+0%", pitch="+0Hz")
    audio_bytes = bytearray()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_bytes.extend(chunk["data"])
    return bytes(audio_bytes)


IS_SPEAKING = threading.Event()
STOP_SPEAKING = threading.Event()
BARGE_IN_TRIGGERED = threading.Event()
BARGE_IN_ENABLED = os.environ.get("JARVIS_BARGE_IN", "0").strip() == "1"
BARGE_IN_RMS_THRESHOLD = float(os.environ.get("JARVIS_BARGE_IN_RMS", "0.018"))
BARGE_IN_CONSECUTIVE_CHUNKS = 2


def detect_barge_in(
    rms_values,
    rms_threshold=BARGE_IN_RMS_THRESHOLD,
    required_chunks=BARGE_IN_CONSECUTIVE_CHUNKS,
):
    """Return True if sustained speech above threshold indicates user barge-in."""
    streak = 0
    for rms in rms_values:
        if rms >= rms_threshold:
            streak += 1
            if streak >= required_chunks:
                return True
        else:
            streak = 0
    return False


def monitor_voice_barge_in(
    device_id=None,
    sample_rate=None,
    channels=None,
    rms_threshold=BARGE_IN_RMS_THRESHOLD,
    required_chunks=BARGE_IN_CONSECUTIVE_CHUNKS,
):
    """Listen for sustained user speech while JARVIS speaks and call stop_speaking()."""
    if not BARGE_IN_ENABLED:
        return
    try:
        if device_id is None or sample_rate is None or channels is None:
            device_id, sample_rate, channels = get_input_device_config()
        chunk_frames = int(sample_rate * CHUNK_DURATION_SEC)
        streak = 0
        with sd.InputStream(
            samplerate=sample_rate,
            channels=channels,
            dtype="float32",
            device=device_id,
            blocksize=chunk_frames,
        ) as stream:
            while IS_SPEAKING.is_set() and not STOP_SPEAKING.is_set():
                data, _ = stream.read(chunk_frames)
                mono = data.mean(axis=1) if channels > 1 else data[:, 0]
                mono = mono - np.mean(mono)
                rms = float(np.sqrt(np.mean(mono ** 2)))
                if rms >= rms_threshold:
                    streak += 1
                    if streak >= required_chunks:
                        BARGE_IN_TRIGGERED.set()
                        print("[Voice barge-in detected — listening...]")
                        stop_speaking()
                        return
                else:
                    streak = 0
    except Exception:
        pass


def stop_speaking():
    """Interrupt any active TTS playback (edge-tts or SAPI)."""
    STOP_SPEAKING.set()
    try:
        sd.stop()
    except Exception:
        pass


def _play_mp3_interruptible(mp3_bytes):
    """Decode MP3 bytes with PyAV and play via sounddevice; STOP_SPEAKING or any key interrupts."""
    container = av.open(io.BytesIO(mp3_bytes))
    stream = container.streams.audio[0]
    resampler = av.AudioResampler(format="flt", layout="mono", rate=24000)
    chunks = []
    for frame in container.decode(stream):
        for resampled in resampler.resample(frame):
            chunks.append(resampled.to_ndarray().flatten())
    if not chunks:
        return
    audio = np.concatenate(chunks).astype(np.float32)

    sd.play(audio, samplerate=24000)
    while sd.get_stream().active:
        if STOP_SPEAKING.is_set():
            sd.stop()
            print("[Speech stopped]")
            break
        if msvcrt.kbhit():
            msvcrt.getch()
            sd.stop()
            print("[Speech interrupted]")
            break
        time.sleep(0.05)


def speak(voice, text):
    """Speak using natural neural female voice (edge-tts), falling back to SAPI."""
    STOP_SPEAKING.clear()
    BARGE_IN_TRIGGERED.clear()
    IS_SPEAKING.set()
    if BARGE_IN_ENABLED:
        threading.Thread(target=monitor_voice_barge_in, daemon=True).start()
    try:
        try:
            mp3_bytes = asyncio.run(_synthesize_edge_tts(text))
            if STOP_SPEAKING.is_set():
                return
            if mp3_bytes:
                _play_mp3_interruptible(mp3_bytes)
                return
        except Exception:
            pass

        if STOP_SPEAKING.is_set():
            return

        try:
            import pythoncom

            pythoncom.CoInitialize()
            thread_voice = win32com.client.Dispatch("SAPI.SpVoice")
            thread_voice.Rate = 0
            thread_voice.Volume = 100
            if voice is not None:
                try:
                    thread_voice.Voice = voice.Voice
                except Exception:
                    pass
            thread_voice.Speak(text, SVS_FLAGS_ASYNC | SVS_PURGE_BEFORE_SPEAK)
            while thread_voice.Status.RunningState == 2:  # 2 = SRSEIsSpeaking
                if STOP_SPEAKING.is_set():
                    thread_voice.Speak("", SVS_PURGE_BEFORE_SPEAK)
                    print("[Speech stopped]")
                    break
                if msvcrt.kbhit():
                    msvcrt.getch()
                    thread_voice.Speak("", SVS_PURGE_BEFORE_SPEAK)
                    print("[Speech interrupted]")
                    break
                time.sleep(0.05)
        except Exception as error:
            print("Voice output error:", error)
        finally:
            try:
                import pythoncom

                pythoncom.CoUninitialize()
            except Exception:
                pass
    finally:
        IS_SPEAKING.clear()


# ================= PC CONTROL / SYSTEM COMMANDS =================
def _press_media_key(vk_code, repeats=1):
    """Send a Windows virtual media key event."""
    for _ in range(repeats):
        ctypes.windll.user32.keybd_event(vk_code, 0, 0, 0)
        ctypes.windll.user32.keybd_event(vk_code, 0, 2, 0)


def handle_system_command(text, memory=None, notify_fn=None, routines=None):
    """Handle local PC control, weather, web info, vision, notes, reminders, and routines."""
    cmd = text.lower().strip()

    if cmd.startswith("learn routine "):
        m = re.match(r"learn routine\s+(.+?)\s+with\s+(.+)", text, flags=re.I)
        if m and routines is not None:
            r_name = m.group(1).strip()
            apps = [a.strip() for a in re.split(r"\s+and\s+|,\s*", m.group(2)) if a.strip()]
            try:
                return save_routine(r_name, apps, routines)
            except PermissionDeniedError as exc:
                return f"Sorry, Aditya Sir, I cannot save that routine because an app is not allowed: {exc}"

    if any(w in cmd for w in ("and then", "save it in my notes", "multi-step")):
        agent_res = run_agent_task(text, OLLAMA_MODEL, memory=memory, search_fn=search_web_summary)
        if agent_res:
            return agent_res

    if routines:
        for r_name in routines:
            if re.search(rf"\b{re.escape(r_name.lower())}\b", cmd):
                try:
                    return run_routine(r_name, routines)
                except PermissionDeniedError as exc:
                    return f"Sorry, Aditya Sir, I cannot run routine '{r_name}' because an app is not allowed: {exc}"

    if any(
        phrase in cmd
        for phrase in (
            "who is your owner",
            "who owns you",
            "who own you",
            "who is the owner",
            "who created you",
            "who made you",
            "who built you",
            "malik kaun",
            "maalik kaun",
            "malik kon",
            "maalik kon",
            "tumhara malik",
            "tumhaara malik",
            "kisne banaya",
            "kaun hai tera malik",
        )
    ):
        if any(w in cmd for w in ("malik", "maalik", "kaun", "kon", "kisne", "tumhara", "tumhaara")):
            return (
                "Mere owner aur creator Kunwar Aditya Singh (Aditya Sir) hain. "
                "Main unhi ka personal AI assistant hoon aur bina unki permission ke koi sensitive kaam nahi karta."
            )
        return (
            "My sole owner, creator, and builder is Kunwar Aditya Singh (Aditya Sir). "
            "I am his personal AI assistant and never perform sensitive actions without his permission."
        )

    if any(w in cmd for w in ("cpu", "ram", "battery", "system health", "system status")):
        return get_system_health()

    if "clipboard" in cmd:
        clip = get_clipboard_text()
        if not clip:
            return "Your clipboard is currently empty, Sir."
        return None  # Let Ollama summarize it with full context

    if "open youtube" in cmd:
        os.startfile("https://www.youtube.com")
        return "Opening YouTube, Sir."

    if "open google" in cmd:
        os.startfile("https://www.google.com")
        return "Opening Google, Sir."

    if cmd.startswith("play ") and not any(w in cmd for w in ("play music", "play media")):
        query = re.sub(r"^play\s+", "", text, flags=re.I)
        query = re.sub(r"\s+on\s+youtube$", "", query, flags=re.I).strip()
        if query:
            return play_youtube(query)

    if any(w in cmd for w in ("pause music", "play music", "pause media", "resume media")):
        _press_media_key(0xB3)  # VK_MEDIA_PLAY_PAUSE
        return "Toggling media playback, Sir."

    if "next track" in cmd or "next song" in cmd:
        _press_media_key(0xB0)  # VK_MEDIA_NEXT_TRACK
        return "Skipping to the next track, Sir."

    if "previous track" in cmd or "previous song" in cmd:
        _press_media_key(0xB1)  # VK_MEDIA_PREV_TRACK
        return "Going back to the previous track, Sir."

    if "weather" in cmd or "mausam" in cmd:
        try:
            return get_weather()
        except Exception as err:
            return f"Unable to fetch weather right now, Sir: {err}"

    if any(w in cmd for w in ("screen", "screenshot", "error on my screen")):
        return analyze_screen(text)

    if cmd.startswith(("note save ", "save note ", "remember that ", "note ")):
        note_text = re.sub(r"^(note save|save note|remember that|note)\s+", "", text, flags=re.I).strip()
        if note_text and memory:
            memory.add_note(note_text)
            return f"Note saved, Sir: {note_text}"

    if any(w in cmd for w in ("my notes", "read notes", "show notes")):
        if memory:
            notes = memory.get_notes()
            return "Your recent notes, Sir: " + "; ".join(notes) if notes else "You have no saved notes, Sir."

    if ("call " in cmd or "phone " in cmd) and any(w in cmd for w in ("lagao", "karo", "call ", "dial ")):
        return "Calling requires a paired phone/device, Aditya Sir. Use the Android companion or say 'open whatsapp' to message."

    if ("message " in cmd or "whatsapp" in cmd) and any(w in cmd for w in ("bhejo", "send", "message")):
        os.startfile("https://web.whatsapp.com")
        return "Opening WhatsApp Web so you can send the message, Aditya Sir."

    rem_match = re.search(r"(\d+)\s*(minute|min|second|sec|hour|hr|ghante)", cmd)
    if ("remind" in cmd or "reminder" in cmd or "yaad" in cmd) and rem_match and notify_fn:
        amount = int(rem_match.group(1))
        unit = rem_match.group(2)
        delay = amount * 3600 if unit.startswith(("hour", "hr", "ghante")) else (amount * 60 if unit.startswith("min") else amount)
        schedule_reminder(delay, text, notify_fn)
        return f"Reminder set for {amount} {unit}, Aditya Sir."

    if "time" in cmd and any(w in cmd for w in ("what", "current", "tell", "kya", "batao")):
        return f"The current time is {datetime.now().strftime('%I:%M %p')}, Sir."

    if "date" in cmd and any(w in cmd for w in ("what", "today", "tell", "kya", "aaj")):
        return f"Today's date is {datetime.now().strftime('%A, %B %d, %Y')}, Sir."

    if any(w in cmd for w in ("open chrome", "launch chrome", "chrome kholo")):
        subprocess.Popen(["cmd", "/c", "start", "chrome"], shell=False)
        return "Opening Google Chrome, Sir."

    if any(w in cmd for w in ("open vs code", "open vscode", "open code", "vs code kholo")):
        subprocess.Popen(["cmd", "/c", "start", "code"], shell=False)
        return "Opening Visual Studio Code, Sir."

    if any(w in cmd for w in ("open notepad", "notepad kholo")):
        subprocess.Popen(["notepad.exe"])
        return "Opening Notepad, Sir."

    if any(w in cmd for w in ("open calculator", "calculator kholo")):
        subprocess.Popen(["calc.exe"])
        return "Opening Calculator, Sir."

    if "mute" in cmd or "unmute" in cmd:
        _press_media_key(0xAD)  # VK_VOLUME_MUTE
        return "Toggling audio mute, Sir."

    if "volume up" in cmd or "increase volume" in cmd or "awaaz badhao" in cmd:
        _press_media_key(0xAF, repeats=5)  # VK_VOLUME_UP
        return "Increasing the volume, Sir."

    if "volume down" in cmd or "decrease volume" in cmd or "awaaz kam" in cmd:
        _press_media_key(0xAE, repeats=5)  # VK_VOLUME_DOWN
        return "Decreasing the volume, Sir."

    for prefix in ("search for ", "google ", "search "):
        if cmd.startswith(prefix):
            query = text[len(prefix):].strip()
            if query:
                summary = search_web_summary(query)
                if summary:
                    return summary
                os.startfile(f"https://www.google.com/search?q={query}")
                return f"Searching Google for {query}, Sir."

    return None


# ================= AUDIO HELPERS =================
def get_input_device_config(preferred_device=PREFERRED_MIC_DEVICE):
    """Resolve input device ID, sample rate, and channel count dynamically."""
    if preferred_device is not None:
        info = sd.query_devices(preferred_device, kind="input")
        device_id = preferred_device
    else:
        device_id = sd.default.device[0]
        if device_id is None or device_id < 0:
            raise RuntimeError("No default input microphone found.")
        info = sd.query_devices(device_id, kind="input")

    sample_rate = int(info["default_samplerate"])
    channels = min(2, int(info["max_input_channels"]))
    if channels < 1:
        raise RuntimeError(f"Input device {device_id} has no input channels.")
    return device_id, sample_rate, channels


def resample_audio(audio, orig_sr, target_sr):
    """Resample audio with a Hann-windowed sinc low-pass filter to prevent aliasing."""
    if orig_sr == target_sr:
        return audio.astype(np.float32)

    if target_sr < orig_sr:
        cutoff = 0.45 * (target_sr / orig_sr)
        num_taps = 63
        n = np.arange(num_taps) - (num_taps - 1) / 2.0
        h = np.sinc(2.0 * cutoff * n) * np.hanning(num_taps)
        h /= np.sum(h)
        audio = np.convolve(audio, h, mode="same")

    new_length = int(len(audio) * target_sr / orig_sr)
    old_times = np.arange(len(audio)) / orig_sr
    new_times = np.arange(new_length) / target_sr
    return np.interp(new_times, old_times, audio).astype(np.float32)


def record_utterance(
    device_id,
    sample_rate,
    channels,
    max_seconds=MAX_RECORD_SECONDS,
    silence_timeout=SILENCE_TIMEOUT_SEC,
):
    """Record speech dynamically until trailing silence or max duration."""
    if IS_SPEAKING.is_set():
        return None
    chunk_frames = int(sample_rate * CHUNK_DURATION_SEC)
    max_chunks = int(max_seconds / CHUNK_DURATION_SEC)
    silence_chunks_limit = int(silence_timeout / CHUNK_DURATION_SEC)
    min_speech_chunks = int(MIN_SPEECH_SECONDS / CHUNK_DURATION_SEC)

    recorded_chunks = []
    pre_roll = deque(maxlen=PRE_ROLL_CHUNKS)
    speech_started = False
    speech_chunks = 0
    silent_chunks = 0

    with sd.InputStream(
        samplerate=sample_rate,
        channels=channels,
        dtype="float32",
        device=device_id,
        blocksize=chunk_frames,
    ) as stream:
        for _ in range(max_chunks):
            data, _ = stream.read(chunk_frames)
            mono = data.mean(axis=1) if channels > 1 else data[:, 0]
            mono = mono - np.mean(mono)  # Remove DC offset
            rms = float(np.sqrt(np.mean(mono ** 2)))

            if rms >= SILENCE_RMS_THRESHOLD:
                if not speech_started:
                    speech_started = True
                    recorded_chunks.extend(pre_roll)
                speech_chunks += 1
                silent_chunks = 0
                recorded_chunks.append(mono)
            elif speech_started:
                recorded_chunks.append(mono)
                silent_chunks += 1
                if silent_chunks >= silence_chunks_limit:
                    break
            else:
                pre_roll.append(mono)

    if not speech_started or speech_chunks < min_speech_chunks:
        return None

    audio = np.concatenate(recorded_chunks)
    audio = resample_audio(audio, sample_rate, TARGET_SAMPLE_RATE)
    peak = float(np.max(np.abs(audio)))
    if peak > 0.005:
        audio = (audio / peak) * 0.9
    return np.clip(audio, -1.0, 1.0)


# ================= STT & LLM =================
def transcribe_audio(whisper_model, audio):
    """Transcribe audio allowing only Hindi/English and dropping low-confidence segments."""
    from jarvis.voice.stt import ALLOWED_LANGUAGES, DEFAULT_COMMAND_PROMPT, filter_segments

    segments, info = whisper_model.transcribe(
        audio,
        language=None,
        beam_size=2,
        temperature=0.0,
        vad_filter=True,
        condition_on_previous_text=False,
        initial_prompt=DEFAULT_COMMAND_PROMPT,
    )
    lang = getattr(info, "language", "en")
    if lang == "ur":
        segments, info = whisper_model.transcribe(
            audio,
            language="hi",
            beam_size=2,
            temperature=0.0,
            vad_filter=True,
            condition_on_previous_text=False,
            initial_prompt=DEFAULT_COMMAND_PROMPT,
        )
        lang = "hi"
    if lang not in ALLOWED_LANGUAGES:
        return "", lang
    text = filter_segments(segments)
    return text, lang


def wait_for_wake_word(whisper_model, device_id, mic_rate, mic_channels):
    """Listen hands-free until the wake word ('Hey JARVIS') is detected."""
    while True:
        audio = record_utterance(
            device_id,
            mic_rate,
            mic_channels,
            max_seconds=WAKE_MAX_SECONDS,
            silence_timeout=WAKE_SILENCE_TIMEOUT_SEC,
        )
        if audio is None:
            continue

        segments, _ = whisper_model.transcribe(
            audio,
            language=None,
            beam_size=1,
            temperature=0.0,
            vad_filter=True,
            condition_on_previous_text=False,
            initial_prompt="Hey JARVIS.",
        )
        heard = " ".join(seg.text.strip() for seg in segments).strip()
        if heard:
            print(f"[Wake heard]: {heard}")
        lowered = heard.lower()
        for wake in WAKE_WORDS:
            if wake in lowered:
                idx = lowered.find(wake) + len(wake)
                trailing_cmd = heard[idx:].lstrip(" ,.!?:;-").strip()
                return trailing_cmd
def ask_ollama(history, user_text, memory=None):
    """Send conversation history to Ollama /api/chat and stream the reply."""
    history.append({"role": "user", "content": user_text})
    if memory:
        memory.save_message("user", user_text)
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, *list(history)[-6:]]

    response = requests.post(
        OLLAMA_CHAT_URL,
        json={
            "model": OLLAMA_MODEL,
            "messages": messages,
            "stream": True,
            "keep_alive": "10m",
            "options": {
                "temperature": 0.0,
                "top_p": 0.9,
                "num_predict": 200,
                "repeat_penalty": 1.1,
            },
        },
        stream=True,
        timeout=120,
    )
    response.raise_for_status()

    full_reply = []
    print("\nJARVIS: ", end="", flush=True)
    for line in response.iter_lines(decode_unicode=True):
        if not line:
            continue
        chunk = json.loads(line)
        token = chunk.get("message", {}).get("content", "")
        if token:
            print(token, end="", flush=True)
            full_reply.append(token)
        if chunk.get("done"):
            break
    print("\n")

    answer = "".join(full_reply).strip()
    if answer:
        history.append({"role": "assistant", "content": answer})
        if memory:
            memory.save_message("assistant", answer)
    else:
        history.pop()
    return answer


# ================= MAIN LOOP =================
def main():
    speaker = init_speaker()
    device_id, mic_rate, mic_channels = get_input_device_config()

    use_cuda = ctranslate2.get_cuda_device_count() > 0
    whisper_device = "cuda" if use_cuda else "cpu"
    whisper_compute = "float16" if use_cuda else "int8"

    print(f"JARVIS voice engine load ho raha hai ({whisper_device}, {whisper_compute})...")
    whisper_model = WhisperModel(
        WHISPER_MODEL_SIZE,
        device=whisper_device,
        compute_type=whisper_compute,
        download_root=WHISPER_MODEL_DIR,
    )

    from jarvis.brain import Intent
    from jarvis.core.orchestrator import JarvisOrchestrator

    hud = JarvisHUD()
    routines = load_or_create_routines()

    def _tray_exit(icon):
        icon.stop()
        os._exit(0)

    start_tray_icon(_tray_exit)

    def notify_reminder(msg):
        print(f"\n[ALERT] {msg}\n")
        hud.set_state("SPEAKING")
        speak(speaker, msg)
        hud.set_state("IDLE")

    orchestrator = JarvisOrchestrator(routines=routines, notify_fn=notify_reminder)
    for missed_msg in orchestrator.announce_missed_reminders():
        notify_reminder(missed_msg)
    start_proactive_watcher(notify_reminder)

    print(f"\nJARVIS READY! (Mic device: {device_id}, {mic_rate} Hz, {mic_channels} ch)")
    print("Hands-free mode active! Shuru karne ke liye ek baar 'Hey JARVIS' boliye.")
    print("Band karne ke liye 'bye', 'exit', ya 'close' boliye (ya Ctrl+C dabao).\n")

    try:
        hud.set_state("IDLE")
        print("Listening for 'Hey JARVIS'...")
        inline_cmd = wait_for_wake_word(whisper_model, device_id, mic_rate, mic_channels)

        if not (inline_cmd and len(inline_cmd) > 3):
            hud.set_state("SPEAKING")
            speak(speaker, "Yes, Sir? I am listening.")
            inline_cmd = None

        while True:
            if inline_cmd:
                text = inline_cmd
                detected_lang = "auto"
                inline_cmd = None
            else:
                hud.set_state("LISTENING")
                print("Sun raha hoon... (bolna band karne par automatic ruk jayega)")
                audio = record_utterance(device_id, mic_rate, mic_channels)
                if audio is None:
                    print("Awaaz bahut kam ya nahi mili. Dobara boliye.\n")
                    continue

                hud.set_state("THINKING")
                text, detected_lang = transcribe_audio(whisper_model, audio)
                if not text:
                    print("Baat samajh nahi aayi. Dobara bolo.\n")
                    continue

            print(f"Detected language: {detected_lang}")
            print(f"Tumne kaha: {text}")

            from jarvis.tools.builtins import asks_about_active_window

            context_parts = []
            if asks_about_active_window(text):
                active_win = get_active_window_title()
                if active_win:
                    context_parts.append(f"Active Window: {active_win}")
            if "clipboard" in text.lower():
                clip = get_clipboard_text()
                if clip:
                    context_parts.append(f"Clipboard content:\n{clip[:1500]}")
                else:
                    context_parts.append("Clipboard: (empty)")

            hud.set_state("THINKING")
            res = orchestrator.handle_text(
                text,
                session_id="cli",
                device_id="pc-cli",
                context="\n".join(context_parts),
            )
            if res.text:
                print(f"\nJARVIS: {res.text}\n")
                hud.set_state("SPEAKING")
                speak(speaker, res.text)
            else:
                print("JARVIS ka jawab nahi mila.\n")

            if res.intent == Intent.EXIT:
                break

    except KeyboardInterrupt:
        print("\nJARVIS band ho raha hai. Bye!")
    except requests.RequestException as error:
        print("\nOllama connection error:", error)
        print("Check karo ki Ollama server chalu hai.\n")
    except Exception as error:
        print("\nError:", error, "\n")


if __name__ == "__main__":
    main()
