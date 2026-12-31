"""Tool Permission Matrix enforcement for J.A.R.V.I.S. 2.0."""

from __future__ import annotations

import ipaddress
import socket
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
    """Ensure URLs use http(s), no embedded credentials, and do not target private/loopback/link-local IPs."""
    raw = url.strip()
    parsed = urlparse(raw)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise PermissionDeniedError(f"Blocked unsafe URL: {url!r}")
    if parsed.username is not None or parsed.password is not None:
        raise PermissionDeniedError(f"Blocked URL with embedded credentials: {url!r}")
    host = (parsed.hostname or "").lower().rstrip(".")
    if (
        not host
        or host in ("localhost", "127.0.0.1", "::1", "0.0.0.0")
        or host.endswith(".localhost")
        or host.startswith("0x7f")
        or host.startswith("127.")
    ):
        raise PermissionDeniedError(f"Blocked loopback/local host: {host!r}")
    try:
        ip = ipaddress.ip_address(host)
        mapped = getattr(ip, "ipv4_mapped", None)
        check_ip = mapped if mapped is not None else ip
        if (
            check_ip.is_private
            or check_ip.is_loopback
            or check_ip.is_link_local
            or check_ip.is_reserved
            or check_ip.is_unspecified
            or check_ip.is_multicast
        ):
            raise PermissionDeniedError(f"Blocked non-public IP: {host!r}")
    except ValueError:
        pass  # Domain name, not a raw IP literal
    return raw


def validate_url_dns(url: str) -> str:
    """Validate URL syntax plus DNS resolution to block DNS-rebinding to private/loopback IPs."""
    raw = validate_https_url(url)
    parsed = urlparse(raw)
    host = (parsed.hostname or "").lower().rstrip(".")
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise PermissionDeniedError(f"DNS resolution failed for host {host!r}: {exc}") from exc
    for info in infos:
        addr = info[4][0]
        try:
            ip = ipaddress.ip_address(addr)
        except ValueError:
            continue
        mapped = getattr(ip, "ipv4_mapped", None)
        check_ip = mapped if mapped is not None else ip
        if (
            check_ip.is_private
            or check_ip.is_loopback
            or check_ip.is_link_local
            or check_ip.is_reserved
            or check_ip.is_unspecified
            or check_ip.is_multicast
        ):
            raise PermissionDeniedError(
                f"Blocked DNS-resolved non-public IP {addr!r} for host {host!r}"
            )
    return raw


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
