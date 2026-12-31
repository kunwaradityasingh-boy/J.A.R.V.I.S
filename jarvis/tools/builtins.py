"""Builtin tool registration and word-boundary command parser for J.A.R.V.I.S."""

from __future__ import annotations

import ctypes
import os
import re
import subprocess
import threading
import urllib.parse
import webbrowser
from datetime import datetime
from typing import Any, Callable

from jarvis.memory.db import MemoryStore
from jarvis.tools.permissions import RiskTier, validate_https_url
from jarvis.tools.registry import ToolRegistry
from jarvis.tools.system import get_system_metrics, launch_allowlisted_app
from jarvis.tools.live_data import get_crypto_price, get_exchange_rate, get_live_news
from jarvis.tools.web import get_weather_summary, search_duckduckgo

_DEVANAGARI_COMMAND_MAP = (
    ("क्रोम", "chrome"),
    ("नोटपैड", "notepad"),
    ("वीएस कोड", "vs code"),
    ("कोड", "code"),
    ("कैलकुलेटर", "calculator"),
    ("व्हाट्सएप", "whatsapp"),
    ("लिंक्डइन", "linkedin"),
    ("यूट्यूब", "youtube"),
    ("गूगल", "google"),
    ("खोलो", "kholo"),
    ("मौसम", "mausam"),
    ("समय", "time"),
    ("तारीख", "date"),
    ("जार्विस", "jarvis"),
    ("मालिक", "malik"),
    ("कौन", "kaun"),
    ("कॉल", "call"),
    ("लगाओ", "lagao"),
    ("मैसेज", "message"),
    ("संदेश", "message"),
    ("भेजो", "bhejo"),
    ("गुड मॉर्निंग", "good morning"),
    ("सुप्रभात", "good morning"),
    ("रिमाइंडर", "reminder"),
    ("टू-डू", "todo"),
    ("टास्क", "todo"),
    ("रद्द", "cancel"),
    ("हटाओ", "cancel"),
    ("दिखाओ", "show"),
    ("लिस्ट", "list"),
    ("शेड्यूल", "schedule"),
    ("मीटिंग", "meeting"),
    ("कल", "tomorrow"),
    ("आज", "today"),
    ("स्क्रीन", "screen"),
    ("एरर", "error"),
    ("समझाओ", "samjhao"),
    ("अनुवाद", "translate"),
    ("सारांश", "summarise"),
    ("क्विज़", "quiz"),
    ("क्विज", "quiz"),
    ("शुरू", "start"),
    ("बंद", "stop"),
    ("फाइल", "file"),
    ("ढूंढो", "find"),
    ("ड्राफ्ट", "draft"),
    ("गाना", "song"),
    ("बजाओ", "play"),
    ("चलाओ", "play"),
    ("लिखो", "write"),
    ("नोट्स", "notes"),
    ("नोट", "note"),
    ("अलार्म", "alarm"),
    ("याद", "remind"),
    ("जोड़ो", "add"),
)

_ACTIVE_WINDOW_RE = re.compile(
    r"\b(active window|current window|this window|current app|this app|which app|what app|kaun sa app|kaunsi window|konsa app)\b",
    re.IGNORECASE,
)


def normalize_devanagari_command(text: str) -> str:
    """Replace common Devanagari command words with Roman Hinglish equivalents."""
    normalized = text
    for dev, rom in _DEVANAGARI_COMMAND_MAP:
        normalized = normalized.replace(dev, rom)
    return normalized


def asks_about_active_window(text: str) -> bool:
    """Return True only when the user explicitly asks about the current window or app."""
    return bool(_ACTIVE_WINDOW_RE.search(normalize_devanagari_command(text)))


_APP_ALIASES = {
    "google chrome": "chrome",
    "chrome": "chrome",
    "vs code": "code",
    "vscode": "code",
    "code": "code",
    "notepad": "notepad",
    "calculator": "calc",
    "calc": "calc",
    "explorer": "explorer",
}

_OWNER_RE = re.compile(
    r"\b("
    r"who is your owner|who owns you|who own you|who is the owner|"
    r"who created you|who made you|who built you|"
    r"malik kaun|maalik kaun|malik kon|maalik kon|tumh?aa?ra malik|kisne banaya|"
    r"kaun hai tera malik"
    r")\b",
    re.IGNORECASE,
)


def _press_media_key(vk_code: int, repeats: int = 1) -> None:
    for _ in range(repeats):
        ctypes.windll.user32.keybd_event(vk_code, 0, 0, 0)
        ctypes.windll.user32.keybd_event(vk_code, 0, 2, 0)


def _open_url_safe(url: str) -> str:
    safe_url = validate_https_url(url)
    webbrowser.open(safe_url)
    return f"Opened {safe_url}, Aditya Sir."


def register_builtin_tools(
    registry: ToolRegistry,
    memory: MemoryStore,
    notify_fn: Callable[[str], Any] | None = None,
    routines: dict[str, list[str]] | None = None,
) -> ToolRegistry:
    """Register all standard J.A.R.V.I.S. tools with RiskTier enforcement."""
    active_routines = routines if routines is not None else {}

    def _owner_info(hinglish: bool = False) -> str:
        if hinglish:
            return (
                "Mere owner aur creator Kunwar Aditya Singh (Aditya Sir) hain. "
                "Main unhi ka personal AI assistant hoon aur bina unki permission ke koi sensitive kaam nahi karta."
            )
        return (
            "My sole owner, creator, and builder is Kunwar Aditya Singh (Aditya Sir). "
            "I am his personal AI assistant and never perform sensitive actions without his permission."
        )

    def _system_health() -> str:
        m = get_system_metrics()
        bat_str = ""
        if m["battery_percent"] is not None:
            mode = "charging" if m["power_plugged"] else "on battery"
            bat_str = f", Battery {m['battery_percent']}% ({mode})"
        return (
            f"System status, Aditya Sir: CPU is at {m['cpu_percent']}%, "
            f"RAM usage is {m['ram_percent']}%, Disk {m['disk_percent']}%{bat_str}."
        )

    def _weather(city: str = "") -> str:
        try:
            return get_weather_summary(city)
        except Exception as err:
            return f"Unable to fetch weather right now, Aditya Sir: {err}"

    def _search_web(query: str) -> str:
        results = search_duckduckgo(query)
        if results:
            return results[0].snippet
        encoded = urllib.parse.quote_plus(query)
        url = validate_https_url(f"https://www.google.com/search?q={encoded}")
        if hasattr(os, "startfile"):
            os.startfile(url)
        else:
            webbrowser.open(url)
        return f"Searching Google for {query}, Aditya Sir."

    def _get_notes(limit: int = 5) -> str:
        notes = memory.get_notes(limit=limit)
        return (
            "Your recent notes, Aditya Sir: " + "; ".join(notes)
            if notes
            else "You have no saved notes, Aditya Sir."
        )

    def _add_note(text: str) -> str:
        memory.add_note(text)
        return f"Note saved, Aditya Sir: {text}"

    def _schedule_reminder(delay_seconds: int, message: str) -> str:
        from datetime import timedelta, timezone

        due_at = (datetime.now(timezone.utc) + timedelta(seconds=delay_seconds)).isoformat()
        rem_id = memory.add_reminder(message, due_at)
        if notify_fn is not None:
            timer = threading.Timer(delay_seconds, lambda: notify_fn(f"Reminder #{rem_id}, Aditya Sir: {message}"))
            timer.daemon = True
            timer.start()
        return f"Reminder #{rem_id} saved for {delay_seconds} seconds, Aditya Sir."

    def _list_reminders() -> str:
        items = memory.list_reminders()
        if not items:
            return "You have no pending reminders, Aditya Sir."
        lines = [f"#{r['id']}: {r['message']} (due {r['due_at'][:16]})" for r in items]
        return "Pending reminders, Aditya Sir: " + "; ".join(lines)

    def _cancel_reminder(reminder_id: int) -> str:
        if memory.cancel_reminder(reminder_id):
            return f"Reminder #{reminder_id} cancelled, Aditya Sir."
        return f"Reminder #{reminder_id} was not found or already cancelled, Aditya Sir."

    def _add_todo(title: str) -> str:
        todo_id = memory.add_todo(title)
        return f"To-do #{todo_id} added, Aditya Sir: {title}"

    def _list_todos() -> str:
        items = memory.list_todos()
        if not items:
            return "You have no pending to-dos, Aditya Sir."
        lines = [f"#{t['id']}: {t['title']}" for t in items]
        return "Pending to-dos, Aditya Sir: " + "; ".join(lines)

    def _cancel_todo(todo_id: int) -> str:
        if memory.cancel_todo(todo_id):
            return f"To-do #{todo_id} cancelled, Aditya Sir."
        return f"To-do #{todo_id} was not found or already cancelled, Aditya Sir."

    def _daily_briefing() -> str:
        now = datetime.now()
        time_str = now.strftime("%I:%M %p")
        date_str = now.strftime("%A, %B %d, %Y")
        try:
            weather_str = get_weather_summary("")
        except Exception:
            weather_str = "unavailable right now"
        m = get_system_metrics()
        bat_str = (
            f"{m['battery_percent']}% ({'charging' if m['power_plugged'] else 'on battery'})"
            if m["battery_percent"] is not None
            else "N/A"
        )
        rems = memory.list_reminders()
        todos = memory.list_todos()
        rem_txt = "; ".join(r["message"] for r in rems[:3]) if rems else "none"
        todo_txt = "; ".join(t["title"] for t in todos[:3]) if todos else "none"
        return (
            f"Good morning, Aditya Sir. It is {time_str} on {date_str}. "
            f"Weather: {weather_str}. Battery: {bat_str}. "
            f"Reminders ({len(rems)}): {rem_txt}. "
            f"To-dos ({len(todos)}): {todo_txt}."
        )

    def _media_control(action: str) -> str:
        mapping = {
            "play_pause": (0xB3, "Toggling media playback, Aditya Sir."),
            "next": (0xB0, "Skipping to the next track, Aditya Sir."),
            "prev": (0xB1, "Going back to the previous track, Aditya Sir."),
        }
        vk, msg = mapping[action]
        _press_media_key(vk)
        return msg

    def _volume_control(action: str) -> str:
        if action == "mute":
            _press_media_key(0xAD)
            return "Toggling audio mute, Aditya Sir."
        if action == "up":
            _press_media_key(0xAF, repeats=5)
            return "Increasing the volume, Aditya Sir."
        _press_media_key(0xAE, repeats=5)
        return "Decreasing the volume, Aditya Sir."

    def _play_youtube(query: str) -> str:
        clean_q = re.sub(r"\s+", " ", query).strip()
        encoded = urllib.parse.quote_plus(clean_q)
        search_url = f"https://www.youtube.com/results?search_query={encoded}"
        target_url = search_url
        # Resolve first matching YouTube video ID so the song plays immediately instead of only opening search results.
        try:
            import requests

            resp = requests.get(
                search_url,
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=4,
            )
            if resp.ok:
                m = re.search(r'"videoId":"([a-zA-Z0-9_-]{11})"', resp.text)
                if m:
                    target_url = f"https://www.youtube.com/watch?v={m.group(1)}"
        except Exception:
            pass
        _open_url_safe(target_url)
        if "watch?v=" in target_url:
            return f"Playing '{clean_q}' on YouTube, Aditya Sir."
        return f"Opened YouTube search for '{clean_q}', Aditya Sir."

    def _run_routine(routine_name: str) -> str:
        apps = active_routines.get(routine_name.lower().strip(), [])
        if not apps:
            return f"Routine '{routine_name}' not found, Aditya Sir."
        launched = []
        for app in apps:
            safe_app = registry.guard.validate_app(app)
            subprocess.Popen(["cmd", "/c", "start", "", safe_app], shell=False)
            launched.append(safe_app)
        return f"Activating {routine_name} ({', '.join(launched)}), Aditya Sir."

    def _learn_routine(routine_name: str, apps: list[str]) -> str:
        import json
        from jarvis.core.config import get_config

        validated = [registry.guard.validate_app(a) for a in apps]
        active_routines[routine_name.lower().strip()] = validated
        path = get_config().routines_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(active_routines, indent=2), encoding="utf-8")
        return f"Learned new routine '{routine_name}' with {', '.join(validated)}, Aditya Sir."

    def _run_terminal(command: list[str]) -> str:
        res = subprocess.run(command, capture_output=True, text=True, check=False, timeout=30)
        return res.stdout.strip() or res.stderr.strip()

    def _analyze_screen(question: str = "Describe what is on my screen.") -> str:
        import io
        from PIL import ImageGrab
        from jarvis.core.config import get_config
        from jarvis.core.exceptions import LLMConnectionError
        from jarvis.vision.screen import analyze_image_bytes

        cfg = get_config()
        try:
            img = ImageGrab.grab()
            shots_dir = cfg.data_dir / "screenshots"
            shots_dir.mkdir(parents=True, exist_ok=True)
            shot_path = shots_dir / f"screenshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            img.save(shot_path, format="PNG")
        except Exception as exc:
            return f"Unable to capture screen right now, Aditya Sir: {exc}"

        try:
            img.thumbnail((1280, 720))
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            analysis = analyze_image_bytes(
                buf.getvalue(),
                question=question,
                model=cfg.ollama_vision_model,
                ollama_host=cfg.ollama_host,
            )
            return f"Screenshot saved to {shot_path.name}. {analysis}"
        except LLMConnectionError:
            return (
                f"Screenshot saved to {shot_path}, Aditya Sir. "
                f"(Vision model '{cfg.ollama_vision_model}' is not installed yet — run 'ollama pull moondream' to describe it.)"
            )
        except Exception as exc:
            return f"Screenshot saved to {shot_path}, Aditya Sir. Vision analysis skipped: {exc}"

    def _find_files(query: str) -> str:
        from jarvis.core.config import get_config
        from jarvis.tools.file_finder import default_search_roots, find_safe_files

        roots = default_search_roots(get_config().docs_dir)
        matches = find_safe_files(query, roots)
        if not matches:
            return f"No matching safe document or image found for '{query}', Aditya Sir."
        if len(matches) == 1:
            return f"Found 1 file, Aditya Sir: {matches[0]}"
        listing = "\n".join(f"{i}. {p.name} ({p.parent.name})" for i, p in enumerate(matches, start=1))
        return (
            f"I found {len(matches)} matching files, Aditya Sir. Which one should I open?\n{listing}"
        )

    def _open_safe_file(path: str) -> str:
        from jarvis.core.config import get_config
        from jarvis.tools.file_finder import default_search_roots, open_safe_file

        roots = default_search_roots(get_config().docs_dir)
        return open_safe_file(path, roots)

    def _whatsapp_draft(message: str, phone: str = "") -> str:
        from jarvis.tools.file_finder import build_whatsapp_draft_url

        url = build_whatsapp_draft_url(message, phone=phone)
        webbrowser.open(url)
        return (
            "WhatsApp draft opened, Aditya Sir. Please review and press Send yourself — "
            "I never send messages automatically."
        )

    def _get_schedule(tomorrow: bool = False) -> str:
        from jarvis.core.config import get_config
        from jarvis.tools.calendar import format_schedule_summary

        return format_schedule_summary(get_config().docs_dir, tomorrow=tomorrow)

    def _call_info() -> str:
        return (
            "Calling is not available on this PC yet, Aditya Sir. "
            "Pair the Android companion app or say 'open whatsapp' to message."
        )

    def _unsupported_action(action: str = "this action") -> str:
        return (
            f"I cannot {action} right now, Aditya Sir. "
            "You can ask me to open WhatsApp or LinkedIn so you can do it yourself."
        )

    # Tier 0 — Read-Only
    registry.register("owner_info", RiskTier.READ_ONLY, _owner_info, "Return owner/creator info.")
    registry.register("call_info", RiskTier.READ_ONLY, _call_info, "Explain calling availability.")
    registry.register("unsupported_action", RiskTier.READ_ONLY, _unsupported_action, "Honest reply for unsupported actions.")
    registry.register("get_system_health", RiskTier.READ_ONLY, _system_health, "CPU/RAM/disk/battery status.")
    def _live_news(query: str = "India") -> str:
        try:
            return get_live_news(query)
        except Exception as err:
            return f"Unable to fetch live news right now, Aditya Sir: {err}"

    def _exchange_rate(base: str = "USD", target: str = "INR") -> str:
        try:
            return get_exchange_rate(base, target)
        except Exception as err:
            return f"Unable to fetch exchange rate right now, Aditya Sir: {err}"

    def _crypto_price(coin: str = "bitcoin", currency: str = "inr") -> str:
        try:
            return get_crypto_price(coin, currency)
        except Exception as err:
            return f"Unable to fetch crypto price right now, Aditya Sir: {err}"

    registry.register("get_weather", RiskTier.READ_ONLY, _weather, "Live weather summary.")
    registry.register("get_live_news", RiskTier.READ_ONLY, _live_news, "Live Google News RSS headlines.")
    registry.register("get_exchange_rate", RiskTier.READ_ONLY, _exchange_rate, "Live currency exchange rate.")
    registry.register("get_crypto_price", RiskTier.READ_ONLY, _crypto_price, "Live cryptocurrency price.")
    registry.register("search_web", RiskTier.READ_ONLY, _search_web, "DuckDuckGo instant answer / Google search.")
    registry.register("get_notes", RiskTier.READ_ONLY, _get_notes, "Read recent notes.")
    registry.register("get_schedule", RiskTier.READ_ONLY, _get_schedule, "Read today's or tomorrow's .ics calendar schedule.")
    registry.register(
        "get_time",
        RiskTier.READ_ONLY,
        lambda: f"The current time is {datetime.now().strftime('%I:%M %p')}, Aditya Sir.",
        "Current local time.",
    )
    registry.register(
        "get_date",
        RiskTier.READ_ONLY,
        lambda: f"Today's date is {datetime.now().strftime('%A, %B %d, %Y')}, Aditya Sir.",
        "Today's date.",
    )

    # Tier 1 — Safe Mutate
    registry.register("add_note", RiskTier.SAFE_MUTATE, _add_note, "Save a note.")
    registry.register("schedule_reminder", RiskTier.SAFE_MUTATE, _schedule_reminder, "Schedule a persistent reminder.")
    registry.register("list_reminders", RiskTier.READ_ONLY, _list_reminders, "List pending reminders.")
    registry.register("cancel_reminder", RiskTier.SAFE_MUTATE, _cancel_reminder, "Cancel a reminder by ID.")
    registry.register("add_todo", RiskTier.SAFE_MUTATE, _add_todo, "Add a persistent to-do item.")
    registry.register("list_todos", RiskTier.READ_ONLY, _list_todos, "List pending to-do items.")
    registry.register("cancel_todo", RiskTier.SAFE_MUTATE, _cancel_todo, "Cancel a to-do by ID.")
    registry.register("daily_briefing", RiskTier.READ_ONLY, _daily_briefing, "Morning briefing summary.")
    registry.register("media_control", RiskTier.SAFE_MUTATE, _media_control, "Play/pause/next/prev media.")
    registry.register("volume_control", RiskTier.SAFE_MUTATE, _volume_control, "Mute/up/down volume.")
    registry.register("play_youtube", RiskTier.SAFE_MUTATE, _play_youtube, "Open YouTube search.")

    # Tier 2 — Controlled System
    registry.register(
        "open_app",
        RiskTier.CONTROLLED_SYSTEM,
        lambda app: launch_allowlisted_app(app, guard=registry.guard),
        "Launch an allowlisted desktop application.",
    )
    registry.register("open_url", RiskTier.CONTROLLED_SYSTEM, _open_url_safe, "Open an SSRF-validated URL.")
    registry.register("analyze_screen", RiskTier.CONTROLLED_SYSTEM, _analyze_screen, "Capture and analyze the screen.")
    registry.register("find_files", RiskTier.READ_ONLY, _find_files, "Search safe files in Documents, Downloads, and docs.")
    registry.register("open_safe_file", RiskTier.CONTROLLED_SYSTEM, _open_safe_file, "Open a safe document or image from allowed folders.")
    registry.register("whatsapp_draft", RiskTier.SAFE_MUTATE, _whatsapp_draft, "Open a pre-filled WhatsApp draft without auto-sending.")
    registry.register("run_routine", RiskTier.CONTROLLED_SYSTEM, _run_routine, "Run an allowlisted routine.")
    registry.register("learn_routine", RiskTier.CONTROLLED_SYSTEM, _learn_routine, "Save an allowlisted routine.")

    # Tier 3 — Destructive / Privileged (requires explicit confirmed=True)
    registry.register("run_terminal", RiskTier.DESTRUCTIVE, _run_terminal, "Execute a terminal command.")
    return registry


def parse_direct_command(
    text: str, routines: dict[str, list[str]] | None = None
) -> tuple[str, dict[str, Any]] | None:
    """Parse natural text into (tool_name, kwargs) using word-boundary regexes."""
    norm_text = normalize_devanagari_command(text)
    cmd = norm_text.lower().strip()
    if not cmd:
        return None

    if _OWNER_RE.search(cmd):
        is_hi = bool(re.search(r"\b(malik|maalik|kaun|kon|kisne|tumh?aa?ra)\b", cmd))
        return "owner_info", {"hinglish": is_hi}

    if cmd.startswith("learn routine "):
        m = re.match(r"learn routine\s+(.+?)\s+with\s+(.+)", text, flags=re.I)
        if m:
            r_name = m.group(1).strip()
            apps = [a.strip() for a in re.split(r"\s+and\s+|,\s*", m.group(2)) if a.strip()]
            return "learn_routine", {"routine_name": r_name, "apps": apps}

    if routines:
        for r_name in routines:
            if re.search(rf"\b{re.escape(r_name.lower())}\b", cmd):
                return "run_routine", {"routine_name": r_name}

    if re.search(r"\b(cpu|ram|battery|system health|system status)\b", cmd) and not re.search(
        r"\b(kaise kaam|how does|how do|why does|explain|what is a|kya hota hai|kya hoti hai)\b", cmd
    ):
        return "get_system_health", {}

    from jarvis.tools.helpers import build_screen_error_question, is_screen_error_query

    if is_screen_error_query(text):
        return "analyze_screen", {"question": build_screen_error_question()}

    if re.search(r"\b(take a screenshot|screenshot|what(?:'s| is) on my screen|error on my screen)\b", cmd):
        return "analyze_screen", {"question": text}

    wa_draft = re.match(
        r"^(?:whatsapp\s+draft|draft\s+whatsapp)\s+(?:to\s+(\+?\d{7,15})\s*[:,-]?\s*)?(.+)",
        norm_text,
        re.IGNORECASE,
    )
    if wa_draft:
        phone = (wa_draft.group(1) or "").strip()
        msg = wa_draft.group(2).strip()
        if msg:
            return "whatsapp_draft", {"message": msg, "phone": phone}

    find_file_match = re.match(
        r"^(?:find\s+file|search\s+file|file\s+find)\s+(.+)",
        norm_text,
        re.IGNORECASE,
    )
    if find_file_match:
        return "find_files", {"query": find_file_match.group(1).strip()}

    if re.search(r"\b(call lagao|phone lagao|call karo|dial)\b", cmd):
        return "call_info", {}

    if re.search(r"\b(weather|mausam)\b", cmd):
        city_match = re.search(r"\b(?:weather|mausam)\s+(?:in|of|at|for)\s+([a-zA-Z\s]+)", text, re.IGNORECASE)
        return "get_weather", {"city": city_match.group(1).strip() if city_match else ""}

    if re.search(r"\b(live news|latest news|top news|aaj ki news|news headlines|headlines)\b", cmd):
        topic_match = re.search(r"\bnews\s+(?:about|on|for|in)\s+([a-zA-Z0-9\s]+)", text, re.IGNORECASE)
        return "get_live_news", {"query": topic_match.group(1).strip() if topic_match else "India"}

    if re.search(r"\b(usd to inr|dollar rate|dollar price|exchange rate|rupee rate|euro to inr|eur to inr)\b", cmd):
        base = "EUR" if "eur" in cmd or "euro" in cmd else "USD"
        return "get_exchange_rate", {"base": base, "target": "INR"}

    crypto_match = re.search(r"\b(bitcoin|btc|ethereum|eth|solana|sol|dogecoin|doge)\b", cmd)
    if crypto_match and re.search(r"\b(price|rate|value|kitna|batao)\b", cmd):
        vs = "usd" if "usd" in cmd or "dollar" in cmd else "inr"
        return "get_crypto_price", {"coin": crypto_match.group(1).lower(), "currency": vs}

    if re.search(r"\b(open linkedin|open linkdin|linkedin kholo|linkdin kholo)\b", cmd):
        return "open_url", {"url": "https://www.linkedin.com"}
    if re.search(r"\b(post on linkedin|post on linkdin|linkedin par post|linkdin par post)\b", cmd):
        return "unsupported_action", {"action": "post on LinkedIn"}
    if re.search(
        r"\b(send (?:a )?message|send whatsapp|message bhejo|whatsapp message bhejo)\b", cmd
    ) and not re.search(r"\b(how to|how do|kaise|kya hai|explain)\b", cmd):
        return "unsupported_action", {"action": "send a message"}

    # Hindi/Hinglish reversed order BEFORE generic "play <q>" so
    # "Apna Bana Le song play karo" doesn't capture "karo" as the song name!
    yt_rev_match = re.match(
        r"^(.+?)\s+(?:song\s+)?(?:play\s+karo|play\s+kar|bajao|chalao)$",
        cmd,
    )
    if yt_rev_match:
        q = yt_rev_match.group(1).strip()
        q = re.sub(r"^(?:open\s+youtube[\s,]+|youtube\s+(?:par|pe)\s+)", "", q, flags=re.I).strip()
        if q:
            return "play_youtube", {"query": q}

    # Check YouTube play commands BEFORE generic "open youtube" so
    # "open youtube, play Malang" actually plays the song instead of just opening YouTube!
    yt_play_match = re.search(
        r"(?:open\s+youtube[\s,]+(?:and\s+)?|youtube\s+(?:par|pe|mein|on)\s+)?play\s+(.+)",
        cmd,
    )
    if (
        yt_play_match
        and not re.search(r"\b(play music|play media)\b", cmd)
        and not re.match(r"^(?:open\s+youtube[\s,]+(?:and\s+)?)?play\s+(?:a\s+role|a\s+part)\b", cmd)
    ):
        raw_q = yt_play_match.group(1).strip()
        raw_q = re.sub(r"\s+on\s+youtube$", "", raw_q, flags=re.I).strip()
        raw_q = re.sub(r"\s+youtube\s+(?:par|pe)$", "", raw_q, flags=re.I).strip()
        if raw_q:
            return "play_youtube", {"query": raw_q}

    # Common websites (safe allowlisted HTTPS URLs)
    _SITE_MAP = (
        ("open github", "https://github.com"),
        ("github kholo", "https://github.com"),
        ("open gmail", "https://mail.google.com"),
        ("gmail kholo", "https://mail.google.com"),
        ("open instagram", "https://www.instagram.com"),
        ("instagram kholo", "https://www.instagram.com"),
        ("open spotify", "https://open.spotify.com"),
        ("spotify kholo", "https://open.spotify.com"),
        ("open chatgpt", "https://chatgpt.com"),
        ("chatgpt kholo", "https://chatgpt.com"),
        ("open maps", "https://maps.google.com"),
        ("maps kholo", "https://maps.google.com"),
    )
    for phrase, site_url in _SITE_MAP:
        if phrase in cmd:
            return "open_url", {"url": site_url}

    if re.search(r"\b(open youtube|youtube kholo)\b", cmd):
        return "open_url", {"url": "https://www.youtube.com"}
    if re.search(r"\b(open google|google kholo)\b", cmd):
        return "open_url", {"url": "https://www.google.com"}
    if re.search(r"\b(open whatsapp|whatsapp)\b", cmd) and re.search(r"\b(open|kholo|bhejo|send|message)\b", cmd):
        return "open_url", {"url": "https://web.whatsapp.com"}

    if re.search(r"\b(pause music|play music|pause media|resume media)\b", cmd):
        return "media_control", {"action": "play_pause"}
    if re.search(r"\b(next track|next song)\b", cmd):
        return "media_control", {"action": "next"}
    if re.search(r"\b(previous track|previous song)\b", cmd):
        return "media_control", {"action": "prev"}

    if re.search(r"\b(unmute|mute)\b", cmd):
        return "volume_control", {"action": "mute"}
    if re.search(r"\b(volume up|increase volume|awaaz badhao)\b", cmd):
        return "volume_control", {"action": "up"}
    if re.search(r"\b(volume down|decrease volume|awaaz kam)\b", cmd):
        return "volume_control", {"action": "down"}

    note_match = re.match(
        r"^(?:add\s+note|write\s+note|note\s+save|save\s+note|remember\s+that|note\s+(?:mein|me)\s+(?:likho|add\s+karo|write)|notes?\s+(?:likho|add\s+karo)|note)(?:\s*[:,-]\s*|\s+)(.+)",
        norm_text,
        re.IGNORECASE,
    )
    if note_match and note_match.group(1).strip().lower() not in ("list", "show", "read", "dikhao"):
        return "add_note", {"text": note_match.group(1).strip()}

    # Only READ calendar schedule when the user is NOT trying to add/set/write a task or reminder!
    is_schedule_write = bool(
        re.search(r"\b(add|set|put|write|create|save|make|new|remind|reminder|to[- ]?do|todo|task)\b", cmd)
    )
    if re.search(r"\b(schedule|meetings?|calendar|aaj ka schedule|kal ki meeting)\b", cmd) and not is_schedule_write:
        is_tomorrow = bool(re.search(r"\b(tomorrow|kal)\b", cmd))
        return "get_schedule", {"tomorrow": is_tomorrow}

    if re.search(r"\b(good morning|suprabhat|daily briefing)\b", cmd):
        return "daily_briefing", {}

    cancel_rem = re.search(r"\bcancel\s+reminder\s+#?(\d+)\b|\breminder\s+#?(\d+)\s+cancel\b", cmd)
    if cancel_rem:
        rid = int(cancel_rem.group(1) or cancel_rem.group(2))
        return "cancel_reminder", {"reminder_id": rid}

    if re.search(r"\b(list reminders|my reminders|show reminders|reminder list)\b", cmd):
        return "list_reminders", {}

    cancel_todo = re.search(r"\bcancel\s+todo\s+#?(\d+)\b|\btodo\s+#?(\d+)\s+cancel\b", cmd)
    if cancel_todo:
        tid = int(cancel_todo.group(1) or cancel_todo.group(2))
        return "cancel_todo", {"todo_id": tid}

    # Natural voice phrasing: "add X to my to-do list" / "write X in to-do list"
    todo_natural = re.match(
        r"^(?:add|write|put|save)\s+(.+?)\s+(?:in|to|into|on)\s+(?:my\s+)?(?:to[- ]?do|todo|task)(?:\s+list)?\b",
        norm_text,
        re.IGNORECASE,
    )
    if todo_natural and todo_natural.group(1).strip():
        return "add_todo", {"title": todo_natural.group(1).strip()}

    todo_match = re.match(
        r"^(?:add\s+to[- ]?do|to[- ]?do\s+add|to[- ]?do\s+(?:mein|me)\s+(?:add\s+karo|likho|add)|add\s+task|task\s+add|to[- ]?do)(?:\s*[:,-]\s*|\s+)(.+)",
        norm_text,
        re.IGNORECASE,
    )
    if todo_match and todo_match.group(1).strip().lower() not in ("list", "show", "dikhao"):
        return "add_todo", {"title": todo_match.group(1).strip()}

    if re.search(r"\b(list todos|my todos|show todos|todo list|my tasks|show tasks|list tasks)\b", cmd):
        return "list_todos", {}

    if re.search(r"\b(my notes|read notes|show notes)\b", cmd):
        return "get_notes", {}

    rem_match = re.search(r"\b(\d+)\s*(minute|min|second|sec|hour|hr|ghante)s?\b", cmd)
    if re.search(r"\b(remind|reminder|alarm|yaad)\b", cmd) and rem_match:
        amount = int(rem_match.group(1))
        unit = rem_match.group(2)
        delay = (
            amount * 3600
            if unit.startswith(("hour", "hr", "ghante"))
            else (amount * 60 if unit.startswith("min") else amount)
        )
        return "schedule_reminder", {"delay_seconds": delay, "message": text}

    # Exact clock time alarm/reminder: e.g. "set alarm for 7:30 am" / "alarm lagao 6 pm"
    clock_match = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", cmd)
    if re.search(r"\b(remind|reminder|alarm)\b", cmd) and clock_match:
        from datetime import timedelta

        hour = int(clock_match.group(1)) % 12
        minute = int(clock_match.group(2) or 0)
        if clock_match.group(3) == "pm":
            hour += 12
        now = datetime.now()
        target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if target <= now:
            target += timedelta(days=1)
        delay = max(1, int((target - now).total_seconds()))
        return "schedule_reminder", {"delay_seconds": delay, "message": text}

    if re.search(r"\b(what(?:'s| is)?\s+(?:the\s+)?time|current time|tell me the time|time kya|time batao)\b", cmd):
        return "get_time", {}
    if re.search(r"\b(today'?s? date|what(?:'s| is)?\s+(?:the\s+)?date|date kya|aaj ki date)\b", cmd):
        return "get_date", {}

    app_match = re.search(
        r"\b(?:open|launch)\s+(google chrome|vs code|vscode|chrome|code|notepad|calculator|calc|explorer)\b",
        cmd,
    )
    if app_match:
        return "open_app", {"app": _APP_ALIASES[app_match.group(1)]}

    kholo_match = re.search(
        r"\b(google chrome|vs code|vscode|chrome|code|notepad|calculator|calc|explorer)\s+kholo\b",
        cmd,
    )
    if kholo_match:
        return "open_app", {"app": _APP_ALIASES[kholo_match.group(1)]}

    if not re.search(r"\b(kya hai|kya hota hai|how to|how does|explain)\b", cmd):
        for prefix in ("search for ", "google ", "search "):
            if cmd.startswith(prefix):
                query = text[len(prefix) :].strip()
                if query:
                    return "search_web", {"query": query}

    return None
