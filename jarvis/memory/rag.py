"""LocalRAG v2 — Multi-format retrieval (text, PDF, DOCX, PPTX, CSV) with hybrid scoring & citations."""

from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

_TEXT_EXTS = {".txt", ".md", ".py", ".json", ".csv", ".log"}
_SUPPORTED_EXTS = _TEXT_EXTS | {".pdf", ".docx", ".pptx"}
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


def _read_docx_text(path: Path) -> str:
    """Extract plain text from a .docx file using stdlib zipfile + XML."""
    try:
        with zipfile.ZipFile(path) as zf:
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        texts = [el.text.strip() for el in root.iter() if el.tag.endswith("}t") and el.text and el.text.strip()]
        return " ".join(texts)
    except Exception:
        return ""


def _read_pptx_slides(path: Path) -> list[tuple[int, str]]:
    """Extract (1-indexed slide_number, text) pairs from a .pptx file using stdlib."""
    slides: list[tuple[int, str]] = []
    try:
        with zipfile.ZipFile(path) as zf:
            names = sorted(
                n for n in zf.namelist() if re.match(r"^ppt/slides/slide\d+\.xml$", n)
            )
            for name in names:
                m = re.search(r"slide(\d+)\.xml$", name)
                slide_num = int(m.group(1)) if m else len(slides) + 1
                root = ET.fromstring(zf.read(name))
                texts = [el.text.strip() for el in root.iter() if el.tag.endswith("}t") and el.text and el.text.strip()]
                joined = " ".join(texts).strip()
                if joined:
                    slides.append((slide_num, joined))
    except Exception:
        return []
    return slides


class LocalRAGv2:
    """Portable local document retriever supporting text, PDF, DOCX, PPTX, and CSV with citations."""

    def __init__(self, docs_dir: Path | str, chunk_size: int = 500, overlap: int = 100):
        self.docs_dir = Path(docs_dir)
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.docs_dir.mkdir(parents=True, exist_ok=True)
        # Incremental mtime cache: path -> (mtime_ns, list[(page_or_none, chunk_idx, text, word_set)])
        self._cache: dict[Path, tuple[int, list[tuple[int | None, int, str, set[str]]]]] = {}

    def _load_chunks(self, path: Path) -> list[tuple[int | None, int, str, set[str]]]:
        try:
            mtime = path.stat().st_mtime_ns
        except OSError:
            return []
        cached = self._cache.get(path)
        if cached and cached[0] == mtime:
            return cached[1]

        step = max(1, self.chunk_size - self.overlap)
        ext = path.suffix.lower()
        items: list[tuple[int | None, int, str, set[str]]] = []

        if ext == ".pdf":
            sections: list[tuple[int | None, str]] = [(p, t) for p, t in _read_pdf_pages(path)]
        elif ext == ".pptx":
            sections = [(p, t) for p, t in _read_pptx_slides(path)]
        elif ext == ".docx":
            txt = _read_docx_text(path)
            sections = [(None, txt)] if txt else []
        else:
            try:
                txt = path.read_text(encoding="utf-8", errors="ignore")
                sections = [(None, txt)] if txt.strip() else []
            except OSError:
                return []

        for page_num, sec_text in sections:
            for idx, start in enumerate(range(0, len(sec_text), step)):
                chunk = sec_text[start : start + self.chunk_size].strip()
                if not chunk:
                    continue
                items.append((page_num, idx, chunk, set(re.findall(r"\w+", chunk.lower()))))

        self._cache[path] = (mtime, items)
        return items

    def search(self, question: str, top_k: int = 3) -> list[RagChunk]:
        """Return top-k matching chunks using hybrid lexical + IDF + phrase scoring."""
        raw_words = set(re.findall(r"\w+", question.lower()))
        words = raw_words - _STOP_WORDS or raw_words
        if not words:
            return []
        phrase = " ".join(re.findall(r"\w+", question.lower())).strip()

        all_candidates: list[tuple[str, int | None, int, str, set[str]]] = []
        df: Counter[str] = Counter()
        for path in self.docs_dir.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in _SUPPORTED_EXTS:
                continue
            rel = str(path.relative_to(self.docs_dir))
            for page_num, idx, chunk, chunk_words in self._load_chunks(path):
                all_candidates.append((rel, page_num, idx, chunk, chunk_words))
                for w in words & chunk_words:
                    df[w] += 1

        total_docs = max(1, len(all_candidates))
        scored: list[tuple[float, RagChunk]] = []
        for rel, page_num, idx, chunk, chunk_words in all_candidates:
            hits = words & chunk_words
            if not hits:
                continue
            idf_score = sum(math.log(1.0 + (total_docs / (1.0 + df[w]))) for w in hits)
            phrase_bonus = 1.5 if len(phrase) >= 6 and phrase in chunk.lower() else 0.0
            final_score = idf_score + phrase_bonus
            scored.append(
                (
                    final_score,
                    RagChunk(
                        source=rel,
                        chunk_index=idx,
                        score=max(1, int(round(final_score * 10))),
                        text=chunk,
                        page=page_num,
                    ),
                )
            )

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [c for _, c in scored[:top_k]]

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
