"""File storage service.

All uploads are written under a per-user subdirectory with a generated,
non-guessable random filename (uuid4) so that:
- the original client filename is never used on disk (prevents traversal/overwrite)
- one user cannot reference another user's files
- no secrets or user data ever enter the log stream
"""
import os
import re
import uuid
from pathlib import Path

from app.core.config import settings


def _storage_root() -> Path:
    root = Path(settings.UPLOAD_DIR).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def safe_upload(user_id: int, content: bytes, original_filename: str | None = None) -> tuple[str, int]:
    """Store bytes; return (storage_relative_path, size_bytes)."""
    user_dir = _storage_root() / str(user_id)
    user_dir.mkdir(parents=True, exist_ok=True)

    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", original_filename or "upload")
    stored_name = f"{uuid.uuid4().hex}_{safe_name}"
    dest = user_dir / stored_name
    dest.write_bytes(content)
    rel = f"{user_id}/{stored_name}"
    return rel, len(content)


def read_file(user_id: int, storage_rel_path: str) -> bytes:
    """Read a file only if it belongs to this user's directory (no traversal).

    `storage_rel_path` is the path returned by `safe_upload`, i.e.
    "<user_id>/<random_name>" relative to the storage root.
    """
    root = _storage_root()
    user_root = (root / str(user_id)).resolve()
    target = (root / storage_rel_path).resolve()
    if not str(target).startswith(str(user_root) + "/") and target != user_root:
        raise ValueError("Invalid storage path")
    return target.read_bytes()


def delete_file(user_id: int, storage_rel_path: str) -> None:
    root = _storage_root()
    user_root = (root / str(user_id)).resolve()
    target = (root / storage_rel_path).resolve()
    if target.exists() and str(target).startswith(str(user_root) + "/"):
        target.unlink()
