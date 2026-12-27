"""Phase 5: Safe Telegram remote controller (allowlisted chat ID, rate limit, audit log)."""

from __future__ import annotations

import os
from typing import Callable

from jarvis.core.exceptions import PermissionDeniedError
from jarvis.memory.db import MemoryStore
from jarvis.security.auth import RateLimiter

BLOCKED_TELEGRAM_TOOLS = frozenset({"run_terminal", "delete_file", "analyze_screen"})


class TelegramController:
    """Handles incoming Telegram messages with strict owner allowlist & rate limiting."""

    def __init__(
        self,
        handler: Callable[[str], str],
        *,
        allowed_chat_id: str | None = None,
        token: str | None = None,
        memory: MemoryStore | None = None,
        rate_limiter: RateLimiter | None = None,
    ):
        self.token = token if token is not None else os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
        self.allowed_chat_id = (
            str(allowed_chat_id).strip()
            if allowed_chat_id is not None
            else os.environ.get("TELEGRAM_ALLOWED_CHAT_ID", "").strip()
        )
        self.handler = handler
        self.memory = memory
        self.rate_limiter = rate_limiter or RateLimiter(max_requests=15, window_sec=60.0)

    def handle_message(self, chat_id: str | int, text: str) -> str | None:
        """Process a Telegram command; silently ignore unauthorized senders."""
        cid = str(chat_id).strip()
        if not self.allowed_chat_id or cid != self.allowed_chat_id:
            if self.memory:
                self.memory.log_tool_execution(
                    f"telegram:{cid}", "telegram_message", 2, {"text": text[:80]}, False, "ignored_unauthorized"
                )
            return None

        if not self.rate_limiter.allow(f"telegram:{cid}"):
            return "Rate limit exceeded. Please wait a moment, Aditya Sir."

        lowered = text.lower()
        if any(
            blocked in lowered
            for blocked in ("run terminal", "terminal command", "delete file", "screenshot", "what is on my screen", "screen ka error")
        ):
            if self.memory:
                self.memory.log_tool_execution(
                    f"telegram:{cid}", "telegram_blocked", 3, {"text": text[:80]}, False, "blocked_policy"
                )
            return "Terminal, file deletion, and screen capture are disabled over Telegram for security, Aditya Sir."

        if self.memory:
            self.memory.log_tool_execution(
                f"telegram:{cid}", "telegram_command", 0, {"text": text[:120]}, True, "ok"
            )
        return self.handler(text)

    @staticmethod
    def ensure_tool_allowed_on_telegram(tool_name: str) -> None:
        if tool_name in BLOCKED_TELEGRAM_TOOLS:
            raise PermissionDeniedError(f"Tool '{tool_name}' is blocked over Telegram.")


def build_telegram_controller(
    orchestrator: object,
    *,
    allowed_chat_id: str | None = None,
    token: str | None = None,
) -> TelegramController:
    """Create a TelegramController wired safely to a JarvisOrchestrator instance."""

    def _dispatch(text: str) -> str:
        resp = orchestrator.handle_text(  # type: ignore[attr-defined]
            text,
            session_id="telegram",
            device_id="telegram-bot",
            confirmed=False,
        )
        return resp.text

    return TelegramController(
        handler=_dispatch,
        allowed_chat_id=allowed_chat_id,
        token=token,
        memory=getattr(orchestrator, "memory", None),
    )
