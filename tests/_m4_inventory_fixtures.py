"""Synthetic fixtures for the M4-I1 inventory tests. NO real data is read or written.

A fixture root mirrors the repository layout under a temporary directory:
  data/processed/event_response/event_response_v2.parquet
  data/interim/alpaca/sip/{SYM}/1min/raw/{YEAR}.parquet
  config/market_exceptions.yaml
  config/event_research.yaml
Every file deliberately also carries FORBIDDEN columns (prices, volumes, surprise magnitudes,
returns, baseline fields) filled with distinctive marker values, so tests can prove the inventory
never reads them and never leaks them.
"""
from __future__ import annotations

import copy
import datetime as dt
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple
from zoneinfo import ZoneInfo

import pyarrow as pa
import pyarrow.parquet as pq
import yaml

from src.data.market_exceptions import MarketExceptionRegistry
from src.research.predictive_value.inventory import load_config

REPO_ROOT = Path(__file__).resolve().parents[1]
UTC = dt.timezone.utc
NY = ZoneInfo("America/New_York")
SYMBOLS = ("SPY", "QQQ")

# Marker values for forbidden content: they must never appear in any output, log or exception.
MARKERS = {"close": 987654.321, "open": 987650.125, "high": 987660.5, "low": 987640.75, "vwap": 987655.0625,
           "volume": 13579246, "transactions": 24681357, "actual": 24680.1357, "forecast": 11223.3445,
           "previous": 55443.2211, "surprise_raw": 97531.8642, "surprise_std": 8642.9753, "post5m_ret": 0.0777777,
           "expected_post5m_ret": 0.0555555}
MARKER_STRINGS = ("987654", "987650", "987660", "987640", "987655", "13579246", "24681357", "24680.1357",
                  "11223.3445", "55443.2211", "97531.8642", "8642.9753", "0.0777777", "0.0555555")


@dataclass
class EventSpec:
    event_id: str
    family: str
    instant: Optional[dt.datetime]
    minute_aligned: Optional[bool] = True
    event_status: Optional[str] = "usable"
    surprise_std_status: Optional[str] = "ok"
    surprise_std: str = "finite"                # finite | null | nan | posinf | neginf
    release_id: Optional[str] = "auto"
    symbols: Tuple[str, ...] = SYMBOLS
    make_bars: bool = True                      # False: generate no bars around this instant


def cpi_instant(year: int, month: int) -> dt.datetime:
    return dt.datetime(year, month, 12, 13, 30, tzinfo=UTC)


def nfp_instant(year: int, month: int) -> dt.datetime:
    return dt.datetime(year, month, 5, 13, 30, tzinfo=UTC)


def month_seq(start: Tuple[int, int], n: int) -> List[Tuple[int, int]]:
    y, m = start
    out = []
    for _ in range(n):
        out.append((y, m))
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def default_events(n_pre: int = 30, n_eval: int = 24, nfp: bool = True) -> List[EventSpec]:
    """CPI m/m + Core CPI m/m simultaneous on day 12, NFP on day 5; n_pre months before 2023-01
    and n_eval months from 2023-01."""
    index = 2023 * 12 - n_pre                     # months since year 0, January 2023 = 2023*12
    months = month_seq((index // 12, index % 12 + 1), n_pre + n_eval)
    assert months[n_pre] == (2023, 1), months[n_pre]
    evs: List[EventSpec] = []
    for (y, m) in months:
        tag = f"{y:04d}{m:02d}"
        evs.append(EventSpec(f"CPI-{tag}", "CPI_MOM", cpi_instant(y, m)))
        evs.append(EventSpec(f"CORE-{tag}", "CORE_CPI_MOM", cpi_instant(y, m)))
        if nfp:
            evs.append(EventSpec(f"NFP-{tag}", "NFP", nfp_instant(y, m)))
    return evs


def release_id_for(instant: dt.datetime) -> str:
    return instant.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S+00:00")


@dataclass
class BarSpec:
    drop: Dict[Tuple[dt.datetime, str], Set[int]] = field(default_factory=dict)   # (instant, symbol) -> offsets
    duplicate: Set[Tuple[dt.datetime, str, int]] = field(default_factory=set)
    misaligned: Set[Tuple[dt.datetime, str, int]] = field(default_factory=set)    # +30 s
    extra_symbol_value: Optional[str] = None                                      # wrong symbol in column


def registry_entry(rid: str, classification: str, symbols: Sequence[str], start: dt.datetime,
                   end: dt.datetime) -> dict:
    s_local, e_local = start.astimezone(NY), end.astimezone(NY)
    return {"id": rid, "classification": classification, "status": "observed", "symbols": list(symbols),
            "provider": "alpaca", "feed": "sip", "date": s_local.date().isoformat(), "timezone": "America/New_York",
            "start_local": s_local.strftime("%H:%M"), "end_local": e_local.strftime("%H:%M"),
            "start_utc": start.strftime("%Y-%m-%dT%H:%M:%SZ"), "end_utc": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "retry_appropriate": classification == "temporary_fetch_failure",
            "invalidates_event_window": True, "evidence": "synthetic fixture", "source": "synthetic fixture",
            "notes": ""}


FROZEN_YEARS = tuple(range(2016, 2027))
REAL_REGISTRY_HASH = "12ec83cfca55cf5ea9558d3db2fb903edb2e837e5c6a05207f508c415458df01"


@dataclass
class Fixture:
    root: Path
    config: object
    raw_config: dict

    @property
    def config_path(self) -> Path:
        return self.root / "config/m4_inventory_v1.yaml"


def write_config_text(root: Path, registry_hash: str, text: Optional[str] = None) -> Path:
    """Copy the repository configuration verbatim, replacing only the registry identity line."""
    src = (REPO_ROOT / "config/m4_inventory_v1.yaml").read_text(encoding="utf-8") if text is None else text
    assert src.count(REAL_REGISTRY_HASH) == 1 or text is not None
    out = root / "config/m4_inventory_v1.yaml"
    out.write_text(src.replace(REAL_REGISTRY_HASH, registry_hash), encoding="utf-8")
    return out


def write_config_mapping(root: Path, raw: dict) -> Path:
    out = root / "config/m4_inventory_v1.yaml"
    out.write_text(yaml.safe_dump(raw, sort_keys=True), encoding="utf-8")
    return out


def event_table_of(events: Sequence[EventSpec]) -> pa.Table:
    return _event_table(events, None)


def mutate_rows(table: pa.Table, predicate, **changes) -> pa.Table:
    """Return a copy of `table` with `changes` applied to rows where predicate(row_dict) is true."""
    rows = table.to_pylist()
    for r in rows:
        if predicate(r):
            r.update(changes)
    return pa.Table.from_pylist(rows, schema=table.schema)


def append_rows(table: pa.Table, predicate, **changes) -> pa.Table:
    rows = table.to_pylist()
    extra = [dict(r, **changes) for r in rows if predicate(r)]
    return pa.Table.from_pylist(rows + extra, schema=table.schema)


def _event_table(events: Sequence[EventSpec], shuffle_seed: Optional[int]) -> pa.Table:
    rows = []
    for ev in events:
        rid = release_id_for(ev.instant) if (ev.release_id == "auto" and ev.instant is not None) else (
            None if ev.release_id == "auto" else ev.release_id)
        sval = {"finite": MARKERS["surprise_std"], "null": None, "nan": float("nan"), "posinf": float("inf"),
                "neginf": float("-inf")}[ev.surprise_std]
        for sym in ev.symbols:
            rows.append({"event_id": ev.event_id, "event_family": ev.family, "family_group": "macro",
                         "release_id": rid, "release_timestamp_utc": ev.instant,
                         "release_date_et": ev.instant.astimezone(NY).date().isoformat() if ev.instant else None,
                         "release_timestamp_minute_aligned": ev.minute_aligned, "event_status": ev.event_status,
                         "event_status_reason": None if ev.event_status == "usable" else "fixture",
                         "surprise_std_status": ev.surprise_std_status, "symbol": sym, "surprise_std": sval,
                         # forbidden columns, with markers
                         "actual": MARKERS["actual"], "forecast": MARKERS["forecast"], "previous": MARKERS["previous"],
                         "surprise_raw": MARKERS["surprise_raw"], "post5m_ret": MARKERS["post5m_ret"],
                         "expected_post5m_ret": MARKERS["expected_post5m_ret"], "post5m_status": "ok"})
    if shuffle_seed is not None:
        random.Random(shuffle_seed).shuffle(rows)
    schema = pa.schema([("event_id", pa.string()), ("event_family", pa.string()), ("family_group", pa.string()),
                        ("release_id", pa.string()), ("release_timestamp_utc", pa.timestamp("ns", tz="UTC")),
                        ("release_date_et", pa.string()), ("release_timestamp_minute_aligned", pa.bool_()),
                        ("event_status", pa.string()), ("event_status_reason", pa.string()),
                        ("surprise_std_status", pa.string()), ("symbol", pa.string()), ("surprise_std", pa.float64()),
                        ("actual", pa.float64()), ("forecast", pa.float64()), ("previous", pa.float64()),
                        ("surprise_raw", pa.float64()), ("post5m_ret", pa.float64()),
                        ("expected_post5m_ret", pa.float64()), ("post5m_status", pa.string())])
    return pa.Table.from_pylist(rows, schema=schema)


def _bar_tables(instants: Iterable[dt.datetime], years: Sequence[int], bars: BarSpec,
                shuffle_seed: Optional[int], naive: bool) -> Dict[Tuple[str, int], pa.Table]:
    tz = None if naive else "UTC"
    schema = pa.schema([("timestamp_utc", pa.timestamp("ns", tz=tz)), ("open", pa.float64()), ("high", pa.float64()),
                        ("low", pa.float64()), ("close", pa.float64()), ("volume", pa.int64()),
                        ("vwap", pa.float64()), ("transactions", pa.int64()), ("symbol", pa.string())])
    by: Dict[Tuple[str, int], List[dict]] = {(s, y): [] for s in SYMBOLS for y in years}
    for inst in sorted(set(instants)):
        for sym in SYMBOLS:
            dropped = bars.drop.get((inst, sym), set())
            for k in range(-31, 35):
                if k in dropped:
                    continue
                ts = inst + dt.timedelta(minutes=k)
                if (inst, sym, k) in bars.misaligned:
                    ts = ts + dt.timedelta(seconds=30)
                row = {"timestamp_utc": ts.replace(tzinfo=None) if naive else ts, "open": MARKERS["open"],
                       "high": MARKERS["high"], "low": MARKERS["low"], "close": MARKERS["close"],
                       "volume": MARKERS["volume"], "vwap": MARKERS["vwap"], "transactions": MARKERS["transactions"],
                       "symbol": bars.extra_symbol_value or sym}
                copies = 2 if (inst, sym, k) in bars.duplicate else 1
                for _ in range(copies):
                    by[(sym, ts.year)].append(dict(row))
    out = {}
    for key, rows in by.items():
        if shuffle_seed is not None:
            random.Random(shuffle_seed + key[1]).shuffle(rows)
        out[key] = pa.Table.from_pylist(rows, schema=schema)
    return out


def build_fixture(root: Path, events: Optional[Sequence[EventSpec]] = None, bars: Optional[BarSpec] = None,
                  registry_entries: Sequence[dict] = (), years: Sequence[int] = FROZEN_YEARS,
                  research_end: str = "2026-09-30", shuffle_seed: Optional[int] = None,
                  naive_bars: bool = False, config_overrides: Optional[dict] = None,
                  event_table: Optional[pa.Table] = None) -> Fixture:
    events = list(default_events() if events is None else events)
    bars = bars or BarSpec()
    root.mkdir(parents=True, exist_ok=True)
    ev_path = root / "data/processed/event_response/event_response_v2.parquet"
    ev_path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(event_table if event_table is not None else _event_table(events, shuffle_seed), ev_path)
    instants = [e.instant for e in events if e.instant is not None and e.make_bars]
    for (sym, year), table in _bar_tables(instants, years, bars, shuffle_seed, naive_bars).items():
        p = root / f"data/interim/alpaca/sip/{sym}/1min/raw/{year}.parquet"
        p.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(table, p)
    (root / "config").mkdir(exist_ok=True)
    reg = {"schema_version": 1, "registry_version": 1, "entries": list(registry_entries)}
    (root / "config/market_exceptions.yaml").write_text(yaml.safe_dump(reg, sort_keys=True), encoding="utf-8")
    (root / "config/event_research.yaml").write_text(
        yaml.safe_dump({"split": {"research_end": research_end}}), encoding="utf-8")
    reg_hash = MarketExceptionRegistry.load(root / "config/market_exceptions.yaml").content_sha256()
    path = write_config_text(root, reg_hash)
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if config_overrides:
        raw = copy.deepcopy(raw)
        for k, v in config_overrides.items():
            raw[k] = v
        write_config_mapping(root, raw)
        return Fixture(root=root, config=None, raw_config=raw)
    return Fixture(root=root, config=load_config(path, "synthetic"), raw_config=raw)
