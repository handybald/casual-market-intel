"""Outcome-free, timestamp-only data access for the coverage audit.

Protections (all independent of the frozen inventory's code):

1. Canonical paths. Every input is a fixed relative path below an authorized root; absolute paths,
   '..', '.', empty components, backslashes and ANY symbolic-link component are refused, and the
   realpath must stay inside the root.
2. Hash-what-you-parse. Each input is opened ONCE (audit-visible Python `open`), its bytes are
   SHA-256 hashed, compared with the expected identity when one is bound, and only then parsed --
   from those same in-memory bytes. A file swapped between hashing and parsing cannot be read.
3. Column projection. `TimestampReader` checks the Parquet footer (column names; types of the two
   allowlisted columns) and then reads ONLY `timestamp_utc` and `symbol` via an explicit column list
   (`ParquetFile.read(columns=[...])`, which decodes only those column chunks). A request for any
   other column raises `ForbiddenColumn` before any decoding.
4. Audit-hook guard. While active, refuses any `open` of a columnar file or of a path below the
   protected data roots that is not on the exact input list. Defense in depth, NOT a sandbox.
"""
from __future__ import annotations

import contextlib
import hashlib
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, Iterator, Optional, Sequence

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from .contract import ALLOWED_BAR_COLUMNS, EXPECTED_BAR_COLUMN_NAMES, UTC_ZONES
from .errors import AuditStop, DataAccessDenied, ForbiddenColumn

NS_PER_MIN = 60_000_000_000
COLUMNAR_SUFFIXES = (".parquet", ".feather", ".arrow")


# --- paths ------------------------------------------------------------------------------------------
def realpath(p) -> Path:
    return Path(os.path.realpath(os.fspath(p)))


def is_under(path, root) -> bool:
    p, r = os.fspath(path), os.fspath(root)
    return p == r or p.startswith(r.rstrip(os.sep) + os.sep)


def canonical_path(root, rel: str, error=AuditStop) -> Path:
    root_real = realpath(root)
    rel = str(rel)
    parts = rel.split("/")
    if os.path.isabs(rel) or "\\" in rel or any(p in ("", ".", "..") for p in parts):
        raise error("path_authorization", f"'{rel}' is not a canonical relative path")
    current = root_real
    for part in parts:
        current = current / part
        if os.path.islink(current):
            raise error("path_authorization", f"'{rel}' contains a symbolic link")
    resolved = realpath(current)
    if resolved != current or not is_under(resolved, root_real):
        raise error("path_authorization", f"'{rel}' resolves outside its authorized root")
    return resolved


# --- audit-hook guard -------------------------------------------------------------------------------
_guard = {"active": False, "allowed": frozenset(), "roots": (), "installed": False}


def _norm(p) -> str:
    return os.path.realpath(os.fsdecode(p))


def _audit(event: str, args) -> None:
    if not _guard["active"] or event != "open":
        return
    target = args[0] if args else None
    if not isinstance(target, (str, bytes, os.PathLike)):
        return
    resolved = _norm(target)
    columnar = resolved.endswith(COLUMNAR_SUFFIXES)
    protected = any(is_under(resolved, r) for r in _guard["roots"])
    if (columnar or protected) and resolved not in _guard["allowed"]:
        raise DataAccessDenied(f"coverage-audit guard refused '{resolved}': not an allowlisted input")


@contextlib.contextmanager
def access_guard(allowed_files: Iterable, protected_roots: Iterable) -> Iterator[None]:
    if not _guard["installed"]:
        sys.addaudithook(_audit)                 # audit hooks cannot be removed; the hook is toggled
        _guard["installed"] = True
    previous = dict(_guard)
    _guard.update(active=True, allowed=frozenset(_norm(p) for p in allowed_files),
                  roots=tuple(_norm(r) for r in protected_roots))
    try:
        yield
    finally:
        _guard.update(active=previous["active"], allowed=previous["allowed"], roots=previous["roots"])


# --- hashed input bytes -----------------------------------------------------------------------------
@dataclass(frozen=True)
class InputBytes:
    rel: str
    data: bytes
    sha256: str


def load_inputs(root: Path, rels: Sequence[str], expected: Optional[Dict[str, str]]) -> Dict[str, InputBytes]:
    """Open each input once, hash its bytes, and verify the bound identity BEFORE anything is parsed."""
    out: Dict[str, InputBytes] = {}
    for rel in rels:
        path = canonical_path(root, rel)
        if not path.is_file():
            raise AuditStop("missing_input_file", f"{rel} does not exist")
        with open(path, "rb") as fh:
            data = fh.read()
        out[rel] = InputBytes(rel, data, hashlib.sha256(data).hexdigest())
    if expected is not None:
        if set(expected) != set(rels):
            raise AuditStop("input_identity_schema", "expected identities do not cover exactly the inputs")
        bad = sorted(rel for rel in rels if out[rel].sha256 != expected[rel])
        if bad:
            raise AuditStop("input_identity_mismatch", f"{len(bad)} input(s) differ from the bound identities")
    return out


# --- timestamp-only Parquet reader ------------------------------------------------------------------
@dataclass(frozen=True)
class BarTimestamps:
    """Timestamps of one bar file as int64 UTC nanoseconds (order preserved, duplicates kept)."""
    rel: str
    symbol: str
    ns: np.ndarray


class TimestampReader:
    def __init__(self, blob: InputBytes):
        self.blob = blob
        self.label = f"bars:{blob.rel}"

    def _file(self) -> pq.ParquetFile:
        try:
            return pq.ParquetFile(pa.BufferReader(self.blob.data))
        except (pa.ArrowException, OSError, ValueError) as exc:
            raise AuditStop("malformed_parquet", f"{self.label}: {type(exc).__name__}") from None

    def verify_schema(self) -> None:
        sch = self._file().schema_arrow                 # footer metadata only
        names = set(sch.names)
        if names != EXPECTED_BAR_COLUMN_NAMES:
            raise AuditStop("unexpected_schema", f"{self.label}: column names differ from the canonical bar schema "
                                                 f"(missing={sorted(EXPECTED_BAR_COLUMN_NAMES - names)}, "
                                                 f"unexpected={sorted(names - EXPECTED_BAR_COLUMN_NAMES)})")
        ts_type = sch.field("timestamp_utc").type
        if not pa.types.is_timestamp(ts_type):
            raise AuditStop("timestamp_type", f"{self.label}: timestamp_utc has type {ts_type}, expected a timestamp")
        if ts_type.tz is None:
            raise AuditStop("timestamp_naive", f"{self.label}: timestamp_utc is timezone-naive")
        if ts_type.tz not in UTC_ZONES:
            raise AuditStop("timestamp_not_utc", f"{self.label}: timestamp_utc has timezone {ts_type.tz!r}")
        sym_type = sch.field("symbol").type
        if not (pa.types.is_string(sym_type) or pa.types.is_large_string(sym_type) or
                (pa.types.is_dictionary(sym_type) and pa.types.is_string(sym_type.value_type))):
            raise AuditStop("symbol_type", f"{self.label}: symbol has type {sym_type}")

    def read(self, columns: Sequence[str]) -> pa.Table:
        cols = tuple(columns)
        bad = [c for c in cols if c not in ALLOWED_BAR_COLUMNS]
        if bad:
            raise ForbiddenColumn(bad, self.label)
        self.verify_schema()
        try:
            table = self._file().read(columns=list(cols))
        except (pa.ArrowException, OSError, ValueError) as exc:
            raise AuditStop("malformed_parquet", f"{self.label}: {type(exc).__name__}") from None
        if table.column_names != list(cols):
            raise AuditStop("unexpected_schema", f"{self.label}: projection returned {table.column_names}")
        return table

    def timestamps(self, symbol: str) -> BarTimestamps:
        table = self.read(ALLOWED_BAR_COLUMNS)
        sym = table.column("symbol")
        if pa.types.is_dictionary(sym.type):
            sym = sym.cast(pa.string())
        if sym.null_count:
            raise AuditStop("bar_symbol_mismatch", f"{self.label}: null symbol values")
        if table.num_rows and not pc.all(pc.equal(sym, pa.scalar(symbol))).as_py():
            raise AuditStop("bar_symbol_mismatch", f"{self.label}: symbol column differs from '{symbol}'")
        ts = table.column("timestamp_utc")
        if ts.null_count:
            raise AuditStop("timestamp_null", f"{self.label}: null timestamps")
        ns = pc.cast(pc.cast(ts, pa.timestamp("ns", tz="UTC")), pa.int64()).to_numpy(zero_copy_only=False)
        return BarTimestamps(self.blob.rel, symbol, np.asarray(ns, dtype=np.int64))
