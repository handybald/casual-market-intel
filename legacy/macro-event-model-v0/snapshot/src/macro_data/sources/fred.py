from __future__ import annotations

import os
from datetime import date
from pathlib import Path
from urllib.parse import urlencode

from ..errors import DataSourceError, MissingCredentialError
from ..http import get_json
from ..storage import persist_raw_json


class FredSource:
    """FRED/ALFRED official-series validation adapter."""

    base_url = "https://api.stlouisfed.org/fred/series/observations"

    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or os.getenv("FRED_API_KEY")

    def fetch_observations(
        self,
        series_id: str,
        start_date: date,
        end_date: date,
        raw_dir: Path,
        *,
        vintage_date: date | None = None,
    ) -> tuple[list[dict], Path]:
        if not self.api_key:
            raise MissingCredentialError("FRED_API_KEY is required for official-series validation")
        params: dict[str, str] = {
            "series_id": series_id,
            "api_key": self.api_key,
            "file_type": "json",
            "observation_start": start_date.isoformat(),
            "observation_end": end_date.isoformat(),
        }
        if vintage_date:
            params["realtime_start"] = vintage_date.isoformat()
            params["realtime_end"] = vintage_date.isoformat()
        payload = get_json(f"{self.base_url}?{urlencode(params)}")
        observations = payload.get("observations") if isinstance(payload, dict) else None
        if not isinstance(observations, list):
            raise DataSourceError("FRED returned no observations list")
        raw_path = persist_raw_json(payload, raw_dir, f"fred_{series_id}")
        return observations, raw_path

