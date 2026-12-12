from __future__ import annotations

import os
from datetime import date
from pathlib import Path
from urllib.parse import quote, urlencode

from ..errors import DataSourceError, MissingCredentialError
from ..http import get_json
from ..storage import persist_raw_json


class TradingEconomicsSource:
    """Historical economic-calendar adapter.

    The API account must include historical calendar access. Whether returned
    forecasts are truly point-in-time consensus must be confirmed with Trading
    Economics for the subscribed plan; this adapter never claims that by itself.
    """

    base_url = "https://api.tradingeconomics.com/calendar/country"

    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or os.getenv("TRADING_ECONOMICS_API_KEY")

    def fetch_calendar(
        self, country: str, start_date: date, end_date: date, raw_dir: Path
    ) -> tuple[list[dict], Path]:
        if not self.api_key:
            raise MissingCredentialError(
                "TRADING_ECONOMICS_API_KEY is required. Historical calendar and "
                "point-in-time forecast access may require a paid plan."
            )
        params = urlencode({"c": self.api_key})
        url = (
            f"{self.base_url}/{quote(country)}/{start_date.isoformat()}/{end_date.isoformat()}"
            f"?{params}"
        )
        payload = get_json(url)
        if not isinstance(payload, list):
            raise DataSourceError("Trading Economics returned a non-list calendar response")
        raw_path = persist_raw_json(payload, raw_dir, "trading_economics_calendar")
        return payload, raw_path

