"""J.A.R.V.I.S. Mission Control — Controlled, audited multi-step mission lifecycle.

Lifecycle:
    REQUEST -> ANALYZE -> PLAN -> RISK CHECK -> PREVIEW -> APPROVAL -> EXECUTE -> VERIFY -> RECEIPT
"""

from __future__ import annotations

import hashlib
import json
import secrets
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from jarvis.core.exceptions import PermissionDeniedError
from jarvis.memory.db import MemoryStore
from jarvis.security.auth import ApprovalManager, EmergencyStop
from jarvis.tools.permissions import RiskTier
from jarvis.tools.receipts import ActionReceipt, issue_action_receipt
from jarvis.tools.registry import ToolRegistry


class MissionState(str, Enum):
    PLANNED = "planned"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class MissionStep:
    step_id: int
    tool_name: str
    params: dict[str, Any]
    risk_tier: int
    description: str = ""
    status: str = "pending"
    output: str = ""
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "step_id": self.step_id,
            "tool_name": self.tool_name,
            "params": self.params,
            "risk_tier": self.risk_tier,
            "description": self.description,
            "status": self.status,
            "output": self.output,
            "error": self.error,
        }


@dataclass
class Mission:
    mission_id: str
    goal: str
    owner_id: str
    state: MissionState
    steps: list[MissionStep]
    max_risk_tier: int
    requires_approval: bool
    created_at: str
    approval_id: str = ""
    receipt_hash: str = ""
    evidence: list[dict[str, Any]] = field(default_factory=list)
    summary: str = ""

    def canonical_payload(self) -> dict[str, Any]:
        return {
            "mission_id": self.mission_id,
            "steps": [{"tool_name": s.tool_name, "params": s.params} for s in self.steps],
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "mission_id": self.mission_id,
            "goal": self.goal,
            "owner_id": self.owner_id,
            "state": self.state.value,
            "max_risk_tier": self.max_risk_tier,
            "requires_approval": self.requires_approval,
            "created_at": self.created_at,
            "approval_id": bool(self.approval_id),
            "receipt_hash": self.receipt_hash,
            "summary": self.summary,
            "steps": [s.to_dict() for s in self.steps],
            "evidence": list(self.evidence),
        }


class MissionControl:
    """Manages safe, owner-approved, auditable multi-step missions."""

    _NEVER_AUTO_TOOLS = frozenset({"run_terminal"})

    def __init__(
        self,
        registry: ToolRegistry,
        *,
        memory: MemoryStore | None = None,
        approvals: ApprovalManager | None = None,
        emergency_stop: EmergencyStop | None = None,
    ):
        self.registry = registry
        self.memory = memory
        self.approvals = approvals or ApprovalManager(ttl_sec=300.0)
        self.emergency_stop = emergency_stop or EmergencyStop()
        self._lock = threading.Lock()
        self._missions: dict[str, Mission] = {}

    def plan(
        self,
        goal: str,
        raw_steps: list[dict[str, Any]],
        *,
        owner_id: str = "owner",
    ) -> Mission:
        """Validate steps against ToolRegistry and compute risk classification."""
        if not goal.strip():
            raise ValueError("Mission goal cannot be empty.")
        if not raw_steps:
            raise ValueError("Mission must include at least one step.")

        steps: list[MissionStep] = []
        max_tier = 0
        for idx, item in enumerate(raw_steps, start=1):
            tool_name = str(item.get("tool_name") or "").strip()
            if not tool_name:
                raise ValueError(f"Step {idx} is missing tool_name.")
            tool = self.registry._tools.get(tool_name)
            if tool is None:
                raise ValueError(f"Unknown or unregistered tool: '{tool_name}'.")
            params = dict(item.get("params") or {})
            tier = int(tool.tier)
            if tool_name in self._NEVER_AUTO_TOOLS:
                tier = max(tier, int(RiskTier.DESTRUCTIVE))
            max_tier = max(max_tier, tier)
            steps.append(
                MissionStep(
                    step_id=idx,
                    tool_name=tool_name,
                    params=params,
                    risk_tier=tier,
                    description=str(item.get("description") or tool.description or tool_name),
                )
            )

        requires_approval = max_tier >= int(RiskTier.CONTROLLED_SYSTEM)
        mission_id = "msn_" + secrets.token_hex(6)
        mission = Mission(
            mission_id=mission_id,
            goal=goal.strip(),
            owner_id=owner_id,
            state=MissionState.AWAITING_APPROVAL if requires_approval else MissionState.PLANNED,
            steps=steps,
            max_risk_tier=max_tier,
            requires_approval=requires_approval,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        with self._lock:
            self._missions[mission_id] = mission
        return mission

    def get(self, mission_id: str, *, owner_id: str = "owner") -> Mission:
        with self._lock:
            mission = self._missions.get(mission_id)
        if mission is None or mission.owner_id != owner_id:
            raise KeyError(f"Mission '{mission_id}' not found.")
        return mission

    def list_missions(self, *, owner_id: str = "owner") -> list[Mission]:
        with self._lock:
            return [m for m in self._missions.values() if m.owner_id == owner_id]

    def preview(self, mission_id: str, *, owner_id: str = "owner") -> dict[str, Any]:
        mission = self.get(mission_id, owner_id=owner_id)
        return mission.to_dict()

    def approve(self, mission_id: str, *, owner_id: str = "owner") -> str:
        """Issue a single-use approval ticket bound to this exact mission plan."""
        mission = self.get(mission_id, owner_id=owner_id)
        if mission.state in (MissionState.CANCELLED, MissionState.COMPLETED):
            raise ValueError(f"Cannot approve mission in state '{mission.state.value}'.")
        approval_id = self.approvals.issue(
            "mission_execute",
            mission.canonical_payload(),
            owner_id=owner_id,
        )
        mission.approval_id = approval_id
        mission.state = MissionState.APPROVED
        return approval_id

    def cancel(self, mission_id: str, *, owner_id: str = "owner") -> Mission:
        mission = self.get(mission_id, owner_id=owner_id)
        if mission.state == MissionState.COMPLETED:
            raise ValueError("Cannot cancel an already completed mission.")
        mission.state = MissionState.CANCELLED
        mission.approval_id = ""
        for step in mission.steps:
            if step.status == "pending":
                step.status = "cancelled"
        mission.summary = "Mission cancelled by owner."
        return mission

    def execute(
        self,
        mission_id: str,
        *,
        owner_id: str = "owner",
        approval_id: str = "",
        device_id: str = "pc-local",
    ) -> tuple[Mission, ActionReceipt | None]:
        """Execute a mission with EmergencyStop checks, bound approval, and ActionReceipt."""
        mission = self.get(mission_id, owner_id=owner_id)
        if mission.state == MissionState.COMPLETED:
            # Idempotent return without re-running steps.
            return mission, None
        if mission.state == MissionState.CANCELLED:
            raise PermissionDeniedError("Mission was cancelled.")
        if self.emergency_stop.triggered:
            mission.state = MissionState.CANCELLED
            mission.summary = f"Blocked by Emergency Stop ({self.emergency_stop.reason})."
            raise PermissionDeniedError(mission.summary)

        confirmed = False
        if mission.requires_approval:
            token = approval_id or mission.approval_id
            if not token or not self.approvals.consume(
                token,
                "mission_execute",
                mission.canonical_payload(),
                owner_id=owner_id,
            ):
                raise PermissionDeniedError(
                    "Mission contains sensitive steps and requires valid owner approval."
                )
            mission.approval_id = ""
            confirmed = True

        mission.state = MissionState.RUNNING
        evidence: list[dict[str, Any]] = []
        failed = False

        for step in mission.steps:
            if self.emergency_stop.triggered:
                step.status = "cancelled"
                step.error = "Emergency Stop triggered."
                failed = True
                break
            try:
                out = self.registry.execute(
                    step.tool_name,
                    device_id=device_id,
                    confirmed=confirmed or step.risk_tier < int(RiskTier.CONTROLLED_SYSTEM),
                    **step.params,
                )
                step.status = "completed"
                step.output = str(out)
                evidence.append(
                    {
                        "step_id": step.step_id,
                        "tool_name": step.tool_name,
                        "status": "completed",
                        "output_sha256": hashlib.sha256(step.output.encode("utf-8")).hexdigest()[:16],
                    }
                )
            except Exception as exc:
                step.status = "failed"
                step.error = str(exc)
                evidence.append(
                    {
                        "step_id": step.step_id,
                        "tool_name": step.tool_name,
                        "status": "failed",
                        "error": str(exc),
                    }
                )
                failed = True
                break

        mission.evidence = evidence
        mission.state = MissionState.FAILED if failed else MissionState.COMPLETED
        digest = hashlib.sha256(
            json.dumps(mission.to_dict(), sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        mission.receipt_hash = digest
        mission.summary = (
            f"Mission {mission.state.value}: "
            f"{sum(1 for s in mission.steps if s.status == 'completed')}/{len(mission.steps)} steps completed."
        )

        receipt = issue_action_receipt(
            tool_name=f"mission:{mission.mission_id}",
            tier=RiskTier(mission.max_risk_tier),
            target=mission.goal,
            dry_run=False,
            memory=self.memory,
            device_id=device_id,
        )
        return mission, receipt
