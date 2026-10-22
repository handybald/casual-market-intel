"""Strict parsing of `GET /v2/stocks/bars` page bodies (documented `stock_bars_resp`; P4.4, P4.9 items 3-4).

Decoding (InvalidJson -> retryable, P4.4 "invalid JSON"):
  * the body must be UTF-8 and RFC 8259 JSON; `NaN`, `Infinity` and `-Infinity` are not JSON and count as
    invalid JSON.
Schema (SchemaViolation -> abort, P4.4 "wrong types, or a missing or unknown field"):
  * top level: an object with exactly the required `bars` and `next_page_token` and optionally the
    documented `currency` (a string); duplicate object keys anywhere are refused;
  * `bars`: an object; only `{}` or `{"<requested symbol>": [bar, ...]}` are accepted (any other key is an
    unexpected symbol; `null` or another type aborts);
  * `next_page_token`: null or a non-empty string of printable ASCII without whitespace (<= 2048 chars);
  * bar: exactly the required fields t, o, h, l, c, v, n, vw (no other field);
      - `t`: RFC-3339 with an explicit offset and at most nanosecond precision, validated component by
        component and converted exactly to integer nanoseconds (no normalization, no leap seconds);
      - o, h, l, c, vw ("number", double): a JSON integer or a JSON number with fraction/exponent, never a
        boolean; parsed by Python's correctly rounded decimal-to-binary64 conversion; non-finite results
        and integers that binary64 cannot represent exactly are refused. No range or sign rule is applied;
      - v, n ("integer", int64): a JSON integer literal (no fraction or exponent, never a boolean) within
        the int64 range; anything else is refused, never rounded.
No price value is compared, filtered or interpreted; prices are only type-checked and carried through.
"""
from __future__ import annotations

import calendar
import json
import math
import re
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from . import contract as C
from .errors import InvalidJson, SchemaViolation

_RFC3339 = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.([0-9]{1,9}))?"
                      r"(?:(Z)|([+-])([0-9]{2}):([0-9]{2}))")
_TOKEN = re.compile(r"^[\x21-\x7e]{1,2048}$")
INT64_MIN, INT64_MAX = -(2 ** 63), 2 ** 63 - 1


class _JsonFloat(float):
    """Marks a number that carried a fraction or exponent in the JSON text."""


def _no_duplicates(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise SchemaViolation("response_schema", "duplicate object key")
        out[k] = v
    return out


def _bad_constant(name):
    raise InvalidJson(f"non-JSON constant {name}")


def decode_json(body: bytes) -> Any:
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError:
        raise InvalidJson("body is not UTF-8") from None
    try:
        return json.loads(text, object_pairs_hook=_no_duplicates, parse_float=_JsonFloat,
                          parse_int=int, parse_constant=_bad_constant)
    except SchemaViolation:
        raise
    except InvalidJson:
        raise
    except (ValueError, RecursionError):
        raise InvalidJson("body is not JSON") from None


def parse_rfc3339_ns(text: Any) -> int:
    m = _RFC3339.fullmatch(text) if type(text) is str else None
    if not m:
        raise SchemaViolation("response_schema", "bar timestamp is not RFC-3339 with an explicit offset")
    y, mo, d, h, mi, s, frac, zulu, sign, oh, om = m.groups()
    y, mo, d, h, mi, s = int(y), int(mo), int(d), int(h), int(mi), int(s)
    if not 1 <= mo <= 12 or not 1 <= d <= calendar.monthrange(y, mo)[1] or h > 23 or mi > 59 or s > 59:
        raise SchemaViolation("response_schema", "bar timestamp has an out-of-range component")
    offset = 0
    if zulu is None:
        if int(oh) > 23 or int(om) > 59:
            raise SchemaViolation("response_schema", "bar timestamp has an invalid UTC offset")
        offset = (1 if sign == "+" else -1) * (int(oh) * 3600 + int(om) * 60)
    secs = calendar.timegm((y, mo, d, h, mi, s, 0, 0, 0)) - offset
    return secs * 1_000_000_000 + int((frac or "").ljust(9, "0"))


def _double(v: Any, name: str) -> float:
    if type(v) is int:
        f = float(v)
        if int(f) != v:
            raise SchemaViolation("response_schema", f"bar field {name} is not exactly representable")
        return f
    if type(v) is _JsonFloat:
        f = float(v)
        if not math.isfinite(f):
            raise SchemaViolation("response_schema", f"bar field {name} is not finite")
        return f
    raise SchemaViolation("response_schema", f"bar field {name} is not a number")


def _int64(v: Any, name: str) -> int:
    if type(v) is not int or not INT64_MIN <= v <= INT64_MAX:
        raise SchemaViolation("response_schema", f"bar field {name} is not an int64 integer literal")
    return v


@dataclass(frozen=True)
class Bar:
    t_ns: int
    open: float
    high: float
    low: float
    close: float
    volume: int
    vwap: float
    transactions: int


def parse_bar(raw: Any) -> Bar:
    if type(raw) is not dict:
        raise SchemaViolation("response_schema", "a bar is not an object")
    keys = set(raw)
    if keys != C.REQUIRED_BAR_FIELDS:
        missing, extra = sorted(C.REQUIRED_BAR_FIELDS - keys), sorted(keys - C.REQUIRED_BAR_FIELDS)
        raise SchemaViolation("response_schema", f"bar fields differ (missing {missing}, unknown {extra})")
    return Bar(parse_rfc3339_ns(raw["t"]), _double(raw["o"], "o"), _double(raw["h"], "h"), _double(raw["l"], "l"),
               _double(raw["c"], "c"), _int64(raw["v"], "v"), _double(raw["vw"], "vw"), _int64(raw["n"], "n"))


def parse_page(payload: Any, symbol: str) -> Tuple[List[Bar], Optional[str]]:
    if type(payload) is not dict:
        raise SchemaViolation("response_schema", "page is not a JSON object")
    keys = set(payload)
    if not C.REQUIRED_PAGE_FIELDS <= keys:
        raise SchemaViolation("response_schema", f"page lacks {sorted(C.REQUIRED_PAGE_FIELDS - keys)}")
    if not keys <= C.ALLOWED_PAGE_FIELDS:
        raise SchemaViolation("response_schema", f"page has unknown field(s) {sorted(keys - C.ALLOWED_PAGE_FIELDS)}")
    if "currency" in payload and type(payload["currency"]) is not str:
        raise SchemaViolation("response_schema", "currency is not a string")
    bars = payload["bars"]
    if type(bars) is not dict:
        raise SchemaViolation("response_schema", "bars is not an object")
    if bars and set(bars) != {symbol}:
        raise SchemaViolation("unexpected_symbol", "bars is keyed by a symbol other than the requested one")
    raw = bars.get(symbol, [])
    if type(raw) is not list:
        raise SchemaViolation("response_schema", "the symbol's bars are not an array")
    if len(raw) > C.PAGE_LIMIT:
        raise SchemaViolation("response_schema", "more bars than the page limit")
    token = payload["next_page_token"]
    if token is not None and (type(token) is not str or not _TOKEN.fullmatch(token)):
        raise SchemaViolation("response_schema", "malformed next_page_token")
    return [parse_bar(b) for b in raw], token


def parse_body(body: bytes, symbol: str) -> Tuple[List[Bar], Optional[str]]:
    return parse_page(decode_json(body), symbol)
