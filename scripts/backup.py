"""Backup helper for J.A.R.V.I.S. memory database with optional encryption."""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import os
from pathlib import Path

from jarvis.core.config import get_config
from jarvis.memory.knowledge_graph import backup_database


def _derive_keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hmac.new(key, nonce + counter.to_bytes(8, "big"), hashlib.sha256).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def encrypt_bytes(data: bytes, passphrase: str) -> bytes:
    """Encrypt backup bytes with authenticated stream cipher (stdlib-only fallback)."""
    salt = os.urandom(16)
    nonce = os.urandom(16)
    key = hashlib.scrypt(passphrase.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)
    stream = _derive_keystream(key, nonce, len(data))
    ciphertext = bytes(a ^ b for a, b in zip(data, stream))
    tag = hmac.new(key, salt + nonce + ciphertext, hashlib.sha256).digest()
    return b"JVENC1" + salt + nonce + tag + ciphertext


def decrypt_bytes(blob: bytes, passphrase: str) -> bytes:
    """Decrypt bytes produced by encrypt_bytes() and verify integrity tag."""
    if not blob.startswith(b"JVENC1") or len(blob) < 70:
        raise ValueError("Invalid encrypted backup format.")
    salt = blob[6:22]
    nonce = blob[22:38]
    tag = blob[38:70]
    ciphertext = blob[70:]
    key = hashlib.scrypt(passphrase.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)
    expected = hmac.new(key, salt + nonce + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected):
        raise ValueError("Backup passphrase incorrect or file corrupted.")
    stream = _derive_keystream(key, nonce, len(ciphertext))
    return bytes(a ^ b for a, b in zip(ciphertext, stream))


def create_backup(encrypt: bool = False, passphrase: str = "") -> Path:
    cfg = get_config()
    if not cfg.db_path.exists():
        raise FileNotFoundError(f"No database found at {cfg.db_path}")
    dst = backup_database(cfg.db_path, cfg.data_dir / "backups")
    if encrypt:
        secret = passphrase or os.environ.get("JARVIS_BACKUP_PASSPHRASE", "").strip()
        if not secret:
            raise ValueError("Set JARVIS_BACKUP_PASSPHRASE or pass --passphrase when using --encrypt.")
        enc_path = dst.with_suffix(dst.suffix + ".enc")
        enc_bytes = encrypt_bytes(dst.read_bytes(), secret)
        enc_path.write_bytes(base64.b64encode(enc_bytes))
        dst.unlink(missing_ok=True)
        return enc_path
    return dst


def main() -> None:
    parser = argparse.ArgumentParser(description="Backup J.A.R.V.I.S. SQLite database.")
    parser.add_argument("--encrypt", action="store_true", help="Encrypt the backup file.")
    parser.add_argument("--passphrase", default="", help="Optional passphrase (or use JARVIS_BACKUP_PASSPHRASE).")
    args = parser.parse_args()
    try:
        dst = create_backup(encrypt=args.encrypt, passphrase=args.passphrase)
        print(f"Backup created at {dst}")
    except (FileNotFoundError, ValueError) as exc:
        print(str(exc))


if __name__ == "__main__":
    main()
