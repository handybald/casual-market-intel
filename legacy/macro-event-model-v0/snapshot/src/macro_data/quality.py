from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Iterable

import pandas as pd

from .schemas import MacroEvent


@dataclass(frozen=True, slots=True)
class QualitySummary:
    total_rows: int
    usable_rows: int
    issue_counts: dict[str, int]


def event_quality_issues(event: MacroEvent) -> list[str]:
    issues: list[str] = []
    if event.release_timestamp_utc.tzinfo is None:
        issues.append("release_timestamp_timezone_naive")
    if event.consensus is None:
        issues.append("missing_consensus")
    if event.actual is None:
        issues.append("missing_actual")
    return issues


def summarize_quality(
    statuses: Iterable[str], usable_flags: Iterable[bool] | None = None
) -> QualitySummary:
    statuses = list(statuses)
    counter: Counter[str] = Counter()
    usable = 0
    for status in statuses:
        if status != "ok":
            counter.update(item for item in status.split(";") if item)
    if usable_flags is None:
        usable = sum(status == "ok" for status in statuses)
    else:
        usable = sum(bool(flag) for flag in usable_flags)
    return QualitySummary(len(statuses), usable, dict(sorted(counter.items())))


def validate_event_frame(frame: pd.DataFrame) -> list[str]:
    required = {"event_id", "event_name", "release_timestamp_utc", "actual", "consensus"}
    missing = sorted(required - set(frame.columns))
    if missing:
        return [f"missing_columns:{','.join(missing)}"]
    issues: list[str] = []
    if frame["event_id"].duplicated().any():
        issues.append("duplicate_event_id")
    timestamps = pd.to_datetime(frame["release_timestamp_utc"], errors="coerce", utc=False)
    if timestamps.isna().any():
        issues.append("missing_timestamp")
    if getattr(timestamps.dt, "tz", None) is None:
        issues.append("timezone_naive_timestamp")
    if frame["consensus"].isna().any():
        issues.append("missing_consensus")
    return issues
