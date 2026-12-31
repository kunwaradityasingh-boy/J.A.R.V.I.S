"""Secret retrieval via OS keyring with safe environment-variable fallback."""

from __future__ import annotations

import os

KEYRING_SERVICE = "J.A.R.V.I.S."


def get_secret(name: str, default: str = "") -> str:
    """Read a secret from environment first, then optional OS keyring."""
    env_val = os.environ.get(name, "").strip()
    if env_val:
        return env_val
    try:
        import keyring  # type: ignore

        stored = keyring.get_password(KEYRING_SERVICE, name)
        if stored:
            return str(stored).strip()
    except Exception:
        pass
    return default


def set_secret(name: str, value: str) -> bool:
    """Store a secret in OS keyring when available; returns True if persisted."""
    try:
        import keyring  # type: ignore

        keyring.set_password(KEYRING_SERVICE, name, value)
        return True
    except Exception:
        return False
