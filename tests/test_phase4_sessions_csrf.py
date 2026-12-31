"""Phase 4 tests: persistent SQLite sessions, logout revocation, CSRF protection, and device revocation."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from jarvis.api import gateway
from jarvis.core.orchestrator import JarvisOrchestrator
from jarvis.memory.db import MemoryStore
from jarvis.security.auth import RateLimiter


def test_persistent_session_cookie_csrf_and_logout(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "owner-p4-tok")
    monkeypatch.setattr(gateway, "_rate_limiter", RateLimiter(max_requests=50, window_sec=60.0))
    orch = JarvisOrchestrator(memory=MemoryStore(tmp_path / "p4.db"))
    monkeypatch.setattr(gateway, "_orchestrator", orch)

    client = TestClient(gateway.app)
    code = client.post("/api/v1/auth/code", headers={"Authorization": "Bearer owner-p4-tok"}).json()["code"]
    r_ex = client.get(f"/auth/exchange?code={code}", follow_redirects=False)
    assert r_ex.status_code == 302
    assert "jarvis_session" in client.cookies

    # Clear in-memory cache to prove session is persisted in SQLite!
    gateway._session_cookies.clear()

    # Cookie GET succeeds
    assert client.get("/api/v1/system/metrics").status_code == 200

    # Cookie POST WITHOUT CSRF header / same-origin is BLOCKED (403)
    assert client.post("/api/v1/chat", json={"text": "what is the time"}).status_code == 403

    # Cookie POST WITH X-Requested-With: JARVIS succeeds
    r_ok = client.post(
        "/api/v1/chat",
        json={"text": "what is the time"},
        headers={"X-Requested-With": "JARVIS"},
    )
    assert r_ok.status_code == 200

    # Logout revokes session immediately
    r_out = client.post("/api/v1/auth/logout", headers={"X-Requested-With": "JARVIS"})
    assert r_out.status_code == 200

    # Using the revoked cookie directly MUST fail (401)
    revoked_tok = r_ex.cookies.get("jarvis_session")
    assert (
        client.get("/api/v1/system/metrics", cookies={"jarvis_session": revoked_tok}).status_code == 401
    )


def test_paired_devices_list_and_revoke_owner_only(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "owner-dev-tok")
    monkeypatch.setenv("JARVIS_MULTI_USER_TOKENS", "guest:guest-dev-tok")
    monkeypatch.setattr(gateway, "_rate_limiter", RateLimiter(max_requests=50, window_sec=60.0))
    orch = JarvisOrchestrator(memory=MemoryStore(tmp_path / "dev.db"))
    orch.memory.save_paired_device("android-1", "Aditya Phone", "user", "hash-123")
    monkeypatch.setattr(gateway, "_orchestrator", orch)

    client = TestClient(gateway.app)
    assert client.get("/api/v1/auth/devices", headers={"Authorization": "Bearer guest-dev-tok"}).status_code == 403

    devs = client.get("/api/v1/auth/devices", headers={"Authorization": "Bearer owner-dev-tok"}).json()["devices"]
    assert len(devs) == 1 and devs[0]["revoked"] is False

    r_rev = client.post(
        "/api/v1/auth/devices/revoke",
        json={"device_id": "android-1"},
        headers={"Authorization": "Bearer owner-dev-tok"},
    )
    assert r_rev.status_code == 200 and r_rev.json()["revoked"] is True
    assert orch.memory.list_paired_devices()[0]["revoked"] is True
