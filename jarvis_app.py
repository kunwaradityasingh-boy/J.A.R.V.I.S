import queue
import threading
import tkinter as tk
import webbrowser
from collections import deque
from tkinter import filedialog, scrolledtext
import importlib.util
import os
import re
from pathlib import Path
from faster_whisper import WhisperModel
from jarvis.api.web_ui import build_web_app_url
from jarvis.brain import Intent
from jarvis.core.orchestrator import JarvisOrchestrator
from jarvis_features import get_clipboard_text, load_or_create_routines
from jarvis_pro import get_active_window_title, start_proactive_watcher

_jarvis_spec = importlib.util.spec_from_file_location("jarvis_legacy", Path(__file__).with_name("jarvis.py"))
jarvis = importlib.util.module_from_spec(_jarvis_spec)
_jarvis_spec.loader.exec_module(jarvis)


class JarvisDesktopApp:
    """Iron Man themed Desktop GUI for JARVIS."""

    THEMES = {
        "dark": {
            "bg": "#0B1020",
            "surface": "#121A33",
            "card": "#1E2744",
            "text": "#E6EAF5",
            "muted": "#93A0C0",
            "accent": "#5EEAD4",
            "second": "#818CF8",
            "on_accent": "#0B1020",
            "ring": "#5EEAD4",
        },
        "light": {
            "bg": "#F4F6FB",
            "surface": "#FFFFFF",
            "card": "#DCE3F0",
            "text": "#0F172A",
            "muted": "#475569",
            "accent": "#0D9488",
            "second": "#4F46E5",
            "on_accent": "#FFFFFF",
            "ring": "#0D9488",
        },
    }

    STATE_COLORS = {
        "LOADING": "#F5B94C",
        "IDLE": "#35C98A",
        "LISTENING": "#5EEAD4",
        "THINKING": "#818CF8",
        "SPEAKING": "#5EEAD4",
    }

    def __init__(self, root):
        self.root = root
        self.root.title("J.A.R.V.I.S. 3.0")
        self.root.geometry("860x620")
        self.current_theme = "dark"
        self.root.configure(bg=self.THEMES[self.current_theme]["bg"])

        self.ui_queue = queue.Queue()
        self.listening_active = True
        self.speaker = jarvis.init_speaker()
        self.routines = load_or_create_routines()
        self.orchestrator = JarvisOrchestrator(routines=self.routines, notify_fn=self._notify)

        self._build_ui()
        self._apply_theme()
        self.root.after(100, self._poll_ui)
        threading.Thread(target=self._init_and_run_voice, daemon=True).start()

    def _build_ui(self):
        self.top = tk.Frame(self.root, height=54)
        self.top.pack(fill="x", padx=16, pady=(14, 8))

        self.status_dot = tk.Canvas(self.top, width=32, height=32, highlightthickness=0)
        self.status_dot.pack(side="left", padx=(12, 10), pady=10)
        self.logo_bg = self.status_dot.create_rectangle(2, 2, 30, 30, fill="#0B1020", outline="#1E2744", width=1.5)
        self.status_dot.create_line(9, 13, 9, 19, fill="#5EEAD4", width=2.5, capstyle="round")
        self.status_dot.create_line(13, 11, 13, 19, fill="#5EEAD4", width=2.5, capstyle="round")
        self.status_dot.create_line(18, 9, 25, 9, fill="#818CF8", width=2.5, capstyle="round")
        self.orb_ring = self.status_dot.create_oval(2, 2, 30, 30, outline="#5EEAD4", width=1.2)
        self.orb = self.status_dot.create_arc(17, 9, 24, 24, start=0, extent=-210, style="arc", outline="#5EEAD4", width=2.8)

        self.status_lbl = tk.Label(
            self.top, text="J.A.R.V.I.S. · Initializing", font=("Segoe UI", 10, "bold")
        )
        self.status_lbl.pack(side="left")

        self.mute_btn = tk.Button(
            self.top, text="Mute Mic", command=self._toggle_mic, relief="flat", padx=12, pady=5, font=("Segoe UI", 9)
        )
        self.mute_btn.pack(side="right", padx=12, pady=10)

        self.web_btn = tk.Button(
            self.top,
            text="Open Web App",
            command=lambda: webbrowser.open(
                build_web_app_url("http://127.0.0.1:8000", os.environ.get("JARVIS_API_TOKEN", ""))
            ),
            relief="flat",
            padx=12,
            pady=5,
            font=("Segoe UI", 9, "bold"),
        )
        self.web_btn.pack(side="right", padx=(0, 6), pady=10)

        self.theme_btn = tk.Button(
            self.top, text="Light", command=self._toggle_theme, relief="flat", padx=12, pady=5, font=("Segoe UI", 9)
        )
        self.theme_btn.pack(side="right", padx=(0, 6), pady=10)

        self.photo_btn = tk.Button(
            self.top, text="Photo", command=self._on_upload_photo, relief="flat", padx=12, pady=5, font=("Segoe UI", 9)
        )
        self.photo_btn.pack(side="right", padx=(0, 6), pady=10)

        self.stop_btn = tk.Button(
            self.top, text="Stop", command=self._on_stop_speaking, bg="#F16B75", fg="#0B1020", relief="flat", padx=12, pady=5, font=("Segoe UI", 9, "bold")
        )
        self.stop_btn.pack(side="right", padx=(0, 6), pady=10)

        self.chat = scrolledtext.ScrolledText(
            self.root, font=("Segoe UI", 10), wrap="word", relief="flat", padx=18, pady=12
        )
        self.chat.pack(fill="both", expand=True, padx=16, pady=6)
        self.chat.config(state="disabled")

        self.bottom = tk.Frame(self.root)
        self.bottom.pack(fill="x", padx=16, pady=(6, 16))

        self.entry = tk.Entry(self.bottom, font=("Segoe UI", 10), relief="flat")
        self.entry.pack(side="left", fill="x", expand=True, ipady=10, padx=(0, 10))
        self.entry.bind("<Return>", lambda _e: self._on_send_text())

        self.send_btn = tk.Button(
            self.bottom, text="Send", command=self._on_send_text, font=("Segoe UI", 9, "bold"), relief="flat", padx=18, pady=8
        )
        self.send_btn.pack(side="right")

    def _toggle_theme(self):
        self.current_theme = "light" if self.current_theme == "dark" else "dark"
        self._apply_theme()

    def _apply_theme(self):
        t = self.THEMES[self.current_theme]
        self.root.configure(bg=t["bg"])
        self.top.configure(bg=t["surface"])
        self.status_dot.configure(bg=t["surface"])
        self.status_dot.itemconfig(self.orb_ring, outline=t["ring"])
        self.status_lbl.configure(fg=t["text"], bg=t["surface"])
        self.mute_btn.configure(bg=t["card"], fg=t["text"])
        self.web_btn.configure(bg=t["card"], fg=t["accent"])
        self.theme_btn.configure(
            bg=t["card"],
            fg=t["text"],
            text="Light" if self.current_theme == "dark" else "Dark",
        )
        self.photo_btn.configure(bg=t["card"], fg=t["text"])
        self.stop_btn.configure(bg="#F16B75", fg="#0B1020")
        self.chat.configure(bg=t["bg"], fg=t["text"])
        self.bottom.configure(bg=t["bg"])
        self.entry.configure(bg=t["surface"], fg=t["text"], insertbackground=t["accent"])
        self.send_btn.configure(bg=t["accent"], fg=t["on_accent"])

    def _set_state(self, state):
        self.ui_queue.put(("state", state))

    def _log(self, sender, text):
        self.ui_queue.put(("log", f"{sender}: {text}\n\n"))

    def _poll_ui(self):
        while not self.ui_queue.empty():
            kind, val = self.ui_queue.get_nowait()
            if kind == "state":
                col = self.STATE_COLORS.get(val, "#5EEAD4")
                self.status_dot.itemconfig(self.orb, outline=col)
                self.status_dot.itemconfig(self.orb_ring, outline=col)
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

    def _on_stop_speaking(self):
        jarvis.stop_speaking()
        self._set_state("IDLE")
        self._log("JARVIS", "[Speech interrupted]")

    def _on_upload_photo(self):
        path = filedialog.askopenfilename(
            title="Select Photo or Document Image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp")],
        )
        if not path:
            return
        question = self.entry.get().strip() or "Describe this photo or document clearly and read any important text."
        self.entry.delete(0, "end")
        threading.Thread(target=self._analyze_photo_file, args=(path, question), daemon=True).start()

    def _analyze_photo_file(self, path, question):
        from jarvis.core.config import get_config
        from jarvis.vision.screen import analyze_image_bytes

        self._log("You", f"[Photo: {Path(path).name}] {question}")
        self._set_state("THINKING")
        cfg = get_config()
        try:
            image_bytes = Path(path).read_bytes()
            reply = analyze_image_bytes(
                image_bytes,
                question=question,
                model=cfg.ollama_vision_model,
                ollama_host=cfg.ollama_host,
            )
            self._notify(reply or "Could not extract details from this image, Aditya Sir.")
        except Exception as exc:
            self._notify(f"Unable to analyze photo right now, Aditya Sir: {exc}")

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
        self._set_state("THINKING")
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
        res = self.orchestrator.handle_text(
            text,
            session_id="desktop",
            device_id="pc-desktop",
            context="\n".join(context_parts),
        )
        if res.text:
            self._notify(res.text)
        if res.intent == Intent.EXIT:
            self.root.quit()
            return
        self._set_state("IDLE")

    def _init_and_run_voice(self):
        whisper_model = WhisperModel(jarvis.WHISPER_MODEL_SIZE, device="cpu", compute_type="int8", download_root=jarvis.WHISPER_MODEL_DIR)
        device_id, mic_rate, mic_channels = jarvis.get_input_device_config()
        for missed_msg in self.orchestrator.announce_missed_reminders():
            self._notify(missed_msg)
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
                threading.Event().wait(0.2)
                continue
            if jarvis.IS_SPEAKING.is_set():
                threading.Event().wait(0.03)
                continue
            if jarvis.BARGE_IN_TRIGGERED.is_set():
                jarvis.BARGE_IN_TRIGGERED.clear()
                self._log("JARVIS", "[Listening to your interruption...]")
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
