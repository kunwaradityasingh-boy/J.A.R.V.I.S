"""Intent and LLM Model routing for J.A.R.V.I.S. 2.0."""

from __future__ import annotations

import re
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
    """Selects fast local model for chat/simple intents, larger model for complex planning/Hinglish."""

    def __init__(self, default_local: str | None = None, complex_model: str | None = None):
        import os

        self.default_local = default_local or os.environ.get("JARVIS_OLLAMA_MODEL", "qwen2.5:3b")
        self.complex_model = complex_model or os.environ.get("JARVIS_COMPLEX_MODEL", "") or self.default_local

    def select_model(self, text: str, intent: Intent) -> str:
        """Route multi-step plans, long inputs, or complex Hindi/Hinglish queries to complex_model."""
        has_devanagari = any("\u0900" <= ch <= "\u097f" for ch in text)
        if intent == Intent.AGENT_PLAN or len(text) > 300 or (has_devanagari and len(text) > 80):
            return self.complex_model
        return self.default_local

    def resolve_available_model(self, target: str, available_models: set[str] | list[str]) -> str:
        """Automatically fall back to default_local if the larger model is not pulled."""
        avail = {m.strip() for m in available_models if m.strip()}
        if target in avail or not avail:
            return target
        return self.default_local


class IntentRouter:
    """Classifies user input into EXIT, DIRECT_TOOL, AGENT_PLAN, or CHAT."""

    _EXIT_RE = re.compile(
        r"^(?:(?:ok|okay|hey|jarvis)\s+)*"
        r"(?:bye|goodbye|exit|quit|close)"
        r"(?:\s+(?:jarvis|sir|please))*$",
        re.IGNORECASE,
    )
    _AGENT_RE = re.compile(
        r"\b(and then|multi-step|step by step|save it in my notes)\b",
        re.IGNORECASE,
    )
    _EXPLAIN_RE = re.compile(
        r"\b(kaise kaam|how does|how do|how to|why does|explain|what is a|kya hota hai|kya hoti hai|kya hai)\b",
        re.IGNORECASE,
    )
    _NON_MEDIA_PLAY_RE = re.compile(
        r"\bplay\s+(?:a\s+role|a\s+part)\b",
        re.IGNORECASE,
    )
    _TOOL_RE = re.compile(
        r"\b("
        r"cpu|ram|battery|system health|system status|"
        r"weather|mausam|"
        r"take a screenshot|screenshot|what(?:'s| is) on my screen|error on my screen|screen ka error|screen error|"
        r"find file|search file|file find|whatsapp draft|draft whatsapp|"
        r"save note|note save|add note|write note|note mein|note me|notes? likho|remember that|my notes|read notes|show notes|"
        r"good morning|suprabhat|daily briefing|schedule|meeting|meetings|calendar|"
        r"list reminders|my reminders|show reminders|reminder list|cancel reminder|"
        r"add to[- ]?do|to[- ]?do add|to[- ]?do mein|to[- ]?do me|add task|task add|list todos|my todos|show todos|todo list|cancel todo|my tasks|show tasks|list tasks|"
        r"learn routine|"
        r"remind|reminder|alarm|yaad|"
        r"open|kholo|play|bajao|chalao|volume|mute|unmute|next track|next song|previous track|previous song|"
        r"pause music|play music|pause media|resume media|"
        r"call lagao|phone lagao|call karo|dial|"
        r"send (?:a )?message|message bhejo|post on linkedin|post on linkdin|linkedin par post|"
        r"search|google|whatsapp|linkedin|linkdin|"
        r"what(?:'s| is)?\s+(?:the\s+)?time|current time|tell me the time|time kya|time batao|"
        r"today'?s? date|what(?:'s| is)?\s+(?:the\s+)?date|date kya|aaj ki date|"
        r"who is your owner|who owns you|who own you|who is the owner|"
        r"who created you|who made you|who built you|"
        r"malik kaun|maalik kaun|malik kon|maalik kon|tumh?aa?ra malik|kisne banaya"
        r")\b",
        re.IGNORECASE,
    )

    def __init__(self, model_router: ModelRouter | None = None):
        self.model_router = model_router or ModelRouter()

    def route(self, text: str) -> RouteDecision:
        """Determine intent and target model for a user message."""
        from jarvis.tools.builtins import normalize_devanagari_command

        lowered = normalize_devanagari_command(text).lower().strip()
        cleaned = re.sub(r"[^\w\s]", "", lowered).strip()

        if self._EXIT_RE.match(cleaned):
            intent = Intent.EXIT
            reason = "exact exit command detected"
        elif self._AGENT_RE.search(lowered):
            intent = Intent.AGENT_PLAN
            reason = "multi-step marker detected"
        elif re.search(r"\b(aaj ka schedule|kal ka schedule|kal ki meeting|today'?s? schedule|tomorrow'?s? schedule|my schedule|my meetings?)\b", lowered):
            intent = Intent.DIRECT_TOOL
            reason = "calendar schedule query detected"
        elif self._EXPLAIN_RE.search(lowered) or self._NON_MEDIA_PLAY_RE.search(lowered):
            intent = Intent.CHAT
            reason = "conversational/explanatory query"
        elif self._TOOL_RE.search(lowered):
            intent = Intent.DIRECT_TOOL
            reason = "direct tool marker detected"
        else:
            intent = Intent.CHAT
            reason = "general conversation"

        model = self.model_router.select_model(text, intent)
        return RouteDecision(intent=intent, model=model, reason=reason)
