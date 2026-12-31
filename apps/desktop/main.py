"""J.A.R.V.I.S. 3.1 Futuristic Desktop HUD (PySide6)."""

from __future__ import annotations

import importlib.util
import os
import threading
import webbrowser
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from jarvis.api.web_ui import build_web_app_url
from jarvis.core.orchestrator import JarvisOrchestrator
from jarvis.tools.system import get_system_metrics

THEME_PATH = Path(__file__).resolve().parent / "themes" / "dark.qss"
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
        from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QRadialGradient  # type: ignore
        from PySide6.QtWidgets import (  # type: ignore
            QApplication,
            QFrame,
            QHBoxLayout,
            QLabel,
            QLineEdit,
            QMenu,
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
        state_changed = Signal(str)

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

    class JarvisHUDWindow(QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowTitle("J.A.R.V.I.S. 3.1 HUD")
            self.resize(1040, 680)
            if LOGO_PATH.exists():
                self.setWindowIcon(QIcon(str(LOGO_PATH)))

            self.orchestrator = JarvisOrchestrator()
            self.voice_mod = _load_legacy_voice()
            self.speaker = self.voice_mod.init_speaker()
            self.voice_enabled = True
            self.bridge = _Bridge()
            self.bridge.reply_ready.connect(self._on_reply)
            self.bridge.state_changed.connect(self._set_orb_state_text)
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

            self.voice_btn = QPushButton("Voice: On")
            self.voice_btn.clicked.connect(self._toggle_voice)
            left_l.addWidget(self.voice_btn)

            web_btn = QPushButton("Open Web App")
            web_btn.clicked.connect(
                lambda: webbrowser.open(
                    build_web_app_url("http://127.0.0.1:8000", os.environ.get("JARVIS_API_TOKEN", ""))
                )
            )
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
            self.entry.setPlaceholderText("Ask J.A.R.V.I.S. anything...")
            self.entry.returnPressed.connect(self._on_send)
            send_btn = QPushButton("Send")
            send_btn.setObjectName("primary")
            send_btn.clicked.connect(self._on_send)
            input_row.addWidget(self.entry)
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

            self._speak_async("All systems online, Aditya Sir. How can I help you?")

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
            self.chat.append(f"<b>You:</b> {text}")
            self.bridge.state_changed.emit(OrbState.THINKING.value)

            def _worker() -> None:
                res = self.orchestrator.handle_text(text, session_id="pyside-hud", device_id="pc-desktop")
                if not self._stop_flag.is_set():
                    self.bridge.reply_ready.emit("J.A.R.V.I.S.", res.text)
                    self.bridge.state_changed.emit(OrbState.IDLE.value)

            threading.Thread(target=_worker, daemon=True).start()

        def _on_reply(self, sender: str, text: str) -> None:
            self.chat.append(f"<b>{sender}:</b> {text}")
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
