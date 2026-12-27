"""Task 4 tests: ensure no hardcoded D:\\JARVIS paths remain in Python runtime files."""

from pathlib import Path

from jarvis.core.config import get_config


def test_no_hardcoded_d_jarvis_paths_in_runtime_modules():
    root = Path(__file__).resolve().parents[1]
    targets = [
        root / "jarvis.py",
        root / "jarvis_app.py",
        root / "jarvis_features.py",
        root / "jarvis_pro.py",
        root / "jarvis_web.py",
    ]
    for path in targets:
        text = path.read_text(encoding="utf-8")
        assert r'r"D:\JARVIS' not in text, f"Hardcoded D:\\JARVIS path found in {path.name}"


def test_config_uses_jarvis_data_dir_for_all_paths(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    cfg = get_config()
    assert cfg.db_path == tmp_path.resolve() / "jarvis_memory.db"
    assert cfg.docs_dir == tmp_path.resolve() / "docs"
    assert cfg.models_dir == tmp_path.resolve() / "models"
    assert cfg.routines_path == tmp_path.resolve() / "commands.json"
