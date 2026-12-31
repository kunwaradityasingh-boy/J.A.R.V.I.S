"""Local-first calendar schedule parser (.ics + SQLite events) for J.A.R.V.I.S."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path


@dataclass(frozen=True)
class CalendarEvent:
    title: str
    event_date: str  # YYYY-MM-DD
    start_time: str = ""  # HH:MM or ""
    source: str = "local"

    def format_line(self) -> str:
        when = f" at {self.start_time}" if self.start_time else ""
        return f"{self.title}{when} [{self.source}]"


def _parse_ics_dt(raw: str) -> tuple[str, str]:
    val = raw.strip().rstrip("Z")
    m = re.match(r"^(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2}))?", val)
    if not m:
        return "", ""
    d_str = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    t_str = f"{m.group(4)}:{m.group(5)}" if m.group(4) else ""
    return d_str, t_str


def parse_ics_events(path: Path | str) -> list[CalendarEvent]:
    """Parse VEVENT entries from a standard Google/Outlook .ics calendar file."""
    target = Path(path)
    if not target.exists():
        return []
    text = target.read_text(encoding="utf-8", errors="ignore")
    events: list[CalendarEvent] = []
    for block in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", text, flags=re.S | re.I):
        summary_m = re.search(r"^SUMMARY(?:;[^:]*)?:(.+)$", block, flags=re.M | re.I)
        dtstart_m = re.search(r"^DTSTART(?:;[^:]*)?:(.+)$", block, flags=re.M | re.I)
        if not summary_m or not dtstart_m:
            continue
        ev_date, ev_time = _parse_ics_dt(dtstart_m.group(1))
        if ev_date:
            events.append(
                CalendarEvent(
                    title=summary_m.group(1).strip(),
                    event_date=ev_date,
                    start_time=ev_time,
                    source=target.name,
                )
            )
    return sorted(events, key=lambda e: (e.event_date, e.start_time))


def get_events_for_day(
    docs_dir: Path | str,
    target_day: date | None = None,
) -> list[CalendarEvent]:
    """Load all events matching target_day from any .ics files inside docs_dir."""
    day_str = (target_day or date.today()).isoformat()
    folder = Path(docs_dir)
    if not folder.exists():
        return []
    matches: list[CalendarEvent] = []
    for ics_file in sorted(folder.glob("*.ics")):
        for ev in parse_ics_events(ics_file):
            if ev.event_date == day_str:
                matches.append(ev)
    return sorted(matches, key=lambda e: e.start_time)


def format_schedule_summary(docs_dir: Path | str, *, tomorrow: bool = False) -> str:
    """Return a friendly schedule summary for today or tomorrow."""
    target = date.today() + (timedelta(days=1) if tomorrow else timedelta(days=0))
    label = "tomorrow" if tomorrow else "today"
    events = get_events_for_day(docs_dir, target_day=target)
    if not events:
        return (
            f"You have no calendar events for {label} ({target.isoformat()}), Aditya Sir. "
            "Drop a Google/Outlook .ics file in JARVIS_DATA_DIR/docs to sync your schedule."
        )
    lines = "; ".join(ev.format_line() for ev in events)
    return f"Your schedule for {label} ({target.isoformat()}), Aditya Sir: {lines}."
