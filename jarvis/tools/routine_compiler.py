"""Hinglish Routine Compiler: natural language -> validated, PermissionGuard-checked workflow."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any

from jarvis.core.exceptions import PermissionDeniedError
from jarvis.tools.builtins import normalize_devanagari_command, parse_direct_command
from jarvis.tools.permissions import PermissionGuard, RiskTier
from jarvis.tools.registry import ToolRegistry


@dataclass(frozen=True)
class CompiledStep:
    tool: str
    args: dict[str, Any] = field(default_factory=dict)
    risk_tier: int = 0


@dataclass(frozen=True)
class CompiledRoutine:
    name: str
    steps: list[CompiledStep]

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, ensure_ascii=False)


def compile_routine(
    name: str,
    description: str,
    *,
    guard: PermissionGuard | None = None,
    allow_destructive: bool = False,
) -> CompiledRoutine:
    """Compile English/Hindi/Hinglish routine text into a strict validated workflow."""
    active_guard = guard or PermissionGuard()
    raw_clauses = re.split(
        r"\s*(?:,|;|->|\band then\b|\bphir\b|\bfir\b|\bthen\b|\band\b|और|फिर)\s*",
        normalize_devanagari_command(description),
        flags=re.IGNORECASE,
    )
    steps: list[CompiledStep] = []
    for clause in raw_clauses:
        c = clause.strip()
        if not c:
            continue
        parsed = parse_direct_command(c)
        if not parsed:
            raise ValueError(f"Could not safely compile routine step: {c!r}")
        tool_name, args = parsed
        tier = RiskTier.READ_ONLY
        if tool_name == "run_terminal":
            if not allow_destructive:
                raise PermissionDeniedError("Terminal steps are forbidden in compiled routines without explicit approval.")
            tier = RiskTier.DESTRUCTIVE
        elif tool_name == "open_app":
            active_guard.validate_app(str(args.get("app", "")))
            tier = RiskTier.CONTROLLED_SYSTEM
        elif tool_name == "open_url":
            tier = RiskTier.CONTROLLED_SYSTEM
        elif tool_name in ("add_note", "add_todo", "schedule_reminder", "play_youtube", "media_control", "volume_control"):
            tier = RiskTier.SAFE_MUTATE
        steps.append(CompiledStep(tool=tool_name, args=args, risk_tier=int(tier)))
    if not steps:
        raise ValueError("Routine description produced zero valid steps.")
    return CompiledRoutine(name=name.strip(), steps=steps)


def execute_compiled_routine(
    routine: CompiledRoutine,
    registry: ToolRegistry,
    *,
    device_id: str = "pc-local",
    confirmed: bool = False,
) -> list[str]:
    """Execute a compiled routine deterministically through ToolRegistry."""
    outputs: list[str] = []
    for step in routine.steps:
        res = registry.execute(step.tool, device_id=device_id, confirmed=confirmed, **step.args)
        outputs.append(str(res))
    return outputs
