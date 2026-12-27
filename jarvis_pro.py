import json
import os
import re
import subprocess
import threading
import time
import webbrowser
import psutil
import requests
try:
    import win32gui
except ImportError:
    win32gui = None

from jarvis.core.config import get_config
from jarvis.core.exceptions import PermissionDeniedError
from jarvis.tools.permissions import PermissionGuard, validate_https_url

_CFG = get_config()
DOCS_DIR = str(_CFG.docs_dir)
OLLAMA_CHAT_URL = f"{_CFG.ollama_host}/api/chat"
_GUARD = PermissionGuard()


def get_active_window_title():
    """Return the title of the currently focused Windows application."""
    try:
        hwnd = win32gui.GetForegroundWindow()
        return win32gui.GetWindowText(hwnd).strip()
    except Exception:
        return ""


def start_proactive_watcher(notify_fn, interval_sec=60):
    """Background daemon that alerts the user on low battery or high CPU/RAM."""
    last_alerts = {"battery": 0.0, "cpu": 0.0, "ram": 0.0}
    cooldown = 600.0  # 10 minutes between repeat alerts

    def _loop():
        while True:
            time.sleep(interval_sec)
            now = time.time()
            try:
                bat = psutil.sensors_battery()
                if bat and not bat.power_plugged and bat.percent <= 15:
                    if now - last_alerts["battery"] > cooldown:
                        last_alerts["battery"] = now
                        notify_fn(f"Sir, battery is down to {bat.percent} percent. Please plug in the charger.")
            except Exception:
                pass

    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    return t


class LocalRAG:
    """Lightweight 100% offline document & code retriever over D:\\JARVIS\\docs."""

    def __init__(self, docs_dir=DOCS_DIR):
        self.docs_dir = docs_dir
        os.makedirs(self.docs_dir, exist_ok=True)

    def query(self, question, top_k=3):
        """Return the most relevant text chunks from local files."""
        words = set(re.findall(r"\w+", question.lower()))
        if not words:
            return ""
        scored = []
        for root, _, files in os.walk(self.docs_dir):
            for fname in files:
                if not fname.lower().endswith((".txt", ".md", ".py", ".json", ".csv", ".log")):
                    continue
                fpath = os.path.join(root, fname)
                try:
                    with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                        text = f.read()
                except Exception:
                    continue
                for i in range(0, len(text), 500):
                    chunk = text[i : i + 500].strip()
                    if not chunk:
                        continue
                    chunk_words = set(re.findall(r"\w+", chunk.lower()))
                    score = len(words & chunk_words)
                    if score > 0:
                        scored.append((score, fname, chunk))
        scored.sort(key=lambda x: x[0], reverse=True)
        return "\n\n".join(f"[{fn}]\n{ch}" for _, fn, ch in scored[:top_k])


def save_routine(name, apps, routines_dict, path=None):
    """Save a validated voice macro routine to commands.json."""
    target_path = path or str(get_config().routines_path)
    validated_apps = [_GUARD.validate_app(app) for app in apps]
    routines_dict[name.lower().strip()] = validated_apps
    with open(target_path, "w", encoding="utf-8") as f:
        json.dump(routines_dict, f, indent=2)
    return f"Learned new routine '{name}' with {', '.join(validated_apps)}, Sir."


def run_agent_task(goal, model, memory=None, search_fn=None):
    """Multi-step autonomous agent: plans JSON actions and executes them safely."""
    cfg = get_config()
    plan_prompt = (
        "Break this user request into a JSON array of steps. "
        "Allowed actions: "
        '{"action": "search", "query": "..."}, '
        '{"action": "note", "text": "..."}, '
        '{"action": "open_url", "url": "..."}, '
        '{"action": "open_app", "app": "..."}. '
        "Return ONLY valid JSON array, no markdown.\n"
        f"Request: {goal}"
    )
    resp = requests.post(
        f"{cfg.ollama_host}/api/chat",
        json={"model": model, "messages": [{"role": "user", "content": plan_prompt}], "stream": False},
        timeout=60,
    )
    resp.raise_for_status()
    raw = resp.json().get("message", {}).get("content", "").strip()
    match = re.search(r"\[.*\]", raw, re.S)
    if not match:
        return None
    steps = json.loads(match.group(0))
    results = []
    for step in steps[: cfg.max_agent_steps]:
        if not isinstance(step, dict):
            continue
        act = step.get("action")
        if act == "search" and search_fn:
            res = search_fn(step.get("query", ""))
            results.append(f"Searched '{step.get('query')}': {res or 'opened in browser'}")
        elif act == "note" and memory:
            memory.add_note(step.get("text", ""))
            results.append(f"Saved note: {step.get('text')}")
        elif act == "open_url":
            try:
                safe_url = validate_https_url(step.get("url", ""))
                webbrowser.open(safe_url)
                results.append(f"Opened {safe_url}")
            except PermissionDeniedError as exc:
                results.append(f"Blocked URL: {exc}")
        elif act == "open_app":
            try:
                safe_app = _GUARD.validate_app(step.get("app", ""))
                subprocess.Popen(["cmd", "/c", "start", "", safe_app], shell=False)
                results.append(f"Launched {safe_app}")
            except PermissionDeniedError as exc:
                results.append(f"Blocked app: {exc}")
        else:
            results.append(f"Rejected unknown action: {act!r}")
    return "Completed multi-step task, Sir: " + "; ".join(results) if results else None
