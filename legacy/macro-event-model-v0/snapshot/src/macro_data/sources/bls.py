from __future__ import annotations

import os
from pathlib import Path

from ..errors import DataSourceError
from ..http import post_json
from ..storage import persist_raw_json


class BlsSource:
    """BLS public time-series adapter for official-value cross-checks."""

    url = "https://api.bls.gov/publicAPI/v2/timeseries/data/"

    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or os.getenv("BLS_API_KEY")

    def fetch_series(
        self, series_ids: list[str], start_year: int, end_year: int, raw_dir: Path
    ) -> tuple[list[dict], Path]:
        payload: dict[str, object] = {
            "seriesid": series_ids,
            "startyear": str(start_year),
            "endyear": str(end_year),
        }
        if self.api_key:
            payload["registrationkey"] = self.api_key
        response = post_json(self.url, payload)
        status = response.get("status") if isinstance(response, dict) else None
        series = response.get("Results", {}).get("series") if isinstance(response, dict) else None
        if status != "REQUEST_SUCCEEDED" or not isinstance(series, list):
            raise DataSourceError(f"BLS request failed: status={status!r}")
        raw_path = persist_raw_json(response, raw_dir, "bls_series")
        return series, raw_path

