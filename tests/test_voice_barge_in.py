"""Tests for hands-free voice barge-in interruption."""

import importlib.util
from pathlib import Path


def _load_legacy_jarvis():
    spec = importlib.util.spec_from_file_location(
        "jarvis_legacy_bargein_test", Path(__file__).resolve().parents[1] / "jarvis.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_detect_barge_in_ignores_echo_and_brief_spike():
    legacy = _load_legacy_jarvis()
    assert legacy.detect_barge_in([0.004, 0.008, 0.012, 0.009]) is False
    assert legacy.detect_barge_in([0.03, 0.005, 0.03, 0.005]) is False


def test_barge_in_off_by_default_and_env_toggle(monkeypatch):
    monkeypatch.delenv("JARVIS_BARGE_IN", raising=False)
    legacy_off = _load_legacy_jarvis()
    assert legacy_off.BARGE_IN_ENABLED is False

    monkeypatch.setenv("JARVIS_BARGE_IN", "1")
    legacy_on = _load_legacy_jarvis()
    assert legacy_on.BARGE_IN_ENABLED is True


def test_detect_barge_in_triggers_on_normal_laptop_speech():
    legacy = _load_legacy_jarvis()
    assert legacy.BARGE_IN_RMS_THRESHOLD <= 0.025
    assert legacy.detect_barge_in([0.005, 0.022, 0.025]) is True
    assert hasattr(legacy, "BARGE_IN_TRIGGERED")
