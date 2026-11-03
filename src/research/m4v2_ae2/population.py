"""The §AE2 diagnostic population and eligibility indicators (clarification C1-C3).

Inputs are already parsed, authorized sources only:
  * design-C panel_eligibility rows (cluster_id, event_family, symbol, panel_ok);
  * bar_status_{A_prime,B,C} rows (cluster_id, symbol, status);
  * the event table projected to exactly the seven columns of C3.3, as an Arrow table.
Two distinct operations: the DIAGNOSTIC usable-S population selection below applies the unchanged inherited predicate
usable_std_surprise; D14 eligibility is never recomputed -- indicators are read from the D14 files only (C2).
All checks of C3.2-C3.8 run over the full matched domain BEFORE any usable-S selection (C3.9).
"""
from __future__ import annotations

import datetime as dt
import struct
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

import pyarrow as pa
import pyarrow.compute as pc

from src.research.predictive_value.inventory.errors import InventoryStop

from . import frozen as F

UTC = dt.timezone.utc


@dataclass(frozen=True)
class Member:
    """One element of P(f): a usable family-cluster with its single event-level S."""
    cluster_id: str
    event_id: str
    s: float


@dataclass(frozen=True)
class Population:
    members: Mapping[str, Tuple[Member, ...]]                    # family -> P(f), ordered by cluster_id
    indicator: Mapping[Tuple[str, str, str, str], int]           # (cluster_id, family, symbol, design) -> 0/1
    domain_sizes: Mapping[str, int]                              # family -> |M(f)|


def _parse_instant(cluster_id: str) -> int:
    t = dt.datetime.strptime(cluster_id, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    return int(t.timestamp()) * 1_000_000_000


def _bool(text: str, where: str) -> bool:
    if text not in ("true", "false"):
        raise InventoryStop("d14_output_malformed", where)
    return text == "true"


def domain(panel_rows: Sequence[Mapping[str, str]]) -> Dict[Tuple[str, str], Dict[str, bool]]:
    """M(f) for every family (C3.1) with its per-symbol panel_ok; C3.2 shape check."""
    out: Dict[Tuple[str, str], Dict[str, bool]] = {}
    for r in panel_rows:
        key = (r["cluster_id"], r["event_family"])
        if r["event_family"] not in F.FAMILIES or r["symbol"] not in F.SYMBOLS:
            raise InventoryStop("d14_output_malformed", "panel_eligibility: unexpected family or symbol")
        sym = out.setdefault(key, {})
        if r["symbol"] in sym:
            raise InventoryStop("domain_shape", f"{key}: duplicate {r['symbol']} row")
        sym[r["symbol"]] = _bool(r["panel_ok"], "panel_eligibility.panel_ok")
    for key, sym in out.items():
        if set(sym) != set(F.SYMBOLS):
            raise InventoryStop("domain_shape", f"{key}: not exactly one row per frozen symbol")
    return out


def bar_status_valid(rows: Sequence[Mapping[str, str]], design: str, clusters) -> Dict[Tuple[str, str], bool]:
    out: Dict[Tuple[str, str], bool] = {}
    for r in rows:
        key = (r["cluster_id"], r["symbol"])
        if key in out:
            raise InventoryStop("d14_output_malformed", f"{F.BAR_STATUS_FILE[design]}: duplicate {key}")
        out[key] = r["status"] == F.VALID
    need = {(c, s) for c in clusters for s in F.SYMBOLS}
    if not need <= set(out):
        raise InventoryStop("d14_output_malformed", f"{F.BAR_STATUS_FILE[design]} does not cover the domain")
    return out


def event_rows(table: pa.Table) -> List[Tuple]:
    """(event_id, event_family, instant_ns|None, symbol, event_status, surprise_std_status, valid, value|None, is_nan)."""
    if tuple(table.column_names) != F.EVENT_PROJECTION:
        raise InventoryStop("unexpected_schema", "event projection differs from clarification C3.3")
    col = {c: table.column(c) for c in F.EVENT_PROJECTION}
    ts = pc.cast(pc.cast(col["release_timestamp_utc"], pa.timestamp("ns", tz="UTC")), pa.int64()).to_pylist()
    s = col["surprise_std"]
    valid = pc.is_valid(s).to_pylist()
    is_nan = pc.fill_null(pc.and_(pc.is_valid(s), pc.is_nan(s)), False).to_pylist()
    vals = s.to_pylist()
    rows = []
    for i in range(table.num_rows):
        rows.append((col["event_id"][i].as_py(), col["event_family"][i].as_py(), ts[i], col["symbol"][i].as_py(),
                     col["event_status"][i].as_py(), col["surprise_std_status"][i].as_py(), bool(valid[i]),
                     vals[i] if valid[i] else None, bool(is_nan[i])))
    return rows


def _row_identity(r: Tuple) -> Tuple:
    """Collision-free identity of a complete projected row for the C3.5 exact-duplicate test: the six metadata fields and
    Arrow validity compared exactly, surprise_std as its complete big-endian IEEE-754 binary64 encoding (so -0.0 and 0.0
    differ; no tolerance), and an Arrow null tagged apart from every valid value."""
    value = ("null",) if r[7] is None else ("binary64", struct.pack(">d", r[7]))
    return r[:7] + (value, r[8])


def build(panel_rows, bar_rows_by_design: Mapping[str, Sequence[Mapping[str, str]]], table: pa.Table) -> Population:
    dom = domain(panel_rows)
    clusters = sorted({c for c, _f in dom})
    bar_valid = {d: bar_status_valid(bar_rows_by_design[d], d, clusters) for d in F.DESIGNS}
    rows = event_rows(table)

    # C3.4 alignment over the full domain
    by_key: Dict[Tuple[str, int], set] = {}
    for r in rows:
        if r[2] is not None:
            by_key.setdefault((r[1], r[2]), set()).add(r[0])
    matched: Dict[Tuple[str, str], str] = {}
    owner: Dict[str, Tuple[str, str]] = {}
    for (cid, fam) in sorted(dom):
        ids = by_key.get((fam, _parse_instant(cid)), set())
        if len(ids) != 1:
            raise InventoryStop("event_alignment", f"{cid}|{fam}: {len(ids)} matching event_id values")
        (eid,) = ids
        if eid in owner:
            raise InventoryStop("event_alignment", f"event_id {eid} matched to more than one family-cluster")
        owner[eid] = (cid, fam)
        matched[(cid, fam)] = eid
    by_event: Dict[str, List[Tuple]] = {}
    for r in rows:
        if r[0] in owner:
            by_event.setdefault(r[0], []).append(r)

    # C3.5-C3.8 row integrity, field agreement, replicated values, Arrow semantics -- every matched event
    event_s: Dict[str, Tuple[bool, Optional[float]]] = {}
    usable: Dict[str, bool] = {}
    for eid in sorted(by_event):
        recs = by_event[eid]
        per_symbol: Dict[str, List[Tuple]] = {}
        for r in recs:
            if r[3] not in F.SYMBOLS:
                raise InventoryStop("unexpected_event_symbol", f"event_id {eid}")
            per_symbol.setdefault(r[3], []).append(r)
        for sym, rs in per_symbol.items():
            if len(rs) > 1:
                same = all(_row_identity(x) == _row_identity(rs[0]) for x in rs)
                raise InventoryStop("duplicate_event_symbol_row" if same else "contradictory_event_symbol_rows",
                                    f"event_id {eid}, symbol {sym}")
        if any(r[8] for r in recs):
            raise InventoryStop("surprise_std_valid_nan", f"event_id {eid}")
        fields = {(r[1], r[2], r[4], r[5], r[6]) for r in recs}
        if len(fields) != 1:
            raise InventoryStop("inconsistent_event_fields", f"event_id {eid}")
        fam, _ts, status, sstatus, valid = next(iter(fields))
        if valid:
            v0 = recs[0][7]
            if any(not (r[7] == v0) for r in recs):                    # IEEE-754 equality (-0.0 == 0.0)
                raise InventoryStop("surprise_std_symbol_mismatch", f"event_id {eid}")
        event_s[eid] = (valid, recs[0][7] if valid else None)
        usable[eid] = (status == F.USABLE_EVENT_STATUS and sstatus == F.USABLE_SURPRISE_STD_STATUS and valid)

    # C3.10 population; C3.12 consistency with the frozen indicator (check only)
    members: Dict[str, List[Member]] = {f: [] for f in F.FAMILIES}
    for (cid, fam), eid in sorted(matched.items()):
        if any(dom[(cid, fam)].values()) and not usable[eid]:
            raise InventoryStop("panel_ok_without_usable_surprise", f"{cid}|{fam}")
        if usable[eid]:
            members[fam].append(Member(cid, eid, event_s[eid][1]))
    indicator: Dict[Tuple[str, str, str, str], int] = {}
    for fam in F.FAMILIES:
        for m in members[fam]:
            for s in F.SYMBOLS:
                indicator[(m.cluster_id, fam, s, "C")] = int(dom[(m.cluster_id, fam)][s])
                for d in ("A_prime", "B"):
                    indicator[(m.cluster_id, fam, s, d)] = int(bar_valid[d][(m.cluster_id, s)])
    return Population({f: tuple(members[f]) for f in F.FAMILIES}, indicator,
                      {f: sum(1 for (_c, x) in dom if x == f) for f in F.FAMILIES})
