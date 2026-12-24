"""Text-to-Speech (edge-tts + Windows SAPI offline fallback) with interruption."""

from __future__ import annotations

import asyncio
import io
import msvcrt
import time
from dataclasses import dataclass

import av
import edge_tts
import numpy as np
import sounddevice as sd

_EDGE_VOICES = {
    "en": "en-IN-NeerjaNeural",
    "hi": "hi-IN-SwaraNeural",
    "hinglish": "en-IN-NeerjaNeural",
}


@dataclass(frozen=True)
class VoiceProfile:
    """Configurable neural/offline voice profile with speed and pitch."""

    name: str = "jarvis-default"
    lang: str = "en"
    rate: str = "+0%"
    pitch: str = "+0Hz"


def select_edge_voice(lang: str = "en") -> str:
    """Return the appropriate neural TTS voice for the detected language."""
    return _EDGE_VOICES.get(lang, _EDGE_VOICES["en"])


async def _synthesize_edge_tts(text: str, voice_name: str, rate: str = "+0%", pitch: str = "+0Hz") -> bytes:
    communicate = edge_tts.Communicate(text, voice_name, rate=rate, pitch=pitch)
    audio_bytes = bytearray()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_bytes.extend(chunk["data"])
    return bytes(audio_bytes)


class VoiceSpeaker:
    """Interruptible neural TTS with automatic offline Windows SAPI fallback."""

    def __init__(self):
        self._sapi = None

    def _get_sapi(self):
        if self._sapi is None:
            import win32com.client

            voice = win32com.client.Dispatch("SAPI.SpVoice")
            voice.Rate = 0
            voice.Volume = 100
            self._sapi = voice
        return self._sapi

    def speak(self, text: str, lang: str = "en", profile: VoiceProfile | None = None) -> None:
        """Speak text using edge-tts, falling back to offline SAPI if unavailable."""
        if not text:
            return
        prof = profile or VoiceProfile(lang=lang)
        voice_name = select_edge_voice(prof.lang)
        try:
            mp3_bytes = asyncio.run(_synthesize_edge_tts(text, voice_name, rate=prof.rate, pitch=prof.pitch))
            if mp3_bytes:
                self._play_mp3_interruptible(mp3_bytes)
                return
        except Exception:
            pass

        sapi = self._get_sapi()
        sapi.Speak(text, 1 | 2)  # SVS_FLAGS_ASYNC | SVS_PURGE_BEFORE_SPEAK
        while sapi.Status.RunningState == 2:
            if msvcrt.kbhit():
                msvcrt.getch()
                sapi.Speak("", 2)
                break
            time.sleep(0.05)

    @staticmethod
    def _play_mp3_interruptible(mp3_bytes: bytes) -> None:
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
            if msvcrt.kbhit():
                msvcrt.getch()
                sd.stop()
                break
            time.sleep(0.05)
