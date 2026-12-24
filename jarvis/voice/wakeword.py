"""Wake-word detection helpers for J.A.R.V.I.S. 2.0."""

from __future__ import annotations

DEFAULT_WAKE_WORDS = ("jarvis", "jarves", "jarvish", "jervis", "जार्विस", "जार्विश")


def extract_wake_command(
    heard: str, wake_words: tuple[str, ...] = DEFAULT_WAKE_WORDS
) -> tuple[bool, str]:
    """Check if heard text contains a wake word and return (detected, trailing_command)."""
    if not heard:
        return False, ""
    lowered = heard.lower()
    for wake in wake_words:
        if wake in lowered:
            idx = lowered.find(wake) + len(wake)
            trailing = heard[idx:].lstrip(" ,.!?:;-").strip()
            return True, trailing
    return False, ""
