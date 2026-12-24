"""Section 6: Developer Assistant — Repo analysis, Git status, and guarded terminal."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from jarvis.tools.permissions import PermissionGuard, RiskTier

_EXT_TO_LANG = {
    ".py": "Python",
    ".java": "Java",
    ".c": "C",
    ".cpp": "C++",
    ".js": "JavaScript",
    ".jsx": "React",
    ".ts": "TypeScript",
    ".tsx": "React/TS",
}

_SAFE_GIT_SUBCOMMANDS = frozenset({"status", "branch", "log", "diff"})


@dataclass(frozen=True)
class ProjectSummary:
    root: Path
    languages: dict[str, int]
    has_docker: bool
    has_k8s: bool
    has_tests: bool


class DeveloperAssistant:
    """Safe developer assistant for repo inspection, Git, and guarded commands."""

    def __init__(self, guard: PermissionGuard | None = None):
        self.guard = guard or PermissionGuard()

    def analyze_project(self, root: Path | str) -> ProjectSummary:
        """Analyze project languages, containerization, and test presence."""
        root_path = Path(root).resolve()
        langs: dict[str, int] = {}
        has_docker = (root_path / "Dockerfile").exists() or (root_path / "docker-compose.yml").exists()
        has_k8s = (root_path / "k8s").is_dir() or (root_path / "kubernetes").is_dir()
        has_tests = (root_path / "tests").is_dir()

        for path in root_path.rglob("*"):
            if not path.is_file() or ".venv" in path.parts or ".git" in path.parts:
                continue
            lang = _EXT_TO_LANG.get(path.suffix.lower())
            if lang:
                langs[lang] = langs.get(lang, 0) + 1

        return ProjectSummary(
            root=root_path,
            languages=langs,
            has_docker=has_docker,
            has_k8s=has_k8s,
            has_tests=has_tests,
        )

    def git_read(self, repo_path: Path | str, subcommand: str = "status") -> str:
        """Run read-only git inspection commands safely."""
        if subcommand not in _SAFE_GIT_SUBCOMMANDS:
            self.guard.check(f"git {subcommand}", RiskTier.DESTRUCTIVE, confirmed=False)
        args = ["git", "-C", str(Path(repo_path).resolve()), subcommand]
        if subcommand == "log":
            args.extend(["-n", "5", "--oneline"])
        res = subprocess.run(args, capture_output=True, text=True, check=False, timeout=15)
        return res.stdout.strip() or res.stderr.strip()

    def run_terminal(self, command: list[str], cwd: Path | str, confirmed: bool = False) -> str:
        """Execute a terminal command only after explicit Tier 3 confirmation."""
        self.guard.check("run_terminal", RiskTier.DESTRUCTIVE, confirmed=confirmed)
        res = subprocess.run(command, cwd=str(Path(cwd).resolve()), capture_output=True, text=True, check=False, timeout=30)
        return res.stdout.strip() or res.stderr.strip()
