from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True, slots=True)
class EventConfig:
    name: str
    provider_event: str
    official_series: str | None = None


@dataclass(frozen=True, slots=True)
class PipelineConfig:
    country: str
    events: tuple[EventConfig, ...]
    market_symbols: tuple[str, ...]
    start_date: date
    end_date: date | None
    point_in_time_consensus: bool
    raw_dir: Path
    interim_dir: Path
    processed_dir: Path


def load_config(path: str | Path) -> PipelineConfig:
    config_path = Path(path)
    raw: dict[str, Any] = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    paths = raw.get("paths", {})
    events = tuple(
        EventConfig(
            name=item if isinstance(item, str) else item["name"],
            provider_event=item if isinstance(item, str) else item.get("provider_event", item["name"]),
            official_series=None if isinstance(item, str) else item.get("official_series"),
        )
        for item in raw["events"]
    )
    return PipelineConfig(
        country=raw["country"],
        events=events,
        market_symbols=tuple(raw["market_symbols"]),
        start_date=date.fromisoformat(str(raw["start_date"])),
        end_date=date.fromisoformat(str(raw["end_date"])) if raw.get("end_date") else None,
        point_in_time_consensus=bool(raw.get("trading_economics_point_in_time_consensus", False)),
        raw_dir=Path(paths.get("raw", "data/raw")),
        interim_dir=Path(paths.get("interim", "data/interim")),
        processed_dir=Path(paths.get("processed", "data/processed")),
    )

