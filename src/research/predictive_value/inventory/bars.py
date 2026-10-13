"""Bar-existence validation (§17.2 D, E, F).

Only the `timestamp_utc` and `symbol` columns of the canonical bar files are read. A window is
complete iff every one of the 66 required minute starts b(-31)..b(34) occurs exactly once; nothing
is interpolated, filled, rounded or substituted.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List
from zoneinfo import ZoneInfo

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc

from src.data.market_exceptions import ExceptionClass, MarketExceptionRegistry

from .access import BAR_ALLOWED_COLUMNS, BAR_SCHEMA, ProjectedParquetReader
from .calendar import NS_PER_MIN, Cluster, ns_to_datetime
from .config import InventoryConfig
from .errors import InventoryStop

# Reason codes, in precedence order (§17.2 E).
PROVISIONAL = "provisional"
PROVIDER_GAP = "provider_gap_in_window"
EXCHANGE_CLOSED = "exchange_closed"
HALT_OR_NO_TRADE = "halt_or_no_trade_in_window"
INSUFFICIENT = "insufficient_market_window"
VALID = "valid"
BAR_STATUSES = (PROVISIONAL, PROVIDER_GAP, EXCHANGE_CLOSED, HALT_OR_NO_TRADE, INSUFFICIENT, VALID)

_GAP_CLASSES = {ExceptionClass.PROVIDER_GAP, ExceptionClass.TEMPORARY_FETCH_FAILURE}
_CLOSED_CLASSES = {ExceptionClass.EXCHANGE_CLOSED}
_HALT_CLASSES = {ExceptionClass.MARKET_WIDE_HALT, ExceptionClass.LEGITIMATE_NO_TRADE_INTERVAL}


def load_bar_minutes(inputs: Dict[str, Path], cfg: InventoryConfig, symbol: str) -> np.ndarray:
    """Sorted int64 minute indices (minutes since epoch, UTC) of every bar start for `symbol`.

    STOP-INTEGRITY on: a missing expected file, an unexpected schema, a timezone-naive or null
    timestamp, a non-minute-aligned timestamp, a symbol mismatch, or a duplicate timestamp."""
    parts: List[np.ndarray] = []
    for year in cfg.bar_years:
        rel = cfg.bar_path(symbol, year)
        path = inputs.get(rel)                      # canonical, symlink-free (paths.canonical_input)
        if path is None or not path.is_file():
            raise InventoryStop("missing_input_file", f"bars file {rel} does not exist")
        reader = ProjectedParquetReader(path, f"bars:{rel}", BAR_ALLOWED_COLUMNS, schema=BAR_SCHEMA)
        table = reader.read(["timestamp_utc", "symbol"])
        sym = table.column("symbol")
        if sym.null_count:
            raise InventoryStop("bar_symbol_mismatch", f"{rel}: null symbol values")
        if table.num_rows and not pc.all(pc.equal(sym, pa.scalar(symbol))).as_py():
            raise InventoryStop("bar_symbol_mismatch", f"{rel}: symbol column differs from '{symbol}'")
        ts = table.column("timestamp_utc")
        if ts.null_count:
            raise InventoryStop("bar_timestamp_null", f"{rel}: null bar timestamps")
        ns = np.asarray(pc.cast(pc.cast(ts, pa.timestamp("ns", tz="UTC")), pa.int64()).to_numpy(), dtype=np.int64)
        if (ns % NS_PER_MIN).any():
            raise InventoryStop("bar_timestamp_not_minute_aligned", f"{rel}: bar timestamps not on minute starts")
        parts.append(ns // NS_PER_MIN)
    minutes = np.sort(np.concatenate(parts)) if parts else np.empty(0, dtype=np.int64)
    if minutes.size > 1 and (np.diff(minutes) == 0).any():
        raise InventoryStop("duplicate_bar_timestamp", f"duplicate bar timestamps for {symbol}")
    return minutes


def window_status(cluster: Cluster, symbol: str, minutes: np.ndarray, registry: MarketExceptionRegistry,
                  cfg: InventoryConfig) -> str:
    """First failure wins (§17.2 E). Window = [tau - 31 min, tau + 35 min) of bar starts."""
    zone = ZoneInfo(cfg.ny_timezone)
    tau_min = cluster.instant_ns // NS_PER_MIN
    first, last = tau_min + cfg.window_first, tau_min + cfg.window_last
    start = ns_to_datetime(first * NS_PER_MIN)
    end = ns_to_datetime((last + 1) * NS_PER_MIN)
    last_bar = ns_to_datetime(last * NS_PER_MIN)
    if last_bar.astimezone(zone).date() > cfg.research_end:
        return PROVISIONAL
    classes = {h.entry.classification
               for h in registry.query_window(symbol, start, end, provider=cfg.provider, feed=cfg.feed).hits}
    if classes & _GAP_CLASSES:
        return PROVIDER_GAP
    if classes & _CLOSED_CLASSES:
        return EXCHANGE_CLOSED
    if classes & _HALT_CLASSES:
        return HALT_OR_NO_TRADE
    lo = np.searchsorted(minutes, first, side="left")
    hi = np.searchsorted(minutes, last + 1, side="left")
    if int(hi - lo) != cfg.window_length:      # minutes are unique and minute-aligned
        return INSUFFICIENT
    return VALID


def bar_status_table(clusters, minutes_by_symbol: Dict[str, np.ndarray], registry: MarketExceptionRegistry,
                     cfg: InventoryConfig) -> Dict[tuple, str]:
    return {(c.cluster_id, s): window_status(c, s, minutes_by_symbol[s], registry, cfg)
            for c in clusters for s in cfg.symbols}
