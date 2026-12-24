"""Sections 15 & 16: Cross-Device Sync, Plugin Ecosystem, and Workflow Builder."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class SyncPacket:
    device_id: str
    session_id: str
    payload: dict[str, Any]


class CrossDeviceSync:
    """Manages synchronized state across PC, Android, Tablet, and Web."""

    def __init__(self):
        self.device_states: dict[str, dict[str, Any]] = {}

    def push_state(self, packet: SyncPacket) -> None:
        self.device_states[packet.device_id] = {
            "session_id": packet.session_id,
            **packet.payload,
        }

    def get_state(self, device_id: str) -> dict[str, Any]:
        return self.device_states.get(device_id, {})


class PluginRegistry:
    """Custom plugin ecosystem for J.A.R.V.I.S. 3.0."""

    def __init__(self):
        self._plugins: dict[str, Callable[..., Any]] = {}

    def register(self, name: str, fn: Callable[..., Any]) -> None:
        self._plugins[name] = fn

    def list_plugins(self) -> list[str]:
        return sorted(self._plugins.keys())

    def run(self, name: str, *args: Any, **kwargs: Any) -> Any:
        if name not in self._plugins:
            raise KeyError(f"Plugin not found: {name!r}")
        return self._plugins[name](*args, **kwargs)


@dataclass
class Workflow:
    name: str
    steps: list[str] = field(default_factory=list)
