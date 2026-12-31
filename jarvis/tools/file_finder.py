"""Phase 4: Safe File Finder (scoped roots, safe extensions only) & WhatsApp draft."""

from __future__ import annotations

import os
import urllib.parse
import webbrowser
from pathlib import Path

from jarvis.core.exceptions import PermissionDeniedError
from jarvis.tools.permissions import validate_https_url

ALLOWED_OPEN_EXTENSIONS = frozenset(
    {".pdf", ".docx", ".pptx", ".txt", ".png", ".jpg", ".jpeg", ".webp", ".bmp"}
)


def default_search_roots(docs_dir: Path | str) -> list[Path]:
    """Only Documents, Downloads, and the JARVIS notes folder."""
    home = Path.home()
    roots = [home / "Documents", home / "Downloads", Path(docs_dir)]
    return [r.resolve() for r in roots if r.exists()]


def find_safe_files(query: str, roots: list[Path], limit: int = 10) -> list[Path]:
    """Find files matching query strictly inside allowed roots and safe extensions."""
    needle = query.strip().lower()
    if not needle:
        return []
    matches: list[Path] = []
    for root in roots:
        resolved_root = root.resolve()
        if not resolved_root.exists():
            continue
        for path in resolved_root.rglob("*"):
            if not path.is_file():
                continue
            resolved_path = path.resolve()
            if resolved_path != resolved_root and resolved_root not in resolved_path.parents:
                continue
            if resolved_path.suffix.lower() not in ALLOWED_OPEN_EXTENSIONS:
                continue
            if needle in resolved_path.name.lower():
                matches.append(resolved_path)
                if len(matches) >= limit:
                    return matches
    return matches


def open_safe_file(path: Path | str, roots: list[Path]) -> str:
    """Open a file only if it is inside allowed roots and has a safe extension."""
    target = Path(path).resolve()
    if target.suffix.lower() not in ALLOWED_OPEN_EXTENSIONS:
        raise PermissionDeniedError(
            f"Blocked opening non-document/executable file type: {target.suffix!r}"
        )
    allowed = any(target == r.resolve() or r.resolve() in target.parents for r in roots)
    if not allowed:
        raise PermissionDeniedError(f"File is outside allowed folders: {target}")
    if hasattr(os, "startfile"):
        os.startfile(str(target))
    else:
        webbrowser.open(target.as_uri())
    return f"Opened {target.name}, Aditya Sir."


def build_whatsapp_draft_url(message: str, phone: str = "") -> str:
    """Return a WhatsApp draft URL (opens chat pre-filled; NEVER sends automatically)."""
    digits = "".join(ch for ch in phone if ch.isdigit())
    encoded_msg = urllib.parse.quote(message.strip(), safe="")
    if digits:
        url = f"https://web.whatsapp.com/send?phone={digits}&text={encoded_msg}"
    else:
        url = f"https://web.whatsapp.com/send?text={encoded_msg}"
    return validate_https_url(url)
