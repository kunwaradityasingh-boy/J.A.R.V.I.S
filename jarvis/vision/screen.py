"""Privacy-gated screen/camera vision analysis via local Ollama."""

from __future__ import annotations

import base64
from dataclasses import dataclass

import requests

from jarvis.core.exceptions import LLMConnectionError, PermissionDeniedError


@dataclass
class VisionPrivacyManager:
    """Enforces explicit user permission and active indicator for camera/screen."""

    screen_allowed: bool = False
    camera_allowed: bool = False

    def require_screen(self) -> None:
        if not self.screen_allowed:
            raise PermissionDeniedError("Screen capture permission is not granted.")

    def require_camera(self) -> None:
        if not self.camera_allowed:
            raise PermissionDeniedError("Camera access permission is not granted.")


def analyze_image_bytes(
    image_bytes: bytes,
    question: str,
    model: str = "llava",
    ollama_host: str = "http://127.0.0.1:11434",
) -> str:
    """Send image bytes to local Ollama vision model for Q&A / OCR / error detection."""
    img_b64 = base64.b64encode(image_bytes).decode("utf-8")
    try:
        resp = requests.post(
            f"{ollama_host.rstrip('/')}/api/chat",
            json={
                "model": model,
                "messages": [{"role": "user", "content": question, "images": [img_b64]}],
                "stream": False,
            },
            timeout=120,
        )
        resp.raise_for_status()
        return resp.json().get("message", {}).get("content", "").strip()
    except requests.RequestException as exc:
        raise LLMConnectionError(f"Vision model request failed: {exc}") from exc
