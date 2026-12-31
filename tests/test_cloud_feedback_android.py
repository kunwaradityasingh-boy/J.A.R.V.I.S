"""Tests for free-tier Cloud LLM fallback, SQLite/API feedback, and Android 13+ Gradle files."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from jarvis.api import gateway
from jarvis.brain.cloud_fallback import FreeCloudLLMClient
from jarvis.memory.db import MemoryStore
from jarvis.security.auth import RateLimiter


def test_free_cloud_llm_unconfigured_and_groq_mock():
    empty = FreeCloudLLMClient(gemini_api_key="", groq_api_key="")
    assert empty.is_configured is False

    groq = FreeCloudLLMClient(gemini_api_key="", groq_api_key="fake-key")
    assert groq.is_configured is True
    fake_resp = MagicMock()
    fake_resp.json.return_value = {"choices": [{"message": {"content": "Namaste Aditya Sir"}}]}
    fake_resp.raise_for_status.return_value = None
    with patch("jarvis.brain.cloud_fallback.requests.post", return_value=fake_resp):
        assert groq.chat([{"role": "user", "content": "hi"}]) == "Namaste Aditya Sir"


def test_feedback_sqlite_and_api(tmp_path: Path, monkeypatch):
    store = MemoryStore(tmp_path / "fb.db")
    fid = store.save_feedback("s1", "Great answer", 1, "clear")
    assert fid >= 1
    assert store.get_feedback_summary() == {"positive": 1, "negative": 0, "total": 1}

    monkeypatch.setenv("JARVIS_API_TOKEN", "fb-tok")
    monkeypatch.setattr(gateway, "_rate_limiter", RateLimiter(max_requests=50, window_sec=60.0))
    client = TestClient(gateway.app)
    r = client.post(
        "/api/v1/feedback",
        json={"session_id": "s1", "reply_text": "hello", "rating": -1},
        headers={"Authorization": "Bearer fb-tok"},
    )
    assert r.status_code == 200
    assert r.json()["summary"]["total"] >= 1


def test_android_gradle_targets_android_13_plus():
    root = Path(__file__).resolve().parents[1] / "apps" / "android"
    assert (root / "settings.gradle.kts").exists()
    assert (root / "build.gradle.kts").exists()
    app_gradle = (root / "app" / "build.gradle.kts").read_text(encoding="utf-8")
    assert "minSdk = 33" in app_gradle
