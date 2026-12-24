"""Phase 1 baseline unit tests for jarvis.core."""

import logging
from pathlib import Path

from jarvis.core import (
    ConfigError,
    JarvisConfig,
    JarvisError,
    LLMConnectionError,
    PermissionDeniedError,
    ToolExecutionError,
    get_config,
    get_logger,
    setup_logging,
)


def test_config_respects_jarvis_data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    cfg = get_config()
    assert cfg.data_dir == tmp_path.resolve()
    assert cfg.db_path == tmp_path.resolve() / "jarvis_memory.db"
    assert cfg.docs_dir == tmp_path.resolve() / "docs"
    assert cfg.routines_path == tmp_path.resolve() / "commands.json"

    cfg.ensure_directories()
    assert cfg.docs_dir.is_dir()
    assert cfg.models_dir.is_dir()
    assert cfg.logs_dir.is_dir()


def test_config_env_overrides(monkeypatch):
    monkeypatch.setenv("OLLAMA_HOST", "http://127.0.0.1:11435/")
    monkeypatch.setenv("JARVIS_MAX_AGENT_STEPS", "3")
    cfg = JarvisConfig.from_env()
    assert cfg.ollama_host == "http://127.0.0.1:11435"
    assert cfg.max_agent_steps == 3


def test_logging_setup_creates_log_file(tmp_path):
    logger = setup_logging(logs_dir=tmp_path, level=logging.DEBUG)
    child = get_logger("test")
    child.info("Phase 1 logging check")
    for handler in logger.handlers:
        handler.flush()
        handler.close()
    assert (tmp_path / "jarvis.log").exists()


def test_exception_hierarchy():
    for exc_cls in (ConfigError, PermissionDeniedError, ToolExecutionError, LLMConnectionError):
        assert issubclass(exc_cls, JarvisError)
