import base64
import io
import json
import os
import queue
import sqlite3
import subprocess
import threading
import tkinter as tk
import urllib.parse
import webbrowser
from datetime import datetime
import psutil
import pystray
import requests
try:
    import win32clipboard
except ImportError:
    win32clipboard = None
from PIL import Image, ImageDraw, ImageGrab

from jarvis.core.config import get_config
from jarvis.tools.permissions import PermissionGuard

_CFG = get_config()
_GUARD = PermissionGuard()
DB_PATH = str(_CFG.db_path)
OLLAMA_CHAT_URL = f"{_CFG.ollama_host}/api/chat"
OLLAMA_VISION_MODEL = _CFG.ollama_vision_model


class MemoryDB:
    """SQLite-backed long-term memory for conversation history and notes."""

    def __init__(self, db_path=DB_PATH):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.lock = threading.Lock()
        with self.lock:
            self.conn.execute(
                "CREATE TABLE IF NOT EXISTS messages ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, content TEXT, ts TEXT)"
            )
            self.conn.execute(
                "CREATE TABLE IF NOT EXISTS notes ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, content TEXT, ts TEXT)"
            )
            self.conn.commit()

    def save_message(self, role, content):
        with self.lock:
            self.conn.execute(
                "INSERT INTO messages (role, content, ts) VALUES (?, ?, ?)",
                (role, content, datetime.now().isoformat()),
            )
            self.conn.commit()

    def load_recent_messages(self, limit=20):
        with self.lock:
            rows = self.conn.execute(
                "SELECT role, content FROM messages ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [{"role": r, "content": c} for r, c in reversed(rows)]

    def add_note(self, content):
        with self.lock:
            self.conn.execute(
                "INSERT INTO notes (content, ts) VALUES (?, ?)",
                (content, datetime.now().isoformat()),
            )
            self.conn.commit()

    def get_notes(self, limit=5):
        with self.lock:
            rows = self.conn.execute(
                "SELECT content FROM notes ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [r[0] for r in rows]


def get_weather(city=""):
    """Fetch live weather summary from wttr.in."""
    safe_city = urllib.parse.quote(city.strip(), safe="")
    url = f"https://wttr.in/{safe_city}?format=%l:+%C,+%t,+Humidity+%h,+Wind+%w"
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    return resp.text.strip()


def search_web_summary(query):
    """Fetch a concise live answer from DuckDuckGo Instant Answer API."""
    resp = requests.get(
        "https://api.duckduckgo.com/",
        params={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1},
        timeout=10,
    )
    resp.raise_for_status()
    data = resp.json()
    abstract = data.get("AbstractText") or data.get("Answer")
    if abstract:
        return abstract.strip()
    related = data.get("RelatedTopics", [])
    for item in related:
        if isinstance(item, dict) and item.get("Text"):
            return item["Text"].strip()
    return None


def analyze_screen(user_question, vision_model=OLLAMA_VISION_MODEL):
    """Capture the current screen and ask a local Ollama vision model to explain it."""
    img = ImageGrab.grab()
    img.thumbnail((1280, 720))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    img_b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

    resp = requests.post(
        OLLAMA_CHAT_URL,
        json={
            "model": vision_model,
            "messages": [
                {
                    "role": "user",
                    "content": (
                        f"You are JARVIS, Aditya's AI assistant. Reply concisely in English as 'Sir'. "
                        f"Look at this screenshot and answer: {user_question}"
                    ),
                    "images": [img_b64],
                }
            ],
            "stream": False,
        },
        timeout=120,
    )
    if resp.status_code == 404:
        return f"Vision model '{vision_model}' is not installed, Sir. Run 'ollama pull {vision_model}' first."
    resp.raise_for_status()
    return resp.json().get("message", {}).get("content", "").strip()


def schedule_reminder(delay_seconds, message, notify_fn):
    """Schedule a background reminder timer."""
    def _fire():
        notify_fn(f"Reminder, Sir: {message}")

    timer = threading.Timer(delay_seconds, _fire)
    timer.daemon = True
    timer.start()
    return timer


class JarvisHUD:
    """Floating Iron Man style status HUD (IDLE / LISTENING / THINKING / SPEAKING)."""

    COLORS = {
        "IDLE": "#1e3a5f",
        "LISTENING": "#00d4ff",
        "THINKING": "#ffaa00",
        "SPEAKING": "#00e676",
    }

    def __init__(self):
        self._queue = queue.Queue()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def set_state(self, state):
        self._queue.put(state.upper())

    def _run(self):
        root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.attributes("-alpha", 0.88)
        root.configure(bg="#0b101b")

        screen_w = root.winfo_screenwidth()
        root.geometry(f"170x42+{screen_w - 190}+20")

        canvas = tk.Canvas(root, width=24, height=24, bg="#0b101b", highlightthickness=0)
        canvas.pack(side="left", padx=(10, 6), pady=8)
        orb = canvas.create_oval(4, 4, 20, 20, fill=self.COLORS["IDLE"], outline="")

        label = tk.Label(
            root,
            text="JARVIS: IDLE",
            fg="#e0f7fa",
            bg="#0b101b",
            font=("Segoe UI", 9, "bold"),
        )
        label.pack(side="left", padx=(0, 10))

        def _poll():
            while not self._queue.empty():
                st = self._queue.get_nowait()
                color = self.COLORS.get(st, self.COLORS["IDLE"])
                canvas.itemconfig(orb, fill=color)
                label.config(text=f"JARVIS: {st}")
            root.after(100, _poll)

        root.after(100, _poll)
        root.mainloop()


ROUTINES_PATH = str(_CFG.routines_path)


def get_system_health():
    """Return CPU, RAM, and battery status."""
    cpu = psutil.cpu_percent(interval=0.4)
    ram = psutil.virtual_memory().percent
    bat = psutil.sensors_battery()
    bat_str = f", Battery {bat.percent}% ({'charging' if bat.power_plugged else 'on battery'})" if bat else ""
    return f"System status, Sir: CPU is at {cpu}%, RAM usage is {ram}%{bat_str}."


def get_clipboard_text():
    """Read plain text from Windows clipboard."""
    try:
        win32clipboard.OpenClipboard()
        try:
            if win32clipboard.IsClipboardFormatAvailable(win32clipboard.CF_UNICODETEXT):
                return win32clipboard.GetClipboardData(win32clipboard.CF_UNICODETEXT)
        finally:
            win32clipboard.CloseClipboard()
    except Exception:
        pass
    return ""


def load_or_create_routines(path=ROUTINES_PATH):
    """Load custom voice routines from commands.json, creating a default if missing."""
    if not os.path.exists(path):
        parent = os.path.dirname(os.path.abspath(path))
        os.makedirs(parent, exist_ok=True)
        default_routines = {
            "work mode": ["code", "chrome"],
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(default_routines, f, indent=2)
        return default_routines
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def run_routine(name, routines):
    """Execute allowlisted apps/commands defined for a named routine."""
    apps = routines.get(name, [])
    launched = []
    for app in apps:
        safe_app = _GUARD.validate_app(app)
        subprocess.Popen(["cmd", "/c", "start", "", safe_app], shell=False)
        launched.append(safe_app)
    return f"Activating {name} ({', '.join(launched)}), Sir." if launched else f"Routine '{name}' is empty, Sir."


def play_youtube(query):
    """Open YouTube search results for the requested song/video."""
    encoded = urllib.parse.quote_plus(query)
    os.startfile(f"https://www.youtube.com/results?search_query={encoded}")
    return f"Opening YouTube for {query}, Sir."


def start_tray_icon(on_exit_fn):
    """Start a lightweight Windows system tray icon for JARVIS."""
    img = Image.new("RGB", (64, 64), "#0b101b")
    draw = ImageDraw.Draw(img)
    draw.ellipse((12, 12, 52, 52), fill="#00d4ff")

    menu = pystray.Menu(pystray.MenuItem("Exit JARVIS", lambda icon, item: on_exit_fn(icon)))
    icon = pystray.Icon("JARVIS", img, "JARVIS Assistant", menu)
    threading.Thread(target=icon.run, daemon=True).start()
    return icon
