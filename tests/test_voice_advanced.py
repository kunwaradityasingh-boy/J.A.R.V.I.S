"""Tests for Section 2 Advanced Voice Assistant features."""

import numpy as np
import pytest

from jarvis.voice import (
    MicPermissionManager,
    VoiceCommandHistory,
    VoiceMode,
    VoiceProfile,
    is_speech_vad,
    reduce_noise,
)


def test_mic_permission_manager():
    mgr = MicPermissionManager()
    with pytest.raises(PermissionError):
        mgr.require_permission()
    mgr.grant()
    mgr.require_permission()
    mgr.revoke()
    assert mgr.granted is False


def test_voice_command_history_and_modes():
    hist = VoiceCommandHistory(maxlen=2)
    hist.add("open chrome", "en")
    hist.add("mausam batao", "hinglish")
    hist.add("समय बताओ", "hi")
    recent = hist.recent()
    assert len(recent) == 2
    assert recent[-1]["lang"] == "hi"
    assert VoiceMode.PUSH_TO_TALK.value == "push_to_talk"
    assert VoiceMode.CONTINUOUS.value == "continuous"


def test_noise_reduction_and_vad():
    quiet = np.full(160, 0.0005, dtype=np.float32)
    cleaned = reduce_noise(quiet, noise_floor=0.002)
    assert np.all(cleaned == 0.0)
    assert is_speech_vad(cleaned) is False

    loud = np.full(160, 0.1, dtype=np.float32)
    assert is_speech_vad(loud) is True


def test_voice_profile_defaults():
    prof = VoiceProfile(name="custom", lang="hi", rate="+10%", pitch="+5Hz")
    assert prof.rate == "+10%"
    assert prof.pitch == "+5Hz"
