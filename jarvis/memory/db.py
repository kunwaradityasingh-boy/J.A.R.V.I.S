"""Session-isolated SQLite memory store with audit logging."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

GENESIS_HASH = "0" * 64
_SENSITIVE_KEY_PARTS = (
    "token",
    "secret",
    "password",
    "passwd",
    "api_key",
    "apikey",
    "passphrase",
    "authorization",
    "cookie",
    "credential",
)


def _redact_sensitive(obj: Any) -> Any:
    """Recursively redact sensitive keys before hashing or storing in audit_logs."""
    if isinstance(obj, dict):
        return {
            k: ("[REDACTED]" if any(p in str(k).lower() for p in _SENSITIVE_KEY_PARTS) else _redact_sensitive(v))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [_redact_sensitive(item) for item in obj]
    return obj


def _compute_audit_hash(
    prev_hash: str,
    device_id: str,
    tool_name: str,
    risk_tier: int,
    args_json: str,
    approved: int,
    status: str,
    ts: str,
) -> str:
    payload = f"{prev_hash}|{device_id}|{tool_name}|{risk_tier}|{args_json}|{approved}|{status}|{ts}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class MemoryStore:
    """Thread-safe SQLite store for scoped sessions, notes, and audit logs."""

    def __init__(self, db_path: Path | str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(
            str(self.db_path),
            check_same_thread=False,
            timeout=10.0,
        )
        self._lock = threading.Lock()
        self._configure_concurrency()
        self._init_schema()

    def _configure_concurrency(self) -> None:
        """Enable SQLite WAL mode and busy timeout for safe concurrent multi-user access."""
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA synchronous=NORMAL")
            self._conn.execute("PRAGMA busy_timeout=10000")

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS session_messages ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "owner_id TEXT NOT NULL DEFAULT 'owner', "
                "session_id TEXT NOT NULL, "
                "role TEXT NOT NULL, "
                "content TEXT NOT NULL, "
                "lang TEXT NOT NULL DEFAULT 'en', "
                "ts TEXT NOT NULL)"
            )
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS notes ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "owner_id TEXT NOT NULL DEFAULT 'owner', "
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
                "ts TEXT NOT NULL, "
                "prev_hash TEXT NOT NULL DEFAULT '', "
                "entry_hash TEXT NOT NULL DEFAULT '')"
            )
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS reminders ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "owner_id TEXT NOT NULL DEFAULT 'owner', "
                "message TEXT NOT NULL, "
                "due_at TEXT NOT NULL, "
                "status TEXT NOT NULL DEFAULT 'pending', "
                "announced INTEGER NOT NULL DEFAULT 0, "
                "ts TEXT NOT NULL)"
            )
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS todos ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "owner_id TEXT NOT NULL DEFAULT 'owner', "
                "title TEXT NOT NULL, "
                "status TEXT NOT NULL DEFAULT 'pending', "
                "due_date TEXT NOT NULL DEFAULT '', "
                "ts TEXT NOT NULL)"
            )
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS feedback ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "owner_id TEXT NOT NULL DEFAULT 'owner', "
                "session_id TEXT NOT NULL, "
                "reply_text TEXT NOT NULL, "
                "rating INTEGER NOT NULL, "
                "note TEXT NOT NULL DEFAULT '', "
                "ts TEXT NOT NULL)"
            )
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS auth_sessions ("
                "token_hash TEXT PRIMARY KEY, "
                "user_id TEXT NOT NULL, "
                "expires_at REAL NOT NULL, "
                "revoked INTEGER NOT NULL DEFAULT 0, "
                "ts TEXT NOT NULL)"
            )
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS paired_devices ("
                "device_id TEXT PRIMARY KEY, "
                "name TEXT NOT NULL, "
                "role TEXT NOT NULL DEFAULT 'user', "
                "token_hash TEXT NOT NULL, "
                "revoked INTEGER NOT NULL DEFAULT 0, "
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

        # 1b. Ensure existing audit_logs table gets hash-chain columns
        audit_cols = {
            row[1] for row in self._conn.execute("PRAGMA table_info(audit_logs)").fetchall()
        }
        if audit_cols and "prev_hash" not in audit_cols:
            self._conn.execute("ALTER TABLE audit_logs ADD COLUMN prev_hash TEXT NOT NULL DEFAULT ''")
        if audit_cols and "entry_hash" not in audit_cols:
            self._conn.execute("ALTER TABLE audit_logs ADD COLUMN entry_hash TEXT NOT NULL DEFAULT ''")

        # 1c. Non-destructively add owner_id to all user-owned tables (legacy rows -> 'owner')
        for tbl in ("session_messages", "notes", "reminders", "todos", "feedback"):
            cols = {row[1] for row in self._conn.execute(f"PRAGMA table_info({tbl})").fetchall()}
            if cols and "owner_id" not in cols:
                self._conn.execute(f"ALTER TABLE {tbl} ADD COLUMN owner_id TEXT NOT NULL DEFAULT 'owner'")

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

    def save_message(
        self, session_id: str, role: str, content: str, lang: str = "en", owner_id: str = "owner"
    ) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO session_messages (owner_id, session_id, role, content, lang, ts) VALUES (?, ?, ?, ?, ?, ?)",
                (owner_id, session_id, role, content, lang, _utc_now()),
            )
            self._conn.commit()

    def load_session_messages(
        self, session_id: str, limit: int = 20, owner_id: str = "owner"
    ) -> list[dict[str, str]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT role, content, lang FROM session_messages WHERE owner_id = ? AND session_id = ? ORDER BY id DESC LIMIT ?",
                (owner_id, session_id, limit),
            ).fetchall()
        return [{"role": r, "content": c, "lang": l} for r, c, l in reversed(rows)]

    def add_note(self, content: str, tags: str = "", owner_id: str = "owner") -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO notes (owner_id, content, tags, ts) VALUES (?, ?, ?, ?)",
                (owner_id, content, tags, _utc_now()),
            )
            self._conn.commit()

    def get_notes(self, limit: int = 10, owner_id: str = "owner") -> list[str]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT content FROM notes WHERE owner_id = ? ORDER BY id DESC LIMIT ?",
                (owner_id, limit),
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
    ) -> str:
        safe_args = _redact_sensitive(args)
        args_json = json.dumps(safe_args, sort_keys=True)
        approved_int = int(approved)
        ts = _utc_now()
        with self._lock:
            row = self._conn.execute(
                "SELECT entry_hash FROM audit_logs WHERE entry_hash != '' ORDER BY id DESC LIMIT 1"
            ).fetchone()
            prev_hash = row[0] if row and row[0] else GENESIS_HASH
            entry_hash = _compute_audit_hash(
                prev_hash, device_id, tool_name, risk_tier, args_json, approved_int, status, ts
            )
            self._conn.execute(
                "INSERT INTO audit_logs (device_id, tool_name, risk_tier, args_json, approved, status, ts, prev_hash, entry_hash) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (device_id, tool_name, risk_tier, args_json, approved_int, status, ts, prev_hash, entry_hash),
            )
            self._conn.commit()
            return entry_hash

    def verify_audit_chain(self) -> tuple[bool, int | None]:
        """Verify SHA-256 hash chain over all hash-chained audit_logs rows."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, device_id, tool_name, risk_tier, args_json, approved, status, ts, prev_hash, entry_hash "
                "FROM audit_logs WHERE entry_hash != '' ORDER BY id ASC"
            ).fetchall()
        expected_prev = GENESIS_HASH
        for row in rows:
            rid, device_id, tool_name, risk_tier, args_json, approved, status, ts, prev_hash, entry_hash = row
            if prev_hash != expected_prev:
                return False, int(rid)
            computed = _compute_audit_hash(
                prev_hash, device_id, tool_name, int(risk_tier), args_json, int(approved), status, ts
            )
            if computed != entry_hash:
                return False, int(rid)
            expected_prev = entry_hash
        return True, None

    def add_reminder(self, message: str, due_at: str, owner_id: str = "owner") -> int:
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO reminders (owner_id, message, due_at, status, announced, ts) VALUES (?, ?, ?, 'pending', 0, ?)",
                (owner_id, message, due_at, _utc_now()),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def list_reminders(self, status: str = "pending", owner_id: str = "owner") -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, message, due_at, status, announced FROM reminders WHERE owner_id = ? AND status = ? ORDER BY due_at ASC",
                (owner_id, status),
            ).fetchall()
        return [
            {"id": r[0], "message": r[1], "due_at": r[2], "status": r[3], "announced": bool(r[4])}
            for r in rows
        ]

    def cancel_reminder(self, reminder_id: int, owner_id: str = "owner") -> bool:
        with self._lock:
            cur = self._conn.execute(
                "UPDATE reminders SET status = 'cancelled' WHERE id = ? AND owner_id = ? AND status = 'pending'",
                (reminder_id, owner_id),
            )
            self._conn.commit()
            return cur.rowcount > 0

    def pop_missed_reminders(self, now_iso: str | None = None, owner_id: str = "owner") -> list[dict[str, Any]]:
        """Return overdue unannounced pending reminders and mark them announced once."""
        cutoff = now_iso or _utc_now()
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, message, due_at FROM reminders "
                "WHERE owner_id = ? AND status = 'pending' AND announced = 0 AND due_at <= ? ORDER BY due_at ASC",
                (owner_id, cutoff),
            ).fetchall()
            for row in rows:
                self._conn.execute(
                    "UPDATE reminders SET announced = 1 WHERE id = ? AND owner_id = ?",
                    (row[0], owner_id),
                )
            self._conn.commit()
        return [{"id": r[0], "message": r[1], "due_at": r[2]} for r in rows]

    def add_todo(self, title: str, due_date: str = "", owner_id: str = "owner") -> int:
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO todos (owner_id, title, status, due_date, ts) VALUES (?, ?, 'pending', ?, ?)",
                (owner_id, title, due_date, _utc_now()),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def list_todos(self, status: str = "pending", owner_id: str = "owner") -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, title, status, due_date FROM todos WHERE owner_id = ? AND status = ? ORDER BY id ASC",
                (owner_id, status),
            ).fetchall()
        return [
            {"id": r[0], "title": r[1], "status": r[2], "due_date": r[3]}
            for r in rows
        ]

    def cancel_todo(self, todo_id: int, owner_id: str = "owner") -> bool:
        with self._lock:
            cur = self._conn.execute(
                "UPDATE todos SET status = 'cancelled' WHERE id = ? AND owner_id = ? AND status = 'pending'",
                (todo_id, owner_id),
            )
            self._conn.commit()
            return cur.rowcount > 0

    def save_feedback(
        self, session_id: str, reply_text: str, rating: int, note: str = "", owner_id: str = "owner"
    ) -> int:
        safe_rating = 1 if rating >= 0 else -1
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO feedback (owner_id, session_id, reply_text, rating, note, ts) VALUES (?, ?, ?, ?, ?, ?)",
                (owner_id, session_id, reply_text[:1000], safe_rating, note[:300], _utc_now()),
            )
            self._conn.commit()
            return int(cur.lastrowid)

    def get_feedback_summary(self, owner_id: str = "owner") -> dict[str, int]:
        with self._lock:
            pos = self._conn.execute(
                "SELECT COUNT(*) FROM feedback WHERE owner_id = ? AND rating > 0", (owner_id,)
            ).fetchone()[0]
            neg = self._conn.execute(
                "SELECT COUNT(*) FROM feedback WHERE owner_id = ? AND rating < 0", (owner_id,)
            ).fetchone()[0]
            return {"positive": int(pos), "negative": int(neg), "total": int(pos + neg)}

    def save_session(self, token_hash: str, user_id: str, expires_at: float) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO auth_sessions (token_hash, user_id, expires_at, revoked, ts) "
                "VALUES (?, ?, ?, 0, ?)",
                (token_hash, user_id, float(expires_at), _utc_now()),
            )
            self._conn.commit()

    def lookup_session(self, token_hash: str, now_ts: float) -> str | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT user_id, expires_at, revoked FROM auth_sessions WHERE token_hash = ?",
                (token_hash,),
            ).fetchone()
        if not row or row[2] or float(row[1]) < now_ts:
            return None
        return str(row[0])

    def revoke_session(self, token_hash: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "UPDATE auth_sessions SET revoked = 1 WHERE token_hash = ? AND revoked = 0",
                (token_hash,),
            )
            self._conn.commit()
            return cur.rowcount > 0

    def save_paired_device(self, device_id: str, name: str, role: str, token_hash: str) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO paired_devices (device_id, name, role, token_hash, revoked, ts) "
                "VALUES (?, ?, ?, ?, 0, ?)",
                (device_id, name, role, token_hash, _utc_now()),
            )
            self._conn.commit()

    def list_paired_devices(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT device_id, name, role, revoked, ts FROM paired_devices ORDER BY ts DESC"
            ).fetchall()
        return [
            {"device_id": r[0], "name": r[1], "role": r[2], "revoked": bool(r[3]), "ts": r[4]}
            for r in rows
        ]

    def revoke_paired_device(self, device_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "UPDATE paired_devices SET revoked = 1 WHERE device_id = ? AND revoked = 0",
                (device_id,),
            )
            self._conn.commit()
            return cur.rowcount > 0

    def close(self) -> None:
        with self._lock:
            self._conn.close()
