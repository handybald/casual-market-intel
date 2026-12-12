from __future__ import annotations

import os
from datetime import date
from pathlib import Path
from urllib.parse import urlencode

from ..errors import DataSourceError, MissingCredentialError
from ..http import get_json
from ..storage import persist_raw_json


class MassiveMarketSource:
    """Polygon-compatible Massive adapter for one-minute aggregate bars."""

    base_url = "https://api.massive.com"

    def __init__(self, api_key: str | None = None, base_url: str | None = None) -> None:
        self.api_key = api_key or os.getenv("MASSIVE_API_KEY")
        self.base_url = (base_url or self.base_url).rstrip("/")

    def fetch_minute_bars(
        self, symbol: str, start_date: date, end_date: date, raw_dir: Path
    ) -> tuple[list[dict], list[Path]]:
        if not self.api_key:
            raise MissingCredentialError("MASSIVE_API_KEY is required for one-minute market data")
        path = (
            f"/v2/aggs/ticker/{symbol.upper()}/range/1/minute/"
            f"{start_date.isoformat()}/{end_date.isoformat()}"
        )
        url: str | None = f"{self.base_url}{path}?{urlencode({'adjusted': 'true', 'sort': 'asc', 'limit': 50000, 'apiKey': self.api_key})}"
        rows: list[dict] = []
        raw_paths: list[Path] = []
        page = 0
        while url:
            payload = get_json(url)
            if not isinstance(payload, dict):
                raise DataSourceError("Massive returned a non-object response")
            raw_paths.append(persist_raw_json(payload, raw_dir, f"massive_{symbol}_p{page}"))
            page_rows = payload.get("results", [])
            if not isinstance(page_rows, list):
                raise DataSourceError("Massive response has no valid results list")
            rows.extend(page_rows)
            next_url = payload.get("next_url")
            url = f"{next_url}&apiKey={self.api_key}" if next_url else None
            page += 1
        return rows, raw_paths

