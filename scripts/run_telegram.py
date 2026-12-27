"""Run J.A.R.V.I.S. Telegram bot polling loop using TELEGRAM_BOT_TOKEN & TELEGRAM_ALLOWED_CHAT_ID."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import requests

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from jarvis.core.orchestrator import JarvisOrchestrator
from jarvis.integrations.telegram import TelegramController, build_telegram_controller


def _api_url(token: str, method: str) -> str:
    return f"https://api.telegram.org/bot{token}/{method}"


def send_reply(token: str, chat_id: str | int, text: str, timeout: int = 15) -> bool:
    """Send a reply message via Telegram Bot API without logging the token."""
    resp = requests.post(
        _api_url(token, "sendMessage"),
        json={"chat_id": chat_id, "text": text[:4000]},
        timeout=timeout,
    )
    return bool(resp.ok)


def process_update(controller: TelegramController, token: str, update: dict) -> bool:
    """Process a single Telegram update dict; returns True if a reply was sent."""
    msg = update.get("message") or update.get("edited_message")
    if not isinstance(msg, dict):
        return False
    text = (msg.get("text") or "").strip()
    chat = msg.get("chat") or {}
    chat_id = chat.get("id")
    if not text or chat_id is None:
        return False
    reply = controller.handle_message(chat_id, text)
    if reply is None:
        return False
    return send_reply(token, chat_id, reply)


def poll_forever(controller: TelegramController, token: str, poll_timeout: int = 25) -> None:
    """Long-poll Telegram getUpdates and dispatch allowed owner commands."""
    offset = 0
    print(f"J.A.R.V.I.S. Telegram bot started (allowed chat ID configured). Press Ctrl+C to stop.")
    while True:
        try:
            resp = requests.get(
                _api_url(token, "getUpdates"),
                params={"offset": offset, "timeout": poll_timeout},
                timeout=poll_timeout + 10,
            )
            data = resp.json()
            if not data.get("ok"):
                time.sleep(2)
                continue
            for update in data.get("result", []):
                update_id = update.get("update_id")
                if isinstance(update_id, int):
                    offset = max(offset, update_id + 1)
                process_update(controller, token, update)
        except KeyboardInterrupt:
            print("\nTelegram bot stopped.")
            break
        except Exception as exc:
            print(f"Telegram polling error: {exc}")
            time.sleep(3)


def main() -> int:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    allowed_chat_id = os.environ.get("TELEGRAM_ALLOWED_CHAT_ID", "").strip()
    if not token or not allowed_chat_id:
        print(
            "Error: Set TELEGRAM_BOT_TOKEN and TELEGRAM_ALLOWED_CHAT_ID environment variables first."
        )
        return 1

    orchestrator = JarvisOrchestrator()
    controller = build_telegram_controller(
        orchestrator,
        allowed_chat_id=allowed_chat_id,
        token=token,
    )
    poll_forever(controller, token)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
