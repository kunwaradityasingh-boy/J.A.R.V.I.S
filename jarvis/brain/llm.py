"""Ollama LLM client with streaming and connection error handling."""

from __future__ import annotations

import json
from typing import Iterator

import requests

from jarvis.core.exceptions import LLMConnectionError


class OllamaClient:
    """Lightweight client for local Ollama /api/chat."""

    def __init__(self, host: str = "http://127.0.0.1:11434", timeout: int = 120):
        self.chat_url = f"{host.rstrip('/')}/api/chat"
        self.timeout = timeout

    def chat(
        self,
        model: str,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        num_predict: int = 512,
    ) -> str:
        """Send a non-streaming chat request to Ollama and return the reply."""
        try:
            resp = requests.post(
                self.chat_url,
                json={
                    "model": model,
                    "messages": messages,
                    "stream": False,
                    "options": {"temperature": temperature, "num_predict": num_predict},
                },
                timeout=self.timeout,
            )
            resp.raise_for_status()
            return resp.json().get("message", {}).get("content", "").strip()
        except requests.RequestException as exc:
            raise LLMConnectionError(f"Ollama request failed: {exc}") from exc

    def stream(
        self,
        model: str,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        num_predict: int = 512,
    ) -> Iterator[str]:
        """Yield tokens from Ollama /api/chat stream."""
        try:
            resp = requests.post(
                self.chat_url,
                json={
                    "model": model,
                    "messages": messages,
                    "stream": True,
                    "options": {"temperature": temperature, "num_predict": num_predict},
                },
                stream=True,
                timeout=self.timeout,
            )
            resp.raise_for_status()
            for line in resp.iter_lines(decode_unicode=True):
                if not line:
                    continue
                chunk = json.loads(line)
                tok = chunk.get("message", {}).get("content", "")
                if tok:
                    yield tok
                if chunk.get("done"):
                    break
        except requests.RequestException as exc:
            raise LLMConnectionError(f"Ollama stream failed: {exc}") from exc


class FallbackLLMClient:
    """Tries primary LLM client/model and falls back to secondary on failure."""

    def __init__(self, primary: OllamaClient, fallback: OllamaClient | None = None, fallback_model: str = "qwen2.5:3b"):
        self.primary = primary
        self.fallback = fallback
        self.fallback_model = fallback_model

    def chat(self, model: str, messages: list[dict[str, str]]) -> str:
        try:
            return self.primary.chat(model=model, messages=messages)
        except LLMConnectionError:
            if self.fallback is not None:
                return self.fallback.chat(model=self.fallback_model, messages=messages)
            raise
