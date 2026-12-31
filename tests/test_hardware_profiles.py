"""Tests for Phase B hardware profile presets and WhisperSTT lazy/unload helpers."""

from __future__ import annotations

from unittest.mock import patch

from jarvis.core.config import (
    JarvisConfig,
    detect_hardware_profile,
    get_profile_preset,
)
from jarvis.voice.stt import WhisperSTT


def test_hardware_profiles_env_override_and_ram_detection(monkeypatch):
    monkeypatch.setenv("JARVIS_PROFILE", "low")
    assert detect_hardware_profile() == "low"
    assert get_profile_preset() == {"ollama_model": "qwen2.5:1.5b", "whisper_model_size": "tiny"}

    cfg = JarvisConfig.from_env()
    assert cfg.ollama_model == "qwen2.5:1.5b"
    assert cfg.whisper_model_size == "tiny"

    monkeypatch.delenv("JARVIS_PROFILE", raising=False)
    fake_mem = type("Mem", (), {"total": 4 * 1024**3})()
    with patch("psutil.virtual_memory", return_value=fake_mem):
        assert detect_hardware_profile() == "low"


def test_whisper_stt_is_loaded_and_unload():
    stt = WhisperSTT(model_size="tiny")
    assert stt.is_loaded is False
    stt._model = object()  # type: ignore[assignment]
    assert stt.is_loaded is True
    stt.unload()
    assert stt.is_loaded is False
