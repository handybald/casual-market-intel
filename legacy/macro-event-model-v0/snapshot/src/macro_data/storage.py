from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def persist_raw_json(payload: Any, directory: Path, prefix: str) -> Path:
    """Write an immutable, timestamped raw response and return its path."""
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    path = directory / f"{prefix}_{stamp}.json"
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))

