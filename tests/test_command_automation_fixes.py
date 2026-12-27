"""Tests for YouTube direct-play parsing, notes/todos/alarms, websites, and Web UI 401 stop."""

from __future__ import annotations

from jarvis.api.web_ui import HTML_PAGE
from jarvis.brain.router import Intent, IntentRouter
from jarvis.tools.builtins import parse_direct_command


def test_youtube_play_commands_never_stop_at_homepage():
    router = IntentRouter()
    for phrase, expected in (
        ("open YouTube, play Malang mere song", "malang mere song"),
        ("open youtube and play Apna Bana Le", "apna bana le"),
        ("Apna Bana Le song play karo", "apna bana le"),
        ("Malang bajao", "malang"),
        ("Kesariya chalao", "kesariya"),
    ):
        assert router.route(phrase).intent == Intent.DIRECT_TOOL, phrase
        parsed = parse_direct_command(phrase)
        assert parsed == ("play_youtube", {"query": expected}), f"{phrase} -> {parsed}"


def test_notes_todos_and_alarms_parse_cleanly():
    router = IntentRouter()

    assert router.route("add note buy milk").intent == Intent.DIRECT_TOOL
    assert parse_direct_command("add note buy milk") == ("add_note", {"text": "buy milk"})
    assert parse_direct_command("note mein likho finish DBMS") == ("add_note", {"text": "finish DBMS"})

    assert router.route("add to-do revise java").intent == Intent.DIRECT_TOOL
    assert parse_direct_command("add to-do revise java") == ("add_todo", {"title": "revise java"})
    assert parse_direct_command("to-do mein add karo submit assignment") == (
        "add_todo",
        {"title": "submit assignment"},
    )

    assert router.route("set alarm for 7:30 am").intent == Intent.DIRECT_TOOL
    alarm = parse_direct_command("set alarm for 7:30 am")
    assert alarm is not None and alarm[0] == "schedule_reminder" and alarm[1]["delay_seconds"] > 0

    alarm_min = parse_direct_command("alarm lagao 10 minute baad")
    assert alarm_min is not None and alarm_min[0] == "schedule_reminder" and alarm_min[1]["delay_seconds"] == 600


def test_common_websites_open_safely():
    assert parse_direct_command("open github") == ("open_url", {"url": "https://github.com"})
    assert parse_direct_command("spotify kholo") == ("open_url", {"url": "https://open.spotify.com"})
    assert parse_direct_command("chatgpt kholo") == ("open_url", {"url": "https://chatgpt.com"})


def test_web_ui_stops_polling_on_401():
    assert "authInvalid = true" in HTML_PAGE
    assert "clearInterval(pollTimer)" in HTML_PAGE
    assert "Auth expired" in HTML_PAGE
