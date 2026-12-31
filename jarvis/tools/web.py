"""Section 7: Internet Intelligence — Live search, citations, weather, and research library."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import html
import re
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


def _clean_search_query(query: str) -> str:
    """Strip conversational filler so search & Wikipedia APIs hit the real topic."""
    q = re.sub(
        r"^(?:hey\s+jarvis[, ]*|jarvis[, ]*)?(?:please\s+)?(?:can you\s+)?(?:tell me|give me|what is|who is|where is|explain)\s+(?:the\s+)?",
        "",
        query.strip(),
        flags=re.IGNORECASE,
    )
    q = re.sub(r"\b(please|jarvis|right now|today|currently|current|latest)\b", "", q, flags=re.IGNORECASE)
    q = re.sub(r"[^\w\s-]", " ", q)
    return re.sub(r"\s+", " ", q).strip() or query.strip()


def search_duckduckgo(query: str, timeout: int = 10, max_results: int = 3) -> list[SearchResult]:
    """Fetch live facts via DuckDuckGo Instant Answer + Wikipedia Search API."""
    clean_q = _clean_search_query(query)
    now = datetime.now(timezone.utc).isoformat()
    results: list[SearchResult] = []
    try:
        resp = requests.get(
            "https://api.duckduckgo.com/",
            params={"q": clean_q, "format": "json", "no_html": 1, "skip_disambig": 1},
            timeout=timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        abstract = data.get("AbstractText") or data.get("Answer")
        abstract_url = data.get("AbstractURL") or "https://duckduckgo.com"
        if abstract:
            results.append(
                SearchResult(
                    title=data.get("Heading") or clean_q,
                    url=validate_https_url(abstract_url),
                    snippet=abstract.strip(),
                    source=data.get("AbstractSource") or "DuckDuckGo",
                    retrieved_at=now,
                )
            )
    except Exception:
        pass

    if len(results) < max_results:
        try:
            sr = requests.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "list": "search",
                    "srsearch": clean_q,
                    "format": "json",
                    "srlimit": max_results,
                },
                headers={"User-Agent": "JARVIS-AI-Assistant/4.0"},
                timeout=min(timeout, 6),
            )
            if sr.ok:
                seen_urls = {r.url for r in results}
                hits = (sr.json().get("query") or {}).get("search") or []
                for hit in hits:
                    title = str(hit.get("title") or "").strip()
                    snippet_html = str(hit.get("snippet") or "")
                    snippet = html.unescape(re.sub(r"<[^>]+>", "", snippet_html)).strip()
                    if not title or not snippet:
                        continue
                    page_url = validate_https_url(
                        f"https://en.wikipedia.org/wiki/{quote(title.replace(' ', '_'), safe='_')}"
                    )
                    if page_url in seen_urls:
                        continue
                    seen_urls.add(page_url)
                    results.append(
                        SearchResult(
                            title=title,
                            url=page_url,
                            snippet=snippet[:500],
                            source="Wikipedia",
                            retrieved_at=now,
                        )
                    )
                    if len(results) >= max_results:
                        break
        except Exception:
            pass
    return results[:max_results]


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
