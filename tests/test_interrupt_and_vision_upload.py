"""Tests for speech interruption (stop_speaking) and photo/document vision upload."""

import base64
import importlib.util
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from jarvis.api.gateway import app
from jarvis.api.web_ui import HTML_PAGE


def _load_legacy_jarvis():
    spec = importlib.util.spec_from_file_location(
        "jarvis_legacy_interrupt_test", Path(__file__).resolve().parents[1] / "jarvis.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_stop_speaking_sets_flag_and_stops_audio():
    legacy = _load_legacy_jarvis()
    legacy.STOP_SPEAKING.clear()
    with patch.object(legacy.sd, "stop") as mock_stop:
        legacy.stop_speaking()
    assert legacy.STOP_SPEAKING.is_set() is True
    assert mock_stop.called is True
    legacy.STOP_SPEAKING.clear()


def test_vision_analyze_endpoint_auth_validation_and_success(monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "vision-secret")
    client = TestClient(app)

    assert client.post("/api/v1/vision/analyze", json={"image_base64": "abc"}).status_code == 401

    bad = client.post(
        "/api/v1/vision/analyze",
        json={"image_base64": "!!!not-base64!!!"},
        headers={"Authorization": "Bearer vision-secret"},
    )
    assert bad.status_code == 400

    sample_b64 = "data:image/png;base64," + base64.b64encode(b"fake-png-bytes").decode("ascii")
    with patch("jarvis.api.gateway.analyze_image_bytes", return_value="Invoice total is 500"):
        ok = client.post(
            "/api/v1/vision/analyze",
            json={"image_base64": sample_b64, "question": "Read the total"},
            headers={"Authorization": "Bearer vision-secret"},
        )
    assert ok.status_code == 200
    assert ok.json()["reply"] == "Invoice total is 500"


def test_web_ui_includes_stop_and_photo_upload_controls():
    assert 'id="stopBtn"' in HTML_PAGE
    assert 'id="photoBtn"' in HTML_PAGE
    assert 'id="photoInput"' in HTML_PAGE
    assert "/api/v1/vision/analyze" in HTML_PAGE
