from __future__ import annotations

import json
import unittest
from datetime import UTC, datetime
from pathlib import Path

from macro_data.normalize import deduplicate_events, normalize_trading_economics, parse_number, to_utc
from macro_data.schemas import MacroEvent


class NormalizeTests(unittest.TestCase):
    def test_eastern_timezone_conversion_observes_dst(self) -> None:
        self.assertEqual(to_utc("2024-01-11T08:30:00").hour, 13)
        self.assertEqual(to_utc("2024-07-05T08:30:00").hour, 12)

    def test_provider_numbers_and_fixture_normalization(self) -> None:
        self.assertEqual(parse_number("206K"), 206_000.0)
        fixture = Path(__file__).parent / "fixtures/trading_economics_calendar.json"
        payload = json.loads(fixture.read_text(encoding="utf-8"))
        events = normalize_trading_economics(
            payload,
            {"Inflation Rate MoM": "CPI", "Non Farm Payrolls": "Nonfarm Payrolls"},
        )
        self.assertEqual(len(events), 2)
        self.assertEqual(events[0].release_timestamp_utc, datetime(2024, 1, 11, 13, 30, tzinfo=UTC))
        self.assertEqual(events[1].actual, 206_000.0)

    def test_deduplication_keeps_more_complete_event(self) -> None:
        timestamp = datetime(2024, 1, 11, 13, 30, tzinfo=UTC)
        incomplete = MacroEvent(
            "a", "CPI", "United States", timestamp, 0.3, None, None, None, "%", "fixture"
        )
        complete = MacroEvent(
            "b", "CPI", "United States", timestamp, 0.3, 0.2, 0.1, None, "%", "fixture"
        )
        kept, removed = deduplicate_events([incomplete, complete])
        self.assertEqual([event.event_id for event in kept], ["b"])
        self.assertEqual(removed, ["a"])


if __name__ == "__main__":
    unittest.main()

