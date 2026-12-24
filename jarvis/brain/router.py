"""Intent and LLM Model routing for J.A.R.V.I.S. 2.0."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Intent(str, Enum):
    """High-level user intent categories."""

    EXIT = "exit"
    DIRECT_TOOL = "direct_tool"
    AGENT_PLAN = "agent_plan"
    CHAT = "chat"


@dataclass(frozen=True)
class RouteDecision:
    """Result of routing a user request."""

    intent: Intent
    model: str
    reason: str


class ModelRouter:
    """Selects local Ollama or optional cloud/larger model based on task complexity."""

    def __init__(self, default_local: str = "qwen2.5:3b", complex_model: str | None = None):
        self.default_local = default_local
        self.complex_model = complex_model or default_local

    def select_model(self, text: str, intent: Intent) -> str:
        """Pick lightweight local model for normal chat/tools, complex model for multi-step/code."""
        if intent == Intent.AGENT_PLAN or len(text) > 400:
            return self.complex_model
        return self.default_local


class IntentRouter:
    """Classifies user input into EXIT, DIRECT_TOOL, AGENT_PLAN, or CHAT."""

    _EXIT_WORDS = {"bye", "goodbye", "exit", "quit", "close"}
    _AGENT_MARKERS = ("and then", "multi-step", "step by step", "save it in my notes")
    _TOOL_MARKERS = (
        "cpu",
        "ram",
        "battery",
        "weather",
        "mausam",
        "screenshot",
        "screen",
        "note",
        "remind",
        "reminder",
        "open ",
        "play ",
        "volume",
        "mute",
        "unmute",
        "search ",
        "google ",
        "time",
        "date",
    )

    def __init__(self, model_router: ModelRouter | None = None):
        self.model_router = model_router or ModelRouter()

    def route(self, text: str) -> RouteDecision:
        """Determine intent and target model for a user message."""
        lowered = text.lower().strip()
        words = set(lowered.split())

        if words & self._EXIT_WORDS:
            intent = Intent.EXIT
            reason = "exit keyword detected"
        elif any(marker in lowered for marker in self._AGENT_MARKERS):
            intent = Intent.AGENT_PLAN
            reason = "multi-step marker detected"
        elif any(marker in lowered for marker in self._TOOL_MARKERS):
            intent = Intent.DIRECT_TOOL
            reason = "direct tool marker detected"
        else:
            intent = Intent.CHAT
            reason = "general conversation"

        model = self.model_router.select_model(text, intent)
        return RouteDecision(intent=intent, model=model, reason=reason)
