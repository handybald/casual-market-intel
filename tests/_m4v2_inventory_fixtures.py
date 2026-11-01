"""Disposable, fully synthetic fixtures for the M4-v2 inventory tests.

Nothing here reads repository data. A fixture root (a temporary directory) receives:
  * a synthetic event table (event x symbol rows) that also physically carries forbidden columns (prices, returns,
    actual values) which the inventory must never read;
  * a synthetic exception registry, a research configuration and synthetic historical bar files (timestamps plus
    forbidden price columns);
  * "run-01" reference tables generated with the unchanged M4-v1 inventory functions (as run-01 was);
  * a REAL-mode, VERIFIED acquisition snapshot built offline through the production acquisition pipeline from
    synthetic pages (tests/_m4v2_acquisition_fakes.ProcessEvidenceFake), and a bound Stage-B record for it.
Every bar value is an arbitrary synthetic number; no market data exists here.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo

import pyarrow as pa
import pyarrow.parquet as pq
import yaml

from src.data.market_exceptions import MarketExceptionRegistry
from src.research.m4v2_acquisition import contract as C
from src.research.m4v2_acquisition import inventory as INV
from src.research.m4v2_acquisition import runner as RUN
from src.research.m4v2_acquisition import snapshot as S
from src.research.m4v2_acquisition.universe import build_universe
from src.research.m4v2_inventory import frozen as F
from src.research.m4v2_inventory import sources as SRC
from src.research.m4v2_inventory.runner import SyntheticFixture, inherited_config
from src.research.predictive_value.inventory import bars as V1B
from src.research.predictive_value.inventory import calendar as V1CAL
from src.research.predictive_value.inventory import tables as V1T
from src.research.predictive_value.inventory.access import (EVENT_ALLOWED_COLUMNS, EVENT_VALIDITY_ONLY_COLUMNS,
                                                            ProjectedParquetReader)
from tests._m4v2_acquisition_fakes import FakeClock, ProcessEvidenceFake, synthetic_stage_a

NY = ZoneInfo("America/New_York")
UTC = dt.timezone.utc
W = tuple(range(F.WINDOW[0], F.WINDOW[1] + 1))
N_CLUSTERS = 255
FIRST_DAY = dt.date(2021, 1, 6)
NON_SESSION_IDX = (10, 60, 120, 180, 230)
CPI_WITHOUT_CORE_IDX = 3
FAMILY_NOT_OK = {5: ("CPI_MOM", "event_status"), 7: ("CORE_CPI_MOM", "surprise_std_status"), 8: ("NFP", "null")}


def day(i: int) -> dt.date:
    return FIRST_DAY + dt.timedelta(days=7 * i)


def tau_s(i: int) -> int:
    return int(dt.datetime(day(i).year, day(i).month, day(i).day, 8, 30, tzinfo=NY).timestamp())


def cid(i: int) -> str:
    return dt.datetime.fromtimestamp(tau_s(i), tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def group(i: int) -> str:
    return "CPI" if i % 2 else "NFP"


def minute_s(i: int, k: int) -> int:
    return tau_s(i) + 60 * k


def utc_text(sec: int) -> str:
    return dt.datetime.fromtimestamp(sec, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def without(*ks: int) -> List[int]:
    drop = set()
    for k in ks:
        drop.update(k if isinstance(k, range) else (k,))
    return [k for k in W if k not in drop]


# --- scenarios: (cluster index, symbol) -> present offsets, with hand-derived expectations -------------------------
SPARSE_N15 = [k for k in W if k < -30 or k >= 0 or k in (-26, -21, -16) or -15 <= k <= -4]
SPARSE_N14 = [k for k in SPARSE_N15 if k != -15]
SCENARIOS: Dict[str, Tuple[int, Tuple[str, ...], List[int], Tuple[str, str, str]]] = {
    # name: (index, symbols, present offsets, expected (A_prime, B, C) status)
    "full": (20, ("SPY",), list(W), ("valid", "valid", "valid")),
    "miss_m32": (21, ("SPY",), without(-32), ("valid", "valid", "valid")),
    "miss_m31": (22, ("SPY",), without(-31), ("insufficient_market_window", "stale_reference", "valid")),
    "miss_lookback": (23, ("SPY",), without(range(-35, -30)),
                      ("insufficient_market_window", "stale_reference", "stale_reference")),
    "miss_34": (24, ("SPY",), without(34), ("insufficient_market_window", "insufficient_endpoint", "insufficient_endpoint")),
    "miss_33": (25, ("SPY",), without(33), ("insufficient_market_window", "valid", "valid")),
    "miss_m1_m5": (26, ("SPY",), without(range(-5, 0)),
                   ("insufficient_market_window", "stale_reference", "stale_reference")),
    "miss_m1_m4": (27, ("SPY",), without(range(-4, 0)), ("insufficient_market_window", "stale_reference", "valid")),
    "sparse_n15": (28, ("SPY",), SPARSE_N15, ("insufficient_market_window", "stale_reference", "valid")),
    "sparse_n14": (29, ("SPY",), SPARSE_N14,
                   ("insufficient_market_window", "stale_reference", "insufficient_volatility_coverage")),
    "gap6": (30, ("SPY",), without(range(-30, -25)),
             ("insufficient_market_window", "insufficient_volatility_coverage", "insufficient_volatility_coverage")),
    "provider_gap_F": (40, ("QQQ",), without(10, 11),
                       ("provider_gap_in_window", "provider_gap_in_window", "provider_gap_in_window")),
    "temp_fetch_with_bar": (41, ("QQQ",), list(W),
                            ("provider_gap_in_window", "provider_gap_in_window", "provider_gap_in_window")),
    "exchange_closed": (42, ("QQQ",), without(25, 26), ("exchange_closed", "exchange_closed", "exchange_closed")),
    "halt_wildcard": (43, ("SPY", "QQQ"), without(15),
                      ("halt_or_no_trade_in_window", "halt_or_no_trade_in_window", "halt_or_no_trade_in_window")),
    "no_trade_L_only": (44, ("QQQ",), without(-33, -32, -31),
                        ("insufficient_market_window", "stale_reference", "halt_or_no_trade_in_window")),
    "retired_ignored": (45, ("QQQ",), list(W), ("valid", "valid", "valid")),
    "other_feed_ignored": (46, ("QQQ",), list(W), ("valid", "valid", "valid")),
    "other_symbol_spy": (47, ("SPY",), without(7),
                         ("provider_gap_in_window", "provider_gap_in_window", "provider_gap_in_window")),
    "other_symbol_qqq": (47, ("QQQ",), list(W), ("valid", "valid", "valid")),
    "outside_region": (48, ("QQQ",), list(W), ("valid", "valid", "valid")),
}
OLD_MISSING = {(20, "SPY"): (-10,),         # historical (old) dataset differs here -> run-01 status differs
               (10, "QQQ"): (-5, 3)}          # a non-session cluster with partial historical availability


def _entry(eid: str, cls: str, i: int, k0: int, k1: int, symbols=("QQQ",), provider="alpaca", feed="sip",
           status="observed", retry=False) -> dict:
    s0, s1 = minute_s(i, k0), minute_s(i, k1)
    a, b = dt.datetime.fromtimestamp(s0, tz=NY), dt.datetime.fromtimestamp(s1, tz=NY)
    return {"id": eid, "classification": cls, "status": status, "symbols": list(symbols), "provider": provider,
            "feed": feed, "date": a.date().isoformat(), "timezone": "America/New_York",
            "start_local": a.strftime("%H:%M"), "end_local": b.strftime("%H:%M"), "start_utc": utc_text(s0),
            "end_utc": utc_text(s1), "retry_appropriate": retry, "invalidates_event_window": True,
            "evidence": "synthetic", "source": "synthetic fixture", "notes": ""}


def scenario_registry_entries() -> List[dict]:
    return [
        _entry("syn-gap-F", "provider_gap", 40, 10, 12),
        _entry("syn-temp-fetch", "temporary_fetch_failure", 41, 20, 21, retry=True),
        _entry("syn-closed", "exchange_closed", 42, 25, 27),
        _entry("syn-halt-wild", "market_wide_halt", 43, 15, 16, symbols=("*",), provider="*", feed="*"),
        _entry("syn-no-trade-L", "legitimate_no_trade_interval", 44, -33, -32),
        _entry("syn-retired", "provider_gap", 45, 5, 6, status="retired"),
        _entry("syn-other-feed", "provider_gap", 46, 6, 7, feed="iex"),
        _entry("syn-other-symbol", "provider_gap", 47, 7, 8, symbols=("SPY",)),
        _entry("syn-outside-region", "market_wide_halt", 48, -35, -34),
    ]


# --- builders ---------------------------------------------------------------------------------------------------------
def event_rows() -> List[dict]:
    rows = []
    for i in range(N_CLUSTERS):
        fams = ["NFP"] if group(i) == "NFP" else (["CPI_MOM"] if i == CPI_WITHOUT_CORE_IDX else ["CPI_MOM", "CORE_CPI_MOM"])
        for f in fams:
            status, sstatus, value = "usable", "ok", 0.5
            if i in FAMILY_NOT_OK and FAMILY_NOT_OK[i][0] == f:
                kind = FAMILY_NOT_OK[i][1]
                status = "excluded" if kind == "event_status" else status
                sstatus = "insufficient_history" if kind == "surprise_std_status" else sstatus
                value = None if kind == "null" else value
            rows.append(dict(event_id=f"{f}-{day(i).isoformat()}", event_family=f, family_group=group(i),
                             release_id=cid(i), ts=tau_s(i), release_date_et=day(i).isoformat(), aligned=True,
                             event_status=status, event_status_reason="", surprise_std_status=sstatus,
                             surprise_std=value))
    # unplaceable and out-of-scope events (never in K)
    rows.append(dict(event_id="CPI_MOM-unplaceable-null", event_family="CPI_MOM", family_group="CPI", release_id=None,
                     ts=None, release_date_et="2022-02-02", aligned=None, event_status="usable", event_status_reason="",
                     surprise_std_status="ok", surprise_std=0.5))
    rows.append(dict(event_id="NFP-unplaceable-seconds", event_family="NFP", family_group="NFP", release_id=cid(2),
                     ts=tau_s(2) + 7, release_date_et=day(2).isoformat(), aligned=False, event_status="usable",
                     event_status_reason="", surprise_std_status="ok", surprise_std=0.5))
    after = dt.datetime(2026, 10, 2, 8, 30, tzinfo=NY)
    rows.append(dict(event_id="NFP-after-research-end", event_family="NFP", family_group="NFP",
                     release_id=after.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), ts=int(after.timestamp()),
                     release_date_et="2026-10-02", aligned=True, event_status="usable", event_status_reason="",
                     surprise_std_status="ok", surprise_std=0.5))
    rows.append(dict(event_id="GDP-out-of-scope", event_family="GDP", family_group="GDP", release_id=cid(4),
                     ts=tau_s(4), release_date_et=day(4).isoformat(), aligned=True, event_status="usable",
                     event_status_reason="", surprise_std_status="ok", surprise_std=0.5))
    return rows


def write_event_table(path: Path, drop_column: Optional[str] = None) -> None:
    out: Dict[str, list] = {c: [] for c in EVENT_ALLOWED_COLUMNS + EVENT_VALIDITY_ONLY_COLUMNS + ("actual", "spy_ret_5m")}
    for r in event_rows():
        for sym in ("SPY", "QQQ"):
            out["event_id"].append(r["event_id"]); out["event_family"].append(r["event_family"])
            out["family_group"].append(r["family_group"]); out["release_id"].append(r["release_id"])
            out["release_timestamp_utc"].append(None if r["ts"] is None else dt.datetime.fromtimestamp(r["ts"], tz=UTC))
            out["release_date_et"].append(r["release_date_et"])
            out["release_timestamp_minute_aligned"].append(r["aligned"])
            out["event_status"].append(r["event_status"]); out["event_status_reason"].append(r["event_status_reason"])
            out["surprise_std_status"].append(r["surprise_std_status"]); out["symbol"].append(sym)
            out["surprise_std"].append(r["surprise_std"]); out["actual"].append(3.25); out["spy_ret_5m"].append(0.0125)
    types = {"release_timestamp_utc": pa.timestamp("us", tz="UTC"), "release_timestamp_minute_aligned": pa.bool_(),
             "surprise_std": pa.float64(), "actual": pa.float64(), "spy_ret_5m": pa.float64()}
    arrays = {c: pa.array(v, type=types.get(c, pa.string())) for c, v in out.items() if c != drop_column}
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.table(arrays), path)


def write_historical_bars(root: Path, cfg) -> None:
    """Old dataset: every cluster window [-35, 34] complete, except OLD_MISSING. Forbidden price columns included."""
    by: Dict[Tuple[str, int], List[int]] = {}
    for i in range(N_CLUSTERS):
        for sym in ("SPY", "QQQ"):
            for k in W:
                if k in OLD_MISSING.get((i, sym), ()):
                    continue
                s = minute_s(i, k)
                by.setdefault((sym, dt.datetime.fromtimestamp(s, tz=UTC).year), []).append(s)
    for sym in ("SPY", "QQQ"):
        for year in cfg.bar_years:
            secs = sorted(by.get((sym, year), []))
            path = root / cfg.bar_path(sym, year)
            path.parent.mkdir(parents=True, exist_ok=True)
            ts = pa.array([dt.datetime.fromtimestamp(s, tz=UTC) for s in secs], type=pa.timestamp("us", tz="UTC"))
            pq.write_table(pa.table({"timestamp_utc": ts, "symbol": pa.array([sym] * len(secs), type=pa.string()),
                                     "open": pa.array([1.0] * len(secs)), "close": pa.array([1.0] * len(secs)),
                                     "volume": pa.array([1] * len(secs), type=pa.int64())}), path)


def write_historical_descriptor(root: Path, dataset_name: str = F.HISTORICAL_DATASET_ID,
                                fingerprint: str = F.HISTORICAL_FINGERPRINT) -> None:
    p = root / F.HISTORICAL_DESCRIPTOR
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"dataset_name": dataset_name, "fingerprint": fingerprint, "synthetic": True},
                            sort_keys=True) + "\n")


def historical_binding(root: Path, cfg, **override) -> SRC.HistoricalBinding:
    """An independent synthetic binding: the digests of the files as written by this fixture (C3-record shape)."""
    files = {rel: hashlib.sha256((root / rel).read_bytes()).hexdigest()
             for rel in SRC.expected_historical_paths(cfg)}
    fields = dict(source_path="synthetic/c3_authorization.yaml", source_commit="0" * 40, source_sha256="1" * 64,
                  dataset_id=F.HISTORICAL_DATASET_ID, dataset_fingerprint=F.HISTORICAL_FINGERPRINT,
                  descriptor_path=F.HISTORICAL_DESCRIPTOR,
                  descriptor_sha256=hashlib.sha256((root / F.HISTORICAL_DESCRIPTOR).read_bytes()).hexdigest(),
                  files=files)
    fields.update(override)
    return SRC.HistoricalBinding(**fields)


def registry_bytes(entries: Sequence[dict]) -> bytes:
    return yaml.safe_dump({"schema_version": 1, "registry_version": 1, "entries": list(entries)}, sort_keys=False).encode()


def present_offsets() -> Dict[Tuple[int, str], List[int]]:
    out: Dict[Tuple[int, str], List[int]] = {}
    for name, (i, syms, offs, _exp) in SCENARIOS.items():
        for s in syms:
            out[(i, s)] = list(offs)
    return out


def _stage_a_for(u) -> dict:
    sa = synthetic_stage_a(u)
    sa["authorization"] = {"path": C.AUTHORIZATION_PATH, "sha256": "3" * 64, "commit": "4" * 40,
                           "approved_by": "synthetic owner", "approval_date": "2027-01-10", "expires_on": "2027-01-20",
                           "documentation_snapshots": [dict(d) for d in C.BOUND_DOCUMENTATION_EVIDENCE],
                           "stage_a_tag": C.STAGE_A_TAG, "stage_a_manifest_sha256": "5" * 64}
    sa["third_party_versions"] = {"dist:synthetic": "1"}
    return sa


@dataclass
class Built:
    fixture: SyntheticFixture
    root: Path
    universe: object
    verification: object


def build(root: Path, registry_entries: Optional[Sequence[dict]] = None,
          offsets: Optional[Mapping[Tuple[int, str], Sequence[int]]] = None,
          drop_event_column: Optional[str] = None) -> Built:
    root = Path(root)
    entries = scenario_registry_entries() if registry_entries is None else list(registry_entries)
    reg_bytes = registry_bytes(entries)
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / F.EXCEPTION_REGISTRY).write_bytes(reg_bytes)
    (root / F.RESEARCH_CONFIG).write_text("split:\n  research_end: '2026-09-30'\n")
    registry = MarketExceptionRegistry.load(root / F.EXCEPTION_REGISTRY)
    cfg = inherited_config("synthetic", registry.content_sha256())
    write_event_table(root / F.EVENT_TABLE)
    write_historical_bars(root, cfg)
    write_historical_descriptor(root)
    binding = historical_binding(root, cfg)                 # digests established now, before any later change

    # "run-01" references with the unchanged M4-v1 functions (from the complete event table)
    reader = ProjectedParquetReader(root / F.EVENT_TABLE, "event_table", EVENT_ALLOWED_COLUMNS,
                                    EVENT_VALIDITY_ONLY_COLUMNS)
    from src.research.predictive_value.inventory.access import EVENT_READ_COLUMNS
    table = reader.read(EVENT_READ_COLUMNS)
    usable, valid_nan = reader.validity_flags("surprise_std")
    events, oos = V1CAL.reduce_events(table, usable, cfg, valid_nan)
    cal = V1CAL.build_calendar(events, cfg, oos)
    from src.research.predictive_value.inventory.feasibility import panel_eligibility
    inputs = {cfg.bar_path(s, y): root / cfg.bar_path(s, y) for s in cfg.symbols for y in cfg.bar_years}
    minutes = {s: V1B.load_bar_minutes(inputs, cfg, s) for s in cfg.symbols}
    v1_status = V1B.bar_status_table(cal.clusters, minutes, registry, cfg)
    family_ok, _ = panel_eligibility(cal, v1_status, cfg)
    ref = {"calendar.csv": V1T.render_calendar(cal.clusters), "unplaceable.csv": V1T.render_unplaceable(cal.unplaceable),
           "family_status.csv": V1T.render_family_status(cal.clusters, family_ok),
           "boundaries.csv": V1T.render_boundaries(V1CAL.compute_boundaries(cal.clusters, cfg)),
           "bar_status.csv": V1T.render_bar_status(cal.clusters, v1_status, cfg),
           "manifest.json": b'{"synthetic": "run-01 manifest"}\n'}
    run01 = root / F.RUN01_DIR
    run01.mkdir(parents=True, exist_ok=True)
    for name, data in ref.items():
        (run01 / name).write_bytes(data)
    if drop_event_column:
        (root / F.EVENT_TABLE).unlink()
        write_event_table(root / F.EVENT_TABLE, drop_column=drop_event_column)

    # the bound snapshot: planned from the same calendar bytes, VERIFIED, then bound by a Stage-B record
    non_session = frozenset(day(i) for i in NON_SESSION_IDX)
    u = build_universe(ref["calendar.csv"], is_session=lambda d: d not in non_session)
    assert len(u.intervals) == 500
    offs = present_offsets() if offsets is None else dict(offsets)
    by_iid = {f"{cid(i)}|{s}": list(v) for (i, s), v in offs.items()}
    sa = _stage_a_for(u)
    clk = FakeClock()
    res = RUN.run_acquisition(root, u, ProcessEvidenceFake(u, clk, offsets=by_iid), {}, sa, "real", clk.clock, clk.wall,
                              clk.sleep)
    assert res.verdict == C.VERIFIED
    ver = S.verify_snapshot(root, u, sa)
    t = INV.stage_b_record_template(ver)
    t[INV.STAGE_B_KEY].update(bound=True, verified_by="synthetic owner", verification_date="2027-01-16",
                              statement="synthetic fixture")
    rec_bytes = yaml.safe_dump(t).encode()
    (root / C.STAGE_B_RECORD_PATH).write_bytes(rec_bytes)
    trusted = INV.parse_stage_b_record(rec_bytes)
    fixture = SyntheticFixture(root=root, universe=u, trusted=trusted, registry_content_sha256=registry.content_sha256(),
                               run01_sha256={n: hashlib.sha256(b).hexdigest() for n, b in ref.items()},
                               non_session_dates=non_session, historical_binding=binding)
    return Built(fixture, root, u, ver)


def expected_index_statuses() -> Dict[Tuple[str, str, str], str]:
    """(cluster_id, symbol, design) -> hand-derived status, for the scenario pairs and the non-session clusters."""
    out = {}
    for name, (i, syms, _offs, exp) in SCENARIOS.items():
        for s in syms:
            for d, st in zip(F.DESIGNS, exp):
                out[(cid(i), s, d)] = st
    for i in NON_SESSION_IDX:
        for s in ("SPY", "QQQ"):
            for d in F.DESIGNS:
                out[(cid(i), s, d)] = "exchange_closed_session"
    return out
