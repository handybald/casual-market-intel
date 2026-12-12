from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class MacroEvent:
    event_id: str
    event_name: str
    country: str
    release_timestamp_utc: datetime
    actual: float | None
    consensus: float | None
    previous: float | None
    revised_previous: float | None
    unit: str | None
    source: str
    source_event_id: str | None = None
    raw_file: str | None = None

    def __post_init__(self) -> None:
        if self.release_timestamp_utc.tzinfo is None:
            raise ValueError("release_timestamp_utc must be timezone-aware")
        if self.release_timestamp_utc.utcoffset() is None:
            raise ValueError("release_timestamp_utc has an invalid timezone")

    def to_record(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class MarketBar:
    symbol: str
    timestamp_utc: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    source: str
    raw_file: str | None = None

    def __post_init__(self) -> None:
        if self.timestamp_utc.tzinfo is None:
            raise ValueError("timestamp_utc must be timezone-aware")

    def to_record(self) -> dict[str, Any]:
        return asdict(self)

