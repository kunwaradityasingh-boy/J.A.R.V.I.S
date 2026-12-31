"""Streaming TTS sentence splitter for minimal time-to-first-audio."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator

_SENTENCE_BOUNDARY_RE = re.compile(r"([.!?।]+(?:\s+|$))")


def split_sentences(buffer: str) -> tuple[list[str], str]:
    """Extract complete sentences from a streaming token buffer, returning (complete, remainder)."""
    parts = _SENTENCE_BOUNDARY_RE.split(buffer)
    complete: list[str] = []
    idx = 0
    while idx + 1 < len(parts):
        sentence = (parts[idx] + parts[idx + 1]).strip()
        if sentence:
            complete.append(sentence)
        idx += 2
    remainder = parts[idx] if idx < len(parts) else ""
    return complete, remainder


def stream_speak_tokens(
    tokens: Iterator[str],
    speak_fn: Callable[[str], None],
    *,
    cancelled: Callable[[], bool] | None = None,
) -> list[str]:
    """Incrementally feed completed sentences to speak_fn as LLM tokens arrive."""
    buffer = ""
    spoken: list[str] = []
    for tok in tokens:
        if cancelled and cancelled():
            return spoken
        buffer += tok
        sentences, buffer = split_sentences(buffer)
        for sent in sentences:
            if cancelled and cancelled():
                return spoken
            speak_fn(sent)
            spoken.append(sent)
    tail = buffer.strip()
    if tail and not (cancelled and cancelled()):
        speak_fn(tail)
        spoken.append(tail)
    return spoken
