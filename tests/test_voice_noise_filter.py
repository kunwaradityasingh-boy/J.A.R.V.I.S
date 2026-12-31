"""Tests for Whisper repeated-symbol / noise hallucination filtering."""

from __future__ import annotations

from jarvis.voice.stt import clean_transcript


def test_clean_transcript_drops_noise_and_symbol_loops():
    assert clean_transcript("†" * 40) == ""
    assert clean_transcript("..." * 10) == ""
    assert clean_transcript("!!!!!!") == ""
    assert clean_transcript("a" * 25) == ""
    assert clean_transcript("   ") == ""
    assert clean_transcript("?? ## **") == ""
    assert clean_transcript("चे चे चे चे चे चे चे") == ""
    assert clean_transcript("तो तो तो तो तो तो") == ""
    assert clean_transcript("अज़ा अज़ा अज़ा अज़ा अज़ा अज़ा") == ""


def test_clean_transcript_keeps_valid_english_hinglish_and_hindi():
    assert clean_transcript("chrome kholo") == "chrome kholo"
    assert clean_transcript("What is the time?") == "What is the time?"
    assert clean_transcript("क्रोम खोलो") == "क्रोम खोलो"
