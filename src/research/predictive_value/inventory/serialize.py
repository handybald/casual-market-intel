"""Canonical serialization and SHA-256 fingerprints (§17.2 L-N).

CSV: UTF-8 without BOM, LF line endings, comma separator, one header row, no quoting (fields are
asserted free of comma, quote, CR and LF), booleans true/false, base-10 integers, timestamps
YYYY-MM-DDTHH:MM:SSZ, dates YYYY-MM-DD; an undefined value (only possible in panel_summary.csv for a
panel with no evaluation step) is the empty field. JSON: UTF-8, sorted keys, 2-space indent, LF,
trailing newline, no NaN/Infinity.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from typing import Any, Dict, Iterable, List, Sequence, Tuple

from .errors import InventoryStop

CSV_FILES: Tuple[str, ...] = ("bar_status.csv", "boundaries.csv", "calendar.csv", "counts.csv",
                              "family_status.csv", "panel_eligibility.csv", "panel_summary.csv",
                              "unplaceable.csv")
MANIFEST = "manifest.json"
OUTPUT_FILES: Tuple[str, ...] = CSV_FILES + (MANIFEST,)

HEADERS: Dict[str, Tuple[str, ...]] = {
    "calendar.csv": ("cluster_id", "instant_utc", "group", "ny_date", "families_present", "is_eval_step"),
    "unplaceable.csv": ("event_id", "event_family", "reason"),
    "bar_status.csv": ("cluster_id", "symbol", "status"),
    "family_status.csv": ("cluster_id", "event_family", "event_id", "family_ok", "reason"),
    "panel_eligibility.csv": ("cluster_id", "event_family", "symbol", "panel_ok"),
    "boundaries.csv": ("step_cluster_id", "group", "block", "block_start_utc", "block_end_utc"),
    "counts.csv": ("event_family", "symbol", "step_cluster_id", "n_train", "n_fold1_train",
                   "n_val_1", "n_val_2", "n_val_3", "n_val_4", "contract_ok"),
    "panel_summary.csv": ("event_family", "symbol", "n_eval", "n_train_first_step", "min_n_train",
                          "min_fold1_train", "min_val_block", "contract_ok", "n_eval_ok", "panel_verdict"),
}
_FORBIDDEN_CHARS = (",", '"', "\r", "\n")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _field(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        raise InventoryStop("unserializable_value", "floating-point values are not permitted in inventory outputs")
    if isinstance(value, dt.datetime):
        raise InventoryStop("unserializable_value", "datetimes must be pre-formatted as UTC instants")
    if isinstance(value, dt.date):
        return value.isoformat()
    text = str(value)
    if any(ch in text for ch in _FORBIDDEN_CHARS):
        raise InventoryStop("unserializable_identifier", "a field contains a comma, quote or line break")
    return text


def csv_bytes(name: str, rows: Iterable[Sequence[Any]]) -> bytes:
    header = HEADERS[name]
    lines: List[str] = [",".join(header)]
    for row in rows:
        if len(row) != len(header):
            raise InventoryStop("unserializable_value", f"{name}: row width differs from the frozen header")
        lines.append(",".join(_field(v) for v in row))
    return ("\n".join(lines) + "\n").encode("utf-8")


def parse_csv(name: str, data: bytes) -> List[Dict[str, str]]:
    text = data.decode("utf-8")
    if not text.endswith("\n") or "\r" in text:
        raise InventoryStop("output_format", f"{name}: not LF-terminated canonical CSV")
    lines = text[:-1].split("\n")
    if tuple(lines[0].split(",")) != HEADERS[name]:
        raise InventoryStop("output_format", f"{name}: header differs from the frozen schema")
    header = HEADERS[name]
    out = []
    for line in lines[1:]:
        parts = line.split(",")
        if len(parts) != len(header):
            raise InventoryStop("output_format", f"{name}: row width differs from the frozen header")
        out.append(dict(zip(header, parts)))
    return out


def json_bytes(obj: Any) -> bytes:
    return (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def estar_fingerprint(output_sha: Dict[str, str]) -> str:
    """SHA-256 of '<file>\\t<sha256>\\n' lines for the eight CSV files, sorted by file name."""
    if set(output_sha) != set(CSV_FILES):
        raise InventoryStop("output_format", "estar fingerprint requires exactly the eight CSV files")
    text = "".join(f"{name}\t{output_sha[name]}\n" for name in sorted(CSV_FILES))
    return sha256_bytes(text.encode("utf-8"))


def estar_id(fingerprint: str) -> str:
    return "Estar-v1-" + fingerprint[:16]
