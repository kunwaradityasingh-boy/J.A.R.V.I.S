"""Audio processing, noise reduction, VAD, mic permissions, and voice modes."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum

import numpy as np


class VoiceMode(str, Enum):
    """Supported voice interaction modes."""

    HANDS_FREE = "hands_free"
    PUSH_TO_TALK = "push_to_talk"
    CONTINUOUS = "continuous"


@dataclass
class MicPermissionManager:
    """Tracks explicit microphone permission and active privacy indicator."""

    granted: bool = False
    is_listening: bool = False

    def grant(self) -> None:
        self.granted = True

    def revoke(self) -> None:
        self.granted = False
        self.is_listening = False

    def require_permission(self) -> None:
        if not self.granted:
            raise PermissionError("Microphone permission has not been granted.")


class VoiceCommandHistory:
    """Bounded history of recent voice commands with detected language."""

    def __init__(self, maxlen: int = 50):
        self._items: deque[dict[str, str]] = deque(maxlen=maxlen)

    def add(self, text: str, lang: str = "en") -> None:
        if text.strip():
            self._items.append({"text": text.strip(), "lang": lang})

    def recent(self, limit: int = 10) -> list[dict[str, str]]:
        return list(self._items)[-limit:]


def reduce_noise(audio: np.ndarray, noise_floor: float = 0.002) -> np.ndarray:
    """Remove DC offset and apply soft noise-gate attenuation."""
    if audio.size == 0:
        return audio.astype(np.float32)
    centered = audio.astype(np.float32) - float(np.mean(audio))
    return np.where(np.abs(centered) < noise_floor, 0.0, centered).astype(np.float32)


def is_speech_vad(audio: np.ndarray, rms_threshold: float = 0.004) -> bool:
    """Return True if audio frame energy exceeds the VAD threshold."""
    if audio.size == 0:
        return False
    rms = float(np.sqrt(np.mean(audio.astype(np.float32) ** 2)))
    return rms >= rms_threshold
