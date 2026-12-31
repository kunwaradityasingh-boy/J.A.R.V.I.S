"""Backup helper for J.A.R.V.I.S. memory database with vetted AES-256-GCM encryption."""

from __future__ import annotations

import argparse
import base64
import os
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from jarvis.core.config import get_config
from jarvis.memory.knowledge_graph import backup_database

_MAGIC = b"JVAEAD2"  # Versioned AES-256-GCM envelope
_SALT_LEN = 16
_NONCE_LEN = 12


def _derive_key(passphrase: str, salt: bytes) -> bytes:
    kdf = Scrypt(salt=salt, length=32, n=2**14, r=8, p=1)
    return kdf.derive(passphrase.encode("utf-8"))


def encrypt_bytes(data: bytes, passphrase: str) -> bytes:
    """Encrypt bytes using vetted AES-256-GCM with Scrypt key derivation."""
    salt = os.urandom(_SALT_LEN)
    nonce = os.urandom(_NONCE_LEN)
    key = _derive_key(passphrase, salt)
    ciphertext = AESGCM(key).encrypt(nonce, data, _MAGIC + salt)
    return _MAGIC + salt + nonce + ciphertext


def decrypt_bytes(blob: bytes, passphrase: str) -> bytes:
    """Decrypt and authenticate an AES-256-GCM backup envelope."""
    header_len = len(_MAGIC) + _SALT_LEN + _NONCE_LEN
    if not blob.startswith(_MAGIC) or len(blob) < header_len + 16:
        raise ValueError("Invalid encrypted backup format.")
    salt = blob[len(_MAGIC) : len(_MAGIC) + _SALT_LEN]
    nonce = blob[len(_MAGIC) + _SALT_LEN : header_len]
    ciphertext = blob[header_len:]
    key = _derive_key(passphrase, salt)
    try:
        return AESGCM(key).decrypt(nonce, ciphertext, _MAGIC + salt)
    except Exception as exc:
        raise ValueError("Backup passphrase incorrect or file corrupted.") from exc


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
        enc_path.write_bytes(base64.b64encode(encrypt_bytes(dst.read_bytes(), secret)))
        dst.unlink(missing_ok=True)
        return enc_path
    return dst


def main() -> None:
    parser = argparse.ArgumentParser(description="Backup J.A.R.V.I.S. SQLite database.")
    parser.add_argument("--encrypt", action="store_true", help="Encrypt the backup using AES-256-GCM.")
    parser.add_argument("--passphrase", default="", help="Optional passphrase (or use JARVIS_BACKUP_PASSPHRASE).")
    args = parser.parse_args()
    try:
        dst = create_backup(encrypt=args.encrypt, passphrase=args.passphrase)
        print(f"Backup created at {dst}")
    except (FileNotFoundError, ValueError) as exc:
        print(str(exc))


if __name__ == "__main__":
    main()
