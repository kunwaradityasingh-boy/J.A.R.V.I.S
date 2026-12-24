"""Tests for Section 7 (Internet Intelligence) and Section 8 (Multi-Agent System)."""

import pytest

from jarvis.agents import AgentCoordinator, AgentRole
from jarvis.core.exceptions import PermissionDeniedError
from jarvis.tools.permissions import RiskTier
from jarvis.tools.web import ResearchLibrary, SearchResult, format_research_report


def test_research_library_and_report_citations():
    lib = ResearchLibrary()
    lib.record_search("FastAPI WebSockets")
    assert lib.history == ["FastAPI WebSockets"]

    results = [
        SearchResult(
            title="FastAPI Docs",
            url="https://fastapi.tiangolo.com",
            snippet="Modern Python web framework.",
            source="Official Docs",
            retrieved_at="2026-12-24T12:00:00+00:00",
        )
    ]
    report = format_research_report("FastAPI", results)
    lib.save_report("FastAPI", report)
    assert "https://fastapi.tiangolo.com" in lib.saved_reports["FastAPI"]
    assert "2026-12-24" in report


def test_multi_agent_coordinator_and_permissions():
    coord = AgentCoordinator()
    coord.register_agent(AgentRole.RESEARCH, lambda t: f"researched:{t}")
    coord.register_agent(AgentRole.DEVOPS, lambda t: f"deployed:{t}")

    res = coord.dispatch(AgentRole.MAIN_ORCHESTRATOR, AgentRole.RESEARCH, "AI OS")
    assert res == "researched:AI OS"
    assert len(coord.comm_log) == 1

    with pytest.raises(PermissionDeniedError):
        coord.dispatch(
            AgentRole.MAIN_ORCHESTRATOR,
            AgentRole.DEVOPS,
            "deploy prod",
            tier=RiskTier.DESTRUCTIVE,
            confirmed=False,
        )

    assert (
        coord.dispatch(
            AgentRole.MAIN_ORCHESTRATOR,
            AgentRole.DEVOPS,
            "deploy prod",
            tier=RiskTier.DESTRUCTIVE,
            confirmed=True,
        )
        == "deployed:deploy prod"
    )
