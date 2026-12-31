"""Model Context Protocol (MCP) adapter routing external tools through PermissionGuard."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from jarvis.tools.permissions import PermissionGuard, RiskTier


@dataclass(frozen=True)
class MCPToolDescriptor:
    server: str
    name: str
    description: str
    risk_tier: RiskTier = RiskTier.CONTROLLED_SYSTEM
    input_schema: dict[str, Any] = field(default_factory=dict)


class MCPToolAdapter:
    """Bridges MCP tool providers into J.A.R.V.I.S. RiskTier permission enforcement."""

    def __init__(self, guard: PermissionGuard | None = None):
        self.guard = guard or PermissionGuard()
        self._tools: dict[str, tuple[MCPToolDescriptor, Callable[..., Any]]] = {}

    def register_mcp_tool(
        self,
        descriptor: MCPToolDescriptor,
        handler: Callable[..., Any],
    ) -> str:
        fq_name = f"{descriptor.server}.{descriptor.name}"
        self._tools[fq_name] = (descriptor, handler)
        return fq_name

    def list_tools(self) -> list[MCPToolDescriptor]:
        return [desc for desc, _ in self._tools.values()]

    def invoke(self, fq_name: str, *, confirmed: bool = False, **kwargs: Any) -> Any:
        if fq_name not in self._tools:
            raise KeyError(f"MCP tool not registered: {fq_name!r}")
        desc, handler = self._tools[fq_name]
        self.guard.check(fq_name, desc.risk_tier, confirmed=confirmed)
        return handler(**kwargs)
