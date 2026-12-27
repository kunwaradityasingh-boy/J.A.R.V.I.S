"""Section 7: Internet Intelligence — Live search, citations, weather, and research library."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import quote

import requests

from jarvis.tools.permissions import validate_https_url


@dataclass(frozen=True)
class SearchResult:
    """A single web search result with source citation and timestamp."""

    title: str
    url: str
    snippet: str
    source: str
    retrieved_at: str


class ResearchLibrary:
    """Stores search history and saved research reports."""

    def __init__(self):
        self.history: list[str] = []
        self.saved_reports: dict[str, str] = {}

    def record_search(self, query: str) -> None:
        if query.strip():
            self.history.append(query.strip())

    def save_report(self, topic: str, report: str) -> None:
        self.saved_reports[topic.strip()] = report


def search_duckduckgo(query: str, timeout: int = 10) -> list[SearchResult]:
    """Fetch instant answer results with source citations."""
    resp = requests.get(
        "https://api.duckduckgo.com/",
        params={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1},
        timeout=timeout,
    )
    resp.raise_for_status()
    data = resp.json()
    now = datetime.now(timezone.utc).isoformat()
    results: list[SearchResult] = []

    abstract = data.get("AbstractText") or data.get("Answer")
    abstract_url = data.get("AbstractURL") or "https://duckduckgo.com"
    if abstract:
        results.append(
            SearchResult(
                title=data.get("Heading") or query,
                url=validate_https_url(abstract_url),
                snippet=abstract.strip(),
                source=data.get("AbstractSource") or "DuckDuckGo",
                retrieved_at=now,
            )
        )
    return results


def get_weather_summary(city: str = "", timeout: int = 10) -> str:
    """Fetch live weather summary from wttr.in."""
    safe_city = quote(city.strip(), safe="")
    url = f"https://wttr.in/{safe_city}?format=%l:+%C,+%t,+Humidity+%h,+Wind+%w"
    resp = requests.get(url, timeout=timeout)
    resp.raise_for_status()
    return resp.text.strip()


def format_research_report(topic: str, results: list[SearchResult]) -> str:
    """Format multiple SearchResults into a cited markdown report."""
    lines = [f"# Research Report: {topic}", ""]
    for idx, res in enumerate(results, start=1):
        lines.append(f"{idx}. **{res.title}** ({res.source}, {res.retrieved_at[:10]})")
        lines.append(f"   - {res.snippet}")
        lines.append(f"   - Source: {res.url}")
    return "\n".join(lines)
