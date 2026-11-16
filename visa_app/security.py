"""File validation — magic-byte checks + safe filenames."""

from __future__ import annotations

import secrets
import string

MAGIC_SIGNATURES = {
    ".pdf": [b"%PDF-"],
    ".jpg": [b"\xff\xd8\xff"],
    ".jpeg": [b"\xff\xd8\xff"],
    ".png": [b"\x89PNG\r\n\x1a\n"],
}


def detect_real_extension(head: bytes, allowed: list[str]) -> str | None:
    for ext in allowed:
        for sig in MAGIC_SIGNATURES.get(ext, []):
            if head.startswith(sig):
                return ext
    return None


def safe_filename(original: str, extension: str) -> str:
    alphabet = string.ascii_letters + string.digits
    stem = "".join(secrets.choice(alphabet) for _ in range(24))
    return f"{stem}{extension}"
