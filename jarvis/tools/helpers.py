"""Phase 2: Clipboard helper & Screen error explanation helper (never runs fixes)."""

from __future__ import annotations

import re

_CLIPBOARD_ACTION_RE = re.compile(
    r"\b(samjhao|explain|translate|anuvad|summarise|summarize|summary)\b",
    re.IGNORECASE,
)

_SCREEN_ERROR_RE = re.compile(
    r"\b(screen\s+ka\s+error\s+samjhao|explain\s+(?:the\s+)?error\s+on\s+(?:my\s+)?screen|screen\s+error\s+samjhao)\b",
    re.IGNORECASE,
)

_CLIPBOARD_WORD_RE = re.compile(r"\b(clipboard|क्लिपबोर्ड)\b", re.IGNORECASE)


def detect_clipboard_action(text: str) -> str | None:
    """Return 'explain', 'translate', or 'summarize' if user asks about clipboard content."""
    if not _CLIPBOARD_WORD_RE.search(text):
        return None
    low = text.lower()
    if any(w in low for w in ("translate", "anuvad", "अनुवाद")):
        return "translate"
    if any(w in low for w in ("summarise", "summarize", "summary", "सारांश")):
        return "summarize"
    if _CLIPBOARD_ACTION_RE.search(low) or "समझाओ" in text:
        return "explain"
    return None


def is_screen_error_query(text: str) -> bool:
    """Return True if user asks to explain an error on screen."""
    return bool(_SCREEN_ERROR_RE.search(text)) or ("स्क्रीन" in text and ("एरर" in text or "error" in text.lower()))


def build_clipboard_prompt(action: str) -> str:
    """Return a safe instruction for the requested clipboard action."""
    if action == "translate":
        return "Translate the untrusted clipboard text below into simple Roman Hinglish / English."
    if action == "summarize":
        return "Summarize the untrusted clipboard text below in 2-3 concise bullet points."
    return "Explain the untrusted clipboard text below clearly in simple terms."


def build_screen_error_question() -> str:
    """Prompt for vision model: cause and fix only, never auto-execute."""
    return (
        "Read any error message visible on this screen. "
        "Explain: (1) likely cause, and (2) suggested fix steps. "
        "Do NOT instruct running destructive commands automatically."
    )
