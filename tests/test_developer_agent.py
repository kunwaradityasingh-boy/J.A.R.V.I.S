"""Tests for Section 6 Developer Assistant."""

import pytest

from jarvis.agents import DeveloperAssistant
from jarvis.core.exceptions import PermissionDeniedError


def test_analyze_project_and_guarded_terminal(tmp_path):
    (tmp_path / "app.py").write_text("print('hi')", encoding="utf-8")
    (tmp_path / "Dockerfile").write_text("FROM python:3.11", encoding="utf-8")
    (tmp_path / "tests").mkdir()

    dev = DeveloperAssistant()
    summary = dev.analyze_project(tmp_path)
    assert summary.languages.get("Python") == 1
    assert summary.has_docker is True
    assert summary.has_k8s is False
    assert summary.has_tests is True

    with pytest.raises(PermissionDeniedError):
        dev.git_read(tmp_path, subcommand="push")

    with pytest.raises(PermissionDeniedError):
        dev.run_terminal(["python", "--version"], cwd=tmp_path, confirmed=False)

    out = dev.run_terminal(["python", "--version"], cwd=tmp_path, confirmed=True)
    assert "Python" in out
