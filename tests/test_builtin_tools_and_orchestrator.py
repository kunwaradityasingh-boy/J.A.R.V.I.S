"""Task 1 tests: builtin tools, word-boundary routing, and orchestrator execution."""

import pytest

from jarvis.brain import Intent, IntentRouter
from jarvis.core.config import JarvisConfig
from jarvis.core.exceptions import PermissionDeniedError
from jarvis.core.orchestrator import JarvisOrchestrator
from jarvis.tools.builtins import parse_direct_command


class _FakeLLM:
    def __init__(self, reply="ok"):
        self.reply = reply

    def chat(self, model, messages):
        return self.reply

    def stream(self, model, messages):
        for part in self.reply.split(" "):
            yield part + " "


def test_word_boundary_routing_no_false_positives():
    router = IntentRouter()
    for sentence in (
        "Explain this Python program",
        "I used a green screen for video",
        "Let us talk sometime",
        "Please update my profile",
        "Buy a notebook tomorrow",
        "How does a diagram work?",
    ):
        assert router.route(sentence).intent == Intent.CHAT, f"False trigger on: {sentence}"
        assert parse_direct_command(sentence) is None


def test_orchestrator_executes_owner_and_note_tools(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    orch = JarvisOrchestrator(config=JarvisConfig.from_env(), llm=_FakeLLM())

    owner = orch.handle_text("Tumhara malik kaun hai?")
    assert "Kunwar Aditya Singh" in owner.text
    assert owner.tool_used == "owner_info"

    saved = orch.handle_text("save note finish task 1")
    assert saved.tool_used == "add_note"
    notes = orch.handle_text("read notes")
    assert "finish task 1" in notes.text
    orch.memory.close()


def test_tier3_terminal_requires_confirmation(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    orch = JarvisOrchestrator(config=JarvisConfig.from_env(), llm=_FakeLLM())

    with pytest.raises(PermissionDeniedError):
        orch.registry.execute("run_terminal", command=["python", "--version"], confirmed=False)

    out = orch.registry.execute("run_terminal", command=["python", "--version"], confirmed=True)
    assert "Python" in out
    orch.memory.close()


def test_orchestrator_agent_plan_blocks_unlisted_app_and_ssrf(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    plan_json = (
        '[{"action": "note", "text": "step ok"}, '
        '{"action": "open_app", "app": "powershell.exe"}, '
        '{"action": "open_url", "url": "http://127.0.0.1:8000/admin"}]'
    )
    orch = JarvisOrchestrator(config=JarvisConfig.from_env(), llm=_FakeLLM(reply=plan_json))

    res = orch.handle_text("do this and then save it in my notes")
    assert res.intent == Intent.AGENT_PLAN
    assert "Note saved" in res.text
    assert "Blocked" in res.text
    orch.memory.close()


def test_orchestrator_stream_text(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    orch = JarvisOrchestrator(config=JarvisConfig.from_env(), llm=_FakeLLM(reply="Hello Aditya"))
    out = "".join(orch.stream_text("Hello there"))
    assert "Hello" in out and "Aditya" in out
    orch.memory.close()
