"""Tests for the 7 voice-testing fixes."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

from jarvis.brain import Intent, IntentRouter, build_system_prompt
from jarvis.core.config import JarvisConfig
from jarvis.core.orchestrator import JarvisOrchestrator
from jarvis.tools.builtins import (
    asks_about_active_window,
    normalize_devanagari_command,
    parse_direct_command,
)
from jarvis.voice.stt import ALLOWED_LANGUAGES, DEFAULT_COMMAND_PROMPT, WhisperSTT, filter_segments


def _load_legacy_jarvis():
    spec = importlib.util.spec_from_file_location(
        "jarvis_legacy_voice_test", Path(__file__).resolve().parents[1] / "jarvis.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_whisper_filters_language_prompt_and_confidence():
    segs = [
        SimpleNamespace(text="chrome kholo", no_speech_prob=0.1, avg_logprob=-0.2),
        SimpleNamespace(text="noise", no_speech_prob=0.9, avg_logprob=-0.3),
        SimpleNamespace(text="mumble", no_speech_prob=0.1, avg_logprob=-1.5),
    ]
    assert filter_segments(segs) == "chrome kholo"
    assert "hi" in ALLOWED_LANGUAGES and "en" in ALLOWED_LANGUAGES
    assert "chrome kholo" in DEFAULT_COMMAND_PROMPT

    stt = WhisperSTT()
    captured = {}

    class _FakeModel:
        def transcribe(self, audio, **kwargs):
            captured.update(kwargs)
            return segs, SimpleNamespace(language="fr")

    stt._model = _FakeModel()
    text, lang = stt.transcribe(None)
    assert lang == "fr" and text == ""
    assert captured["initial_prompt"] == DEFAULT_COMMAND_PROMPT


def test_devanagari_command_normalization():
    assert normalize_devanagari_command("क्रोम खोलो") == "chrome kholo"
    assert parse_direct_command("क्रोम खोलो") == ("open_app", {"app": "chrome"})
    assert IntentRouter().route("क्रोम खोलो").intent == Intent.DIRECT_TOOL


def test_record_utterance_skips_while_speaking():
    legacy = _load_legacy_jarvis()
    legacy.IS_SPEAKING.set()
    try:
        assert legacy.record_utterance(0, 16000, 1) is None
    finally:
        legacy.IS_SPEAKING.clear()


def test_asks_about_active_window_gate():
    assert asks_about_active_window("which app is open right now") is True
    assert asks_about_active_window("what is in the active window") is True
    assert asks_about_active_window("tell me a joke") is False


def test_open_linkedin_and_linkdin_misspelling():
    assert parse_direct_command("open linkedin") == ("open_url", {"url": "https://www.linkedin.com"})
    assert parse_direct_command("open linkdin") == ("open_url", {"url": "https://www.linkedin.com"})


def test_unsupported_actions_reply_honestly_from_code(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    orch = JarvisOrchestrator(config=JarvisConfig.from_env())

    msg_res = orch.handle_text("send a message to rahul")
    assert msg_res.tool_used == "unsupported_action"
    assert "cannot send a message" in msg_res.text.lower()

    li_res = orch.handle_text("post on linkedin about my project")
    assert li_res.tool_used == "unsupported_action"
    assert "cannot post on linkedin" in li_res.text.lower()
    orch.memory.close()


def test_hindi_prompt_requests_roman_hinglish():
    prompt = build_system_prompt("hi")
    assert "Roman Hinglish" in prompt
    assert "Avoid Devanagari script" in prompt
