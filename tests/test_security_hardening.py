"""Security regression tests for SSRF bypasses, owner-only API isolation, headers, and session spoofing."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from jarvis.api import gateway
from jarvis.core.exceptions import PermissionDeniedError
from jarvis.security.auth import RateLimiter
from jarvis.tools.permissions import validate_https_url


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://[::ffff:127.0.0.1]/secret",
        "http://foo.localhost/admin",
        "http://0x7f000001/",
        "http://127.1/",
        "https://user:pass@example.com/",
        "file:///etc/passwd",
        "javascript:alert(1)",
    ],
)
def test_ssrf_blocks_advanced_bypasses(bad_url: str):
    with pytest.raises(PermissionDeniedError):
        validate_https_url(bad_url)


def test_gateway_security_headers_and_owner_only_endpoints(monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "owner-tok")
    monkeypatch.setenv("JARVIS_MULTI_USER_TOKENS", "guest:guest-tok")
    monkeypatch.setattr(gateway, "_rate_limiter", RateLimiter(max_requests=50, window_sec=60.0))

    client = TestClient(gateway.app)

    # Security headers present on UI and API
    r_home = client.get("/")
    assert r_home.headers.get("x-content-type-options") == "nosniff"
    assert r_home.headers.get("x-frame-options") == "DENY"
    assert r_home.headers.get("referrer-policy") == "no-referrer"

    # Guest token CANNOT read owner PC data (403 Forbidden)
    for ep in ("/api/v1/notes", "/api/v1/productivity", "/api/v1/files", "/api/v1/system/metrics"):
        r_guest = client.get(ep, headers={"Authorization": "Bearer guest-tok"})
        assert r_guest.status_code == 403, f"Guest should be blocked from {ep}"
        assert r_guest.headers.get("cache-control") == "no-store"

        r_owner = client.get(ep, headers={"Authorization": "Bearer owner-tok"})
        assert r_owner.status_code == 200, f"Owner should access {ep}"


def test_session_id_sanitizes_colons_against_spoofing():
    assert gateway._scope_session("guest", "owner:secret") == "guest:ownersecret"
    assert gateway._scope_session("owner", "alice:chat") == "alicechat"
    assert gateway._scope_session("guest", "../../etc") == "guest:etc"
