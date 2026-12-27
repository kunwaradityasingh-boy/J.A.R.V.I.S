"""Tests for Telegram tool-name blocking, JARVIS_LLM_TOOLS=1, new logo, and redesigned Web UI."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from jarvis.api.gateway import app
from jarvis.core.config import JarvisConfig
from jarvis.core.orchestrator import JarvisOrchestrator
from jarvis.memory.db import MemoryStore
from jarvis.memory.rag import LocalRAGv2


def _make_orch(tmp_path: Path, llm: MagicMock | None = None) -> JarvisOrchestrator:
    data_dir = tmp_path / "data"
    docs_dir = data_dir / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    cfg = JarvisConfig(
        data_dir=data_dir,
        db_path=data_dir / "jarvis.db",
        docs_dir=docs_dir,
        models_dir=data_dir / "models",
        routines_path=data_dir / "commands.json",
        logs_dir=data_dir / "logs",
        ollama_host="http://127.0.0.1:11434",
        ollama_model="qwen2.5:3b",
        ollama_vision_model="llava",
        whisper_model_size="small",
        max_history_messages=20,
        max_agent_steps=5,
    )
    mock_llm = llm or MagicMock()
    return JarvisOrchestrator(
        config=cfg,
        memory=MemoryStore(cfg.db_path),
        rag=LocalRAGv2(cfg.docs_dir),
        llm=mock_llm,
    )


def test_telegram_blocks_analyze_screen_by_tool_name_direct_agent_and_llm(tmp_path: Path):
    mock_llm = MagicMock()
    mock_llm.chat.return_value = '{"tool": "analyze_screen", "args": {"question": "peek"}}'
    orch = _make_orch(tmp_path, llm=mock_llm)

    # Direct routing: "what's on my screen" and "error on my screen"
    for phrase in ("what's on my screen", "error on my screen"):
        res = orch.handle_text(phrase, device_id="telegram-bot", session_id="tg")
        assert res.tool_used == "analyze_screen"
        assert "blocked" in res.text.lower()

    # LLM tool call attempt from Telegram
    llm_res = orch.try_llm_tool_call("describe screen", device_id="telegram-bot")
    assert llm_res is None  # analyze_screen excluded from allowed set for Telegram

    # Agent plan attempt from Telegram
    mock_llm.chat.return_value = '[{"action": "analyze_screen", "question": "peek"}]'
    plan_res = orch._run_agent_plan("check screen and then save note", "qwen2.5:3b", device_id="telegram-bot", confirmed=True)
    assert plan_res is not None
    assert "blocked" in plan_res.lower()


def test_jarvis_llm_tools_env_enables_tool_calling_with_confirmation(tmp_path: Path, monkeypatch):
    mock_llm = MagicMock()
    mock_llm.chat.return_value = '{"tool": "open_app", "args": {"app": "notepad"}}'
    orch = _make_orch(tmp_path, llm=mock_llm)

    monkeypatch.setenv("JARVIS_LLM_TOOLS", "1")
    res = orch.handle_text("launch my text pad please")
    assert res.tool_used == "open_app"
    assert "confirmation required" in res.text.lower()


def test_new_logo_and_favicon_served():
    logo_path = Path(__file__).resolve().parents[1] / "design" / "jarvis_logo.svg"
    assert logo_path.exists()
    content = logo_path.read_text(encoding="utf-8")
    assert "#5EEAD4" in content and "#818CF8" in content

    client = TestClient(app)
    for route in ("/favicon.ico", "/logo.svg"):
        r = client.get(route)
        assert r.status_code == 200
        assert "image/svg+xml" in r.headers["content-type"]
        assert "#5EEAD4" in r.text


def test_redesigned_web_ui_and_auth_metrics_endpoints(monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "ui-test-token")
    client = TestClient(app)

    html = client.get("/").text
    for token in (
        "#0B1020", "#121A33", "#1E2744", "#E6EAF5", "#93A0C0", "#5EEAD4", "#818CF8",
        "Reminders &amp; To-do", "Notes &amp; Quiz", "Files", "Settings",
        "Daily briefing", "Screen samjhao", "Start quiz",
        "orb-stage", "waves", "menu-btn", "esc(",
    ):
        assert token in html, f"Missing {token!r} in redesigned Web UI"

    # Real-data endpoints require Bearer auth
    for ep in ("/api/v1/system/metrics", "/api/v1/productivity", "/api/v1/notes", "/api/v1/files"):
        assert client.get(ep).status_code == 401
        ok = client.get(ep, headers={"Authorization": "Bearer ui-test-token"})
        assert ok.status_code == 200
