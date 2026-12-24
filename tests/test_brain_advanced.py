"""Tests for advanced AI Brain features (personalities, fallback, planner, confidence)."""

import pytest

from jarvis.brain.llm import FallbackLLMClient
from jarvis.brain.planner import estimate_confidence, parse_structured_plan, summarize_messages
from jarvis.brain.prompts import Personality, build_system_prompt
from jarvis.core.exceptions import LLMConnectionError


class _FailingClient:
    def chat(self, model, messages):
        raise LLMConnectionError("primary down")


class _WorkingClient:
    def chat(self, model, messages):
        return f"fallback-{model}"


def test_personalities_in_system_prompt():
    dev_prompt = build_system_prompt("en", personality=Personality.DEVELOPER)
    concise_prompt = build_system_prompt("hi", personality=Personality.CONCISE)
    assert "technical precision" in dev_prompt
    assert "ultra-brief" in concise_prompt


def test_fallback_llm_client():
    client = FallbackLLMClient(primary=_FailingClient(), fallback=_WorkingClient(), fallback_model="qwen2.5:3b")
    assert client.chat("qwen2.5:14b", [{"role": "user", "content": "hi"}]) == "fallback-qwen2.5:3b"

    with pytest.raises(LLMConnectionError):
        FallbackLLMClient(primary=_FailingClient(), fallback=None).chat("m", [])


def test_planner_summarizer_and_confidence():
    raw = '[{"action": "note", "text": "buy milk", "priority": 2}, {"action": "search", "query": "python", "priority": 1}]'
    steps = parse_structured_plan(raw)
    assert len(steps) == 2
    assert steps[0].action == "search"  # sorted by priority=1 first

    summary = summarize_messages([{"role": "user", "content": "hello"}, {"role": "assistant", "content": "hi sir"}])
    assert "user: hello" in summary

    assert estimate_confidence("I am not sure about that.") < 0.5
    assert estimate_confidence("Here is the answer.", has_rag_context=True) >= 0.8
