from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterable, Mapping
from zoneinfo import ZoneInfo

from .schemas import MacroEvent, MarketBar

EASTERN = ZoneInfo("America/New_York")
_NUMBER_RE = re.compile(r"[-+]?\d[\d,]*(?:\.\d+)?")
_MULTIPLIERS = {"K": 1_000.0, "M": 1_000_000.0, "B": 1_000_000_000.0}


def parse_number(value: Any) -> float | None:
    """Parse provider values such as ``3.2%``, ``187K`` and ``1.1M``."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().upper()
    match = _NUMBER_RE.search(text)
    if not match:
        return None
    number = float(match.group(0).replace(",", ""))
    suffix = text[match.end() :].strip()[:1]
    return number * _MULTIPLIERS.get(suffix, 1.0)


def to_utc(value: str | datetime, *, assume_timezone: ZoneInfo = EASTERN) -> datetime:
    """Convert an ISO/provider timestamp to UTC without applying a fixed offset."""
    if isinstance(value, str):
        normalized = value.strip().replace("Z", "+00:00")
        parsed = datetime.fromisoformat(normalized)
    else:
        parsed = value
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=assume_timezone)
    return parsed.astimezone(UTC)


def _event_id(source: str, source_id: str | None, name: str, timestamp: datetime) -> str:
    identity = f"{source}|{source_id or ''}|{name}|{timestamp.isoformat()}"
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]


def normalize_trading_economics(
    rows: Iterable[Mapping[str, Any]],
    event_mapping: Mapping[str, str],
    *,
    raw_file: str | Path | None = None,
) -> list[MacroEvent]:
    """Normalize Trading Economics calendar rows into provider-independent events."""
    normalized: list[MacroEvent] = []
    for row in rows:
        provider_name = str(row.get("Event") or row.get("Category") or "").strip()
        canonical_name = event_mapping.get(provider_name)
        if canonical_name is None:
            continue
        timestamp = to_utc(row["Date"])
        source_id = str(row.get("CalendarId") or row.get("Id") or "") or None
        unit = str(row.get("Unit") or "").strip() or None
        normalized.append(
            MacroEvent(
                event_id=_event_id("trading_economics", source_id, canonical_name, timestamp),
                event_name=canonical_name,
                country=str(row.get("Country") or "United States"),
                release_timestamp_utc=timestamp,
                actual=parse_number(row.get("Actual")),
                consensus=parse_number(row.get("Forecast")),
                previous=parse_number(row.get("Previous")),
                revised_previous=parse_number(row.get("Revised")),
                unit=unit,
                source="trading_economics",
                source_event_id=source_id,
                raw_file=str(raw_file) if raw_file else None,
            )
        )
    return normalized


def deduplicate_events(events: Iterable[MacroEvent]) -> tuple[list[MacroEvent], list[str]]:
    """Keep the most complete duplicate and report every removed event id."""
    grouped: dict[tuple[str, str, datetime], list[MacroEvent]] = {}
    for event in events:
        key = (event.country.casefold(), event.event_name.casefold(), event.release_timestamp_utc)
        grouped.setdefault(key, []).append(event)

    kept: list[MacroEvent] = []
    removed: list[str] = []
    for candidates in grouped.values():
        ranked = sorted(
            candidates,
            key=lambda item: sum(
                value is not None
                for value in (item.actual, item.consensus, item.previous, item.revised_previous)
            ),
            reverse=True,
        )
        kept.append(ranked[0])
        removed.extend(item.event_id for item in ranked[1:])
    kept.sort(key=lambda item: (item.release_timestamp_utc, item.event_name))
    return kept, removed


def normalize_massive_bars(
    rows: Iterable[Mapping[str, Any]], symbol: str, *, raw_file: str | Path | None = None
) -> list[MarketBar]:
    bars: list[MarketBar] = []
    for row in rows:
        timestamp = datetime.fromtimestamp(float(row["t"]) / 1000.0, tz=UTC)
        bars.append(
            MarketBar(
                symbol=symbol.upper(),
                timestamp_utc=timestamp,
                open=float(row["o"]),
                high=float(row["h"]),
                low=float(row["l"]),
                close=float(row["c"]),
                volume=float(row.get("v", 0.0)),
                source="massive",
                raw_file=str(raw_file) if raw_file else None,
            )
        )
    return sorted(bars, key=lambda item: item.timestamp_utc)

