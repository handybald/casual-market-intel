from __future__ import annotations

import unittest

import pandas as pd

from macro_data.features import calculate_market_features, compute_surprise


class FeatureTests(unittest.TestCase):
    def setUp(self) -> None:
        timestamps = pd.date_range("2024-07-05T12:00:00Z", periods=1_500, freq="min")
        self.bars = pd.DataFrame(
            {
                "timestamp_utc": timestamps,
                "open": [100.0 + i * 0.01 for i in range(len(timestamps))],
                "close": [100.005 + i * 0.01 for i in range(len(timestamps))],
            }
        )

    def test_surprise_calculation_does_not_ratio_percentage_indicators(self) -> None:
        percentage = compute_surprise(0.3, 0.2, "%")
        self.assertAlmostEqual(percentage["surprise_raw"], 0.1)
        self.assertIsNone(percentage["surprise_pct"])
        values = compute_surprise(206_000, 190_000, "Thousand")
        self.assertAlmostEqual(values["surprise_pct"], 16_000 / 190_000)

    def test_return_and_market_alignment(self) -> None:
        features, issues = calculate_market_features(self.bars, "2024-07-05T12:30:30Z")
        # 12:30:30 releases anchor to the full 12:31 bar.
        anchor_open = float(self.bars.iloc[31]["open"])
        expected_5m = float(self.bars.iloc[35]["close"]) / anchor_open - 1.0
        self.assertAlmostEqual(features["return_5m"], expected_5m)
        self.assertIn("event_outside_regular_us_session", issues)
        self.assertIsNotNone(features["pre_return_5m"])
        self.assertIsNotNone(features["return_1d"])

    def test_missing_market_window_is_reported_not_dropped(self) -> None:
        short = self.bars.iloc[:35]
        features, issues = calculate_market_features(short, "2024-07-05T12:30:00Z")
        self.assertIsNone(features["return_15m"])
        self.assertIn("missing_post_window_15m", issues)


if __name__ == "__main__":
    unittest.main()
