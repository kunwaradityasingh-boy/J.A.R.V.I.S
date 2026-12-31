"""Phase 2 tests: wired EmergencyStop, parameter-bound ApprovalManager, and AES-256-GCM backups."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from jarvis.api import gateway
from jarvis.core.exceptions import PermissionDeniedError
from jarvis.core.orchestrator import JarvisOrchestrator
from jarvis.memory.db import MemoryStore
from jarvis.security.auth import ApprovalManager, EmergencyStop, RateLimiter
from jarvis.tools.permissions import RiskTier
from jarvis.tools.registry import ToolRegistry
from scripts.backup import decrypt_bytes, encrypt_bytes


def test_emergency_stop_blocks_registry_and_orchestrator(tmp_path: Path):
    es = EmergencyStop()
    mem = MemoryStore(tmp_path / "es.db")
    reg = ToolRegistry(memory=mem, emergency_stop=es)
    reg.register("ping", RiskTier.READ_ONLY, lambda: "pong")

    assert reg.execute("ping") == "pong"
    es.trigger(reason="security_alert", by="owner")
    with pytest.raises(PermissionDeniedError):
        reg.execute("ping")

    orch = JarvisOrchestrator(memory=mem, emergency_stop=es)
    res = orch.handle_text("what is the time")
    assert res.tool_used == "emergency_stop"
    assert "emergency stop is active" in res.text.lower()

    es.reset()
    assert reg.execute("ping") == "pong"


def test_emergency_stop_api_owner_only(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "owner-es-tok")
    monkeypatch.setenv("JARVIS_MULTI_USER_TOKENS", "guest:guest-es-tok")
    monkeypatch.setattr(gateway, "_rate_limiter", RateLimiter(max_requests=50, window_sec=60.0))
    orch = JarvisOrchestrator(memory=MemoryStore(tmp_path / "es_api.db"))
    monkeypatch.setattr(gateway, "_orchestrator", orch)

    client = TestClient(gateway.app)
    assert client.post("/api/v1/emergency-stop", json={"reason": "hack"}, headers={"Authorization": "Bearer guest-es-tok"}).status_code == 403

    r_stop = client.post("/api/v1/emergency-stop", json={"reason": "test_halt"}, headers={"Authorization": "Bearer owner-es-tok"})
    assert r_stop.status_code == 200 and r_stop.json()["triggered"] is True
    assert client.get("/api/v1/emergency-stop/status", headers={"Authorization": "Bearer owner-es-tok"}).json()["triggered"] is True

    r_reset = client.post("/api/v1/emergency-stop/reset", headers={"Authorization": "Bearer owner-es-tok"})
    assert r_reset.status_code == 200 and r_reset.json()["triggered"] is False


def test_approval_manager_binds_exact_tool_params_and_expiry():
    am = ApprovalManager(ttl_sec=60.0)
    tid = am.issue("run_terminal", {"cmd": "echo hi"}, owner_id="owner", now=100.0)

    # Changed params MUST be rejected
    assert am.consume(tid, "run_terminal", {"cmd": "rm -rf /"}, owner_id="owner", now=110.0) is False
    # Wrong owner MUST be rejected
    assert am.consume(tid, "run_terminal", {"cmd": "echo hi"}, owner_id="guest", now=110.0) is False
    # Expired ticket MUST be rejected
    assert am.consume(tid, "run_terminal", {"cmd": "echo hi"}, owner_id="owner", now=200.0) is False
    # Exact match succeeds once
    assert am.consume(tid, "run_terminal", {"cmd": "echo hi"}, owner_id="owner", now=120.0) is True
    # Single-use replay MUST be rejected
    assert am.consume(tid, "run_terminal", {"cmd": "echo hi"}, owner_id="owner", now=121.0) is False


def test_aes_gcm_backup_roundtrip_and_tamper_detection():
    blob = encrypt_bytes(b"sqlite-db-content", "very-strong-pass")
    assert blob.startswith(b"JVAEAD2")
    assert decrypt_bytes(blob, "very-strong-pass") == b"sqlite-db-content"

    tampered = blob[:-1] + bytes([blob[-1] ^ 0xFF])
    with pytest.raises(ValueError):
        decrypt_bytes(tampered, "very-strong-pass")
    with pytest.raises(ValueError):
        decrypt_bytes(blob, "wrong-pass")
