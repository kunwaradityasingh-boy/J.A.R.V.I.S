"""Tests for scripts/run_telegram.py update handling."""

from __future__ import annotations

from unittest.mock import patch

from jarvis.integrations.telegram import TelegramController
from scripts.run_telegram import process_update


def test_process_update_replies_only_to_allowed_chat():
    tg = TelegramController(
        handler=lambda text: f"Echo: {text}",
        allowed_chat_id="5322864195",
        token="dummy-token",
    )

    with patch("scripts.run_telegram.send_reply", return_value=True) as mock_send:
        # Unauthorized sender ignored
        sent_bad = process_update(
            tg,
            "dummy-token",
            {"update_id": 1, "message": {"chat": {"id": 111}, "text": "hi"}},
        )
        assert sent_bad is False
        mock_send.assert_not_called()

        # Authorized sender receives reply
        sent_ok = process_update(
            tg,
            "dummy-token",
            {"update_id": 2, "message": {"chat": {"id": 5322864195}, "text": "hello"}},
        )
        assert sent_ok is True
        mock_send.assert_called_once_with("dummy-token", 5322864195, "Echo: hello")
