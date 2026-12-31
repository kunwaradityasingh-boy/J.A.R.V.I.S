"""Configurable application settings for J.A.R.V.I.S. 2.0."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

HARDWARE_PROFILES: dict[str, dict[str, str]] = {
    "low": {"ollama_model": "qwen2.5:1.5b", "whisper_model_size": "tiny"},
    "balanced": {"ollama_model": "qwen2.5:3b", "whisper_model_size": "small"},
    "high": {"ollama_model": "qwen2.5:7b", "whisper_model_size": "medium"},
}


def detect_hardware_profile() -> str:
    """Pick a safe default profile based on total system RAM (env override: JARVIS_PROFILE)."""
    env_profile = os.environ.get("JARVIS_PROFILE", "").strip().lower()
    if env_profile in HARDWARE_PROFILES:
        return env_profile
    try:
        import psutil

        total_gb = psutil.virtual_memory().total / (1024**3)
        if total_gb <= 6.5:
            return "low"
        if total_gb >= 24.0:
            return "high"
    except Exception:
        pass
    return "balanced"


def get_profile_preset(profile: str | None = None) -> dict[str, str]:
    """Return recommended Ollama and Whisper model names for the chosen profile."""
    name = (profile or detect_hardware_profile()).strip().lower()
    return dict(HARDWARE_PROFILES.get(name, HARDWARE_PROFILES["balanced"]))


def _default_data_dir() -> Path:
    env_dir = os.environ.get("JARVIS_DATA_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class JarvisConfig:
    """Centralized, portable configuration (no hardcoded drive paths)."""

    data_dir: Path
    db_path: Path
    docs_dir: Path
    models_dir: Path
    routines_path: Path
    logs_dir: Path
    ollama_host: str
    ollama_model: str
    ollama_vision_model: str
    whisper_model_size: str
    max_history_messages: int
    max_agent_steps: int

    @classmethod
    def from_env(cls) -> JarvisConfig:
        """Build configuration from environment variables with safe defaults."""
        data_dir = _default_data_dir()
        ollama_host = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
        preset = get_profile_preset()
        return cls(
            data_dir=data_dir,
            db_path=data_dir / "jarvis_memory.db",
            docs_dir=data_dir / "docs",
            models_dir=data_dir / "models",
            routines_path=data_dir / "commands.json",
            logs_dir=data_dir / "logs",
            ollama_host=ollama_host,
            ollama_model=os.environ.get("JARVIS_OLLAMA_MODEL", preset["ollama_model"]),
            ollama_vision_model=os.environ.get("JARVIS_VISION_MODEL", "moondream"),
            whisper_model_size=os.environ.get("JARVIS_WHISPER_SIZE", preset["whisper_model_size"]),
            max_history_messages=int(os.environ.get("JARVIS_MAX_HISTORY", "20")),
            max_agent_steps=int(os.environ.get("JARVIS_MAX_AGENT_STEPS", "5")),
        )

    def ensure_directories(self) -> None:
        """Create required runtime directories if they do not exist."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.docs_dir.mkdir(parents=True, exist_ok=True)
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)


def get_config() -> JarvisConfig:
    """Return a fresh JarvisConfig resolved from the current environment."""
    return JarvisConfig.from_env()
