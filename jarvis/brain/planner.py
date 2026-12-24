"""Multi-step task planning, prioritization, summarization, and confidence helpers."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class TaskStep:
    """A single structured step in a multi-step plan."""

    action: str
    params: dict[str, Any]
    priority: int = 1


def parse_structured_plan(raw_output: str, max_steps: int = 5) -> list[TaskStep]:
    """Parse JSON array output from an LLM into prioritized TaskSteps."""
    match = re.search(r"\[.*\]", raw_output, re.S)
    if not match:
        return []
    try:
        items = json.loads(match.group(0))
    except json.JSONDecodeError:
        return []
    steps: list[TaskStep] = []
    for item in items[:max_steps]:
        if isinstance(item, dict) and "action" in item:
            action = str(item["action"])
            priority = int(item.get("priority", 1))
            params = {k: v for k, v in item.items() if k not in ("action", "priority")}
            steps.append(TaskStep(action=action, params=params, priority=priority))
    steps.sort(key=lambda s: s.priority)
    return steps


def summarize_messages(messages: list[dict[str, str]], max_items: int = 5) -> str:
    """Create a compact extractive summary of recent conversation turns."""
    if not messages:
        return ""
    recent = messages[-max_items:]
    return " | ".join(f"{m['role']}: {m['content'][:80]}" for m in recent)


def estimate_confidence(reply: str, has_rag_context: bool = False) -> float:
    """Estimate response confidence (0.0 - 1.0) based on hedging and grounding."""
    lowered = reply.lower()
    if any(w in lowered for w in ("not sure", "unsure", "cannot verify", "offline", "don't know")):
        return 0.35
    return 0.85 if has_rag_context else 0.7
