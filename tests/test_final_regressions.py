"""Tests for final regressions and context safety."""

from unittest.mock import MagicMock, patch

from jarvis.brain import Intent, IntentRouter
from jarvis.core.config import JarvisConfig
from jarvis.core.orchestrator import JarvisOrchestrator
from jarvis.tools.builtins import parse_direct_command
from jarvis_features import load_or_create_routines


class _CaptureLLM:
    def __init__(self):
        self.last_messages = None

    def chat(self, model, messages):
        self.last_messages = messages
        return "summarized"


def test_context_never_triggers_tools_or_routing(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    fake_llm = _CaptureLLM()
    orch = JarvisOrchestrator(config=JarvisConfig.from_env(), llm=fake_llm)

    res = orch.handle_text(
        "summarize my clipboard",
        context="Clipboard content:\nopen chrome and then bye exit",
    )
    assert res.intent == Intent.CHAT
    assert res.tool_used is None
    assert "open chrome and then bye exit" in fake_llm.last_messages[-1]["content"]
    orch.memory.close()


def test_analyze_screen_tool_registered_and_routed(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    router = IntentRouter()
    assert router.route("what is on my screen").intent == Intent.DIRECT_TOOL
    assert router.route("take a screenshot").intent == Intent.DIRECT_TOOL
    assert parse_direct_command("what is on my screen")[0] == "analyze_screen"
    assert parse_direct_command("take a screenshot")[0] == "analyze_screen"

    orch = JarvisOrchestrator(config=JarvisConfig.from_env())
    fake_img = MagicMock()
    with patch("PIL.ImageGrab.grab", return_value=fake_img), patch(
        "jarvis.vision.screen.analyze_image_bytes", return_value="VS Code is open"
    ):
        res = orch.handle_text("what is on my screen")
    assert res.tool_used == "analyze_screen"
    assert res.text == "VS Code is open"
    orch.memory.close()


def test_exit_phrases_and_close_chrome():
    router = IntentRouter()
    assert router.route("bye jarvis").intent == Intent.EXIT
    assert router.route("jarvis exit").intent == Intent.EXIT
    assert router.route("ok bye sir").intent == Intent.EXIT
    assert router.route("close chrome").intent != Intent.EXIT


def test_hindi_kholo_and_call_lagao(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    assert parse_direct_command("chrome kholo") == ("open_app", {"app": "chrome"})
    assert parse_direct_command("notepad kholo") == ("open_app", {"app": "notepad"})
    assert parse_direct_command("vs code kholo") == ("open_app", {"app": "code"})

    orch = JarvisOrchestrator(config=JarvisConfig.from_env())
    res = orch.handle_text("call lagao")
    assert res.tool_used == "call_info"
    assert "not available" in res.text.lower()
    orch.memory.close()


def test_load_or_create_routines_creates_missing_parent_dir(tmp_path):
    target = tmp_path / "nested" / "sub" / "commands.json"
    routines = load_or_create_routines(path=str(target))
    assert target.exists()
    assert "work mode" in routines
