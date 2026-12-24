import queue
import threading
import tkinter as tk
import webbrowser
from collections import deque
from tkinter import scrolledtext
import importlib.util
from pathlib import Path
from faster_whisper import WhisperModel
from jarvis_features import MemoryDB, load_or_create_routines
from jarvis_pro import LocalRAG, get_active_window_title, start_proactive_watcher

_jarvis_spec = importlib.util.spec_from_file_location("jarvis_legacy", Path(__file__).with_name("jarvis.py"))
jarvis = importlib.util.module_from_spec(_jarvis_spec)
_jarvis_spec.loader.exec_module(jarvis)


class JarvisDesktopApp:
    """Iron Man themed Desktop GUI for JARVIS."""

    STATE_COLORS = {
        "LOADING": "#f59e0b",
        "IDLE": "#22c55e",
        "LISTENING": "#3b82f6",
        "THINKING": "#f59e0b",
        "SPEAKING": "#22c55e",
    }

    def __init__(self, root):
        self.root = root
        self.root.title("JARVIS")
        self.root.geometry("760x560")
        self.root.configure(bg="#111113")

        self.ui_queue = queue.Queue()
        self.listening_active = True
        self.speaker = jarvis.init_speaker()
        self.memory = MemoryDB()
        self.rag = LocalRAG()
        self.routines = load_or_create_routines()
        self.history = deque(self.memory.load_recent_messages(jarvis.MAX_HISTORY_MESSAGES), maxlen=jarvis.MAX_HISTORY_MESSAGES)

        self._build_ui()
        self.root.after(100, self._poll_ui)
        threading.Thread(target=self._init_and_run_voice, daemon=True).start()

    def _build_ui(self):
        top = tk.Frame(self.root, bg="#18181b", height=48)
        top.pack(fill="x", padx=14, pady=(14, 6))

        self.status_dot = tk.Canvas(top, width=14, height=14, bg="#18181b", highlightthickness=0)
        self.status_dot.pack(side="left", padx=(12, 8), pady=12)
        self.orb = self.status_dot.create_oval(2, 2, 12, 12, fill="#f59e0b", outline="")

        self.status_lbl = tk.Label(
            top, text="JARVIS · Loading", fg="#f4f4f5", bg="#18181b", font=("Segoe UI", 10, "bold")
        )
        self.status_lbl.pack(side="left")

        self.mute_btn = tk.Button(
            top, text="Mute Mic", command=self._toggle_mic, bg="#27272a", fg="#f4f4f5", relief="flat", padx=12, pady=4, font=("Segoe UI", 9)
        )
        self.mute_btn.pack(side="right", padx=10, pady=8)

        self.web_btn = tk.Button(
            top, text="Open Web App", command=lambda: webbrowser.open("http://127.0.0.1:8000"), bg="#151F30", fg="#35D6F2", relief="flat", padx=12, pady=4, font=("Segoe UI", 9, "bold")
        )
        self.web_btn.pack(side="right", padx=(0, 6), pady=8)

        self.chat = scrolledtext.ScrolledText(
            self.root, bg="#111113", fg="#e4e4e7", font=("Segoe UI", 10), wrap="word", relief="flat", padx=16, pady=12
        )
        self.chat.pack(fill="both", expand=True, padx=14, pady=6)
        self.chat.config(state="disabled")

        bottom = tk.Frame(self.root, bg="#111113")
        bottom.pack(fill="x", padx=14, pady=(6, 14))

        self.entry = tk.Entry(bottom, bg="#18181b", fg="#f4f4f5", insertbackground="#f4f4f5", font=("Segoe UI", 10), relief="flat")
        self.entry.pack(side="left", fill="x", expand=True, ipady=9, padx=(0, 8))
        self.entry.bind("<Return>", lambda _e: self._on_send_text())

        send_btn = tk.Button(
            bottom, text="Send", command=self._on_send_text, bg="#fafafa", fg="#09090b", font=("Segoe UI", 9, "bold"), relief="flat", padx=16, pady=7
        )
        send_btn.pack(side="right")

    def _set_state(self, state):
        self.ui_queue.put(("state", state))

    def _log(self, sender, text):
        self.ui_queue.put(("log", f"{sender}: {text}\n\n"))

    def _poll_ui(self):
        while not self.ui_queue.empty():
            kind, val = self.ui_queue.get_nowait()
            if kind == "state":
                self.status_dot.itemconfig(self.orb, fill=self.STATE_COLORS.get(val, "#1e88e5"))
                self.status_lbl.config(text=f"JARVIS: {val}")
            elif kind == "log":
                self.chat.config(state="normal")
                self.chat.insert("end", val)
                self.chat.see("end")
                self.chat.config(state="disabled")
        self.root.after(100, self._poll_ui)

    def _toggle_mic(self):
        self.listening_active = not self.listening_active
        self.mute_btn.config(text="Unmute Mic" if not self.listening_active else "Mute Mic")

    def _on_send_text(self):
        text = self.entry.get().strip()
        if not text:
            return
        self.entry.delete(0, "end")
        threading.Thread(target=self._handle_query, args=(text,), daemon=True).start()

    def _notify(self, msg):
        self._log("JARVIS", msg)
        self._set_state("SPEAKING")
        jarvis.speak(self.speaker, msg)
        self._set_state("IDLE")

    def _handle_query(self, text):
        self._log("You", text)
        if any(w in text.lower().split() for w in ("bye", "goodbye", "exit", "close")):
            self._notify("Goodbye, Aditya Sir. Shutting down.")
            self.root.quit()
            return

        self._set_state("THINKING")
        sys_reply = jarvis.handle_system_command(text, memory=self.memory, notify_fn=self._notify, routines=self.routines)
        if sys_reply:
            self._notify(sys_reply)
            return

        active_win = get_active_window_title()
        rag_ctx = self.rag.query(text)
        prompt_text = text
        if active_win or rag_ctx:
            extra = []
            if active_win:
                extra.append(f"[Active Window: {active_win}]")
            if rag_ctx:
                extra.append(f"[Local Docs Context:\n{rag_ctx[:1200]}]")
            prompt_text = f"{text}\n\n" + "\n".join(extra)

        answer = jarvis.ask_ollama(self.history, prompt_text, memory=self.memory)
        if answer:
            self._notify(answer)
        self._set_state("IDLE")

    def _init_and_run_voice(self):
        whisper_model = WhisperModel(jarvis.WHISPER_MODEL_SIZE, device="cpu", compute_type="int8", download_root=jarvis.WHISPER_MODEL_DIR)
        device_id, mic_rate, mic_channels = jarvis.get_input_device_config()
        start_proactive_watcher(self._notify)

        self._set_state("IDLE")
        self._log("JARVIS", "Online and ready, Aditya Sir. Say 'Hey JARVIS' or type below.")

        inline_cmd = jarvis.wait_for_wake_word(whisper_model, device_id, mic_rate, mic_channels)
        if inline_cmd and len(inline_cmd) > 3:
            self._handle_query(inline_cmd)
        else:
            self._notify("Yes, Sir? I am listening.")

        while True:
            if not self.listening_active:
                self._set_state("IDLE")
                threading.Event().wait(0.3)
                continue
            self._set_state("LISTENING")
            audio = jarvis.record_utterance(device_id, mic_rate, mic_channels)
            if audio is None:
                continue
            self._set_state("THINKING")
            text, _ = jarvis.transcribe_audio(whisper_model, audio)
            if text:
                self._handle_query(text)


if __name__ == "__main__":
    root = tk.Tk()
    app = JarvisDesktopApp(root)
    root.mainloop()
