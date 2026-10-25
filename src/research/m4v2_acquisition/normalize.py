"""Normalization of COMPLETE intervals into one Parquet file per symbol (Appendix P4.7; P4.9 items 1-5, 9).

Input: ONLY the stored raw bodies of the accepted pages of COMPLETE intervals, identified through the
interval record and the attempt log and re-read from the raw store (their SHA-256 must equal the logged
`response_sha256`). FAILED intervals are never normalized. Each bar becomes one row; nothing is filled,
interpolated, filtered or adjusted, and no eligibility rule is evaluated.

Columns, in order, with exact Arrow types (contract.NORMALIZED_COLUMNS):
  timestamp_utc timestamp[ns, tz=UTC] | symbol string | open, high, low, close double | volume int64 |
  vwap double | transactions int64 | source, feed, adjustment, timeframe, interval_id, raw_page_sha256,
  acquisition_id string
Mapping: t -> timestamp_utc, o/h/l/c -> open/high/low/close, v -> volume, vw -> vwap, n -> transactions.
Constant provenance values: source "alpaca", feed "sip", adjustment "raw", timeframe "1Min",
acquisition_id contract.ACQUISITION_ID, "alpaca-sip-m4v2-acq-v2" (the preassigned identifier, never a fingerprint).
Order: rows sorted by (timestamp_utc, interval_id) within the symbol's file; a (symbol, timestamp)
appearing in two intervals is refused (the frozen calendar's windows do not overlap).
Writer: pyarrow, contract.PARQUET_WRITER (format 2.6, data page v1, uncompressed, no dictionary, no
statistics, no page index or checksums, one row group, no Arrow schema or pandas metadata). The bytes are
deterministic for a fixed pyarrow version, which is bound in the Stage-A dependency versions.
"""
from __future__ import annotations

import io
from typing import Dict, List, Mapping, Sequence, Tuple

from . import contract as C
from .errors import AcquisitionError
from .parse import parse_body
from .serialize import csv_bytes, sha256_bytes
from .store import Layout
from .universe import utc_text


class NormalizationError(AcquisitionError):
    kind = "NORMALIZATION"


Row = Tuple  # (t_ns, symbol, o, h, l, c, v, vw, n, interval_id, raw_page_sha256)


def accepted_pages(attempt_rows: Sequence[Sequence[str]], interval_rows: Sequence[Sequence[str]]
                   ) -> Dict[str, List[Tuple[int, int, str]]]:
    """interval_id -> [(page_index, attempt_index, response_sha256)] of the accepted pages of COMPLETE
    intervals, in page order. Logged values are strings (as read back from the CSV files)."""
    h = {n: i for i, n in enumerate(C.ATTEMPT_LOG_HEADER)}
    complete = {r[0] for r in interval_rows if r[C.INTERVAL_RECORD_HEADER.index("final_status")] == C.COMPLETE}
    out: Dict[str, List[Tuple[int, int, str]]] = {iid: [] for iid in complete}
    for r in attempt_rows:
        if r[h["interval_id"]] in complete and r[h["attempt_outcome"]] == C.ATTEMPT_ACCEPTED:
            out[r[h["interval_id"]]].append((int(r[h["page_index"]]), int(r[h["attempt_index"]]),
                                             r[h["response_sha256"]]))
    for v in out.values():
        v.sort()
    return out


def normalized_rows(layout: Layout, intervals_by_id: Mapping[str, object],
                    pages: Mapping[str, List[Tuple[int, int, str]]]) -> Dict[str, List[Row]]:
    rows: Dict[str, List[Row]] = {s: [] for s in C.SYMBOLS}
    for iid in sorted(pages):
        iv = intervals_by_id.get(iid)
        if iv is None:
            raise NormalizationError("unplanned_interval", iid)
        for page_index, attempt_index, sha in pages[iid]:
            path = layout.raw_dir / layout.raw_body_rel(iv.symbol, iv.cluster_key, page_index, attempt_index)
            if not path.is_file() or path.is_symlink():
                raise NormalizationError("raw_body_missing", f"{iid} page {page_index}")
            body = path.read_bytes()
            if sha256_bytes(body) != sha:
                raise NormalizationError("raw_body_hash_mismatch", f"{iid} page {page_index}")
            bars, _ = parse_body(body, iv.symbol)
            rows[iv.symbol].extend((b.t_ns, iv.symbol, b.open, b.high, b.low, b.close, b.volume, b.vwap,
                                    b.transactions, iid, sha) for b in bars)
    for s, rs in rows.items():
        rs.sort(key=lambda r: (r[0], r[9]))
        ts = [r[0] for r in rs]
        if len(set(ts)) != len(ts):
            raise NormalizationError("duplicate_symbol_timestamp", s)
    return rows


def table_bytes(rows: Sequence[Row]) -> bytes:
    import pyarrow as pa
    import pyarrow.parquet as pq
    W = C.PARQUET_WRITER
    n = len(rows)
    col = lambda i: [r[i] for r in rows]  # noqa: E731
    const = lambda k: [C.PROVENANCE_VALUES[k]] * n  # noqa: E731
    arrays = [
        pa.array(col(0), type=pa.timestamp("ns", tz="UTC")),
        pa.array(col(1), type=pa.string()),
        pa.array(col(2), type=pa.float64()), pa.array(col(3), type=pa.float64()),
        pa.array(col(4), type=pa.float64()), pa.array(col(5), type=pa.float64()),
        pa.array(col(6), type=pa.int64()),
        pa.array(col(7), type=pa.float64()),
        pa.array(col(8), type=pa.int64()),
        pa.array(const("source"), type=pa.string()), pa.array(const("feed"), type=pa.string()),
        pa.array(const("adjustment"), type=pa.string()), pa.array(const("timeframe"), type=pa.string()),
        pa.array(col(9), type=pa.string()), pa.array(col(10), type=pa.string()),
        pa.array(const("acquisition_id"), type=pa.string()),
    ]
    schema = pa.schema([pa.field(name, a.type, nullable=False) for (name, _), a in zip(C.NORMALIZED_COLUMNS, arrays)])
    if [str(f.type) for f in schema] != [t for _, t in C.NORMALIZED_COLUMNS]:
        raise NormalizationError("normalized_schema", "Arrow types differ from the frozen schema")
    table = pa.Table.from_arrays(arrays, schema=schema)
    buf = io.BytesIO()
    pq.write_table(table, buf, version=W["version"], data_page_version=W["data_page_version"],
                   compression=W["compression"], use_dictionary=W["use_dictionary"],
                   write_statistics=W["write_statistics"], row_group_size=W["row_group_size"],
                   store_schema=W["store_schema"], write_page_index=W["write_page_index"],
                   write_page_checksum=W["write_page_checksum"],
                   use_deprecated_int96_timestamps=W["use_deprecated_int96_timestamps"],
                   coerce_timestamps=W["coerce_timestamps"])
    return buf.getvalue()


def normalized_files(layout: Layout, intervals_by_id: Mapping[str, object], attempt_rows, interval_rows
                     ) -> Dict[str, Tuple[bytes, int]]:
    """symbol -> (file bytes, row count); every symbol gets a file, possibly with zero rows."""
    return derive_outputs(layout, intervals_by_id, attempt_rows, interval_rows)[0]


def projection_bytes(rows: Mapping[str, Sequence[Row]], intervals_by_id: Mapping[str, object],
                     pages: Mapping[str, List[Tuple[int, int, str]]]) -> bytes:
    """The outcome-free inventory projection (P4.7 "Separation of price-bearing data"): one row per
    normalized row, in normalized-file order (QQQ then SPY; each by timestamp), carrying ONLY interval_id,
    cluster_id, symbol, timestamp_utc and the raw-page provenance (page_index, raw_page_sha256). No price,
    volume, VWAP or trade count. It is derived from exactly the rows written to the normalized files."""
    page_of = {(iid, sha): p for iid, ps in pages.items() for p, _, sha in ps}
    out = []
    for s in C.SYMBOLS:
        for r in rows[s]:
            t_ns, iid, sha = r[0], r[9], r[10]
            if t_ns % 1_000_000_000:
                raise NormalizationError("projection_timestamp", iid)
            out.append((iid, intervals_by_id[iid].cluster_id, s, utc_text(t_ns // 1_000_000_000), page_of[(iid, sha)],
                        sha))
    return csv_bytes(C.PROJECTION_HEADER, out)


def derive_outputs(layout: Layout, intervals_by_id: Mapping[str, object], attempt_rows, interval_rows
                   ) -> Tuple[Dict[str, Tuple[bytes, int]], bytes]:
    """({symbol: (normalized file bytes, row count)}, inventory projection bytes), from the raw store."""
    pages = accepted_pages(attempt_rows, interval_rows)
    rows = normalized_rows(layout, intervals_by_id, pages)
    return ({s: (table_bytes(rows[s]), len(rows[s])) for s in C.SYMBOLS},
            projection_bytes(rows, intervals_by_id, pages))


def read_back(data: bytes) -> Dict[str, list]:
    """Decode a normalized file (verification only)."""
    import pyarrow.parquet as pq
    t = pq.read_table(io.BytesIO(data))
    if t.schema.names != [n for n, _ in C.NORMALIZED_COLUMNS] or \
            [str(f.type) for f in t.schema] != [ty for _, ty in C.NORMALIZED_COLUMNS]:
        raise NormalizationError("normalized_schema", "stored file schema differs")
    return {n: t.column(n).to_pylist() for n in t.schema.names}
