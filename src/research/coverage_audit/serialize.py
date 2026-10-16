"""Deterministic serialization of the audit outputs.

daily_coverage.csv bands are mutually exclusive and sum to n_bars (New York local time):
  n_overnight [00:00,04:00) | n_premarket [04:00,09:30) (with n_pm_* hourly sub-bands) |
  n_session_regular [official NYSE open, official close) on NYSE sessions ONLY (0 on non-session dates;
  early closes end at 13:00) | n_clock_regular_outside_session [09:30,16:00) not inside an official
  session (holidays, weekends, early-close afternoons -- preserved, never dropped) | n_1600_2000
  [16:00,20:00) | n_late [20:00,24:00). n_session_regular_expected = official session minutes (0 on
  non-session dates). n_bars_0759_0904 / full_0759_0904 are a clock-time window, independent of sessions.
  Registered market exceptions are ANNOTATIONS (registry_ids); they never change expected minutes.
out_of_domain_dates.csv: every record whose actual New York date is outside the declared audit domain
  (see analysis.CoverageDomain), with that actual date -- never clipped into the domain or dropped.

CSV: UTF-8 without BOM, LF, comma separator, one header row, no quoting (fields are asserted free of
comma, quote, CR and LF), booleans true/false, base-10 integers, dates YYYY-MM-DD, local times HH:MM,
UTC instants YYYY-MM-DDTHH:MM:SSZ, undefined values as the empty field. Floating-point values are
refused. JSON: UTF-8, keys sorted, 2-space indent, LF, trailing newline, no NaN/Infinity.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from typing import Any, Dict, Iterable, Sequence, Tuple

from .contract import PREMARKET_HOUR_BANDS
from .errors import AuditStop

MANIFEST = "manifest.json"
HEADERS: Dict[str, Tuple[str, ...]] = {
    "window_coverage.csv": (
        "cluster_id", "symbol", "group", "ny_date", "release_local_time", "utc_offset_minutes",
        "days_from_dst_transition", "n_expected", "n_observed", "n_missing", "n_missing_pre_release",
        "n_missing_post_release", "n_missing_runs", "longest_missing_run", "first_observed_offset",
        "last_observed_offset", "missing_offsets", "n_duplicate_timestamps", "n_misaligned_timestamps",
        "registry_ids", "inventory_bar_status", "inventory_consistent"),
    "offset_coverage.csv": ("symbol", "group", "year", "offset", "local_time", "n_windows", "n_present"),
    "daily_coverage.csv": (
        "symbol", "ny_date", "nyse_session", "early_close", "release_day", "release_groups", "utc_offset_minutes",
        "days_from_dst_transition", "n_bars", "first_bar_local", "last_bar_local", "n_overnight", "n_premarket",
        *[name for name, _a, _b in PREMARKET_HOUR_BANDS], "first_premarket_bar_local", "n_bars_0759_0904",
        "full_0759_0904", "n_session_regular", "n_session_regular_expected", "session_open_bar",
        "session_last_bar", "n_clock_regular_outside_session", "n_1600_2000", "n_late",
        "n_duplicate_timestamps", "n_misaligned_timestamps", "registry_ids"),
    "out_of_domain_dates.csv": ("symbol", "ny_date", "position", "n_aligned", "n_misaligned", "n_duplicate_extra"),
    "session_minute_profile.csv": ("symbol", "year", "local_time", "n_sessions", "n_sessions_with_bar"),
    "file_inventory.csv": (
        "path", "symbol", "year", "byte_sha256", "n_rows", "n_unique_timestamps", "n_duplicate_timestamps",
        "n_misaligned_timestamps", "n_rows_outside_file_year", "n_local_dates_outside_file_year",
        "first_timestamp_utc", "last_timestamp_utc", "n_local_dates_with_bars", "n_nyse_sessions",
        "n_sessions_with_bars", "n_sessions_full_regular", "n_sessions_with_premarket",
        "n_sessions_with_0759_bar", "n_sessions_full_0759_0904"),
}
CSV_FILES: Tuple[str, ...] = tuple(sorted(HEADERS))
OUTPUT_FILES: Tuple[str, ...] = CSV_FILES + (MANIFEST,)
_FORBIDDEN = (",", '"', "\r", "\n")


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
        raise AuditStop("unserializable_value", "floating-point values are not permitted in audit outputs")
    if isinstance(v, dt.datetime):
        raise AuditStop("unserializable_value", "datetimes must be pre-formatted")
    if isinstance(v, dt.date):
        return v.isoformat()
    text = str(v)
    if any(ch in text for ch in _FORBIDDEN):
        raise AuditStop("unserializable_identifier", "a field contains a comma, quote or line break")
    return text


def csv_bytes(name: str, rows: Iterable[Sequence[Any]]) -> bytes:
    header = HEADERS[name]
    lines = [",".join(header)]
    for r in rows:
        if len(r) != len(header):
            raise AuditStop("output_schema", f"{name}: row width {len(r)} != {len(header)}")
        lines.append(",".join(_field(v) for v in r))
    return ("\n".join(lines) + "\n").encode("utf-8")


def json_bytes(obj: Any) -> bytes:
    return (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
