"""Phase 6: Safe Ollama LLM tool calling (never exposes run_terminal; confirms app/URL)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from jarvis.tools.permissions import PermissionGuard, RiskTier
from jarvis.tools.registry import ToolRegistry

NEVER_EXPOSE_TO_LLM = frozenset({"run_terminal"})
NEEDS_CONFIRMATION_FROM_LLM = frozenset({"open_app", "open_url"})


@dataclass(frozen=True)
class ToolCallDecision:
    tool_name: str
    args: dict[str, Any]


def parse_llm_tool_call(raw_output: str, allowed_tools: frozenset[str]) -> ToolCallDecision | None:
    """Extract and validate a single JSON tool call from LLM output."""
    match = re.search(r"\{.*\}", raw_output, re.S)
    if not match:
        return None
    try:
        payload = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    tool_name = str(payload.get("tool", "")).strip()
    args = payload.get("args", {})
    if not tool_name or tool_name in NEVER_EXPOSE_TO_LLM or tool_name not in allowed_tools:
        return None
    if not isinstance(args, dict):
        return None
    return ToolCallDecision(tool_name=tool_name, args=args)


def execute_llm_tool_call(
    decision: ToolCallDecision,
    registry: ToolRegistry,
    *,
    device_id: str = "pc-local",
    confirmed: bool = False,
) -> str:
    """Execute a validated LLM-selected tool safely with confirmation gates."""
    if decision.tool_name in NEVER_EXPOSE_TO_LLM:
        return f"Blocked '{decision.tool_name}': terminal execution is never allowed from LLM tool calls."
    if decision.tool_name in NEEDS_CONFIRMATION_FROM_LLM and not confirmed:
        return (
            f"Confirmation required, Aditya Sir: model wants to run '{decision.tool_name}' "
            f"with {decision.args}. Please confirm before I proceed."
        )
    result = registry.execute(
        decision.tool_name,
        device_id=device_id,
        confirmed=confirmed,
        **decision.args,
    )
    return str(result)


def list_safe_llm_tools(registry: ToolRegistry) -> frozenset[str]:
    """Return tool names safe to expose to Ollama tool calling (excludes run_terminal)."""
    return frozenset(name for name in registry._tools if name not in NEVER_EXPOSE_TO_LLM)
