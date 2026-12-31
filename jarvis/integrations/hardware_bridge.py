"""Disabled-by-default Hardware & Maker Bridge scaffold (Arduino / ESP32 / 3D printer)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from jarvis.core.exceptions import PermissionDeniedError


@dataclass
class HardwareBridgeConfig:
    enabled: bool = False
    allowed_topics: frozenset[str] = field(default_factory=frozenset)
    allowed_ports: frozenset[str] = field(default_factory=frozenset)

    @classmethod
    def from_env(cls) -> HardwareBridgeConfig:
        enabled = os.environ.get("JARVIS_HARDWARE_BRIDGE", "0").strip() == "1"
        topics = frozenset(
            t.strip() for t in os.environ.get("JARVIS_MQTT_ALLOWED_TOPICS", "").split(",") if t.strip()
        )
        ports = frozenset(
            p.strip().upper() for p in os.environ.get("JARVIS_SERIAL_ALLOWED_PORTS", "").split(",") if p.strip()
        )
        return cls(enabled=enabled, allowed_topics=topics, allowed_ports=ports)


class HardwareBridge:
    """Allowlist-gated scaffold for MQTT / Serial telemetry & job notifications."""

    def __init__(self, config: HardwareBridgeConfig | None = None):
        self.config = config or HardwareBridgeConfig.from_env()

    def validate_mqtt_topic(self, topic: str) -> str:
        if not self.config.enabled:
            raise PermissionDeniedError("Hardware bridge is disabled (set JARVIS_HARDWARE_BRIDGE=1 to enable).")
        clean = topic.strip()
        if clean not in self.config.allowed_topics:
            raise PermissionDeniedError(f"MQTT topic {clean!r} is not allowlisted.")
        return clean

    def validate_serial_port(self, port: str) -> str:
        if not self.config.enabled:
            raise PermissionDeniedError("Hardware bridge is disabled (set JARVIS_HARDWARE_BRIDGE=1 to enable).")
        clean = port.strip().upper()
        if clean not in self.config.allowed_ports:
            raise PermissionDeniedError(f"Serial port {clean!r} is not allowlisted.")
        return clean
