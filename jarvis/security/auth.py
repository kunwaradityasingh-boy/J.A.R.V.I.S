"""Section 11: Security & Privacy — Device pairing, RBAC, rate limiting, and Emergency Stop."""

from __future__ import annotations

import hashlib
import secrets
import time
from collections import deque
from dataclasses import dataclass


@dataclass
class PairedDevice:
    device_id: str
    name: str
    role: str
    token_hash: str
    revoked: bool = False


class DeviceAuthManager:
    """Manages device-specific tokens, RBAC roles, and token revocation."""

    def __init__(self):
        self._devices: dict[str, PairedDevice] = {}

    @staticmethod
    def _hash_token(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def pair_device(self, device_id: str, name: str, role: str = "user") -> str:
        raw_token = secrets.token_urlsafe(32)
        self._devices[device_id] = PairedDevice(
            device_id=device_id,
            name=name,
            role=role,
            token_hash=self._hash_token(raw_token),
        )
        return raw_token

    def verify(self, device_id: str, raw_token: str) -> PairedDevice | None:
        dev = self._devices.get(device_id)
        if not dev or dev.revoked:
            return None
        if secrets.compare_digest(dev.token_hash, self._hash_token(raw_token)):
            return dev
        return None

    def revoke(self, device_id: str) -> bool:
        if device_id not in self._devices:
            return False
        self._devices[device_id].revoked = True
        return True


class RateLimiter:
    """Sliding-window rate limiter per caller/device."""

    def __init__(self, max_requests: int = 30, window_sec: float = 60.0):
        self.max_requests = max_requests
        self.window_sec = window_sec
        self._hits: dict[str, deque[float]] = {}

    def allow(self, key: str, now: float | None = None) -> bool:
        ts = now if now is not None else time.time()
        q = self._hits.setdefault(key, deque())
        while q and ts - q[0] >= self.window_sec:
            q.popleft()
        if len(q) >= self.max_requests:
            return False
        q.append(ts)
        return True


class EmergencyStop:
    """Global emergency stop flag with lockout state and reason tracking."""

    def __init__(self):
        self.triggered: bool = False
        self.reason: str = ""
        self.triggered_by: str = ""

    def trigger(self, reason: str = "owner_stop", by: str = "owner") -> None:
        self.triggered = True
        self.reason = reason
        self.triggered_by = by

    def reset(self) -> None:
        self.triggered = False
        self.reason = ""
        self.triggered_by = ""


@dataclass(frozen=True)
class ApprovalTicket:
    approval_id: str
    tool_name: str
    params_hash: str
    owner_id: str
    expires_at: float
    used: bool = False


class ApprovalManager:
    """Issues single-use, expiring approvals bound to exact (tool_name, params)."""

    def __init__(self, ttl_sec: float = 120.0):
        self.ttl_sec = ttl_sec
        self._tickets: dict[str, ApprovalTicket] = {}

    @staticmethod
    def hash_params(params: dict) -> str:
        import json

        canonical = json.dumps(params, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def issue(self, tool_name: str, params: dict, *, owner_id: str = "owner", now: float | None = None) -> str:
        ts = now if now is not None else time.time()
        aid = secrets.token_urlsafe(16)
        self._tickets[aid] = ApprovalTicket(
            approval_id=aid,
            tool_name=tool_name,
            params_hash=self.hash_params(params),
            owner_id=owner_id,
            expires_at=ts + self.ttl_sec,
        )
        return aid

    def consume(
        self,
        approval_id: str,
        tool_name: str,
        params: dict,
        *,
        owner_id: str = "owner",
        now: float | None = None,
    ) -> bool:
        ts = now if now is not None else time.time()
        ticket = self._tickets.get(approval_id)
        if not ticket or ticket.used or ticket.expires_at < ts:
            return False
        if ticket.owner_id != owner_id or ticket.tool_name != tool_name:
            return False
        if not secrets.compare_digest(ticket.params_hash, self.hash_params(params)):
            return False
        self._tickets[approval_id] = ApprovalTicket(
            approval_id=ticket.approval_id,
            tool_name=ticket.tool_name,
            params_hash=ticket.params_hash,
            owner_id=ticket.owner_id,
            expires_at=ticket.expires_at,
            used=True,
        )
        return True
