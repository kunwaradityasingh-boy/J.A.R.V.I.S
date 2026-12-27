"""Tests for the 4 targeted routing, exit, and routine error-handling fixes."""

import importlib.util
from pathlib import Path

from jarvis.brain import Intent, IntentRouter
from jarvis.core.config import JarvisConfig
from jarvis.core.orchestrator import JarvisOrchestrator
from jarvis.tools.builtins import parse_direct_command


def _load_legacy_jarvis():
    spec = importlib.util.spec_from_file_location("jarvis_legacy_test", Path(__file__).resolve().parents[1] / "jarvis.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_blocked_app_in_routine_and_learn_routine_returns_polite_reply():
    legacy = _load_legacy_jarvis()
    routines = {"bad mode": ["powershell.exe"]}

    reply_learn = legacy.handle_system_command("learn routine hack with powershell.exe", routines=routines)
    assert reply_learn is not None
    assert "cannot save" in reply_learn.lower()
    assert "not in the allowlist" in reply_learn.lower()

    reply_run = legacy.handle_system_command("bad mode", routines=routines)
    assert reply_run is not None
    assert "cannot run" in reply_run.lower()
    assert "not in the allowlist" in reply_run.lower()


def test_close_chrome_does_not_exit_jarvis():
    router = IntentRouter()
    assert router.route("close chrome").intent != Intent.EXIT
    assert router.route("bye").intent == Intent.EXIT
    assert router.route("exit").intent == Intent.EXIT
    assert router.route("quit!").intent == Intent.EXIT
    assert router.route("close").intent == Intent.EXIT


def test_conversational_play_and_battery_go_to_llm():
    router = IntentRouter()
    assert router.route("play a role in this story").intent == Intent.CHAT
    assert parse_direct_command("play a role in this story") is None

    assert router.route("battery kaise kaam karti hai").intent == Intent.CHAT
    assert parse_direct_command("battery kaise kaam karti hai") is None


def test_whats_the_time_uses_get_time_tool(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    router = IntentRouter()
    assert router.route("what's the time").intent == Intent.DIRECT_TOOL
    assert parse_direct_command("what's the time") == ("get_time", {})

    orch = JarvisOrchestrator(config=JarvisConfig.from_env())
    res = orch.handle_text("what's the time")
    assert res.tool_used == "get_time"
    assert "current time is" in res.text.lower()
    orch.memory.close()
