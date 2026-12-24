"""Personal Knowledge Graph, memory categorization, importance scoring, and backup."""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class MemoryCategory(str, Enum):
    PROFILE = "profile"
    CONVERSATION = "conversation"
    PROJECT = "project"
    TASK = "task"
    KNOWLEDGE = "knowledge"
    SEMANTIC = "semantic"
    EPISODIC = "episodic"


@dataclass
class MemoryItem:
    id: str
    category: MemoryCategory
    content: str
    importance: float = 0.5
    tags: list[str] = field(default_factory=list)


class PersonalKnowledgeGraph:
    """In-memory + JSON-exportable graph linking projects, tasks, notes, and entities."""

    def __init__(self):
        self.nodes: dict[str, MemoryItem] = {}
        self.edges: list[tuple[str, str, str]] = []  # (src_id, relation, dst_id)

    def add_node(self, item: MemoryItem) -> None:
        self.nodes[item.id] = item

    def edit_node(self, node_id: str, new_content: str, importance: float | None = None) -> bool:
        if node_id not in self.nodes:
            return False
        self.nodes[node_id].content = new_content
        if importance is not None:
            self.nodes[node_id].importance = max(0.0, min(1.0, importance))
        return True

    def delete_node(self, node_id: str) -> bool:
        if node_id not in self.nodes:
            return False
        del self.nodes[node_id]
        self.edges = [e for e in self.edges if e[0] != node_id and e[2] != node_id]
        return True

    def link(self, src_id: str, relation: str, dst_id: str) -> None:
        if src_id in self.nodes and dst_id in self.nodes:
            self.edges.append((src_id, relation, dst_id))

    def query_by_category(self, category: MemoryCategory) -> list[MemoryItem]:
        items = [n for n in self.nodes.values() if n.category == category]
        return sorted(items, key=lambda i: i.importance, reverse=True)

    def export_json(self, path: Path | str) -> Path:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "nodes": [
                {
                    "id": n.id,
                    "category": n.category.value,
                    "content": n.content,
                    "importance": n.importance,
                    "tags": n.tags,
                }
                for n in self.nodes.values()
            ],
            "edges": self.edges,
        }
        out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return out


def backup_database(db_path: Path | str, backup_dir: Path | str) -> Path:
    """Create a safe file backup of the SQLite memory database."""
    src = Path(db_path)
    dst_dir = Path(backup_dir)
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / f"{src.stem}.backup{src.suffix}"
    shutil.copy2(src, dst)
    return dst
