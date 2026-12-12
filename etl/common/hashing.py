"""Deterministic SHA-256 hashing utilities for lineage and change detection."""

import hashlib
import json
from pathlib import Path
from typing import Any


def compute_record_hash(payload: dict[str, Any], *, ignore_keys: set[str] | None = None) -> str:
    """Compute a stable SHA-256 hex digest over normalized dictionary contents."""
    excluded = ignore_keys or set()
    clean_items = {k: v for k, v in payload.items() if k not in excluded}
    canonical = json.dumps(clean_items, sort_keys=True, default=str, ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compute_file_checksum(file_path: Path) -> str:
    """Compute SHA-256 hex digest for a file in streaming chunks."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()
