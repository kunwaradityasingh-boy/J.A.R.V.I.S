"""Optional free-tier Cloud LLM fallback (Gemini / Groq) — zero mandatory cost."""

from __future__ import annotations

import os
import requests

from jarvis.core.exceptions import LLMConnectionError


class FreeCloudLLMClient:
    """Calls Gemini Flash or Groq free-tier API only when a key is configured."""

    def __init__(
        self,
        gemini_api_key: str | None = None,
        groq_api_key: str | None = None,
        timeout: int = 20,
    ):
        self.gemini_api_key = (
            gemini_api_key if gemini_api_key is not None else os.environ.get("GEMINI_API_KEY", "").strip()
        )
        self.groq_api_key = (
            groq_api_key if groq_api_key is not None else os.environ.get("GROQ_API_KEY", "").strip()
        )
        self.timeout = timeout

    @property
    def is_configured(self) -> bool:
        return bool(self.gemini_api_key or self.groq_api_key)

    def chat(self, messages: list[dict[str, str]]) -> str:
        """Send messages to Groq or Gemini free API; raises LLMConnectionError if unavailable."""
        if self.groq_api_key:
            return self._call_groq(messages)
        if self.gemini_api_key:
            return self._call_gemini(messages)
        raise LLMConnectionError("No free cloud API key configured (GROQ_API_KEY or GEMINI_API_KEY).")

    def _call_groq(self, messages: list[dict[str, str]]) -> str:
        model = os.environ.get("JARVIS_GROQ_MODEL", "llama-3.1-8b-instant")
        try:
            resp = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.groq_api_key}", "Content-Type": "application/json"},
                json={"model": model, "messages": messages, "temperature": 0.0},
                timeout=self.timeout,
            )
            resp.raise_for_status()
            return (resp.json()["choices"][0]["message"]["content"] or "").strip()
        except Exception as exc:
            raise LLMConnectionError(f"Groq fallback failed: {exc}") from exc

    def _call_gemini(self, messages: list[dict[str, str]]) -> str:
        model = os.environ.get("JARVIS_GEMINI_MODEL", "gemini-2.0-flash")
        prompt_parts = [f"{m.get('role', 'user').upper()}: {m.get('content', '')}" for m in messages]
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        try:
            resp = requests.post(
                url,
                params={"key": self.gemini_api_key},
                json={"contents": [{"parts": [{"text": "\n\n".join(prompt_parts)}]}]},
                timeout=self.timeout,
            )
            resp.raise_for_status()
            candidates = resp.json().get("candidates") or []
            if not candidates:
                return ""
            parts = (candidates[0].get("content") or {}).get("parts") or []
            return "".join(p.get("text", "") for p in parts).strip()
        except Exception as exc:
            raise LLMConnectionError(f"Gemini fallback failed: {exc}") from exc
