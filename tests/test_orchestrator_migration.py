"""Step 5 migration parity tests: Web, Desktop, and CLI all backed by JarvisOrchestrator."""

from fastapi.testclient import TestClient

import jarvis_web
from jarvis.api.web_ui import HTML_PAGE
from jarvis.core.config import JarvisConfig
from jarvis.core.orchestrator import JarvisOrchestrator


def test_jarvis_web_uses_shared_ui_and_orchestrator():
    assert isinstance(jarvis_web.orchestrator, JarvisOrchestrator)
    client = TestClient(jarvis_web.app)
    root = client.get("/")
    assert root.status_code == 200
    assert root.text == HTML_PAGE

    res = client.post("/api/ask_stream", json={"text": "what's the time"})
    assert res.status_code == 200
    assert "current time is" in res.text.lower()


def test_learn_routine_tool_allowlist_and_save(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    orch = JarvisOrchestrator(config=JarvisConfig.from_env())

    bad = orch.handle_text("learn routine hack with powershell.exe")
    assert bad.tool_used == "learn_routine"
    assert "blocked" in bad.text.lower()

    good = orch.handle_text("learn routine coding with chrome and code")
    assert good.tool_used == "learn_routine"
    assert "learned new routine" in good.text.lower()
    assert (tmp_path / "commands.json").exists()
    orch.memory.close()
