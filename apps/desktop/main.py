"""J.A.R.V.I.S. 3.2 Futuristic Desktop HUD (PySide6) — Full Feature Parity."""

from __future__ import annotations

import html
import importlib.util
import math
import os
import secrets
import subprocess
import sys
import threading
import time
import webbrowser
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import requests

from jarvis.api.web_ui import build_web_app_url
from jarvis.brain import Intent
from jarvis.core.config import get_config
from jarvis.core.orchestrator import JarvisOrchestrator
from jarvis.tools.builtins import asks_about_active_window
from jarvis.tools.system import get_system_metrics
from jarvis.vision.screen import analyze_image_bytes
from jarvis.voice.stt import clean_transcript
from jarvis_features import get_clipboard_text, load_or_create_routines
from jarvis_pro import get_active_window_title, start_proactive_watcher

THEME_PATH = Path(__file__).resolve().parent / "themes" / "dark.qss"
LOGO_PATH = Path(__file__).resolve().parents[2] / "design" / "jarvis_logo.svg"
_LEGACY_JARVIS_PATH = Path(__file__).resolve().parents[2] / "jarvis.py"

LIGHT_QSS = """
QWidget { background-color: #F4F6FB; color: #0F172A; font-family: "Inter", "Segoe UI", sans-serif; font-size: 13px; }
QFrame#headerBar, QFrame#panel, QFrame#card { background-color: #FFFFFF; border: 1px solid #DCE3F0; border-radius: 14px; }
QFrame#subcard { background-color: #F1F5F9; border: 1px solid #DCE3F0; border-radius: 10px; }
QLabel#muted { color: #475569; font-size: 11.5px; }
QLabel#sectionTitle { color: #0D9488; font-size: 11px; font-weight: 700; letter-spacing: 0.14em; }
QLabel#title { color: #0F172A; font-size: 17px; font-weight: 800; letter-spacing: 0.12em; }
QLabel#pill { color: #0D9488; background-color: rgba(13,148,136,0.10); border: 1px solid rgba(13,148,136,0.35); border-radius: 999px; padding: 4px 10px; font-size: 11px; font-weight: 600; }
QLineEdit, QTextEdit { background-color: #FFFFFF; color: #0F172A; border: 1px solid #DCE3F0; border-radius: 11px; padding: 9px 13px; }
QLineEdit:focus { border-color: #0D9488; }
QPushButton { background-color: #EEF2F9; color: #0F172A; border: 1px solid #DCE3F0; border-radius: 10px; padding: 7px 12px; font-weight: 500; }
QPushButton:hover { border-color: #0D9488; color: #0D9488; }
QPushButton#primary { background-color: #0D9488; color: #FFFFFF; border: none; font-weight: 800; padding: 8px 18px; }
QPushButton#danger { background-color: rgba(220,38,38,0.08); color: #DC2626; border: 1px solid #DC2626; font-weight: 800; padding: 9px 14px; }
QPushButton#danger:hover { background-color: #DC2626; color: #FFFFFF; }
QProgressBar { background-color: #EEF2F9; border: 1px solid #DCE3F0; border-radius: 6px; height: 11px; text-align: center; font-size: 9.5px; font-weight: 700; color: #0F172A; }
QProgressBar::chunk { background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0D9488, stop:1 #4F46E5); border-radius: 5px; }
"""


def _load_legacy_voice():
    """Load root jarvis.py without being shadowed by the jarvis/ package."""
    spec = importlib.util.spec_from_file_location("jarvis_legacy_hud", _LEGACY_JARVIS_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


class OrbState(str, Enum):
    IDLE = "IDLE"
    LISTENING = "LISTENING"
    THINKING = "THINKING"
    SPEAKING = "SPEAKING"
    STOPPED = "STOPPED"


@dataclass(frozen=True)
class DesktopTheme:
    name: str = "jarvis-dark"
    background: str = "#0B1020"
    panel: str = "#121A33"
    border: str = "#1E2744"
    text: str = "#E6EAF5"
    muted: str = "#93A0C0"
    accent: str = "#5EEAD4"
    second: str = "#818CF8"
    danger: str = "#F16B75"
    glass_alpha: float = 0.94


STATE_COLORS: dict[OrbState, str] = {
    OrbState.IDLE: "#35C98A",
    OrbState.LISTENING: "#5EEAD4",
    OrbState.THINKING: "#818CF8",
    OrbState.SPEAKING: "#5EEAD4",
    OrbState.STOPPED: "#F16B75",
}


def load_qss_theme(path: Path | None = None) -> str:
    target = path or THEME_PATH
    if target.exists():
        return target.read_text(encoding="utf-8")
    return ""


def get_real_metrics_snapshot() -> dict[str, object]:
    """Return real psutil system metrics (never fake placeholder numbers)."""
    return get_system_metrics()


def launch_desktop_ui() -> None:
    """Launch PySide6 futuristic HUD with auto wake-word, barge-in, auto gateway, and full parity."""
    try:
        from PySide6.QtCore import QObject, Qt, QTimer, Signal  # type: ignore
        from PySide6.QtGui import (  # type: ignore
            QColor,
            QIcon,
            QKeySequence,
            QPainter,
            QPen,
            QRadialGradient,
            QShortcut,
        )
        from PySide6.QtWidgets import (  # type: ignore
            QApplication,
            QFileDialog,
            QFrame,
            QGridLayout,
            QHBoxLayout,
            QLabel,
            QLineEdit,
            QMenu,
            QMessageBox,
            QProgressBar,
            QPushButton,
            QSystemTrayIcon,
            QTextEdit,
            QVBoxLayout,
            QWidget,
        )
    except ImportError as exc:
        raise RuntimeError(
            "PySide6 is not installed. Run: .venv\\Scripts\\pip install PySide6"
        ) from exc

    class _Bridge(QObject):
        reply_ready = Signal(str, str)
        user_heard = Signal(str)
        state_changed = Signal(str)
        exit_requested = Signal()

    class JarvisOrbWidget(QWidget):
        """Tony Stark-inspired dual-ring orbital reactor with live voice wave bars."""

        def __init__(self, parent: QWidget | None = None):
            super().__init__(parent)
            self.setMinimumSize(164, 164)
            self._phase = 0.0
            self._state = OrbState.IDLE
            self._timer = QTimer(self)
            self._timer.timeout.connect(self._tick)
            self._timer.start(40)

        def set_state(self, state: OrbState) -> None:
            self._state = state
            self.update()

        def _tick(self) -> None:
            speed = 6.5 if self._state in (OrbState.THINKING, OrbState.SPEAKING) else 3.2
            self._phase = (self._phase + speed) % 360.0
            self.update()

        def paintEvent(self, _event) -> None:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.Antialiasing)
            cx, cy = self.width() / 2, self.height() / 2
            color = QColor(STATE_COLORS.get(self._state, "#5EEAD4"))
            second = QColor("#818CF8")

            grad = QRadialGradient(cx, cy, 62)
            glow = QColor(color)
            glow.setAlpha(200 if self._state != OrbState.IDLE else 110)
            grad.setColorAt(0.0, glow)
            grad.setColorAt(0.55, QColor(second.red(), second.green(), second.blue(), 85))
            grad.setColorAt(1.0, QColor(7, 11, 22, 0))
            painter.setBrush(grad)
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(int(cx - 66), int(cy - 66), 132, 132)

            # Outer counter-rotating tech ring
            pen_outer = QPen(color, 2.6)
            painter.setPen(pen_outer)
            painter.setBrush(Qt.NoBrush)
            painter.drawArc(int(cx - 56), int(cy - 56), 112, 112, int(self._phase * 16), 205 * 16)
            painter.drawArc(int(cx - 56), int(cy - 56), 112, 112, int((self._phase + 225) * 16), 60 * 16)

            # Inner accent ring
            pen_inner = QPen(second, 2.2)
            painter.setPen(pen_inner)
            painter.drawArc(int(cx - 41), int(cy - 41), 82, 82, int(-self._phase * 1.5 * 16), 165 * 16)

            # Pulsing wave bars inside reactor
            bar_pen = QPen(color, 3.2)
            bar_pen.setCapStyle(Qt.RoundCap)
            painter.setPen(bar_pen)
            active = self._state in (OrbState.LISTENING, OrbState.SPEAKING, OrbState.THINKING)
            for idx in range(-3, 4):
                x = int(cx + idx * 8)
                amp = 16 if active else 5
                h = int(4 + amp * abs(math.sin((self._phase / 18.0) + idx * 0.65)))
                painter.drawLine(x, int(cy - h), x, int(cy + h))

    class JarvisHUDWindow(QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowTitle("J.A.R.V.I.S. 3.2 HUD — Mark OS")
            self.resize(1180, 740)
            if LOGO_PATH.exists():
                self.setWindowIcon(QIcon(str(LOGO_PATH)))

            self.routines = load_or_create_routines()
            self.voice_mod = _load_legacy_voice()
            self.speaker = self.voice_mod.init_speaker()
            self.orchestrator = JarvisOrchestrator(
                routines=self.routines,
                notify_fn=self._notify_from_bg,
            )
            self.current_theme = "dark"
            self.voice_enabled = True
            self._last_reply = ""
            self._stop_flag = threading.Event()
            self._shutdown_flag = threading.Event()
            self._gateway_proc: subprocess.Popen[bytes] | None = None
            self._ensure_gateway_running()

            self.bridge = _Bridge()
            self.bridge.reply_ready.connect(self._on_reply)
            self.bridge.user_heard.connect(self._on_user_heard)
            self.bridge.state_changed.connect(self._set_orb_state_text)
            self.bridge.exit_requested.connect(lambda: QTimer.singleShot(800, QApplication.quit))

            # Main vertical layout: Top header + 3-column body
            outer = QVBoxLayout(self)
            outer.setContentsMargins(14, 14, 14, 14)
            outer.setSpacing(12)

            # Top Header Bar
            header = QFrame()
            header.setObjectName("headerBar")
            header_l = QHBoxLayout(header)
            header_l.setContentsMargins(16, 10, 16, 10)
            logo_lbl = QLabel()
            if LOGO_PATH.exists():
                logo_lbl.setPixmap(QIcon(str(LOGO_PATH)).pixmap(30, 30))
            title_col = QVBoxLayout()
            title_lbl = QLabel("J.A.R.V.I.S.")
            title_lbl.setObjectName("title")
            sub_lbl = QLabel("Personal AI Operating System · Hands-Free Wake Word + Interruption Active")
            sub_lbl.setObjectName("muted")
            title_col.addWidget(title_lbl)
            title_col.addWidget(sub_lbl)

            cfg = self.orchestrator.config
            pill = QLabel(f"ONLINE · {cfg.ollama_model} · {cfg.ollama_vision_model}")
            pill.setObjectName("pill")

            self.voice_btn = QPushButton("Voice: On")
            self.voice_btn.clicked.connect(self._toggle_voice)
            self.theme_btn = QPushButton("Light")
            self.theme_btn.clicked.connect(self._toggle_theme)
            web_btn = QPushButton("Open Web App")
            web_btn.clicked.connect(self._open_web_app)
            stop_top_btn = QPushButton("Stop Speech")
            stop_top_btn.clicked.connect(self._stop_speech_only)

            header_l.addWidget(logo_lbl)
            header_l.addLayout(title_col)
            header_l.addStretch(1)
            header_l.addWidget(pill)
            header_l.addWidget(stop_top_btn)
            header_l.addWidget(self.voice_btn)
            header_l.addWidget(self.theme_btn)
            header_l.addWidget(web_btn)
            outer.addWidget(header)

            # 3-Column Body
            body = QHBoxLayout()
            body.setSpacing(12)

            # Left Command Dock
            left = QFrame()
            left.setObjectName("panel")
            left.setFixedWidth(265)
            left_l = QVBoxLayout(left)
            left_l.setContentsMargins(14, 14, 14, 14)
            left_l.setSpacing(10)

            arc_lbl = QLabel("ARC REACTOR CORE")
            arc_lbl.setObjectName("sectionTitle")
            arc_lbl.setAlignment(Qt.AlignCenter)
            self.orb = JarvisOrbWidget()
            self.state_lbl = QLabel("INITIALIZING VOICE...")
            self.state_lbl.setObjectName("muted")
            self.state_lbl.setAlignment(Qt.AlignCenter)

            left_l.addWidget(arc_lbl)
            left_l.addWidget(self.orb, alignment=Qt.AlignCenter)
            left_l.addWidget(self.state_lbl)

            cmd_lbl = QLabel("QUICK COMMANDS")
            cmd_lbl.setObjectName("sectionTitle")
            left_l.addWidget(cmd_lbl)

            grid = QGridLayout()
            grid.setSpacing(6)
            quick_items = (
                ("Briefing", "Good morning", 0, 0),
                ("Schedule", "aaj ka schedule kya hai", 0, 1),
                ("Screen Fix", "screen ka error samjhao", 1, 0),
                ("Screenshot", "take a screenshot", 1, 1),
                ("Exam Quiz", "start quiz", 2, 0),
                ("To-dos", "list todos", 2, 1),
                ("Reminders", "list reminders", 3, 0),
                ("Notes", "my notes", 3, 1),
            )
            for label, cmd, r, c in quick_items:
                btn = QPushButton(label)
                btn.clicked.connect(lambda _=False, q=cmd: self._dispatch(q))
                grid.addWidget(btn, r, c)
            left_l.addLayout(grid)

            photo_full = QPushButton("Analyze Photo / Document")
            photo_full.clicked.connect(self._on_upload_photo)
            left_l.addWidget(photo_full)
            left_l.addStretch(1)

            stop_btn = QPushButton("EMERGENCY STOP")
            stop_btn.setObjectName("danger")
            stop_btn.clicked.connect(self._emergency_stop)
            left_l.addWidget(stop_btn)

            # Center Console
            center = QFrame()
            center.setObjectName("panel")
            center_l = QVBoxLayout(center)
            center_l.setContentsMargins(14, 14, 14, 14)
            center_l.setSpacing(10)

            self.chat = QTextEdit()
            self.chat.setReadOnly(True)
            self.chat.append(
                "<div style='padding:8px 12px;margin:4px 0;background:#141E38;border-radius:10px;border-left:3px solid #5EEAD4;'>"
                "<b>J.A.R.V.I.S.:</b> Good evening, Aditya Sir. All systems online. Say <b>'Hey JARVIS'</b> anytime — hands-free wake word &amp; interruption are active."
                "</div>"
            )
            center_l.addWidget(self.chat)

            input_row = QHBoxLayout()
            input_row.setSpacing(8)
            photo_sm_btn = QPushButton("Photo")
            photo_sm_btn.clicked.connect(self._on_upload_photo)
            self.entry = QLineEdit()
            self.entry.setPlaceholderText("Ask J.A.R.V.I.S. anything, play a song, open an app, or upload a photo...")
            self.entry.returnPressed.connect(self._on_send)
            stop_sm_btn = QPushButton("Stop")
            stop_sm_btn.clicked.connect(self._stop_speech_only)
            like_btn = QPushButton("+1")
            like_btn.setToolTip("Good reply")
            like_btn.clicked.connect(lambda: self._record_feedback(1))
            dislike_btn = QPushButton("-1")
            dislike_btn.setToolTip("Needs improvement")
            dislike_btn.clicked.connect(lambda: self._record_feedback(-1))
            send_btn = QPushButton("Send")
            send_btn.setObjectName("primary")
            send_btn.clicked.connect(self._on_send)
            input_row.addWidget(photo_sm_btn)
            input_row.addWidget(self.entry, 1)
            input_row.addWidget(like_btn)
            input_row.addWidget(dislike_btn)
            input_row.addWidget(stop_sm_btn)
            input_row.addWidget(send_btn)
            center_l.addLayout(input_row)

            # Right Telemetry Rail
            right = QFrame()
            right.setObjectName("panel")
            right.setFixedWidth(250)
            right_l = QVBoxLayout(right)
            right_l.setContentsMargins(14, 14, 14, 14)
            right_l.setSpacing(10)

            m_title = QLabel("LIVE TELEMETRY")
            m_title.setObjectName("sectionTitle")
            right_l.addWidget(m_title)

            self.cpu_bar = QProgressBar()
            self.ram_bar = QProgressBar()
            self.bat_bar = QProgressBar()
            for name, bar in (("CPU LOAD", self.cpu_bar), ("MEMORY (RAM)", self.ram_bar), ("BATTERY", self.bat_bar)):
                lbl = QLabel(name)
                lbl.setObjectName("muted")
                right_l.addWidget(lbl)
                right_l.addWidget(bar)

            sys_card = QFrame()
            sys_card.setObjectName("subcard")
            sc_l = QVBoxLayout(sys_card)
            sc_l.addWidget(QLabel("<b>ACTIVE ENGINES</b>"))
            sc_l.addWidget(QLabel(f"Chat LLM: {cfg.ollama_model}"))
            sc_l.addWidget(QLabel(f"Vision: {cfg.ollama_vision_model}"))
            sc_l.addWidget(QLabel(f"Whisper STT: {cfg.whisper_model_size}"))
            sc_l.addWidget(QLabel("Wake Word: Hey JARVIS"))
            right_l.addWidget(sys_card)

            todo_title = QLabel("PENDING TASKS & REMINDERS")
            todo_title.setObjectName("sectionTitle")
            right_l.addWidget(todo_title)
            self.tasks_lbl = QLabel("Loading...")
            self.tasks_lbl.setObjectName("muted")
            self.tasks_lbl.setWordWrap(True)
            right_l.addWidget(self.tasks_lbl)
            right_l.addStretch(1)

            body.addWidget(left)
            body.addWidget(center, 1)
            body.addWidget(right)
            outer.addLayout(body, 1)

            # Live metrics & tasks timer
            self._metrics_timer = QTimer(self)
            self._metrics_timer.timeout.connect(self._refresh_metrics)
            self._metrics_timer.start(3000)
            self._refresh_metrics()

            # System tray icon
            self.tray = None
            if QSystemTrayIcon.isSystemTrayAvailable():
                self.tray = QSystemTrayIcon(self.windowIcon(), self)
                menu = QMenu()
                menu.addAction("Show HUD", self.showNormal)
                menu.addAction("Open Web App", self._open_web_app)
                menu.addAction("Emergency Stop", self._emergency_stop)
                menu.addAction("Quit", QApplication.quit)
                self.tray.setContextMenu(menu)
                self.tray.setToolTip("J.A.R.V.I.S. 3.2 HUD")
                self.tray.show()

            self.shortcut_toggle = QShortcut(QKeySequence("Ctrl+Shift+J"), self)
            self.shortcut_toggle.activated.connect(self._toggle_visibility)

            # Auto-start ALL legacy features: missed reminders, proactive watcher, & hands-free wake-word loop!
            for missed_msg in self.orchestrator.announce_missed_reminders():
                self._append_msg("J.A.R.V.I.S.", missed_msg)
                self._speak_async(missed_msg)
            threading.Thread(target=lambda: start_proactive_watcher(self._notify_from_bg), daemon=True).start()
            threading.Thread(target=self._init_and_run_handsfree_voice, daemon=True).start()

        def _gateway_healthy(self) -> bool:
            try:
                return requests.get("http://127.0.0.1:8000/health", timeout=0.6).ok
            except Exception:
                return False

        def _ensure_gateway_running(self) -> None:
            if not os.environ.get("JARVIS_API_TOKEN", "").strip():
                os.environ["JARVIS_API_TOKEN"] = secrets.token_urlsafe(24)
            if self._gateway_healthy():
                return
            if self._gateway_proc is not None and self._gateway_proc.poll() is None:
                return
            root_dir = Path(__file__).resolve().parents[2]
            self._gateway_proc = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "jarvis.api.gateway:app", "--host", "127.0.0.1", "--port", "8000"],
                cwd=str(root_dir),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

        def _open_web_app(self) -> None:
            self._ensure_gateway_running()
            for _ in range(15):
                if self._gateway_healthy():
                    break
                time.sleep(0.2)
            webbrowser.open(
                build_web_app_url("http://127.0.0.1:8000", os.environ.get("JARVIS_API_TOKEN", ""))
            )

        def closeEvent(self, event) -> None:
            self._shutdown_flag.set()
            self.voice_mod.stop_speaking()
            if self._gateway_proc is not None and self._gateway_proc.poll() is None:
                self._gateway_proc.terminate()
            super().closeEvent(event)

        def _toggle_visibility(self) -> None:
            if self.isVisible() and not self.isMinimized():
                self.hide()
            else:
                self.showNormal()
                self.raise_()
                self.activateWindow()

        def _append_msg(self, sender: str, text: str) -> None:
            safe_s = html.escape(sender)
            safe_t = html.escape(text).replace("\n", "<br>")
            if sender == "You":
                self.chat.append(
                    f"<p style='margin:6px 0;color:#E6EAF5;'><b style='color:#818CF8;'>{safe_s}:</b> {safe_t}</p>"
                )
            else:
                self.chat.append(
                    f"<p style='margin:6px 0 10px 0;color:#D6DDF0;'><b style='color:#5EEAD4;'>{safe_s}:</b> {safe_t}</p>"
                )

        def _notify_from_bg(self, msg: str) -> None:
            self.bridge.reply_ready.emit("J.A.R.V.I.S.", msg)

        def _toggle_voice(self) -> None:
            self.voice_enabled = not self.voice_enabled
            self.voice_btn.setText("Voice: On" if self.voice_enabled else "Voice: Off")
            if not self.voice_enabled:
                self.voice_mod.stop_speaking()

        def _toggle_theme(self) -> None:
            app_inst = QApplication.instance()
            if self.current_theme == "dark":
                self.current_theme = "light"
                self.theme_btn.setText("Dark")
                if app_inst:
                    app_inst.setStyleSheet(LIGHT_QSS)
            else:
                self.current_theme = "dark"
                self.theme_btn.setText("Light")
                if app_inst:
                    app_inst.setStyleSheet(load_qss_theme())

        def _stop_speech_only(self) -> None:
            self.voice_mod.stop_speaking()
            self.bridge.state_changed.emit(OrbState.IDLE.value)
            self._append_msg("J.A.R.V.I.S.", "[Speech interrupted]")

        def _speak_async(self, text: str) -> None:
            if not self.voice_enabled or not text.strip():
                return

            def _tts_worker() -> None:
                self.bridge.state_changed.emit(OrbState.SPEAKING.value)
                try:
                    self.voice_mod.speak(self.speaker, text)
                finally:
                    if not self._stop_flag.is_set() and not self._shutdown_flag.is_set():
                        self.bridge.state_changed.emit(OrbState.IDLE.value)

            threading.Thread(target=_tts_worker, daemon=True).start()

        def _init_and_run_handsfree_voice(self) -> None:
            """Auto-start legacy hands-free wake-word + interruption voice loop."""
            try:
                from faster_whisper import WhisperModel

                cfg = self.orchestrator.config
                whisper_model = WhisperModel(
                    cfg.whisper_model_size,
                    device="cpu",
                    compute_type="int8",
                    download_root=str(cfg.models_dir),
                )
                dev_id, mic_rate, mic_channels = self.voice_mod.get_input_device_config()
                self.bridge.state_changed.emit(OrbState.IDLE.value)
                self._speak_async("All systems online, Aditya Sir. Say Hey JARVIS anytime.")

                inline_cmd = self.voice_mod.wait_for_wake_word(
                    whisper_model, dev_id, mic_rate, mic_channels
                )
                if inline_cmd and len(inline_cmd) > 3:
                    cleaned = clean_transcript(inline_cmd)
                    if cleaned:
                        self.bridge.user_heard.emit(cleaned)
                else:
                    self.bridge.reply_ready.emit("J.A.R.V.I.S.", "Yes, Sir? I am listening.")

                while not self._shutdown_flag.is_set():
                    if self.voice_mod.IS_SPEAKING.is_set():
                        threading.Event().wait(0.03)
                        continue
                    if self.voice_mod.BARGE_IN_TRIGGERED.is_set():
                        self.voice_mod.BARGE_IN_TRIGGERED.clear()
                        self.bridge.reply_ready.emit("J.A.R.V.I.S.", "[Listening to your interruption...]")
                    self.bridge.state_changed.emit(OrbState.LISTENING.value)
                    audio = self.voice_mod.record_utterance(dev_id, mic_rate, mic_channels)
                    if self._shutdown_flag.is_set() or audio is None:
                        continue
                    self.bridge.state_changed.emit(OrbState.THINKING.value)
                    text, _ = self.voice_mod.transcribe_audio(whisper_model, audio)
                    text = clean_transcript(text)
                    if text:
                        self.bridge.user_heard.emit(text)
            except Exception as exc:
                self.bridge.reply_ready.emit("J.A.R.V.I.S.", f"Voice loop unavailable: {exc}")
                self.bridge.state_changed.emit(OrbState.IDLE.value)

        def _on_user_heard(self, text: str) -> None:
            self._dispatch(text)

        def _confirm_sensitive(self, action_text: str) -> bool:
            box = QMessageBox(self)
            box.setWindowTitle("J.A.R.V.I.S. Permission Required")
            box.setText(f"Approve this sensitive action?\n\n{action_text}")
            box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
            box.setDefaultButton(QMessageBox.No)
            return box.exec() == QMessageBox.Yes

        def _on_upload_photo(self) -> None:
            path, _ = QFileDialog.getOpenFileName(
                self,
                "Select Photo or Document Image",
                "",
                "Images (*.png *.jpg *.jpeg *.webp *.bmp)",
            )
            if not path:
                return
            question = self.entry.text().strip() or "Describe this photo or document clearly and read any important text."
            self.entry.clear()
            self._append_msg("You", f"[Photo: {Path(path).name}] {question}")
            self.bridge.state_changed.emit(OrbState.THINKING.value)

            def _vision_worker() -> None:
                cfg = get_config()
                try:
                    image_bytes = Path(path).read_bytes()
                    reply = analyze_image_bytes(
                        image_bytes,
                        question=question,
                        model=cfg.ollama_vision_model,
                        ollama_host=cfg.ollama_host,
                    )
                    self.bridge.reply_ready.emit(
                        "J.A.R.V.I.S.",
                        reply or "Could not extract details from this image, Aditya Sir.",
                    )
                except Exception as exc:
                    self.bridge.reply_ready.emit(
                        "J.A.R.V.I.S.",
                        f"Unable to analyze photo right now, Aditya Sir: {exc}",
                    )
                    self.bridge.state_changed.emit(OrbState.IDLE.value)

            threading.Thread(target=_vision_worker, daemon=True).start()

        def _set_orb_state_text(self, state_name: str) -> None:
            st = OrbState(state_name)
            self.orb.set_state(st)
            self.state_lbl.setText(st.value)

        def _refresh_metrics(self) -> None:
            m = get_real_metrics_snapshot()
            self.cpu_bar.setValue(int(m["cpu_percent"]))
            self.ram_bar.setValue(int(m["ram_percent"]))
            bp = m.get("battery_percent")
            if bp is not None:
                self.bat_bar.setValue(int(bp))
            else:
                self.bat_bar.setFormat("N/A")
            try:
                todos = self.orchestrator.memory.list_todos()
                rems = self.orchestrator.memory.list_reminders()
                lines = []
                if todos:
                    lines.append("To-dos: " + ", ".join(t["title"] for t in todos[:3]))
                if rems:
                    lines.append("Next: " + rems[0]["message"])
                self.tasks_lbl.setText("\n".join(lines) if lines else "No pending tasks or reminders.")
            except Exception:
                pass

        def _emergency_stop(self) -> None:
            self._stop_flag.set()
            self.voice_mod.stop_speaking()
            self.bridge.state_changed.emit(OrbState.STOPPED.value)
            self._append_msg("J.A.R.V.I.S.", "Emergency stop activated.")
            if self.tray:
                self.tray.showMessage("J.A.R.V.I.S.", "Emergency stop activated.", QSystemTrayIcon.Warning, 2000)

        def _on_send(self) -> None:
            text = self.entry.text().strip()
            if not text:
                return
            self.entry.clear()
            self._dispatch(text)

        def _dispatch(self, text: str) -> None:
            self._stop_flag.clear()
            self._append_msg("You", text)
            self.bridge.state_changed.emit(OrbState.THINKING.value)

            def _worker() -> None:
                context_parts: list[str] = []
                if asks_about_active_window(text):
                    active_win = get_active_window_title()
                    if active_win:
                        context_parts.append(f"Active Window: {active_win}")
                if "clipboard" in text.lower():
                    clip = get_clipboard_text()
                    context_parts.append(
                        f"Clipboard content:\n{clip[:1500]}" if clip else "Clipboard: (empty)"
                    )
                res = self.orchestrator.handle_text(
                    text,
                    session_id="pyside-hud",
                    device_id="pc-desktop",
                    context="\n".join(context_parts),
                )
                if not self._stop_flag.is_set():
                    self.bridge.reply_ready.emit("J.A.R.V.I.S.", res.text)
                    self.bridge.state_changed.emit(OrbState.IDLE.value)
                if res.intent == Intent.EXIT:
                    self.bridge.exit_requested.emit()

            threading.Thread(target=_worker, daemon=True).start()

        def _record_feedback(self, rating: int) -> None:
            if not self._last_reply:
                return
            self.orchestrator.memory.save_feedback("pyside-hud", self._last_reply, rating)
            label = "Positive feedback saved." if rating > 0 else "Feedback noted — I will keep improving."
            self._append_msg("J.A.R.V.I.S.", label)

        def _on_reply(self, sender: str, text: str) -> None:
            self._last_reply = text
            self._append_msg(sender, text)
            self._speak_async(text)

    app = QApplication([])
    qss = load_qss_theme()
    if qss:
        app.setStyleSheet(qss)
    win = JarvisHUDWindow()
    win.show()
    app.exec()


if __name__ == "__main__":
    launch_desktop_ui()
