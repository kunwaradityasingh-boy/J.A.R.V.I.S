"""Tool Permission Matrix enforcement for J.A.R.V.I.S. 2.0."""

from __future__ import annotations

from enum import IntEnum
from urllib.parse import urlparse

from jarvis.core.exceptions import PermissionDeniedError


class RiskTier(IntEnum):
    """Risk classification matching docs/TOOL_PERMISSION_MATRIX.md."""

    READ_ONLY = 0
    SAFE_MUTATE = 1
    CONTROLLED_SYSTEM = 2
    DESTRUCTIVE = 3


DEFAULT_ALLOWED_APPS = frozenset({"chrome", "code", "notepad", "calc", "explorer"})


def validate_https_url(url: str) -> str:
    """Ensure URLs use http(s) and have a valid network location."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise PermissionDeniedError(f"Blocked unsafe URL: {url!r}")
    return url.strip()


class PermissionGuard:
    """Enforces RiskTier policies, app allowlists, and Tier 3 confirmation."""

    def __init__(self, allowed_apps: frozenset[str] = DEFAULT_ALLOWED_APPS):
        self.allowed_apps = allowed_apps

    def check(self, tool_name: str, tier: RiskTier, confirmed: bool = False) -> None:
        """Raise PermissionDeniedError if Tier 3 action is not explicitly confirmed."""
        if tier >= RiskTier.DESTRUCTIVE and not confirmed:
            raise PermissionDeniedError(
                f"Tool '{tool_name}' (Tier {tier}) requires explicit user confirmation."
            )

    def validate_app(self, app_name: str) -> str:
        """Ensure an application is in the allowlist before launching."""
        normalized = app_name.strip().lower()
        if normalized not in self.allowed_apps:
            raise PermissionDeniedError(f"Application '{app_name}' is not in the allowlist.")
        return normalized
