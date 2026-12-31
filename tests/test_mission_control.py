"""Tests for Step 1: Mission Control lifecycle, approvals, EmergencyStop, and API."""

import pytest
from fastapi.testclient import TestClient

from jarvis.api import gateway
from jarvis.core.exceptions import PermissionDeniedError
from jarvis.core.mission_control import MissionControl, MissionState
from jarvis.memory.db import MemoryStore
from jarvis.security.auth import EmergencyStop
from jarvis.tools.permissions import RiskTier
from jarvis.tools.registry import ToolRegistry


def _make_mc(tmp_path):
    mem = MemoryStore(tmp_path / "mc.db")
    es = EmergencyStop()
    reg = ToolRegistry(memory=mem, emergency_stop=es)
    reg.register("read_info", RiskTier.READ_ONLY, lambda: "ok-info", "Read info")
    reg.register("modify_cfg", RiskTier.CONTROLLED_SYSTEM, lambda key="a": f"set:{key}", "Modify config")
    mc = MissionControl(reg, memory=mem, emergency_stop=es)
    return mc, es, mem


def test_mission_readonly_executes_and_is_idempotent(tmp_path):
    mc, _, mem = _make_mc(tmp_path)
    m = mc.plan("Check info", [{"tool_name": "read_info"}], owner_id="owner")
    assert m.state == MissionState.PLANNED
    assert m.requires_approval is False

    done, receipt = mc.execute(m.mission_id, owner_id="owner")
    assert done.state == MissionState.COMPLETED
    assert receipt is not None
    assert done.steps[0].output == "ok-info"

    # Idempotent retry does not emit a duplicate receipt
    again, receipt2 = mc.execute(m.mission_id, owner_id="owner")
    assert again.state == MissionState.COMPLETED
    assert receipt2 is None
    valid, _ = mem.verify_audit_chain()
    assert valid is True


def test_mission_sensitive_requires_bound_approval_and_respects_owner(tmp_path):
    mc, _, _ = _make_mc(tmp_path)
    m = mc.plan("Change config", [{"tool_name": "modify_cfg", "params": {"key": "x"}}], owner_id="owner")
    assert m.state == MissionState.AWAITING_APPROVAL
    assert m.requires_approval is True

    with pytest.raises(PermissionDeniedError):
        mc.execute(m.mission_id, owner_id="owner")

    # Guest cannot view or approve owner's mission
    with pytest.raises(KeyError):
        mc.get(m.mission_id, owner_id="guest")

    aid = mc.approve(m.mission_id, owner_id="owner")
    done, _ = mc.execute(m.mission_id, owner_id="owner", approval_id=aid)
    assert done.state == MissionState.COMPLETED
    assert done.steps[0].output == "set:x"


def test_mission_blocked_by_emergency_stop_and_cancel(tmp_path):
    mc, es, _ = _make_mc(tmp_path)
    m = mc.plan("Blocked mission", [{"tool_name": "read_info"}], owner_id="owner")
    es.trigger("test_stop", by="owner")
    with pytest.raises(PermissionDeniedError):
        mc.execute(m.mission_id, owner_id="owner")
    assert m.state == MissionState.CANCELLED

    es.reset()
    m2 = mc.plan("Cancel me", [{"tool_name": "read_info"}], owner_id="owner")
    mc.cancel(m2.mission_id, owner_id="owner")
    assert m2.state == MissionState.CANCELLED


def test_mission_api_endpoints_owner_only(monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "owner-tok")
    monkeypatch.setenv("JARVIS_MULTI_USER_TOKENS", "guest:guest-tok")
    client = TestClient(gateway.app)

    # Guest forbidden
    r_guest = client.post(
        "/api/v1/missions",
        json={"goal": "Check time", "steps": [{"tool_name": "get_time"}]},
        headers={"Authorization": "Bearer guest-tok"},
    )
    assert r_guest.status_code == 403

    # Owner plan + execute
    r_plan = client.post(
        "/api/v1/missions",
        json={"goal": "Check time", "steps": [{"tool_name": "get_time"}]},
        headers={"Authorization": "Bearer owner-tok"},
    )
    assert r_plan.status_code == 200
    mid = r_plan.json()["mission_id"]

    r_exec = client.post(
        f"/api/v1/missions/{mid}/execute",
        json={},
        headers={"Authorization": "Bearer owner-tok"},
    )
    assert r_exec.status_code == 200
    assert r_exec.json()["mission"]["state"] == "completed"
