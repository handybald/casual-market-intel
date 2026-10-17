"""Deterministic serialization of the pilot specification and outputs.

CSV: UTF-8 without BOM, LF, comma separator, one header row, no quoting (fields are asserted free of
comma, quote, CR and LF), booleans true/false, base-10 integers, undefined values as the empty field.
Floating-point values are refused (shares are written as exact integer ratios "k/n"). Condition codes
are percent-encoded per code ([A-Za-z0-9@] kept; everything else, including the CTA regular-sale code
" ", becomes %XX) and joined with "|". JSON: UTF-8, keys sorted, 2-space indent, LF, trailing newline,
no NaN/Infinity.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Iterable, Sequence

from .errors import PilotStop

_FORBIDDEN = (",", '"', "\r", "\n")
_KEEP = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789@")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encode_code(code: str) -> str:
    return "".join(ch if ch in _KEEP else "".join(f"%{b:02X}" for b in ch.encode("utf-8")) for ch in code)


def encode_codes(codes: Sequence[str]) -> str:
    return "|".join(encode_code(c) for c in codes)


def _field(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        raise PilotStop("unserializable_value", "floating-point values are not permitted in pilot outputs")
    text = str(v)
    if any(ch in text for ch in _FORBIDDEN):
        raise PilotStop("unserializable_identifier", "a field contains a comma, quote or line break")
    return text


def csv_bytes(header: Sequence[str], rows: Iterable[Sequence[Any]]) -> bytes:
    lines = [",".join(header)]
    for r in rows:
        if len(r) != len(header):
            raise PilotStop("output_schema", f"row width {len(r)} != {len(header)}")
        lines.append(",".join(_field(v) for v in r))
    return ("\n".join(lines) + "\n").encode("utf-8")


def json_bytes(obj: Any) -> bytes:
    return (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def ratio(k: int, n: int) -> str:
    return f"{k}/{n}"
