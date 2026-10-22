"""Deterministic serialization (Appendix P4.9 item 8).

CSV: UTF-8 without BOM, LF line ends, comma separator, one header row, no quoting. Every field is
asserted free of comma, double quote, CR and LF (identifiers, hex digests and percent-encoded query
strings never contain them). Booleans are `true`/`false`, integers base-10, an undefined value is the
empty field; floating-point values are refused (CSV outputs carry no prices).
JSON: UTF-8, keys sorted, 2-space indent, separators ", " / ": ", LF, one trailing newline,
`ensure_ascii=False`, NaN and Infinity refused. These are the canonical bytes that are hashed.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Iterable, List, Sequence

from .errors import AcquisitionError

_FORBIDDEN = (",", '"', "\r", "\n")


class SerializationError(AcquisitionError):
    kind = "SERIALIZATION"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _field(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        raise SerializationError("unserializable_value", "floating-point values are not permitted in CSV outputs")
    text = str(v)
    if any(ch in text for ch in _FORBIDDEN):
        raise SerializationError("unserializable_field", "a field contains a comma, quote or line break")
    return text


def csv_line(values: Sequence[Any]) -> bytes:
    return (",".join(_field(v) for v in values) + "\n").encode("utf-8")


def csv_bytes(header: Sequence[str], rows: Iterable[Sequence[Any]]) -> bytes:
    out: List[bytes] = [csv_line(header)]
    for r in rows:
        if len(r) != len(header):
            raise SerializationError("output_schema", f"row width {len(r)} != {len(header)}")
        out.append(csv_line(r))
    return b"".join(out)


def parse_csv(data: bytes, header: Sequence[str]) -> List[List[str]]:
    """Strict reader for the files written by csv_bytes (exact header, exact widths)."""
    text = data.decode("utf-8")
    if not text.endswith("\n") or "\r" in text:
        raise SerializationError("csv_format", "expected LF-terminated lines")
    lines = text[:-1].split("\n")
    if lines[0].split(",") != list(header):
        raise SerializationError("csv_header", "unexpected header")
    rows = [ln.split(",") for ln in lines[1:]]
    if any(len(r) != len(header) for r in rows):
        raise SerializationError("csv_width", "unexpected row width")
    return rows


def json_bytes(obj: Any) -> bytes:
    return (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


class StrictJsonError(ValueError):
    pass


def _strict_pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise StrictJsonError("duplicate object key")
        out[k] = v
    return out


def _strict_constant(name):
    raise StrictJsonError(f"non-finite number {name}")


def _strict_float(text):
    import math
    v = float(text)
    if not math.isfinite(v):
        raise StrictJsonError("non-finite number")
    return v


def strict_json_loads(data: bytes) -> Any:
    """Fail-closed JSON for internal messages: UTF-8 only; duplicate keys rejected at EVERY depth (never
    last-key-wins); NaN, Infinity and overflowing numbers rejected; control characters in strings rejected.
    Raises StrictJsonError (a ValueError) or UnicodeDecodeError."""
    return json.loads(data.decode("utf-8"), object_pairs_hook=_strict_pairs, parse_constant=_strict_constant,
                      parse_float=_strict_float)
