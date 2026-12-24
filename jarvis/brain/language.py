"""Lightweight language detection for English, Hindi, and Hinglish."""

from __future__ import annotations

import re

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_HINGLISH_MARKERS = {
    "kya",
    "hai",
    "hain",
    "kaise",
    "karo",
    "kholo",
    "batao",
    "sun",
    "sunao",
    "mera",
    "meri",
    "tum",
    "aaj",
    "kal",
    "mausam",
    "awaaz",
    "badhao",
    "kam",
    "band",
    "chalu",
    "pura",
    "samjhao",
}


def detect_language(text: str) -> str:
    """Return 'hi' (Hindi), 'hinglish', or 'en' (English)."""
    if not text or not text.strip():
        return "en"
    if _DEVANAGARI_RE.search(text):
        return "hi"
    words = set(re.findall(r"[a-zA-Z]+", text.lower()))
    if words & _HINGLISH_MARKERS:
        return "hinglish"
    return "en"
