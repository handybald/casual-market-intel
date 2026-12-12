#!/usr/bin/env python3
from __future__ import annotations

import argparse
import logging
from pathlib import Path

from macro_data.build_dataset import build_dataset
from macro_data.config import load_config

LOGGER = logging.getLogger("build_macro_dataset")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the processed macro-event dataset")
    parser.add_argument("--config", type=Path, default=Path("config/macro_events.yaml"))
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    config = load_config(args.config)
    output = config.processed_dir / "macro_events.parquet"
    report = config.processed_dir / "data_quality_report.json"
    try:
        frame, summary = build_dataset(
            config.interim_dir / "macro_events.parquet",
            config.interim_dir / "market_bars.parquet",
            output,
            report,
        )
    except (OSError, ValueError, ImportError) as exc:
        LOGGER.error("Dataset build failed: %s", exc)
        return 2
    LOGGER.info("Input events: %d", len(frame))
    LOGGER.info("Events with consensus: %d", summary["events_with_consensus"])
    LOGGER.info("Rows usable for core 5-minute experiment: %d", summary["usable_rows"])
    LOGGER.info("Rows not core-usable: %d", summary["total_rows"] - summary["usable_rows"])
    LOGGER.info("Final dataset rows: %d", len(frame))
    LOGGER.info("Dataset: %s", output)
    LOGGER.info("Quality report: %s", report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
