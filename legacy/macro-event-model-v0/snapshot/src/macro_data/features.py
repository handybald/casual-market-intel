from __future__ import annotations

from datetime import timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

INTRADAY_HORIZONS = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "60m": 60}
NEW_YORK = ZoneInfo("America/New_York")


def compute_surprise(
    actual: float | None, consensus: float | None, unit: str | None = None
) -> dict[str, float | None]:
    if actual is None or consensus is None:
        return {"surprise_raw": None, "surprise_pct": None}
    raw = actual - consensus
    unit_text = (unit or "").casefold()
    is_percentage_indicator = "%" in unit_text or "percent" in unit_text
    pct = None if is_percentage_indicator or consensus == 0 else raw / abs(consensus)
    return {"surprise_raw": raw, "surprise_pct": pct}


def is_regular_us_session(timestamp: pd.Timestamp) -> bool:
    local = timestamp.tz_convert(NEW_YORK)
    minutes = local.hour * 60 + local.minute
    return local.weekday() < 5 and 570 <= minutes < 960


def _first_position_at_or_after(index: pd.DatetimeIndex, timestamp: pd.Timestamp) -> int | None:
    position = int(index.searchsorted(timestamp, side="left"))
    return position if position < len(index) else None


def _last_position_before(index: pd.DatetimeIndex, timestamp: pd.Timestamp) -> int | None:
    position = int(index.searchsorted(timestamp, side="left")) - 1
    return position if position >= 0 else None


def calculate_market_features(
    bars: pd.DataFrame, release_timestamp_utc: Any
) -> tuple[dict[str, float | None], list[str]]:
    """Calculate returns using a documented first-full-bar convention.

    Bar timestamps denote the start of each one-minute interval. ``price(t)`` is
    the open of the first full bar beginning at or after the release. An h-minute
    return ends at the close of the bar ending at ``t + h``. ``return_1d`` uses
    the first bar close at or after 24 elapsed hours, not a trading-session day.
    """
    result: dict[str, float | None] = {
        **{f"pre_return_{label}": None for label in ("5m", "30m")},
        **{f"return_{label}": None for label in (*INTRADAY_HORIZONS, "1d")},
    }
    issues: list[str] = []
    if bars.empty:
        return result, ["market_data_missing"]

    frame = bars.copy()
    frame["timestamp_utc"] = pd.to_datetime(frame["timestamp_utc"], utc=True)
    frame = frame.sort_values("timestamp_utc").drop_duplicates("timestamp_utc", keep="last")
    frame = frame.set_index("timestamp_utc")
    index = frame.index
    release = pd.Timestamp(release_timestamp_utc)
    if release.tzinfo is None:
        return result, ["release_timestamp_timezone_naive"]
    release = release.tz_convert("UTC")
    anchor_target = release.ceil("min")
    anchor_position = _first_position_at_or_after(index, anchor_target)
    if anchor_position is None or index[anchor_position] - anchor_target > timedelta(minutes=2):
        return result, ["market_anchor_missing"]

    anchor_time = index[anchor_position]
    anchor_price = float(frame.iloc[anchor_position]["open"])
    if anchor_price <= 0:
        return result, ["market_anchor_invalid"]

    if not is_regular_us_session(release):
        issues.append("event_outside_regular_us_session")

    for label, minutes in (("5m", 5), ("30m", 30)):
        end_position = _last_position_before(index, anchor_time)
        start_position = _first_position_at_or_after(index, anchor_time - timedelta(minutes=minutes))
        if start_position is None or end_position is None or start_position > end_position:
            issues.append(f"missing_pre_window_{label}")
            continue
        expected_start = anchor_time - timedelta(minutes=minutes)
        if index[start_position] - expected_start > timedelta(minutes=1):
            issues.append(f"market_gap_pre_{label}")
            continue
        start_price = float(frame.iloc[start_position]["open"])
        end_price = float(frame.iloc[end_position]["close"])
        result[f"pre_return_{label}"] = end_price / start_price - 1.0

    for label, minutes in INTRADAY_HORIZONS.items():
        target_bar_start = anchor_time + timedelta(minutes=minutes - 1)
        position = _first_position_at_or_after(index, target_bar_start)
        if position is None or index[position] - target_bar_start > timedelta(minutes=1):
            issues.append(f"missing_post_window_{label}")
            continue
        result[f"return_{label}"] = float(frame.iloc[position]["close"]) / anchor_price - 1.0

    one_day_target = anchor_time + timedelta(days=1) - timedelta(minutes=1)
    one_day_position = _first_position_at_or_after(index, one_day_target)
    if one_day_position is None or index[one_day_position] - one_day_target > timedelta(minutes=2):
        issues.append("missing_post_window_1d")
        if release.tz_convert(NEW_YORK).weekday() >= 4:
            issues.append("possible_weekend_or_market_holiday")
    else:
        result["return_1d"] = (
            float(frame.iloc[one_day_position]["close"]) / anchor_price - 1.0
        )
    return result, sorted(set(issues))

