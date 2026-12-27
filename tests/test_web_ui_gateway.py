"""Task 3 tests: shared Web UI served at GET /, /api/v1/info, and fail-closed /api/v1/ask_stream."""

from fastapi.testclient import TestClient

from jarvis.api.gateway import app
from jarvis.api.web_ui import build_web_app_url


def test_build_web_app_url_uses_hash_fragment():
    url = build_web_app_url("http://127.0.0.1:8000", "abc token")
    assert url == "http://127.0.0.1:8000/#token=abc%20token"
    assert "?token=" not in url
    assert build_web_app_url("http://127.0.0.1:8000/", "") == "http://127.0.0.1:8000/"


def test_gateway_root_serves_html_and_info_json():
    client = TestClient(app)
    root = client.get("/")
    assert root.status_code == 200
    assert "text/html" in root.headers["content-type"]
    assert "J.A.R.V.I.S." in root.text
    assert "/api/v1/ask_stream" in root.text

    info = client.get("/api/v1/info")
    assert info.status_code == 200
    assert info.json()["ask_stream"] == "/api/v1/ask_stream"


def test_ask_stream_requires_bearer_token(monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "stream-secret")
    client = TestClient(app)

    assert client.post("/api/v1/ask_stream", json={"text": "hi"}).status_code == 401
    ok = client.post(
        "/api/v1/ask_stream",
        json={"text": "Who is your owner?"},
        headers={"Authorization": "Bearer stream-secret"},
    )
    assert ok.status_code == 200
    assert "Kunwar Aditya Singh" in ok.text


def test_ask_stream_fails_closed_when_token_unset(monkeypatch):
    monkeypatch.delenv("JARVIS_API_TOKEN", raising=False)
    client = TestClient(app)
    assert client.post("/api/v1/ask_stream", json={"text": "hi"}).status_code == 503
