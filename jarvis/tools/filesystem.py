"""Section 5: Safe, sandboxed filesystem operations."""

from __future__ import annotations

import shutil
from pathlib import Path

from jarvis.core.exceptions import PermissionDeniedError


class SafeFileManager:
    """File operations strictly confined to a configured base directory."""

    def __init__(self, base_dir: Path | str):
        self.base_dir = Path(base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_safe(self, rel_path: str) -> Path:
        target = (self.base_dir / rel_path).resolve()
        if target != self.base_dir and self.base_dir not in target.parents:
            raise PermissionDeniedError(f"Path escapes sandbox: {rel_path!r}")
        return target

    def create_folder(self, rel_path: str) -> Path:
        folder = self._resolve_safe(rel_path)
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def search_files(self, pattern: str) -> list[Path]:
        return [p for p in self.base_dir.rglob(pattern) if p.is_file()]

    def copy_file(self, src_rel: str, dst_rel: str) -> Path:
        src = self._resolve_safe(src_rel)
        dst = self._resolve_safe(dst_rel)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        return dst

    def move_file(self, src_rel: str, dst_rel: str) -> Path:
        src = self._resolve_safe(src_rel)
        dst = self._resolve_safe(dst_rel)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        return dst
