"""Action Receipts with dry-run preview and rollback snapshot for modifying tools."""

from __future__ import annotations

import hashlib
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from jarvis.memory.db import MemoryStore
from jarvis.tools.permissions import RiskTier


@dataclass(frozen=True)
class ActionReceipt:
    timestamp: str
    tool_name: str
    risk_tier: int
    target: str
    sha256_hash: str
    dry_run: bool
    snapshot_path: str = ""


def _file_sha256(path: Path) -> str:
    if not path.exists() or not path.is_file():
        return hashlib.sha256(str(path).encode("utf-8")).hexdigest()
    return hashlib.sha256(path.read_bytes()).hexdigest()


def create_rollback_snapshot(target: Path | str, snapshots_dir: Path | str) -> Path | None:
    """Create a rollback backup copy of an existing file before modifying it."""
    src = Path(target)
    if not src.exists() or not src.is_file():
        return None
    dst_dir = Path(snapshots_dir)
    dst_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    dst = dst_dir / f"{src.name}.{stamp}.bak"
    shutil.copy2(src, dst)
    return dst


def issue_action_receipt(
    tool_name: str,
    tier: RiskTier,
    target: str,
    *,
    dry_run: bool = False,
    snapshot_path: str = "",
    memory: MemoryStore | None = None,
    device_id: str = "pc-local",
) -> ActionReceipt:
    """Generate a SHA-256 Action Receipt and persist it in hash-chained audit_logs."""
    ts = datetime.now(timezone.utc).isoformat()
    digest = _file_sha256(Path(target))
    receipt = ActionReceipt(
        timestamp=ts,
        tool_name=tool_name,
        risk_tier=int(tier),
        target=target,
        sha256_hash=digest,
        dry_run=dry_run,
        snapshot_path=snapshot_path,
    )
    if memory is not None:
        memory.log_tool_execution(
            device_id=device_id,
            tool_name=tool_name,
            risk_tier=int(tier),
            args={"target": target, "sha256": digest, "dry_run": dry_run, "snapshot": snapshot_path},
            approved=not dry_run,
            status="dry_run" if dry_run else "receipt_issued",
        )
    return receipt
