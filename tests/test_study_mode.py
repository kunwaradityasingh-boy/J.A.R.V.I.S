"""Step 2 tests: Study Mode Q&A over text and PDF notes with source & page citations."""

from types import SimpleNamespace
from unittest.mock import patch

from jarvis.core.config import JarvisConfig
from jarvis.core.orchestrator import JarvisOrchestrator, is_study_query
from jarvis.memory.rag import LocalRAGv2


class _FakeStudyLLM:
    def __init__(self, reply="Answered from notes."):
        self.reply = reply
        self.called = False

    def chat(self, model, messages):
        self.called = True
        return self.reply


def test_study_mode_text_note_with_source_citation(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "os_notes.txt").write_text("Deadlock occurs with mutual exclusion and hold-and-wait.", encoding="utf-8")

    fake_llm = _FakeStudyLLM(reply="Deadlock happens due to mutual exclusion.")
    orch = JarvisOrchestrator(config=JarvisConfig.from_env(), llm=fake_llm)

    assert is_study_query("Study mode: what causes deadlock?") is True
    res = orch.handle_text("Study mode: what causes deadlock?")
    assert res.tool_used == "study_qa"
    assert fake_llm.called is True
    assert "os_notes.txt" in res.text
    orch.memory.close()


def test_study_mode_pdf_page_citation(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "dbms.pdf").write_bytes(b"%PDF-mock")

    fake_reader = SimpleNamespace(
        pages=[
            SimpleNamespace(extract_text=lambda: "Introduction to relational databases."),
            SimpleNamespace(extract_text=lambda: "BCNF eliminates transitive dependencies."),
        ]
    )
    with patch("pypdf.PdfReader", return_value=fake_reader):
        rag = LocalRAGv2(docs)
        chunks = rag.search("What does BCNF eliminate?")
        assert len(chunks) == 1
        assert chunks[0].source == "dbms.pdf"
        assert chunks[0].page == 2
        assert "[dbms.pdf#page-2]" in rag.format_context("BCNF")


def test_study_mode_missing_answer_does_not_call_llm(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    (tmp_path / "docs").mkdir()
    fake_llm = _FakeStudyLLM()
    orch = JarvisOrchestrator(config=JarvisConfig.from_env(), llm=fake_llm)

    res = orch.handle_text("from my notes, explain quantum gravity")
    assert res.tool_used == "study_qa"
    assert fake_llm.called is False
    assert "could not find the answer in your notes" in res.text.lower()
    orch.memory.close()
