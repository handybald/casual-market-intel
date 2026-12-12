from __future__ import annotations

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .errors import DataSourceError


def get_json(url: str, *, headers: dict[str, str] | None = None) -> Any:
    request = Request(url, headers=headers or {"User-Agent": "macro-event-model/0.1"})
    try:
        with urlopen(request, timeout=60) as response:  # noqa: S310 - configured HTTPS APIs only
            return json.load(response)
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise DataSourceError(f"GET request failed for {url.split('?')[0]}: {exc}") from exc


def post_json(url: str, payload: dict[str, Any]) -> Any:
    request = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "macro-event-model/0.1"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=60) as response:  # noqa: S310 - configured HTTPS APIs only
            return json.load(response)
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise DataSourceError(f"POST request failed for {url}: {exc}") from exc

