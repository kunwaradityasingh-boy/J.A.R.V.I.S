"""Tests for Section 7 (Internet Intelligence) and Section 8 (Multi-Agent System)."""

from unittest.mock import MagicMock, patch

import pytest

from jarvis.agents import AgentCoordinator, AgentRole
from jarvis.core.exceptions import PermissionDeniedError
from jarvis.core.orchestrator import _WEB_LOOKUP_RE
from jarvis.tools.permissions import RiskTier
from jarvis.tools.web import ResearchLibrary, SearchResult, _clean_search_query, format_research_report, search_duckduckgo


def test_clean_search_query_and_web_lookup_trigger():
    assert _clean_search_query("Tell me the current GDP of India.") == "GDP of India"
    assert _clean_search_query("Hey Jarvis, please who is the PM of India right now?") == "PM of India"
    assert _WEB_LOOKUP_RE.search("Tell me the current GDP of India.")
    assert _WEB_LOOKUP_RE.search("aaj ka gold rate kitna hai")
    assert _WEB_LOOKUP_RE.search("latest news India")


def test_search_duckduckgo_wikipedia_fallback_and_dedup():
    ddg_resp = MagicMock()
    ddg_resp.raise_for_status.return_value = None
    ddg_resp.json.return_value = {
        "AbstractText": "India is the world's sixth-largest economy by nominal GDP.",
        "AbstractURL": "https://en.wikipedia.org/wiki/Economy_of_India",
        "AbstractSource": "Wikipedia",
        "Heading": "Economy of India",
    }
    wiki_resp = MagicMock()
    wiki_resp.ok = True
    wiki_resp.json.return_value = {
        "query": {
            "search": [
                {
                    "title": "Economy of India",
                    "snippet": "<span>Duplicate</span> India&#039;s GDP",
                },
                {
                    "title": "GDP of India",
                    "snippet": "India&#039;s &quot;nominal&quot; GDP overview.",
                },
            ]
        }
    }
    with patch("jarvis.tools.web.requests.get", side_effect=[ddg_resp, wiki_resp]):
        results = search_duckduckgo("Tell me the current GDP of India.", max_results=3)

    assert len(results) == 2
    assert results[0].title == "Economy of India"
    assert results[1].title == "GDP of India"
    assert results[1].snippet == 'India\'s "nominal" GDP overview.'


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
