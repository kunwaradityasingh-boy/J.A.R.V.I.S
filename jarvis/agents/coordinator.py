"""Section 8: Multi-Agent AI System — Specialist roles & logged coordinator."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable

from jarvis.tools.permissions import PermissionGuard, RiskTier


class AgentRole(str, Enum):
    MAIN_ORCHESTRATOR = "main_orchestrator"
    RESEARCH = "research"
    CODING = "coding"
    CODE_REVIEW = "code_review"
    DEBUGGING = "debugging"
    DEVOPS = "devops"
    SECURITY = "security"
    COMPUTER_CONTROL = "computer_control"
    VISION = "vision"
    PRODUCTIVITY = "productivity"
    DOCUMENT = "document"
    DATA_ANALYSIS = "data_analysis"
    GITHUB = "github"
    CLOUD_INFRASTRUCTURE = "cloud_infrastructure"
    LEARNING_STUDY = "learning_study"


@dataclass(frozen=True)
class AgentMessage:
    sender: AgentRole
    recipient: AgentRole
    task: str
    risk_tier: RiskTier
    ts: str


class AgentCoordinator:
    """Coordinates specialist agents with central permission checks and comm logging."""

    def __init__(self, guard: PermissionGuard | None = None):
        self.guard = guard or PermissionGuard()
        self._agents: dict[AgentRole, Callable[[str], Any]] = {}
        self.comm_log: list[AgentMessage] = []

    def register_agent(self, role: AgentRole, handler: Callable[[str], Any]) -> None:
        self._agents[role] = handler

    def dispatch(
        self,
        sender: AgentRole,
        recipient: AgentRole,
        task: str,
        *,
        tier: RiskTier = RiskTier.READ_ONLY,
        confirmed: bool = False,
    ) -> Any:
        if recipient not in self._agents:
            raise KeyError(f"Agent role not registered: {recipient.value}")
        self.guard.check(f"agent:{recipient.value}", tier, confirmed=confirmed)
        self.comm_log.append(
            AgentMessage(
                sender=sender,
                recipient=recipient,
                task=task,
                risk_tier=tier,
                ts=datetime.now(timezone.utc).isoformat(),
            )
        )
        return self._agents[recipient](task)
