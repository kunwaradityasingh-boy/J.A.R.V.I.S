"""J.A.R.V.I.S. 3.1 Futuristic Desktop HUD (PySide6)."""

from __future__ import annotations

import html
import importlib.util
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
LIGHT_QSS = """
QWidget { background-color: #F4F6FB; color: #0F172A; font-family: "Inter", "Segoe UI", sans-serif; font-size: 13px; }
QFrame#panel, QFrame#card { background-color: #FFFFFF; border: 1px solid #DCE3F0; border-radius: 12px; }
QLabel#muted { color: #475569; font-size: 12px; }
QLabel#title { color: #0F172A; font-size: 16px; font-weight: 700; letter-spacing: 0.08em; }
QLineEdit, QTextEdit { background-color: #FFFFFF; color: #0F172A; border: 1px solid #DCE3F0; border-radius: 10px; padding: 8px 12px; }
QLineEdit:focus { border-color: #0D9488; }
QPushButton { background-color: #EEF2F9; color: #0F172A; border: 1px solid #DCE3F0; border-radius: 10px; padding: 8px 14px; }
QPushButton:hover { border-color: #0D9488; color: #0D9488; }
QPushButton#primary { background-color: #0D9488; color: #FFFFFF; border-color: #0D9488; font-weight: 700; }
QPushButton#danger { background-color: transparent; color: #DC2626; border: 1px solid #DC2626; font-weight: 700; }
QPushButton#danger:hover { background-color: #DC2626; color: #FFFFFF; }
QProgressBar { background-color: #EEF2F9; border: 1px solid #DCE3F0; border-radius: 6px; height: 10px; text-align: center; font-size: 10px; color: #0F172A; }
QProgressBar::chunk { background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0D9488, stop:1 #4F46E5); border-radius: 5px; }
"""
LOGO_PATH = Path(__file__).resolve().parents[2] / "design" / "jarvis_logo.svg"
_LEGACY_JARVIS_PATH = Path(__file__).resolve().parents[2] / "jarvis.py"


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
    """Launch PySide6 futuristic HUD with animated orb, real metrics, and system tray."""
    try:
        from PySide6.QtCore import Qt, QTimer, Signal, QObject  # type: ignore
        from PySide6.QtGui import QColor, QIcon, QKeySequence, QPainter, QPen, QRadialGradient, QShortcut  # type: ignore
        from PySide6.QtWidgets import (  # type: ignore
            QApplication,
            QFileDialog,
            QFrame,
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
        """Animated glowing orbital core representing J.A.R.V.I.S. state."""

        def __init__(self, parent: QWidget | None = None):
            super().__init__(parent)
            self.setMinimumSize(130, 130)
            self._phase = 0.0
            self._state = OrbState.IDLE
            self._timer = QTimer(self)
            self._timer.timeout.connect(self._tick)
            self._timer.start(45)

        def set_state(self, state: OrbState) -> None:
            self._state = state
            self.update()

        def _tick(self) -> None:
            self._phase = (self._phase + 4.0) % 360.0
            self.update()

        def paintEvent(self, _event) -> None:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.Antialiasing)
            cx, cy = self.width() / 2, self.height() / 2
            color = QColor(STATE_COLORS.get(self._state, "#5EEAD4"))
            second = QColor("#818CF8")

            grad = QRadialGradient(cx, cy, 48)
            glow = QColor(color)
            glow.setAlpha(180 if self._state != OrbState.IDLE else 115)
            grad.setColorAt(0.0, glow)
            grad.setColorAt(0.65, QColor(second.red(), second.green(), second.blue(), 80))
            grad.setColorAt(1.0, QColor(11, 16, 32, 0))
            painter.setBrush(grad)
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(int(cx - 50), int(cy - 50), 100, 100)

            pen_outer = QPen(color, 2.5)
            painter.setPen(pen_outer)
            painter.setBrush(Qt.NoBrush)
            painter.drawArc(int(cx - 42), int(cy - 42), 84, 84, int(self._phase * 16), 210 * 16)

            pen_inner = QPen(second, 2.0)
            painter.setPen(pen_inner)
            painter.drawArc(int(cx - 30), int(cy - 30), 60, 60, int(-self._phase * 1.4 * 16), 160 * 16)

            # Audio wave pulse bars when listening/speaking
            if self._state in (OrbState.LISTENING, OrbState.SPEAKING):
                import math

                bar_pen = QPen(color, 3.0)
                bar_pen.setCapStyle(Qt.RoundCap)
                painter.setPen(bar_pen)
                for idx in range(-2, 3):
                    x = int(cx + idx * 9)
                    h = int(6 + 10 * abs(math.sin((self._phase / 20.0) + idx * 0.7)))
                    painter.drawLine(x, int(cy - h), x, int(cy + h))

    class JarvisHUDWindow(QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowTitle("J.A.R.V.I.S. 3.1 HUD")
            self.resize(1040, 680)
            if LOGO_PATH.exists():
                self.setWindowIcon(QIcon(str(LOGO_PATH)))

            self.routines = load_or_create_routines()
            self.voice_mod = _load_legacy_voice()
            self.speaker = self.voice_mod.init_speaker()
            self.orchestrator = JarvisOrchestrator(routines=self.routines, notify_fn=self._notify_from_bg)
            self.current_theme = "dark"
            self.voice_enabled = True
            self.mic_active = False
            self._mic_thread: threading.Thread | None = None
            self._gateway_proc: subprocess.Popen[bytes] | None = None
            self._ensure_gateway_running()
            self.bridge = _Bridge()
            self.bridge.reply_ready.connect(self._on_reply)
            self.bridge.user_heard.connect(self._on_user_heard)
            self.bridge.state_changed.connect(self._set_orb_state_text)
            self.bridge.exit_requested.connect(lambda: QTimer.singleShot(800, QApplication.quit))
            self._stop_flag = threading.Event()

            root_layout = QHBoxLayout(self)
            root_layout.setContentsMargins(16, 16, 16, 16)
            root_layout.setSpacing(14)

            # Left HUD column: Orb + Quick actions
            left = QFrame()
            left.setObjectName("panel")
            left.setFixedWidth(250)
            left_l = QVBoxLayout(left)
            title = QLabel("J.A.R.V.I.S.")
            title.setObjectName("title")
            title.setAlignment(Qt.AlignCenter)
            sub = QLabel("Personal AI OS · HUD")
            sub.setObjectName("muted")
            sub.setAlignment(Qt.AlignCenter)
            self.orb = JarvisOrbWidget()
            self.state_lbl = QLabel("IDLE · READY")
            self.state_lbl.setObjectName("muted")
            self.state_lbl.setAlignment(Qt.AlignCenter)

            left_l.addWidget(title)
            left_l.addWidget(sub)
            left_l.addWidget(self.orb, alignment=Qt.AlignCenter)
            left_l.addWidget(self.state_lbl)
            left_l.addSpacing(8)

            for label, cmd in (
                ("Daily Briefing", "Good morning"),
                ("Screen Error Helper", "screen ka error samjhao"),
                ("Start Exam Quiz", "start quiz"),
                ("List To-dos", "list todos"),
            ):
                b = QPushButton(label)
                b.clicked.connect(lambda _=False, c=cmd: self._dispatch(c))
                left_l.addWidget(b)

            self.mic_btn = QPushButton("Mic: Off (Start Voice)")
            self.mic_btn.clicked.connect(self._toggle_mic)
            left_l.addWidget(self.mic_btn)

            self.voice_btn = QPushButton("Voice: On")
            self.voice_btn.clicked.connect(self._toggle_voice)
            left_l.addWidget(self.voice_btn)

            self.theme_btn = QPushButton("Light Theme")
            self.theme_btn.clicked.connect(self._toggle_theme)
            left_l.addWidget(self.theme_btn)

            photo_btn = QPushButton("Photo / Document")
            photo_btn.clicked.connect(self._on_upload_photo)
            left_l.addWidget(photo_btn)

            web_btn = QPushButton("Open Web App")
            web_btn.clicked.connect(self._open_web_app)
            left_l.addWidget(web_btn)
            left_l.addStretch(1)

            stop_btn = QPushButton("EMERGENCY STOP")
            stop_btn.setObjectName("danger")
            stop_btn.clicked.connect(self._emergency_stop)
            left_l.addWidget(stop_btn)

            # Center column: Chat console
            center = QFrame()
            center.setObjectName("panel")
            center_l = QVBoxLayout(center)
            self.chat = QTextEdit()
            self.chat.setReadOnly(True)
            self.chat.append("<b>J.A.R.V.I.S.:</b> Good evening, Aditya Sir. All systems online.")
            center_l.addWidget(self.chat)

            input_row = QHBoxLayout()
            self.entry = QLineEdit()
            self.entry.setPlaceholderText("Ask J.A.R.V.I.S. anything or upload a photo...")
            self.entry.returnPressed.connect(self._on_send)
            photo_sm_btn = QPushButton("Photo")
            photo_sm_btn.clicked.connect(self._on_upload_photo)
            stop_sm_btn = QPushButton("Stop")
            stop_sm_btn.clicked.connect(self._stop_speech_only)
            send_btn = QPushButton("Send")
            send_btn.setObjectName("primary")
            send_btn.clicked.connect(self._on_send)
            input_row.addWidget(photo_sm_btn)
            input_row.addWidget(self.entry)
            input_row.addWidget(stop_sm_btn)
            input_row.addWidget(send_btn)
            center_l.addLayout(input_row)

            # Right column: Real system metrics
            right = QFrame()
            right.setObjectName("panel")
            right.setFixedWidth(230)
            right_l = QVBoxLayout(right)
            m_title = QLabel("LIVE SYSTEM")
            m_title.setObjectName("title")
            right_l.addWidget(m_title)

            self.cpu_bar = QProgressBar()
            self.ram_bar = QProgressBar()
            self.bat_bar = QProgressBar()
            for name, bar in (("CPU", self.cpu_bar), ("RAM", self.ram_bar), ("Battery", self.bat_bar)):
                lbl = QLabel(name)
                lbl.setObjectName("muted")
                right_l.addWidget(lbl)
                right_l.addWidget(bar)
            right_l.addStretch(1)

            model_lbl = QLabel(f"Model: {self.orchestrator.config.ollama_model}")
            model_lbl.setObjectName("muted")
            right_l.addWidget(model_lbl)

            root_layout.addWidget(left)
            root_layout.addWidget(center, 1)
            root_layout.addWidget(right)

            # Real psutil metrics timer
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
                menu.addAction("Emergency Stop", self._emergency_stop)
                menu.addAction("Quit", QApplication.quit)
                self.tray.setContextMenu(menu)
                self.tray.setToolTip("J.A.R.V.I.S. 3.1")
                self.tray.show()

            self.shortcut_toggle = QShortcut(QKeySequence("Ctrl+Shift+J"), self)
            self.shortcut_toggle.activated.connect(self._toggle_visibility)

            # Restore missed reminders & proactive system watcher
            for missed_msg in self.orchestrator.announce_missed_reminders():
                self.chat.append(f"<b>J.A.R.V.I.S.:</b> {missed_msg}")
                self._speak_async(missed_msg)
            threading.Thread(target=lambda: start_proactive_watcher(self._notify_from_bg), daemon=True).start()

            self._speak_async("All systems online, Aditya Sir. How can I help you?")

        def _notify_from_bg(self, msg: str) -> None:
            self.bridge.reply_ready.emit("J.A.R.V.I.S.", msg)

        def _toggle_theme(self) -> None:
            app_inst = QApplication.instance()
            if self.current_theme == "dark":
                self.current_theme = "light"
                self.theme_btn.setText("Dark Theme")
                if app_inst:
                    app_inst.setStyleSheet(LIGHT_QSS)
            else:
                self.current_theme = "dark"
                self.theme_btn.setText("Light Theme")
                if app_inst:
                    app_inst.setStyleSheet(load_qss_theme())

        def _stop_speech_only(self) -> None:
            self.voice_mod.stop_speaking()
            self.bridge.state_changed.emit(OrbState.IDLE.value)
            self.chat.append("<b>J.A.R.V.I.S.:</b> [Speech interrupted]")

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
            self.chat.append(f"<b>You:</b> [Photo: {Path(path).name}] {question}")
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
            self.mic_active = False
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

        def _toggle_mic(self) -> None:
            self.mic_active = not self.mic_active
            self.mic_btn.setText("Mic: Listening (Stop)" if self.mic_active else "Mic: Off (Start Voice)")
            if self.mic_active and (self._mic_thread is None or not self._mic_thread.is_alive()):
                self._mic_thread = threading.Thread(target=self._mic_loop, daemon=True)
                self._mic_thread.start()
            elif not self.mic_active:
                self.bridge.state_changed.emit(OrbState.IDLE.value)

        def _mic_loop(self) -> None:
            try:
                from faster_whisper import WhisperModel

                self.bridge.reply_ready.emit("J.A.R.V.I.S.", "Loading voice recognition model...")
                cfg = self.orchestrator.config
                model = WhisperModel(
                    cfg.whisper_model_size,
                    device="cpu",
                    compute_type="int8",
                    download_root=str(cfg.models_dir),
                )
                dev_id, rate, ch = self.voice_mod.get_input_device_config()
                self.bridge.reply_ready.emit("J.A.R.V.I.S.", "Voice mic active. Speak now, Aditya Sir.")
                while self.mic_active:
                    if self.voice_mod.IS_SPEAKING.is_set():
                        threading.Event().wait(0.05)
                        continue
                    self.bridge.state_changed.emit(OrbState.LISTENING.value)
                    audio = self.voice_mod.record_utterance(dev_id, rate, ch)
                    if not self.mic_active or audio is None:
                        continue
                    self.bridge.state_changed.emit(OrbState.THINKING.value)
                    text, _ = self.voice_mod.transcribe_audio(model, audio)
                    text = clean_transcript(text)
                    if text and self.mic_active:
                        self.bridge.user_heard.emit(text)
            except Exception as exc:
                self.mic_active = False
                self.bridge.reply_ready.emit("J.A.R.V.I.S.", f"Mic unavailable: {exc}")
                self.bridge.state_changed.emit(OrbState.IDLE.value)

        def _on_user_heard(self, text: str) -> None:
            self._dispatch(text)

        def _confirm_sensitive(self, action_text: str) -> bool:
            box = QMessageBox(self)
            box.setWindowTitle("J.A.R.V.I.S. Permission Required")
            box.setText(f"Approve this action?\n\n{action_text}")
            box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
            box.setDefaultButton(QMessageBox.No)
            return box.exec() == QMessageBox.Yes

        def _toggle_voice(self) -> None:
            self.voice_enabled = not self.voice_enabled
            self.voice_btn.setText("Voice: On" if self.voice_enabled else "Voice: Off")
            if not self.voice_enabled:
                self.voice_mod.stop_speaking()

        def _speak_async(self, text: str) -> None:
            if not self.voice_enabled or not text.strip():
                return

            def _tts_worker() -> None:
                self.bridge.state_changed.emit(OrbState.SPEAKING.value)
                try:
                    self.voice_mod.speak(self.speaker, text)
                finally:
                    if not self._stop_flag.is_set():
                        self.bridge.state_changed.emit(OrbState.IDLE.value)

            threading.Thread(target=_tts_worker, daemon=True).start()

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

        def _emergency_stop(self) -> None:
            self._stop_flag.set()
            self.mic_active = False
            self.mic_btn.setText("Mic: Off (Start Voice)")
            self.voice_mod.stop_speaking()
            self.bridge.state_changed.emit(OrbState.STOPPED.value)
            self.chat.append("<b>J.A.R.V.I.S.:</b> Emergency stop activated.")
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
            self.chat.append(f"<b>You:</b> {html.escape(text)}")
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

        def _on_reply(self, sender: str, text: str) -> None:
            self.chat.append(f"<b>{html.escape(sender)}:</b> {html.escape(text)}")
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
