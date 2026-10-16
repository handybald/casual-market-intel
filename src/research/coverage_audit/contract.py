"""Timestamp-only coverage audit contract (M4-I2-C2; POST-INVENTORY DIAGNOSTIC).

This module is the single source of the audit's constants. The audit is NOT part of the frozen
M4-I1 inventory: it lives outside `src/research/predictive_value/**` (so it is outside the frozen
behavior-code fingerprint and the inventory's untracked-code scope), never imports the inventory,
never changes an eligibility rule, and never alters the original NO GO result.

It reads, from the market-bar files, ONLY `timestamp_utc` and `symbol`, by explicit Parquet column
projection. Prices, volumes, VWAP, trade counts, surprise values, returns and targets are never read.
"""
from __future__ import annotations

from typing import Dict, Tuple

AUDIT_VERSION = 1
AUDIT_SCOPE = "m4-i2-c-timestamp-coverage-audit-v1"
LABEL = "POST-INVENTORY DIAGNOSTIC"

# --- the frozen window under audit (the inventory's 66-bar requirement, restated, not imported) ---
WINDOW_FIRST = -31                      # b(-31): 07:59 ET for an 08:30 ET release
WINDOW_LAST = 34                        # b(34):  09:04 ET for an 08:30 ET release (inclusive)
WINDOW_OFFSETS: Tuple[int, ...] = tuple(range(WINDOW_FIRST, WINDOW_LAST + 1))
assert len(WINDOW_OFFSETS) == 66

SYMBOLS: Tuple[str, ...] = ("SPY", "QQQ")
GROUPS: Tuple[str, ...] = ("CPI", "NFP")
BAR_YEARS: Tuple[int, ...] = tuple(range(2016, 2027))
BARS_TEMPLATE = "data/interim/alpaca/sip/{symbol}/1min/raw/{year}.parquet"
REGISTRY_PATH = "config/market_exceptions.yaml"
# Declared source coverage: the committed dataset descriptor (benchmark interval, per-year expected NYSE
# sessions and normalized-artifact hashes). With the frozen research_end recorded in the run-01 manifest
# it defines the audit date domain (analysis.CoverageDomain); observed bars never define it.
DESCRIPTOR_PATH = "metadata/datasets/core_market_alpaca_sip_1min_raw_qqq_spy.json"
FROZEN_MARKET_DATASET_FINGERPRINT = "sha256:b4c6573e873774053183ecbe9a8a981431926795b8bcaaa9b6c440e7b654b1d7"
FROZEN_RESEARCH_END = "2026-09-30"
INVENTORY_RUN_DIR = "data/reports/m4_inventory/v1/run-01"
INVENTORY_FILES: Tuple[str, ...] = ("bar_status.csv", "calendar.csv", "manifest.json")
NY_TIMEZONE = "America/New_York"
PROVIDER, FEED = "alpaca", "sip"

# --- column contract ------------------------------------------------------------------------------
ALLOWED_BAR_COLUMNS: Tuple[str, ...] = ("timestamp_utc", "symbol")
# The complete column set written by src/data/normalize/market.py (BAR_COLUMNS + provenance columns).
# A file whose column NAMES differ is an unexpected schema change -> STOP. Only names and the types
# of the two allowed columns are inspected (Parquet footer metadata); no other column is read.
EXPECTED_BAR_COLUMN_NAMES = frozenset({
    "timestamp_utc", "open", "high", "low", "close", "volume", "vwap", "transactions",
    "symbol", "source", "feed", "feed_scope", "timeframe", "adjustment",
    "retrieval_timestamp_utc", "normalized_at_utc", "raw_artifact_checksum", "raw_artifact_path",
})
UTC_ZONES = ("UTC", "Etc/UTC", "+00:00", "Z")

# --- the original inventory (preserved, read-only) --------------------------------------------------
CALENDAR_HEADER = ("cluster_id", "instant_utc", "group", "ny_date", "families_present", "is_eval_step")
BAR_STATUS_HEADER = ("cluster_id", "symbol", "status")
FROZEN_INVENTORY_REFERENCE: Dict[str, str] = {
    "inventory_tag": "m4-inventory-v1",
    "inventory_commit": "6311f015507093c1c5da1ebdf4fcff4d2221be02",
    "inventory_authorization_commit": "d1d76c0aa9342afd6d630ab862ded8f68f3d8922",
    "run_dir": INVENTORY_RUN_DIR,
    "verdict": "NO GO",
    "manifest_sha256": "bf1f3b0bf8cf90a36d031fe818a968b9d635655d2a5539cebdc700f1f7aa4f71",
    "calendar_sha256": "9456d03e436348d3a7d222dce28e8e0466904884e4ec8404ae3ce45aa65da2b1",
    "bar_status_sha256": "cea9be0bf29ab186c41af3950d0211d946aaf4c3f1eb0b16e5511eb992e40b8b",
    "estar_fingerprint": "c682ce2503c8ec04aea63029ac3a603c42c1cc42ba3811e40ae644fb06731965",
}

# --- New York local-time bands (minutes after local midnight) --------------------------------------
PREMARKET_START = 4 * 60                # 04:00 ET
REGULAR_OPEN = 9 * 60 + 30              # 09:30 ET
AFTER_HOURS_END = 20 * 60               # 20:00 ET
PREMARKET_HOUR_BANDS: Tuple[Tuple[str, int, int], ...] = (
    ("n_pm_0400", 240, 300), ("n_pm_0500", 300, 360), ("n_pm_0600", 360, 420),
    ("n_pm_0700", 420, 480), ("n_pm_0800", 480, 540), ("n_pm_0900", 540, 570))

# --- statuses and exit codes ------------------------------------------------------------------------
COMPLETE = "COMPLETE"
INCONSISTENT = "INCONSISTENT"            # published; audit disagrees with the frozen inventory bar status
STOP_INTEGRITY = "STOP-INTEGRITY"
EXECUTION_FAILED = "EXECUTION-FAILED"
REFUSED = "REFUSED"
EXIT_CODES = {COMPLETE: 0, INCONSISTENT: 11, STOP_INTEGRITY: 20, EXECUTION_FAILED: 30, REFUSED: 3}


def bar_inputs() -> Tuple[str, ...]:
    return tuple(BARS_TEMPLATE.format(symbol=s, year=y) for s in SYMBOLS for y in BAR_YEARS)


def inventory_inputs() -> Tuple[str, ...]:
    return tuple(f"{INVENTORY_RUN_DIR}/{n}" for n in INVENTORY_FILES)


def input_paths() -> Tuple[str, ...]:
    """Every file the audit may open: 22 bar files, the registry, the dataset descriptor and the 3
    run-01 inventory artifacts (27)."""
    return tuple(sorted(bar_inputs() + (REGISTRY_PATH, DESCRIPTOR_PATH) + inventory_inputs()))
