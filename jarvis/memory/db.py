"""Session-isolated SQLite memory store with audit logging."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class MemoryStore:
    """Thread-safe SQLite store for scoped sessions, notes, and audit logs."""

    def __init__(self, db_path: Path | str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._lock = threading.Lock()
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS session_messages ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "session_id TEXT NOT NULL, "
                "role TEXT NOT NULL, "
                "content TEXT NOT NULL, "
                "lang TEXT NOT NULL DEFAULT 'en', "
                "ts TEXT NOT NULL)"
            )
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS notes ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "content TEXT NOT NULL, "
                "tags TEXT NOT NULL DEFAULT '', "
                "ts TEXT NOT NULL)"
            )
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS audit_logs ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "device_id TEXT NOT NULL, "
                "tool_name TEXT NOT NULL, "
                "risk_tier INTEGER NOT NULL, "
                "args_json TEXT NOT NULL, "
                "approved INTEGER NOT NULL, "
                "status TEXT NOT NULL, "
                "ts TEXT NOT NULL)"
            )
            self._migrate_legacy_schema()
            self._conn.commit()

    def _migrate_legacy_schema(self) -> None:
        """Non-destructively migrate legacy MemoryDB tables into MemoryStore schema."""
        # 1. Ensure legacy 2/3-column notes table gets the 'tags' column
        note_cols = {
            row[1] for row in self._conn.execute("PRAGMA table_info(notes)").fetchall()
        }
        if note_cols and "tags" not in note_cols:
            self._conn.execute("ALTER TABLE notes ADD COLUMN tags TEXT NOT NULL DEFAULT ''")

        # 2. Copy legacy 'messages' rows into 'session_messages' once if present and empty
        tables = {
            row[0]
            for row in self._conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        if "messages" in tables:
            existing_count = self._conn.execute(
                "SELECT COUNT(*) FROM session_messages"
            ).fetchone()[0]
            if existing_count == 0:
                legacy_rows = self._conn.execute(
                    "SELECT role, content, ts FROM messages ORDER BY id ASC"
                ).fetchall()
                for role, content, ts in legacy_rows:
                    self._conn.execute(
                        "INSERT INTO session_messages (session_id, role, content, lang, ts) "
                        "VALUES (?, ?, ?, ?, ?)",
                        ("legacy", role, content, "en", ts or _utc_now()),
                    )

    def save_message(self, session_id: str, role: str, content: str, lang: str = "en") -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO session_messages (session_id, role, content, lang, ts) VALUES (?, ?, ?, ?, ?)",
                (session_id, role, content, lang, _utc_now()),
            )
            self._conn.commit()

    def load_session_messages(self, session_id: str, limit: int = 20) -> list[dict[str, str]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT role, content, lang FROM session_messages WHERE session_id = ? ORDER BY id DESC LIMIT ?",
                (session_id, limit),
            ).fetchall()
        return [{"role": r, "content": c, "lang": l} for r, c, l in reversed(rows)]

    def add_note(self, content: str, tags: str = "") -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO notes (content, tags, ts) VALUES (?, ?, ?)",
                (content, tags, _utc_now()),
            )
            self._conn.commit()

    def get_notes(self, limit: int = 10) -> list[str]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT content FROM notes ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [r[0] for r in rows]

    def log_tool_execution(
        self,
        device_id: str,
        tool_name: str,
        risk_tier: int,
        args: dict[str, Any],
        approved: bool,
        status: str,
    ) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO audit_logs (device_id, tool_name, risk_tier, args_json, approved, status, ts) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (device_id, tool_name, risk_tier, json.dumps(args), int(approved), status, _utc_now()),
            )
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()
