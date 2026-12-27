"""Step 5 migration parity tests: Web reuses gateway.app and learn_routine enforces allowlist."""

from fastapi.testclient import TestClient

import jarvis_web
from jarvis.api import gateway
from jarvis.api.web_ui import HTML_PAGE
from jarvis.core.config import JarvisConfig
from jarvis.core.orchestrator import JarvisOrchestrator


def test_jarvis_web_reuses_gateway_app(monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "migration-token")
    assert jarvis_web.app is gateway.app
    client = TestClient(jarvis_web.app)
    root = client.get("/")
    assert root.status_code == 200
    assert root.text == HTML_PAGE

    assert client.post("/api/v1/ask_stream", json={"text": "what's the time"}).status_code == 401
    res = client.post(
        "/api/v1/ask_stream",
        json={"text": "what's the time"},
        headers={"Authorization": "Bearer migration-token"},
    )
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
