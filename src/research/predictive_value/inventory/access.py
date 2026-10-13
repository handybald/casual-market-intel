"""Strict, outcome-free data access for the M4 inventory (methodology §17.1).

Two independent protections:

1. **Reader-level column allowlist.** `ProjectedParquetReader` only ever passes an explicit column
   list to pyarrow, built from the §17.1 A allowlist. A request for any other column raises
   `ForbiddenColumnRequest` (STOP-INTEGRITY) *before* any I/O. Forbidden columns may be physically
   present in a source file; they are simply never read (parquet column projection reads only the
   requested column chunks).
2. **Path allowlist guard.** Every data file is opened through Python's `open` (pyarrow receives the
   file object), so `data_access_guard` -- a process audit hook in the M3 style -- sees every open
   and refuses any path under the protected data roots, or any columnar file, that is not on the
   exact inventory input list.

`surprise_std` is special: only two booleans per row are ever produced from it (contract amendment
01 §A-§C): `valid` = Arrow validity (the frozen §17.2 G eligibility conjunct), and `valid_nan` =
valid AND IEEE NaN. The canonical M2 producer never stores a valid NaN (pandas float64 writes NaN as
Arrow null; the producer only computes finite values or None), so a valid NaN is a non-canonical
encoding: the inventory STOPs on it (proposed fail-closed rule) instead of silently deciding its
eligibility. Detecting it reads the value buffer only through Arrow's `is_nan` kernel; values are
never converted to Python/NumPy objects, compared, logged, aggregated or written, and no sign or
size is used.

The audit hook is defense in depth, NOT a sandbox: it cannot see native I/O that bypasses Python's
`open`, and it does not defend against malicious code in the same process.
"""
from __future__ import annotations

import contextlib
import os
import sys
from pathlib import Path
from typing import Iterable, Iterator, Sequence, Tuple

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from .errors import DataAccessPolicyError, ForbiddenColumnRequest, InventoryStop

# §17.1 A -- exact allowlists.
EVENT_ALLOWED_COLUMNS: Tuple[str, ...] = (
    "event_id", "event_family", "family_group", "release_id", "release_timestamp_utc", "release_date_et",
    "release_timestamp_minute_aligned", "event_status", "event_status_reason", "surprise_std_status", "symbol")
EVENT_VALIDITY_ONLY_COLUMNS: Tuple[str, ...] = ("surprise_std",)
BAR_ALLOWED_COLUMNS: Tuple[str, ...] = ("timestamp_utc", "symbol")

# Columns the inventory actually reads (a subset of the allowlist), with their required Arrow kinds.
EVENT_READ_COLUMNS: Tuple[str, ...] = (
    "event_id", "event_family", "family_group", "release_id", "release_timestamp_utc", "release_date_et",
    "release_timestamp_minute_aligned", "event_status", "event_status_reason", "surprise_std_status", "symbol")
_STRING = "string"
_TIMESTAMP_UTC = "timestamp_utc"
_BOOL = "bool"
_FLOAT = "float"
EVENT_SCHEMA = {"event_id": _STRING, "event_family": _STRING, "family_group": _STRING, "release_date_et": _STRING,
                "release_id": _STRING,
                "release_timestamp_utc": _TIMESTAMP_UTC, "release_timestamp_minute_aligned": _BOOL,
                "event_status": _STRING, "event_status_reason": _STRING, "surprise_std_status": _STRING,
                "symbol": _STRING, "surprise_std": _FLOAT}
BAR_SCHEMA = {"timestamp_utc": _TIMESTAMP_UTC, "symbol": _STRING}
_UTC_ZONES = ("UTC", "Etc/UTC", "+00:00", "Z")
COLUMNAR_SUFFIXES = (".parquet", ".feather", ".arrow")


def _kind_ok(typ: pa.DataType, kind: str) -> bool:
    if kind == _STRING:
        return pa.types.is_string(typ) or pa.types.is_large_string(typ) or (
            pa.types.is_dictionary(typ) and (pa.types.is_string(typ.value_type) or pa.types.is_large_string(typ.value_type)))
    if kind == _BOOL:
        return pa.types.is_boolean(typ)
    if kind == _FLOAT:
        return pa.types.is_floating(typ)
    if kind == _TIMESTAMP_UTC:
        return pa.types.is_timestamp(typ) and typ.tz in _UTC_ZONES
    raise ValueError(kind)


class ProjectedParquetReader:
    """Reads only allowlisted columns of one parquet file, through a guarded Python file object."""

    def __init__(self, path: Path, label: str, allowed: Sequence[str], validity_only: Sequence[str] = (),
                 schema: dict = None):
        self.path = Path(path)
        self.label = label
        self.allowed = tuple(allowed)
        self.validity_only = tuple(validity_only)
        self.expected = dict(schema or {})

    def _check_request(self, columns: Iterable[str], validity: bool = False) -> Tuple[str, ...]:
        cols = tuple(columns)
        permitted = self.validity_only if validity else self.allowed
        bad = [c for c in cols if c not in permitted]
        if bad:
            raise ForbiddenColumnRequest(bad, self.label)
        return cols

    def _guarded(self, fn):
        """Run a pyarrow read; malformed files become STOP-INTEGRITY, guard refusals propagate."""
        try:
            with open(self.path, "rb") as fh:      # audit-visible open
                return fn(fh)
        except DataAccessPolicyError:
            raise
        except FileNotFoundError:
            raise InventoryStop("missing_input_file", f"{self.label} does not exist") from None
        except (pa.ArrowException, OSError, ValueError) as exc:
            raise InventoryStop("malformed_parquet", f"{self.label}: {type(exc).__name__}") from None

    def schema(self) -> pa.Schema:
        return self._guarded(pq.read_schema)

    def verify_schema(self, columns: Sequence[str]) -> None:
        """Required columns must exist with the expected kind; extra columns are irrelevant."""
        sch = self.schema()
        names = set(sch.names)
        for c in columns:
            if c not in names:
                raise InventoryStop("unexpected_schema", f"{self.label}: required column '{c}' is missing")
            kind = self.expected.get(c)
            if kind is not None and not _kind_ok(sch.field(c).type, kind):
                if kind == _TIMESTAMP_UTC and pa.types.is_timestamp(sch.field(c).type) and sch.field(c).type.tz is None:
                    code = "bar_timestamp_naive" if self.label.startswith("bars") else "event_timestamp_naive"
                    raise InventoryStop(code, f"{self.label}: column '{c}' is timezone-naive")
                raise InventoryStop("unexpected_schema", f"{self.label}: column '{c}' has type {sch.field(c).type}, "
                                                         f"expected {kind}")

    def read(self, columns: Sequence[str]) -> pa.Table:
        cols = self._check_request(columns)
        self.verify_schema(cols)
        table = self._guarded(lambda fh: pq.read_table(fh, columns=list(cols)))
        if table.column_names != list(cols):
            raise InventoryStop("unexpected_schema", f"{self.label}: projection returned {table.column_names}")
        return table

    def validity_flags(self, column: str) -> Tuple[list, list]:
        """(valid, valid_nan) boolean lists for a validity-only column. Values never escape."""
        (col,) = self._check_request([column], validity=True)
        self.verify_schema([col])
        arr = self._guarded(lambda fh: pq.read_table(fh, columns=[col])).column(0)
        valid = pc.is_valid(arr)
        valid_nan = pc.fill_null(pc.and_(valid, pc.is_nan(arr)), False)
        del arr
        return valid.to_pylist(), valid_nan.to_pylist()

    def usable_value_mask(self, column: str) -> list:
        """Eligibility conjunct under the frozen §17.2 G: Arrow validity only. (Valid NaN is handled
        as an integrity STOP by the caller, using `validity_flags`.)"""
        return self.validity_flags(column)[0]


# ---------------------------------------------------------------------------------------------
# Path allowlist guard (M3-style audit hook)
# ---------------------------------------------------------------------------------------------
_guard = {"active": False, "allowed": frozenset(), "roots": (), "installed": False}


def _norm(p) -> str:
    return os.path.realpath(os.fsdecode(p))


def _under(path: str, root: str) -> bool:
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def _audit(event: str, args) -> None:
    if not _guard["active"] or event != "open":
        return
    target = args[0] if args else None
    if not isinstance(target, (str, bytes, os.PathLike)):
        return
    resolved = _norm(target)
    columnar = resolved.endswith(COLUMNAR_SUFFIXES) or os.fsdecode(target).endswith(COLUMNAR_SUFFIXES)
    protected = any(_under(resolved, r) for r in _guard["roots"])
    if (columnar or protected) and resolved not in _guard["allowed"]:
        raise DataAccessPolicyError(f"inventory data-access guard refused '{resolved}': not an allowlisted input")


@contextlib.contextmanager
def data_access_guard(allowed_files: Iterable, protected_roots: Iterable) -> Iterator[None]:
    """Refuse every open of a columnar file or a path under `protected_roots` unless it is one of
    `allowed_files` (realpath-resolved). Audit hooks cannot be removed; the hook is toggled."""
    if not _guard["installed"]:
        sys.addaudithook(_audit)
        _guard["installed"] = True
    previous = dict(_guard)
    _guard.update(active=True, allowed=frozenset(_norm(p) for p in allowed_files),
                  roots=tuple(_norm(r) for r in protected_roots))
    try:
        yield
    finally:
        _guard.update(active=previous["active"], allowed=previous["allowed"], roots=previous["roots"])
