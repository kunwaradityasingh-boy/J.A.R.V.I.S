"""Section 12: Futuristic Desktop Interface (PySide6 scaffold)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DesktopTheme:
    name: str = "neon-dark"
    background: str = "#0b101b"
    accent: str = "#00d4ff"
    glass_alpha: float = 0.88


def launch_desktop_ui() -> None:
    """Launch PySide6 futuristic HUD if installed, else instruct user."""
    try:
        from PySide6.QtWidgets import QApplication, QLabel, QWidget  # type: ignore
    except ImportError as exc:
        raise RuntimeError("PySide6 is not installed. Run: pip install PySide6") from exc

    app = QApplication([])
    win = QWidget()
    win.setWindowTitle("J.A.R.V.I.S. 3.0 HUD")
    win.resize(900, 620)
    QLabel("J.A.R.V.I.S. 3.0 — Online", parent=win)
    win.show()
    app.exec()
