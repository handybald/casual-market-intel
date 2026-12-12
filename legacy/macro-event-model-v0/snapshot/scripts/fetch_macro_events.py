#!/usr/bin/env python3
from __future__ import annotations

import argparse
import logging
from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd

from macro_data.config import load_config
from macro_data.errors import DataSourceError
from macro_data.normalize import deduplicate_events, normalize_trading_economics
from macro_data.sources import TradingEconomicsSource
from macro_data.storage import read_json

LOGGER = logging.getLogger("fetch_macro_events")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch and normalize historical macro releases")
    parser.add_argument("--config", type=Path, default=Path("config/macro_events.yaml"))
    parser.add_argument("--start", type=date.fromisoformat)
    parser.add_argument("--end", type=date.fromisoformat)
    parser.add_argument("--fixture", type=Path, help="Parse a local raw response without API access")
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    config = load_config(args.config)
    start = args.start or config.start_date
    end = args.end or config.end_date or datetime.now(UTC).date()
    mapping = {event.provider_event: event.name for event in config.events}
    try:
        if args.fixture:
            payload = read_json(args.fixture)
            raw_path = args.fixture
        else:
            payload, raw_path = TradingEconomicsSource().fetch_calendar(
                config.country, start, end, config.raw_dir
            )
        events = normalize_trading_economics(payload, mapping, raw_file=raw_path)
        events, duplicate_ids = deduplicate_events(events)
        output = config.interim_dir / "macro_events.parquet"
        output.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(event.to_record() for event in events).to_parquet(output, index=False)
    except (DataSourceError, OSError, ValueError) as exc:
        LOGGER.error("Macro fetch failed: %s", exc)
        return 2

    LOGGER.info("Fetched macro events: %d", len(events) + len(duplicate_ids))
    LOGGER.info("Duplicate releases removed: %d", len(duplicate_ids))
    LOGGER.info("Events with consensus: %d", sum(event.consensus is not None for event in events))
    LOGGER.info("Normalized output: %s", output)
    if not config.point_in_time_consensus:
        LOGGER.warning(
            "Config does not confirm true point-in-time Trading Economics consensus access"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

