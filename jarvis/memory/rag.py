"""LocalRAG v2 — Document retrieval with overlap chunking and source citations."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

_SUPPORTED_EXTS = {".txt", ".md", ".py", ".json", ".csv", ".log"}


@dataclass(frozen=True)
class RagChunk:
    """A retrieved document chunk with source citation."""

    source: str
    chunk_index: int
    score: int
    text: str


class LocalRAGv2:
    """Portable local document retriever with source citations."""

    def __init__(self, docs_dir: Path | str, chunk_size: int = 500, overlap: int = 100):
        self.docs_dir = Path(docs_dir)
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.docs_dir.mkdir(parents=True, exist_ok=True)

    def search(self, question: str, top_k: int = 3) -> list[RagChunk]:
        """Return top-k matching chunks with source path and chunk index."""
        words = set(re.findall(r"\w+", question.lower()))
        if not words:
            return []

        scored: list[RagChunk] = []
        step = max(1, self.chunk_size - self.overlap)
        for path in self.docs_dir.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in _SUPPORTED_EXTS:
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            rel = str(path.relative_to(self.docs_dir))
            for idx, start in enumerate(range(0, len(text), step)):
                chunk = text[start : start + self.chunk_size].strip()
                if not chunk:
                    continue
                chunk_words = set(re.findall(r"\w+", chunk.lower()))
                score = len(words & chunk_words)
                if score > 0:
                    scored.append(RagChunk(source=rel, chunk_index=idx, score=score, text=chunk))

        scored.sort(key=lambda c: c.score, reverse=True)
        return scored[:top_k]

    def format_context(self, question: str, top_k: int = 3) -> str:
        """Format retrieved chunks with explicit source citations."""
        chunks = self.search(question, top_k=top_k)
        return "\n\n".join(f"[{c.source}#chunk-{c.chunk_index}]\n{c.text}" for c in chunks)
