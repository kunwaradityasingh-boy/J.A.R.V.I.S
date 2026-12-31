"""LocalRAG v2 — Document retrieval (text + PDF) with overlap chunking and page citations."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

_TEXT_EXTS = {".txt", ".md", ".py", ".json", ".csv", ".log"}
_SUPPORTED_EXTS = _TEXT_EXTS | {".pdf"}
_STOP_WORDS = {
    "the", "is", "are", "in", "on", "of", "to", "a", "an", "and", "or",
    "for", "from", "my", "me", "what", "when", "where", "who", "how",
    "why", "study", "mode", "notes", "note", "according", "mere", "se",
    "kya", "hai", "hain", "batao", "about", "does", "do", "tell",
}


@dataclass(frozen=True)
class RagChunk:
    """A retrieved document chunk with source citation and optional 1-indexed PDF page."""

    source: str
    chunk_index: int
    score: int
    text: str
    page: int | None = None

    def citation(self) -> str:
        if self.page is not None:
            return f"{self.source}#page-{self.page}"
        return f"{self.source}#chunk-{self.chunk_index}"


def _read_pdf_pages(path: Path) -> list[tuple[int, str]]:
    """Extract (1-indexed page_number, text) pairs from a PDF file."""
    try:
        from pypdf import PdfReader
    except ImportError:
        return []
    try:
        reader = PdfReader(str(path))
        pages: list[tuple[int, str]] = []
        for page_num, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                pages.append((page_num, text))
        return pages
    except Exception:
        return []


class LocalRAGv2:
    """Portable local document retriever supporting text and PDF files with citations."""

    def __init__(self, docs_dir: Path | str, chunk_size: int = 500, overlap: int = 100):
        self.docs_dir = Path(docs_dir)
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.docs_dir.mkdir(parents=True, exist_ok=True)

    def search(self, question: str, top_k: int = 3) -> list[RagChunk]:
        """Return top-k matching chunks with source path and page/chunk index."""
        raw_words = set(re.findall(r"\w+", question.lower()))
        words = raw_words - _STOP_WORDS or raw_words
        if not words:
            return []

        scored: list[RagChunk] = []
        step = max(1, self.chunk_size - self.overlap)
        for path in self.docs_dir.rglob("*"):
            if not path.is_file():
                continue
            ext = path.suffix.lower()
            if ext not in _SUPPORTED_EXTS:
                continue
            rel = str(path.relative_to(self.docs_dir))

            if ext == ".pdf":
                for page_num, page_text in _read_pdf_pages(path):
                    for idx, start in enumerate(range(0, len(page_text), step)):
                        chunk = page_text[start : start + self.chunk_size].strip()
                        if not chunk:
                            continue
                        chunk_words = set(re.findall(r"\w+", chunk.lower()))
                        score = len(words & chunk_words)
                        if score > 0:
                            scored.append(
                                RagChunk(source=rel, chunk_index=idx, score=score, text=chunk, page=page_num)
                            )
            else:
                try:
                    text = path.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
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
        """Format retrieved chunks with explicit source/page citations."""
        chunks = self.search(question, top_k=top_k)
        return "\n\n".join(f"[{c.citation()}]\n{c.text}" for c in chunks)

    def verify_answer_citations(self, answer: str, chunks: list[RagChunk]) -> dict[str, object]:
        """Verify answer grounding against retrieved chunks and attach exact citations/quotes."""
        if not chunks:
            return {
                "supported": False,
                "citations": [],
                "quotes": [],
                "warning": "No supporting local documents found.",
            }
        ans_words = set(re.findall(r"[a-zA-Z0-9\u0900-\u097F]{4,}", answer.lower())) - _STOP_WORDS
        chunk_words = set()
        for c in chunks:
            chunk_words |= set(re.findall(r"[a-zA-Z0-9\u0900-\u097F]{4,}", c.text.lower())) - _STOP_WORDS
        overlap = ans_words & chunk_words
        supported = bool(overlap) if ans_words else True
        citations = list(dict.fromkeys(c.citation() for c in chunks))
        quotes = [c.text[:160].strip() for c in chunks[:2]]
        return {
            "supported": supported,
            "citations": citations,
            "quotes": quotes,
            "warning": "" if supported else "Answer contains claims not directly grounded in cited notes.",
        }
