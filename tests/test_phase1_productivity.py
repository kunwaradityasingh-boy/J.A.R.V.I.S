"""Phase 1 tests: persistent SQLite reminders/to-dos, missed alerts, and daily briefing."""

from unittest.mock import patch

from jarvis.core.config import JarvisConfig
from jarvis.core.orchestrator import JarvisOrchestrator


def test_reminders_persist_and_announce_missed_once(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    orch1 = JarvisOrchestrator(config=JarvisConfig.from_env())

    rid = orch1.memory.add_reminder("Submit report", "2020-01-01T09:00:00+00:00")
    listed = orch1.handle_text("list reminders")
    assert listed.tool_used == "list_reminders"
    assert "Submit report" in listed.text
    orch1.memory.close()

    # Simulate restart
    orch2 = JarvisOrchestrator(config=JarvisConfig.from_env())
    missed_first = orch2.announce_missed_reminders()
    assert len(missed_first) == 1 and "Submit report" in missed_first[0]
    assert orch2.announce_missed_reminders() == []

    cancelled = orch2.handle_text(f"cancel reminder {rid}")
    assert cancelled.tool_used == "cancel_reminder"
    assert "cancelled" in cancelled.text.lower()
    orch2.memory.close()


def test_todos_crud_and_persistence(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    orch = JarvisOrchestrator(config=JarvisConfig.from_env())

    added = orch.handle_text("add todo Finish DBMS lab")
    assert added.tool_used == "add_todo"
    listed = orch.handle_text("list todos")
    assert "Finish DBMS lab" in listed.text

    cancelled = orch.handle_text("cancel todo 1")
    assert "cancelled" in cancelled.text.lower()
    assert "no pending to-dos" in orch.handle_text("list todos").text.lower()
    orch.memory.close()


def test_daily_briefing_en_hinglish_and_devanagari(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    orch = JarvisOrchestrator(config=JarvisConfig.from_env())
    orch.memory.add_todo("Revise BCNF")
    orch.memory.add_reminder("Call mentor", "2099-01-01T09:00:00+00:00")

    with patch("jarvis.tools.builtins.get_weather_summary", return_value="Varanasi: Clear, 25C"), patch(
        "jarvis.tools.builtins.get_system_metrics",
        return_value={"cpu_percent": 10, "ram_percent": 40, "disk_percent": 50, "battery_percent": 82, "power_plugged": True},
    ):
        for phrase in ("good morning", "suprabhat", "गुड मॉर्निंग"):
            res = orch.handle_text(phrase)
            assert res.tool_used == "daily_briefing"
            assert "Varanasi: Clear, 25C" in res.text
            assert "82%" in res.text
            assert "Revise BCNF" in res.text
            assert "Call mentor" in res.text
    orch.memory.close()
