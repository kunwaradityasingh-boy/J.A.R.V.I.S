"""Task 2 tests: non-destructive SQLite migration and jarvis_pro/features hardening."""

import sqlite3
from unittest.mock import MagicMock, patch

import pytest

from jarvis.core.exceptions import PermissionDeniedError
from jarvis.memory import MemoryStore
import jarvis_features
import jarvis_pro


def test_memory_store_migrates_legacy_tables_without_data_loss(tmp_path):
    db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, content TEXT, ts TEXT)")
    conn.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY AUTOINCREMENT, content TEXT, ts TEXT)")
    conn.execute("INSERT INTO messages (role, content, ts) VALUES ('user', 'old question', '2026-01-01')")
    conn.execute("INSERT INTO notes (content, ts) VALUES ('old note', '2026-01-01')")
    conn.commit()
    conn.close()

    store = MemoryStore(db_path)
    msgs = store.load_session_messages("legacy")
    assert len(msgs) == 1 and msgs[0]["content"] == "old question"
    assert store.get_notes() == ["old note"]
    store.add_note("new note", tags="work")
    assert "new note" in store.get_notes()
    store.close()


def test_save_routine_and_run_routine_enforce_allowlist(tmp_path):
    routines = {}
    out_file = tmp_path / "commands.json"
    jarvis_pro.save_routine("dev", ["Chrome", "code"], routines, path=str(out_file))
    assert routines["dev"] == ["chrome", "code"]

    with pytest.raises(PermissionDeniedError):
        jarvis_pro.save_routine("bad", ["powershell.exe"], routines, path=str(out_file))

    with pytest.raises(PermissionDeniedError):
        jarvis_features.run_routine("bad", {"bad": ["cmd.exe"]})


def test_run_agent_task_blocks_unsafe_url_app_and_unknown_action():
    fake_resp = MagicMock()
    fake_resp.raise_for_status.return_value = None
    fake_resp.json.return_value = {
        "message": {
            "content": (
                '[{"action": "open_url", "url": "http://127.0.0.1:8000"}, '
                '{"action": "open_app", "app": "powershell.exe"}, '
                '{"action": "rm_rf"}]'
            )
        }
    }
    with patch("jarvis_pro.requests.post", return_value=fake_resp):
        res = jarvis_pro.run_agent_task("do unsafe things", "qwen2.5:3b")
    assert "Blocked URL" in res
    assert "Blocked app" in res
    assert "Rejected unknown action" in res


def test_get_weather_url_encodes_city():
    fake_resp = MagicMock()
    fake_resp.raise_for_status.return_value = None
    fake_resp.text = "New Delhi: Clear"
    with patch("jarvis_features.requests.get", return_value=fake_resp) as mock_get:
        assert jarvis_features.get_weather("New Delhi") == "New Delhi: Clear"
        assert "New%20Delhi" in mock_get.call_args.args[0]
