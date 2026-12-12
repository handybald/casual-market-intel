#!/usr/bin/env python3
from __future__ import annotations

import argparse
import logging
from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd

from macro_data.config import load_config
from macro_data.errors import DataSourceError
from macro_data.normalize import normalize_massive_bars
from macro_data.sources import MassiveMarketSource

LOGGER = logging.getLogger("fetch_market_data")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch one-minute market bars")
    parser.add_argument("--config", type=Path, default=Path("config/macro_events.yaml"))
    parser.add_argument("--start", type=date.fromisoformat)
    parser.add_argument("--end", type=date.fromisoformat)
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    config = load_config(args.config)
    start = args.start or config.start_date
    end = args.end or config.end_date or datetime.now(UTC).date()
    source = MassiveMarketSource()
    all_bars = []
    try:
        for symbol in config.market_symbols:
            rows, raw_paths = source.fetch_minute_bars(symbol, start, end, config.raw_dir)
            bars = normalize_massive_bars(
                rows, symbol, raw_file=",".join(str(path) for path in raw_paths)
            )
            all_bars.extend(bar.to_record() for bar in bars)
            LOGGER.info("Fetched %s minute bars: %d", symbol, len(bars))
        output = config.interim_dir / "market_bars.parquet"
        output.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(all_bars).to_parquet(output, index=False)
    except (DataSourceError, OSError, ValueError) as exc:
        LOGGER.error("Market fetch failed: %s", exc)
        return 2
    LOGGER.info("Normalized market output: %s", output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

