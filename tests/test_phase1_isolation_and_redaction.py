"""Phase 1 tests: multi-user owner_id isolation, legacy migration, audit redaction, DNS-SSRF."""

from __future__ import annotations

import json
import socket
import sqlite3
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from jarvis.api import gateway
from jarvis.core.exceptions import PermissionDeniedError
from jarvis.core.orchestrator import JarvisOrchestrator
from jarvis.memory.db import MemoryStore
from jarvis.security.auth import RateLimiter
from jarvis.tools.permissions import validate_url_dns


def test_sqlite_owner_id_isolation_across_all_tables(tmp_path: Path):
    store = MemoryStore(tmp_path / "iso.db")

    store.add_note("owner secret note", owner_id="owner")
    store.add_note("guest private note", owner_id="guest")
    assert store.get_notes(owner_id="owner") == ["owner secret note"]
    assert store.get_notes(owner_id="guest") == ["guest private note"]

    r_owner = store.add_reminder("owner alarm", "2099-01-01T00:00:00+00:00", owner_id="owner")
    assert [r["message"] for r in store.list_reminders(owner_id="owner")] == ["owner alarm"]
    assert store.list_reminders(owner_id="guest") == []
    assert store.cancel_reminder(r_owner, owner_id="guest") is False
    assert store.cancel_reminder(r_owner, owner_id="owner") is True

    t_owner = store.add_todo("owner task", owner_id="owner")
    assert [t["title"] for t in store.list_todos(owner_id="owner")] == ["owner task"]
    assert store.list_todos(owner_id="guest") == []
    assert store.cancel_todo(t_owner, owner_id="guest") is False

    store.save_message("s1", "user", "owner msg", owner_id="owner")
    store.save_message("s1", "user", "guest msg", owner_id="guest")
    assert [m["content"] for m in store.load_session_messages("s1", owner_id="owner")] == ["owner msg"]
    assert [m["content"] for m in store.load_session_messages("s1", owner_id="guest")] == ["guest msg"]

    store.save_feedback("s1", "r1", 1, owner_id="owner")
    assert store.get_feedback_summary(owner_id="owner")["total"] == 1
    assert store.get_feedback_summary(owner_id="guest")["total"] == 0


def test_legacy_tables_without_owner_id_migrate_to_owner(tmp_path: Path):
    db_file = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(db_file))
    conn.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, content TEXT, ts TEXT)")
    conn.execute("INSERT INTO notes (content, ts) VALUES ('old note', '2025-01-01')")
    conn.commit()
    conn.close()

    store = MemoryStore(db_file)
    assert store.get_notes(owner_id="owner") == ["old note"]
    assert store.get_notes(owner_id="guest") == []


def test_chat_api_blocks_guest_from_owner_notes_todos_and_pc_tools(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "owner-p1-tok")
    monkeypatch.setenv("JARVIS_MULTI_USER_TOKENS", "guest:guest-p1-tok")
    monkeypatch.setattr(gateway, "_rate_limiter", RateLimiter(max_requests=50, window_sec=60.0))

    orch = JarvisOrchestrator(memory=MemoryStore(tmp_path / "api_iso.db"))
    orch.memory.add_note("owner bank pin note", owner_id="owner")
    orch.memory.add_todo("owner private task", owner_id="owner")
    monkeypatch.setattr(gateway, "_orchestrator", orch)

    client = TestClient(gateway.app)
    r_notes = client.post("/api/v1/chat", json={"text": "my notes"}, headers={"Authorization": "Bearer guest-p1-tok"})
    assert r_notes.status_code == 200
    assert "bank pin" not in r_notes.json()["reply"].lower()

    r_todos = client.post("/api/v1/chat", json={"text": "list todos"}, headers={"Authorization": "Bearer guest-p1-tok"})
    assert r_todos.status_code == 200
    assert "private task" not in r_todos.json()["reply"].lower()

    r_app = client.post("/api/v1/chat", json={"text": "open notepad"}, headers={"Authorization": "Bearer guest-p1-tok"})
    assert r_app.status_code == 200
    assert "restricted" in r_app.json()["reply"].lower() or "blocked" in r_app.json()["reply"].lower()


def test_audit_log_redacts_sensitive_fields_and_preserves_hash_chain(tmp_path: Path):
    store = MemoryStore(tmp_path / "redact.db")
    store.log_tool_execution(
        "pc",
        "connect_api",
        2,
        {"api_key": "sk-secret", "nested": {"password": "pw", "safe": "ok"}, "token": "tok"},
        True,
        "ok",
    )
    row = store._conn.execute("SELECT args_json FROM audit_logs").fetchone()
    data = json.loads(row[0])
    assert data["api_key"] == "[REDACTED]"
    assert data["token"] == "[REDACTED]"
    assert data["nested"]["password"] == "[REDACTED]"
    assert data["nested"]["safe"] == "ok"
    assert store.verify_audit_chain() == (True, None)


def test_validate_url_dns_blocks_rebinding_to_private_and_loopback():
    fake_loopback = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))]
    with patch("jarvis.tools.permissions.socket.getaddrinfo", return_value=fake_loopback):
        with pytest.raises(PermissionDeniedError):
            validate_url_dns("https://evil.example.com/hook")

    fake_metadata = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("169.254.169.254", 80))]
    with patch("jarvis.tools.permissions.socket.getaddrinfo", return_value=fake_metadata):
        with pytest.raises(PermissionDeniedError):
            validate_url_dns("http://rebind.example.com/latest/meta-data")

    fake_public = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]
    with patch("jarvis.tools.permissions.socket.getaddrinfo", return_value=fake_public):
        assert validate_url_dns("https://example.com") == "https://example.com"
