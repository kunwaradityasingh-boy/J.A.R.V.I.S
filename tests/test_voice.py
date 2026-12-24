"""Phase 3 unit tests for jarvis.voice."""

from jarvis.voice import extract_wake_command, select_edge_voice, select_whisper_device


def test_extract_wake_command():
    detected, cmd = extract_wake_command("Hey JARVIS, what is the weather?")
    assert detected is True
    assert cmd == "what is the weather?"

    detected_hi, cmd_hi = extract_wake_command("जार्विस समय बताओ")
    assert detected_hi is True
    assert cmd_hi == "समय बताओ"

    assert extract_wake_command("hello world") == (False, "")


def test_select_edge_voice():
    assert select_edge_voice("en") == "en-IN-NeerjaNeural"
    assert select_edge_voice("hi") == "hi-IN-SwaraNeural"
    assert select_edge_voice("hinglish") == "en-IN-NeerjaNeural"


def test_select_whisper_device():
    device, compute_type = select_whisper_device()
    assert device in ("cuda", "cpu")
    assert compute_type in ("float16", "int8")
