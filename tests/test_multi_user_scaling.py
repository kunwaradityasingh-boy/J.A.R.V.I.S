"""Tests for multi-user concurrency, WAL mode, session/quiz isolation, and rate limiting."""

from __future__ import annotations

import threading
from pathlib import Path
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from jarvis.api import gateway
from jarvis.api.web_ui import HTML_PAGE
from jarvis.core.config import JarvisConfig
from jarvis.core.orchestrator import JarvisOrchestrator
from jarvis.memory.db import MemoryStore
from jarvis.memory.rag import LocalRAGv2
from jarvis.security.auth import RateLimiter


def _make_orch(tmp_path: Path) -> JarvisOrchestrator:
    data_dir = tmp_path / "data"
    docs_dir = data_dir / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    cfg = JarvisConfig(
        data_dir=data_dir,
        db_path=data_dir / "jarvis.db",
        docs_dir=docs_dir,
        models_dir=data_dir / "models",
        routines_path=data_dir / "commands.json",
        logs_dir=data_dir / "logs",
        ollama_host="http://127.0.0.1:11434",
        ollama_model="qwen2.5:3b",
        ollama_vision_model="llava",
        whisper_model_size="small",
        max_history_messages=20,
        max_agent_steps=5,
    )
    mock_llm = MagicMock()
    mock_llm.chat.return_value = "Reply OK"
    return JarvisOrchestrator(
        config=cfg,
        memory=MemoryStore(cfg.db_path),
        rag=LocalRAGv2(cfg.docs_dir),
        llm=mock_llm,
    )


def test_sqlite_wal_mode_and_concurrent_writes(tmp_path: Path):
    store = MemoryStore(tmp_path / "concurrent.db")
    mode = store._conn.execute("PRAGMA journal_mode").fetchone()[0]
    assert mode.lower() == "wal"

    errors: list[Exception] = []

    def _worker(uid: int) -> None:
        try:
            for i in range(15):
                store.save_message(f"user-{uid}", "user", f"msg-{i}")
                _ = store.load_session_messages(f"user-{uid}", limit=5)
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=_worker, args=(u,)) for u in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == []
    for u in range(8):
        msgs = store.load_session_messages(f"user-{u}", limit=20)
        assert len(msgs) == 15


def test_exam_quiz_isolated_per_session(tmp_path: Path):
    orch = _make_orch(tmp_path)
    (orch.config.docs_dir / "dbms.txt").write_text(
        "Normalization reduces redundancy and improves data integrity in databases.\n",
        encoding="utf-8",
    )

    # Alice starts quiz; Bob must NOT be stuck inside Alice's quiz
    start_a = orch.handle_text("start quiz on normalization", session_id="alice:tab1")
    assert start_a.tool_used == "exam_quiz"
    assert orch._get_quiz_session("alice:tab1").active is True
    assert orch._get_quiz_session("bob:tab1").active is False

    bob_res = orch.handle_text("hello", session_id="bob:tab1")
    assert bob_res.tool_used is None


def test_multi_user_tokens_and_rate_limit(monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "")
    monkeypatch.setenv("JARVIS_MULTI_USER_TOKENS", "alice:tok-a,bob:tok-b")
    monkeypatch.setattr(gateway, "_rate_limiter", RateLimiter(max_requests=2, window_sec=60.0))

    assert gateway._scope_session("alice", "s1") == "alice:s1"
    assert gateway._scope_session("bob", "s1") == "bob:s1"

    client = TestClient(gateway.app)
    r1 = client.post("/api/v1/chat", json={"text": "what is the time", "session_id": "s1"}, headers={"Authorization": "Bearer tok-a"})
    r2 = client.post("/api/v1/chat", json={"text": "what is the time", "session_id": "s1"}, headers={"Authorization": "Bearer tok-a"})
    r3 = client.post("/api/v1/chat", json={"text": "what is the time", "session_id": "s1"}, headers={"Authorization": "Bearer tok-a"})
    rb = client.post("/api/v1/chat", json={"text": "what is the time", "session_id": "s1"}, headers={"Authorization": "Bearer tok-b"})

    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r3.status_code == 429  # Alice rate-limited
    assert rb.status_code == 200  # Bob unaffected!


def test_web_ui_uses_unique_session_id():
    assert "function getSessionId()" in HTML_PAGE
    assert "session_id:getSessionId()" in HTML_PAGE
