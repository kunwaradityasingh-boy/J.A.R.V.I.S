"""Tests for Section 3 (Memory KG), Section 4 (Vision Privacy), and Section 5 (PC Automation)."""

import pytest

from jarvis.core.exceptions import PermissionDeniedError
from jarvis.memory.knowledge_graph import (
    MemoryCategory,
    MemoryItem,
    PersonalKnowledgeGraph,
    backup_database,
)
from jarvis.tools.filesystem import SafeFileManager
from jarvis.tools.system import get_system_metrics
from jarvis.vision.screen import VisionPrivacyManager


def test_knowledge_graph_crud_export_and_backup(tmp_path):
    kg = PersonalKnowledgeGraph()
    kg.add_node(MemoryItem(id="p1", category=MemoryCategory.PROJECT, content="JARVIS 3.0", importance=0.9))
    kg.add_node(MemoryItem(id="t1", category=MemoryCategory.TASK, content="Add Vision", importance=0.7))
    kg.link("p1", "has_task", "t1")

    assert kg.edit_node("t1", "Add Vision & OCR", importance=0.8) is True
    assert len(kg.query_by_category(MemoryCategory.PROJECT)) == 1

    exported = kg.export_json(tmp_path / "kg.json")
    assert exported.exists()

    assert kg.delete_node("t1") is True
    assert len(kg.edges) == 0

    db_file = tmp_path / "jarvis_memory.db"
    db_file.write_text("dummy", encoding="utf-8")
    bak = backup_database(db_file, tmp_path / "backups")
    assert bak.exists()


def test_vision_privacy_controls():
    vp = VisionPrivacyManager()
    with pytest.raises(PermissionDeniedError):
        vp.require_screen()
    with pytest.raises(PermissionDeniedError):
        vp.require_camera()
    vp.screen_allowed = True
    vp.require_screen()


def test_safe_file_manager_and_system_metrics(tmp_path):
    fm = SafeFileManager(tmp_path)
    fm.create_folder("notes")
    sample = tmp_path / "notes" / "todo.txt"
    sample.write_text("test", encoding="utf-8")

    assert len(fm.search_files("*.txt")) == 1
    fm.copy_file("notes/todo.txt", "notes/todo_copy.txt")
    assert (tmp_path / "notes" / "todo_copy.txt").exists()

    with pytest.raises(PermissionDeniedError):
        fm.create_folder("../../outside")

    metrics = get_system_metrics()
    assert "cpu_percent" in metrics and "ram_percent" in metrics and "disk_percent" in metrics
