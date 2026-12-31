"""Speech-to-Text (faster-whisper) with unified CUDA/CPU auto-detection."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ctranslate2
from faster_whisper import WhisperModel

ALLOWED_LANGUAGES = frozenset({"hi", "en"})
DEFAULT_COMMAND_PROMPT = "Jarvis, chrome kholo, notepad kholo, vs code kholo, WhatsApp, LinkedIn."


def filter_segments(
    segments: Any,
    max_no_speech_prob: float = 0.6,
    min_avg_logprob: float = -1.0,
) -> str:
    """Join segments while dropping low-confidence or likely no-speech chunks."""
    kept: list[str] = []
    for seg in segments:
        no_speech = getattr(seg, "no_speech_prob", 0.0)
        avg_logprob = getattr(seg, "avg_logprob", 0.0)
        if no_speech > max_no_speech_prob or avg_logprob < min_avg_logprob:
            continue
        text = getattr(seg, "text", "").strip()
        if text:
            kept.append(text)
    return " ".join(kept).strip()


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

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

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

    def unload(self) -> None:
        """Release the Whisper model from memory on low-end devices."""
        self._model = None

    def transcribe(self, audio: Any, initial_prompt: str | None = None) -> tuple[str, str]:
        """Transcribe audio allowing only Hindi/English and filtering low-confidence segments."""
        model = self.load()
        kwargs: dict[str, Any] = {
            "language": None,
            "beam_size": 2,
            "temperature": 0.0,
            "vad_filter": True,
            "condition_on_previous_text": False,
            "initial_prompt": initial_prompt or DEFAULT_COMMAND_PROMPT,
        }
        segments, info = model.transcribe(audio, **kwargs)
        lang = getattr(info, "language", "en")
        if lang == "ur":
            kwargs["language"] = "hi"
            segments, info = model.transcribe(audio, **kwargs)
            lang = "hi"
        if lang not in ALLOWED_LANGUAGES:
            return "", lang
        text = filter_segments(segments)
        return text, lang
