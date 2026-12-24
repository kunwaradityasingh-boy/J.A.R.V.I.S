"""Section 5: System monitoring (CPU, RAM, Battery, Storage, Network) & safe app launch."""

from __future__ import annotations

import subprocess
from typing import Any

import psutil

from jarvis.tools.permissions import PermissionGuard


def get_system_metrics() -> dict[str, Any]:
    """Return CPU, RAM, storage, network, and battery metrics."""
    cpu = psutil.cpu_percent(interval=0.1)
    ram = psutil.virtual_memory().percent
    disk = psutil.disk_usage("/").percent
    net = psutil.net_io_counters()
    bat = psutil.sensors_battery()
    return {
        "cpu_percent": cpu,
        "ram_percent": ram,
        "disk_percent": disk,
        "bytes_sent": net.bytes_sent,
        "bytes_recv": net.bytes_recv,
        "battery_percent": bat.percent if bat else None,
        "power_plugged": bat.power_plugged if bat else None,
    }


def launch_allowlisted_app(app_name: str, guard: PermissionGuard | None = None) -> str:
    """Launch an application only if it passes the PermissionGuard allowlist."""
    active_guard = guard or PermissionGuard()
    safe_app = active_guard.validate_app(app_name)
    subprocess.Popen(["cmd", "/c", "start", "", safe_app], shell=False)
    return f"Launched {safe_app}, Sir."
