"""Tests for Sections 12-16 (Desktop, Web, Android scaffolds & Ecosystem)."""

from pathlib import Path

from jarvis.integrations import CrossDeviceSync, PluginRegistry, SyncPacket, Workflow


def test_app_scaffolds_exist():
    root = Path(__file__).resolve().parents[1]
    assert (root / "apps" / "desktop" / "main.py").exists()
    assert (root / "apps" / "web" / "src" / "App.tsx").exists()
    assert (root / "apps" / "android" / "app" / "src" / "main" / "java" / "com" / "jarvis" / "companion" / "MainActivity.kt").exists()


def test_cross_device_sync_and_plugins():
    sync = CrossDeviceSync()
    sync.push_state(SyncPacket(device_id="android-1", session_id="s1", payload={"battery": 85}))
    assert sync.get_state("android-1")["battery"] == 85

    plugins = PluginRegistry()
    plugins.register("greet", lambda name: f"Hello {name}")
    assert plugins.list_plugins() == ["greet"]
    assert plugins.run("greet", "Sir") == "Hello Sir"

    wf = Workflow(name="morning", steps=["briefing", "weather"])
    assert len(wf.steps) == 2
