"""Tests for Sections 9 (Productivity), 10 (Proactive), and 11 (Security)."""

from jarvis.proactive import ProactiveMonitor
from jarvis.security import DeviceAuthManager, EmergencyStop, RateLimiter
from jarvis.tools.productivity import ProductivityManager


def test_productivity_manager():
    pm = ProductivityManager()
    pm.add_task("t1", "Finish JARVIS 3.0")
    assert "1 pending tasks" in pm.daily_briefing()
    assert pm.habits.check_in("coding") == 1
    assert pm.complete_task("t1") is True
    assert "0 pending tasks" in pm.daily_briefing()


def test_proactive_monitor_thresholds_and_cooldown():
    mon = ProactiveMonitor()
    alerts = mon.evaluate(
        {"battery_percent": 10.0, "power_plugged": False, "cpu_percent": 95.0, "ram_percent": 50.0, "disk_percent": 60.0},
        now=1000.0,
    )
    assert len(alerts) == 2
    assert mon.evaluate({"battery_percent": 10.0, "power_plugged": False}, now=1010.0) == []


def test_device_auth_rate_limiter_and_emergency_stop():
    auth = DeviceAuthManager()
    tok = auth.pair_device("android-1", "Pixel", role="mobile")
    assert auth.verify("android-1", tok) is not None
    assert auth.revoke("android-1") is True
    assert auth.verify("android-1", tok) is None

    rl = RateLimiter(max_requests=2, window_sec=60.0)
    assert rl.allow("u1", now=1.0) is True
    assert rl.allow("u1", now=2.0) is True
    assert rl.allow("u1", now=3.0) is False

    estop = EmergencyStop()
    estop.trigger()
    assert estop.triggered is True
