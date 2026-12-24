"""Phase 4 & 5 unit tests for jarvis.memory and jarvis.tools."""

import pytest

from jarvis.core.exceptions import PermissionDeniedError
from jarvis.memory import LocalRAGv2, MemoryStore
from jarvis.tools import PermissionGuard, RiskTier, validate_https_url


def test_memory_store_session_isolation(tmp_path):
    store = MemoryStore(tmp_path / "test.db")
    store.save_message("web-1", "user", "hello from web", lang="en")
    store.save_message("pc-1", "user", "namaste from pc", lang="hi")

    web_msgs = store.load_session_messages("web-1")
    pc_msgs = store.load_session_messages("pc-1")
    assert len(web_msgs) == 1 and web_msgs[0]["content"] == "hello from web"
    assert len(pc_msgs) == 1 and pc_msgs[0]["content"] == "namaste from pc"

    store.log_tool_execution("pc-1", "get_system_health", RiskTier.READ_ONLY, {}, True, "ok")
    store.close()


def test_local_rag_v2_citations(tmp_path):
    (tmp_path / "notes.md").write_text("JARVIS uses FastAPI and Ollama qwen2.5:3b.", encoding="utf-8")
    rag = LocalRAGv2(tmp_path)
    ctx = rag.format_context("Which model does JARVIS use?")
    assert "[notes.md#chunk-0]" in ctx
    assert "qwen2.5:3b" in ctx


def test_permission_guard_and_allowlist():
    guard = PermissionGuard()
    guard.check("get_weather", RiskTier.READ_ONLY)
    assert guard.validate_app("Chrome") == "chrome"
    assert validate_https_url("https://github.com") == "https://github.com"

    with pytest.raises(PermissionDeniedError):
        guard.check("run_terminal", RiskTier.DESTRUCTIVE, confirmed=False)

    with pytest.raises(PermissionDeniedError):
        guard.validate_app("powershell.exe")

    with pytest.raises(PermissionDeniedError):
        validate_https_url("file:///C:/Windows/System32")
