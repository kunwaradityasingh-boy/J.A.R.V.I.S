"""J.A.R.V.I.S. 2.1 integration tests for Orchestrator, ToolRegistry, SSRF, and Auth Gateway."""

import pytest
from fastapi.testclient import TestClient

from jarvis.api.gateway import app
from jarvis.brain import Intent
from jarvis.core.config import JarvisConfig
from jarvis.core.exceptions import PermissionDeniedError
from jarvis.core.orchestrator import JarvisOrchestrator
from jarvis.memory import MemoryStore
from jarvis.tools.permissions import RiskTier, validate_https_url
from jarvis.tools.registry import ToolRegistry


def test_ssrf_blocks_private_and_loopback_ips():
    with pytest.raises(PermissionDeniedError):
        validate_https_url("http://127.0.0.1:8000/admin")
    with pytest.raises(PermissionDeniedError):
        validate_https_url("https://192.168.1.1/router")
    with pytest.raises(PermissionDeniedError):
        validate_https_url("http://169.254.169.254/latest/meta-data/")
    assert validate_https_url("https://github.com") == "https://github.com"


def test_tool_registry_enforces_permissions_and_audits(tmp_path):
    store = MemoryStore(tmp_path / "audit.db")
    reg = ToolRegistry(memory=store)
    reg.register("ping", RiskTier.READ_ONLY, lambda: "pong")
    reg.register("wipe", RiskTier.DESTRUCTIVE, lambda: "wiped")

    assert reg.execute("ping") == "pong"
    with pytest.raises(PermissionDeniedError):
        reg.execute("wipe", confirmed=False)
    assert reg.execute("wipe", confirmed=True) == "wiped"
    store.close()


def test_orchestrator_handles_multilingual_and_exit(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    cfg = JarvisConfig.from_env()
    orch = JarvisOrchestrator(config=cfg)

    res_hi = orch.handle_text("aaj mausam kaisa hai", session_id="s1")
    assert res_hi.lang == "hinglish"
    assert res_hi.intent == Intent.DIRECT_TOOL

    res_exit = orch.handle_text("bye", session_id="s1")
    assert res_exit.intent == Intent.EXIT
    orch.memory.close()


def test_api_gateway_requires_bearer_token(monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "test-token-123")
    client = TestClient(app)

    assert client.get("/health").status_code == 200
    assert client.post("/api/v1/chat", json={"text": "hello"}).status_code == 401
    assert (
        client.post(
            "/api/v1/chat",
            json={"text": "hello"},
            headers={"Authorization": "Bearer wrong"},
        ).status_code
        == 401
    )
    ok = client.post(
        "/api/v1/chat",
        json={"text": "hello"},
        headers={"Authorization": "Bearer test-token-123"},
    )
    assert ok.status_code == 200
    assert "reply" in ok.json()
