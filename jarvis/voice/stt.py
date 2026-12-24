"""Speech-to-Text (faster-whisper) with unified CUDA/CPU auto-detection."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ctranslate2
from faster_whisper import WhisperModel


def select_whisper_device() -> tuple[str, str]:
    """Select CUDA float16 when available, otherwise CPU int8."""
    try:
        if ctranslate2.get_cuda_device_count() > 0:
            return "cuda", "float16"
    except Exception:
        pass
    return "cpu", "int8"


class WhisperSTT:
    """Unified STT engine shared by CLI, Desktop, and API services."""

    def __init__(self, model_size: str = "small", download_root: Path | str | None = None):
        self.model_size = model_size
        self.download_root = str(download_root) if download_root else None
        self.device, self.compute_type = select_whisper_device()
        self._model: WhisperModel | None = None

    def load(self) -> WhisperModel:
        """Lazy-load WhisperModel to respect 4 GB VRAM / 16 GB RAM budget."""
        if self._model is None:
            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
                download_root=self.download_root,
            )
        return self._model

    def transcribe(self, audio: Any, initial_prompt: str | None = None) -> tuple[str, str]:
        """Transcribe audio array with Silero VAD and auto language detection."""
        model = self.load()
        kwargs: dict[str, Any] = {
            "language": None,
            "beam_size": 2,
            "temperature": 0.0,
            "vad_filter": True,
            "condition_on_previous_text": False,
        }
        if initial_prompt:
            kwargs["initial_prompt"] = initial_prompt
            kwargs["beam_size"] = 1
        segments, info = model.transcribe(audio, **kwargs)
        text = " ".join(seg.text.strip() for seg in segments).strip()
        return text, getattr(info, "language", "en")
