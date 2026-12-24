"""Section 10: Proactive Intelligence — Configurable system & deadline alerts."""

from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass(frozen=True)
class AlertThresholds:
    battery_min_percent: float = 15.0
    cpu_max_percent: float = 90.0
    ram_max_percent: float = 90.0
    disk_max_percent: float = 92.0
    cooldown_sec: float = 600.0


class ProactiveMonitor:
    """Evaluates system metrics against thresholds with cooldowns."""

    def __init__(self, thresholds: AlertThresholds | None = None):
        self.thresholds = thresholds or AlertThresholds()
        self._last_fired: dict[str, float] = {}

    def evaluate(self, metrics: dict[str, float | None], now: float | None = None) -> list[str]:
        ts = now if now is not None else time.time()
        alerts: list[str] = []

        bat = metrics.get("battery_percent")
        plugged = metrics.get("power_plugged")
        if bat is not None and not plugged and bat <= self.thresholds.battery_min_percent:
            if self._can_fire("battery", ts):
                alerts.append(f"Low battery alert: {bat}% remaining.")

        cpu = metrics.get("cpu_percent")
        if cpu is not None and cpu >= self.thresholds.cpu_max_percent:
            if self._can_fire("cpu", ts):
                alerts.append(f"High CPU usage alert: {cpu}%.")

        ram = metrics.get("ram_percent")
        if ram is not None and ram >= self.thresholds.ram_max_percent:
            if self._can_fire("ram", ts):
                alerts.append(f"High RAM usage alert: {ram}%.")

        disk = metrics.get("disk_percent")
        if disk is not None and disk >= self.thresholds.disk_max_percent:
            if self._can_fire("disk", ts):
                alerts.append(f"Low storage alert: {disk}% disk used.")

        return alerts

    def _can_fire(self, key: str, now: float) -> bool:
        last = self._last_fired.get(key, 0.0)
        if now - last >= self.thresholds.cooldown_sec:
            self._last_fired[key] = now
            return True
        return False
