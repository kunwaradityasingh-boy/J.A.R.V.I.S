"""Centralized Tool Registry with mandatory PermissionGuard & audit logging."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from jarvis.memory.db import MemoryStore
from jarvis.tools.permissions import PermissionGuard, RiskTier


@dataclass(frozen=True)
class RegisteredTool:
    """Metadata and handler for a registered tool."""

    name: str
    tier: RiskTier
    handler: Callable[..., Any]
    description: str = ""


class ToolRegistry:
    """Centralized registry enforcing PermissionGuard and audit logging on every call."""

    def __init__(self, guard: PermissionGuard | None = None, memory: MemoryStore | None = None):
        self.guard = guard or PermissionGuard()
        self.memory = memory
        self._tools: dict[str, RegisteredTool] = {}

    def register(
        self, name: str, tier: RiskTier, handler: Callable[..., Any], description: str = ""
    ) -> None:
        self._tools[name] = RegisteredTool(name=name, tier=tier, handler=handler, description=description)

    def execute(
        self,
        name: str,
        *,
        device_id: str = "pc-local",
        confirmed: bool = False,
        **kwargs: Any,
    ) -> Any:
        if name not in self._tools:
            raise KeyError(f"Unknown tool: {name!r}")
        tool = self._tools[name]
        try:
            self.guard.check(name, tool.tier, confirmed=confirmed)
            result = tool.handler(**kwargs)
            if self.memory:
                self.memory.log_tool_execution(device_id, name, int(tool.tier), kwargs, confirmed, "ok")
            return result
        except Exception as exc:
            if self.memory:
                self.memory.log_tool_execution(
                    device_id, name, int(tool.tier), kwargs, confirmed, f"denied_or_error: {exc}"
                )
            raise
