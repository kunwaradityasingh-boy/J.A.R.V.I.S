"""Tests for Option 1 (PySide6 HUD), Option 3 (ICS Calendar), and Option 4 (Android companion)."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from apps.desktop.main import DesktopTheme, OrbState, get_real_metrics_snapshot, load_qss_theme
from jarvis.brain.router import Intent, IntentRouter
from jarvis.tools.builtins import parse_direct_command
from jarvis.tools.calendar import format_schedule_summary, parse_ics_events


def test_desktop_hud_theme_qss_and_real_metrics():
    theme = DesktopTheme()
    assert theme.background == "#0B1020"
    assert theme.accent == "#5EEAD4"
    assert theme.second == "#818CF8"
    assert OrbState.THINKING.value == "THINKING"

    qss = load_qss_theme()
    assert "#0B1020" in qss and "#5EEAD4" in qss and "#818CF8" in qss

    metrics = get_real_metrics_snapshot()
    assert "cpu_percent" in metrics and "ram_percent" in metrics


def test_ics_calendar_parsing_and_routing(tmp_path: Path):
    today = date.today()
    tomorrow = today + timedelta(days=1)
    ics = tmp_path / "my_cal.ics"
    ics.write_text(
        "BEGIN:VCALENDAR\n"
        "BEGIN:VEVENT\n"
        f"DTSTART:{today.strftime('%Y%m%d')}T093000\n"
        "SUMMARY:DBMS Viva\n"
        "END:VEVENT\n"
        "BEGIN:VEVENT\n"
        f"DTSTART:{tomorrow.strftime('%Y%m%d')}T140000\n"
        "SUMMARY:Project Review\n"
        "END:VEVENT\n"
        "END:VCALENDAR\n",
        encoding="utf-8",
    )

    events = parse_ics_events(ics)
    assert len(events) == 2
    assert events[0].title == "DBMS Viva"
    assert events[0].start_time == "09:30"

    today_msg = format_schedule_summary(tmp_path, tomorrow=False)
    assert "DBMS Viva" in today_msg and "Project Review" not in today_msg

    tom_msg = format_schedule_summary(tmp_path, tomorrow=True)
    assert "Project Review" in tom_msg

    router = IntentRouter()
    assert router.route("aaj ka schedule kya hai").intent == Intent.DIRECT_TOOL
    assert parse_direct_command("aaj ka schedule kya hai") == ("get_schedule", {"tomorrow": False})
    assert parse_direct_command("kal ki meeting batao") == ("get_schedule", {"tomorrow": True})


def test_android_companion_security_defaults():
    root = Path(__file__).resolve().parents[1] / "apps" / "android"
    manifest = (root / "app" / "src" / "main" / "AndroidManifest.xml").read_text(encoding="utf-8")
    assert 'android:allowBackup="false"' in manifest
    assert 'android:usesCleartextTraffic="false"' in manifest

    client = (
        root / "app" / "src" / "main" / "java" / "com" / "jarvis" / "companion" / "JarvisApiClient.kt"
    ).read_text(encoding="utf-8")
    assert "https://" in client and "Authorization" in client
