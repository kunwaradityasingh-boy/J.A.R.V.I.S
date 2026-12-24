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
    """Global emergency stop flag to halt active agents and sensors."""

    def __init__(self):
        self.triggered: bool = False

    def trigger(self) -> None:
        self.triggered = True

    def reset(self) -> None:
        self.triggered = False
