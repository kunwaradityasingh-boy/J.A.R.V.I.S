"""Backup helper for J.A.R.V.I.S. memory database."""

from jarvis.core.config import get_config
from jarvis.memory.knowledge_graph import backup_database


def main() -> None:
    cfg = get_config()
    if not cfg.db_path.exists():
        print(f"No database found at {cfg.db_path}")
        return
    dst = backup_database(cfg.db_path, cfg.data_dir / "backups")
    print(f"Backup created at {dst}")


if __name__ == "__main__":
    main()
