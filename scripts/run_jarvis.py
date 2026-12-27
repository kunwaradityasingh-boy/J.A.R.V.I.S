"""Single-command launcher for J.A.R.V.I.S. (API Gateway + Desktop UI)."""

from __future__ import annotations

import argparse
import os
import secrets
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="Launch J.A.R.V.I.S. with a single command.")
    parser.add_argument("--cli", action="store_true", help="Launch Voice CLI instead of Desktop GUI.")
    parser.add_argument("--no-telegram", action="store_true", help="Skip starting the Telegram bot runner.")
    parser.add_argument("--check", action="store_true", help="Verify environment and exit.")
    args = parser.parse_args()

    if not os.environ.get("JARVIS_API_TOKEN"):
        os.environ["JARVIS_API_TOKEN"] = secrets.token_urlsafe(24)

    sys.path.insert(0, str(ROOT_DIR))
    from jarvis.core.config import get_config
    from jarvis.memory.db import MemoryStore
    import requests

    cfg = get_config()
    if not os.environ.get("JARVIS_DATA_DIR") and Path(r"D:\JARVIS").exists() and cfg.data_dir != Path(r"D:\JARVIS").resolve():
        print(f"[INFO] Using data dir {cfg.data_dir}. Set JARVIS_DATA_DIR=D:\\JARVIS to use legacy data.")
    cfg.ensure_directories()
    store = MemoryStore(cfg.db_path)
    store.close()

    try:
        requests.get(f"{cfg.ollama_host}/api/tags", timeout=3).raise_for_status()
    except Exception:
        print(f"[WARN] Ollama not reachable at {cfg.ollama_host}. Start 'ollama serve' if needed.")

    if args.check:
        tg_ready = bool(
            os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
            and os.environ.get("TELEGRAM_ALLOWED_CHAT_ID", "").strip()
        )
        print(f"J.A.R.V.I.S. launcher ready. (Telegram configured: {tg_ready})")
        return 0

    python_exe = sys.executable
    api_proc = subprocess.Popen(
        [python_exe, "-m", "uvicorn", "jarvis.api.gateway:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(ROOT_DIR),
    )

    tg_proc: subprocess.Popen[bytes] | None = None
    has_tg = bool(
        os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
        and os.environ.get("TELEGRAM_ALLOWED_CHAT_ID", "").strip()
    )
    if has_tg and not args.no_telegram:
        print("[INFO] Starting Telegram bot runner (@kunwar_jarvis_bot / configured bot)...")
        tg_proc = subprocess.Popen(
            [python_exe, str(ROOT_DIR / "scripts" / "run_telegram.py")],
            cwd=str(ROOT_DIR),
        )
    elif not args.no_telegram:
        print("[INFO] Telegram env vars not set; skipping Telegram bot runner.")

    target_script = "jarvis.py" if args.cli else "jarvis_app.py"
    try:
        ui_proc = subprocess.run([python_exe, str(ROOT_DIR / target_script)], cwd=str(ROOT_DIR))
        return ui_proc.returncode
    except KeyboardInterrupt:
        return 0
    finally:
        for proc in (tg_proc, api_proc):
            if proc is not None and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
