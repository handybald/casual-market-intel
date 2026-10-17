"""Narrowly scoped client for Alpaca's HISTORICAL TRADES endpoint (GET /v2/stocks/trades).

Documented contract (public reference "Historical trades", checked 2026-10-17):
  params: symbols, start / end (both inclusive, RFC-3339), limit (<= 10000), feed (sip|iex|boats|otc),
          sort (asc|desc), page_token, asof, currency;   headers: APCA-API-KEY-ID, APCA-API-SECRET-KEY
  200 -> {"trades": {"<SYM>": [trade, ...]}, "next_page_token": str|null, "currency": "USD"}
  trade (required t, i, x, p, s, c, z; optional u):
      t RFC-3339 with nanosecond precision, i trade id, x exchange, p price, s size, c condition flags,
      z tape (A|B|C|N|O), u update (canceled | incorrect | corrected; absent = valid)

Scope: only this endpoint, only `feed=sip` (sent explicitly; never a fallback to IEX or any other feed),
only SPY or QQQ, only the 60 frozen request intervals. `asof` is not sent (as for the stored bars).

Safeguards: a hard request counter (every attempt counts); minimum spacing between requests; bounded
retries for 429 (honouring X-RateLimit-Reset, capped) and for 5xx / transport errors; 401/403 stop the
run; any other status is a contract STOP; per-response byte cap; bounded pages per interval; repeated
page-token and duplicate-page detection; fail-closed schema validation with exact JSON types and no
truthiness defaults (unknown or missing fields, wrong symbol, malformed tokens, invalid RFC-3339
components, out-of-interval or out-of-order timestamps all STOP); trade-identity resolution across all
pages of an interval (`resolve_identities`).

DATA MINIMIZATION: responses necessarily carry `p` (price) and `s` (size). Their PRESENCE is checked
(they are required fields) but their values are never read, compared, computed with, logged or stored:
each trade is projected immediately to (t, i, x, c, z, u) and the decoded page is discarded. Response
bodies are never logged or written; only their SHA-256 and length are recorded. Credentials live only
in the request headers, never in a log, error message, repr or output. This module performs no logging.
"""
from __future__ import annotations

import calendar
import hashlib
import json
import re
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Mapping, Optional, Protocol, Sequence, Tuple

from . import contract as C
from .errors import AccessDenied, IntervalIncomplete, PilotRefused, PilotStop, RequestLimitReached
from .spec import Interval

REQUIRED_TRADE_FIELDS = frozenset({"t", "i", "x", "p", "s", "c", "z"})
ALLOWED_TRADE_FIELDS = REQUIRED_TRADE_FIELDS | {"u"}
REQUIRED_PAGE_FIELDS = frozenset({"trades", "next_page_token"})
ALLOWED_PAGE_FIELDS = REQUIRED_PAGE_FIELDS | {"currency"}
# Syntax only; every numeric field is range-checked separately (nothing is normalized). At most 9
# fractional digits (nanosecond precision); an explicit offset is mandatory.
_RFC3339 = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.([0-9]{1,9}))?"
                      r"(?:(Z)|([+-])([0-9]{2}):([0-9]{2}))")       # ASCII digits only; used with fullmatch
# Opaque pagination token: printable ASCII without whitespace, bounded length.
_TOKEN = re.compile(r"^[\x21-\x7e]{1,2048}$")


# --- credentials ------------------------------------------------------------------------------------------
class Credentials:
    """Opaque holder; never printable."""
    __slots__ = ("_key", "_secret")

    def __init__(self, key_id: str, secret: str):
        self._key, self._secret = key_id, secret

    @classmethod
    def from_environment(cls, environ: Mapping[str, str]) -> "Credentials":
        key, secret = (environ.get(v) for v in C.CREDENTIAL_ENV_VARS)
        if not key or not secret:
            raise PilotRefused("credentials_missing", "set " + " and ".join(C.CREDENTIAL_ENV_VARS))
        return cls(key, secret)

    def headers(self) -> Dict[str, str]:
        return {"APCA-API-KEY-ID": self._key, "APCA-API-SECRET-KEY": self._secret}

    def __repr__(self) -> str:
        return "Credentials(<redacted>)"

    __str__ = __repr__


# --- transport ----------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class HttpResponse:
    status: int
    body: bytes                      # at most max_bytes (truncated responses are flagged)
    too_large: bool = False
    rate_limit_reset: Optional[int] = None   # X-RateLimit-Reset (epoch seconds), when parseable


class TransportError(Exception):
    """Network-level failure (no HTTP status). Carries no request detail."""


class Transport(Protocol):
    def get(self, url: str, params: Mapping[str, str], headers: Mapping[str, str], max_bytes: int,
            timeout: Tuple[int, int]) -> HttpResponse: ...


class RequestsTransport:
    """The only real network transport. Streams the body and stops reading past `max_bytes`."""

    def __init__(self):
        import requests
        self._requests = requests
        self._session = requests.Session()

    def get(self, url, params, headers, max_bytes, timeout) -> HttpResponse:
        try:
            resp = self._session.get(url, params=dict(params), headers=dict(headers), timeout=timeout,
                                     stream=True, allow_redirects=False)
        except self._requests.RequestException:
            raise TransportError("request_failed") from None
        try:
            chunks, size, too_large = [], 0, False
            for chunk in resp.iter_content(65536):
                size += len(chunk)
                if size > max_bytes:
                    too_large = True
                    break
                chunks.append(chunk)
            reset = resp.headers.get("X-RateLimit-Reset")
            return HttpResponse(resp.status_code, b"" if too_large else b"".join(chunks), too_large,
                                int(reset) if reset is not None and reset.isdigit() else None)
        except self._requests.RequestException:
            raise TransportError("read_failed") from None
        finally:
            resp.close()


# --- parsing ---------------------------------------------------------------------------------------------------
def _bad_timestamp(detail: str) -> None:
    raise PilotStop("response_schema", f"trade timestamp {detail}")


def parse_rfc3339_ns(text) -> int:
    """Exact integer nanoseconds since the epoch (no floating point, no normalization).

    The calendar date, hour (0-23), minute (0-59), second (0-59), fraction (1-9 digits) and offset
    (hours 0-23, minutes 0-59) are validated BEFORE any conversion; an out-of-range component is refused,
    never carried into the next field. A leap second (second = 60) is refused explicitly: the pilot
    cannot place it in a minute without normalizing it."""
    m = _RFC3339.fullmatch(text) if type(text) is str else None
    if not m:
        _bad_timestamp("is not RFC-3339 with an explicit offset and at most nanosecond precision")
    y, mo, d, h, mi, s, frac, zulu, sign, oh, om = m.groups()
    y, mo, d, h, mi, s = int(y), int(mo), int(d), int(h), int(mi), int(s)
    if not 1 <= mo <= 12 or not 1 <= d <= calendar.monthrange(y, mo)[1]:
        _bad_timestamp("has an invalid calendar date")
    if h > 23 or mi > 59:
        _bad_timestamp("has an hour or minute out of range")
    if s == 60:
        _bad_timestamp("is a leap second, which is not supported")
    if s > 59:
        _bad_timestamp("has a second out of range")
    offset = 0
    if zulu is None:
        if int(oh) > 23 or int(om) > 59:
            _bad_timestamp("has an invalid UTC offset")
        offset = (1 if sign == "+" else -1) * (int(oh) * 3600 + int(om) * 60)
    secs = calendar.timegm((y, mo, d, h, mi, s, 0, 0, 0)) - offset
    return secs * 1_000_000_000 + int((frac or "").ljust(9, "0"))


@dataclass(frozen=True)
class ProjectedTrade:
    """Everything the pilot keeps of a trade. There is deliberately no price or size attribute."""
    t_ns: int
    i: int
    x: str
    c: Tuple[str, ...]
    z: str
    u: Optional[str]


def project_trade(raw) -> ProjectedTrade:
    if not isinstance(raw, dict):
        raise PilotStop("response_schema", "a trade is not an object")
    keys = set(raw)
    if not REQUIRED_TRADE_FIELDS <= keys:
        raise PilotStop("response_schema", f"trade lacks required field(s) {sorted(REQUIRED_TRADE_FIELDS - keys)}")
    if not keys <= ALLOWED_TRADE_FIELDS:
        raise PilotStop("response_schema", f"trade has undocumented field(s) {sorted(keys - ALLOWED_TRADE_FIELDS)}")
    i, x, c, z, u = raw["i"], raw["x"], raw["c"], raw["z"], raw.get("u")
    if type(i) is not int or i < 0 or type(x) is not str or not x or type(z) is not str \
            or type(c) is not list or not all(type(code) is str for code in c) or (u is not None and type(u) is not str):
        raise PilotStop("response_schema", "trade field types differ from the documented schema")
    return ProjectedTrade(parse_rfc3339_ns(raw["t"]), i, x, tuple(c), z, u)


def parse_page(body: bytes, symbol: str) -> Tuple[List[ProjectedTrade], Optional[str]]:
    """Strict page validation. Actual JSON types are checked BEFORE any default is applied; there is no
    truthiness fallback. The only accepted shape is
        {"trades": {"<SYMBOL>": [trade, ...]}, "next_page_token": <token string> | null[, "currency": str]}
    so `trades` = false / 0 / "" / null / {} / a list, a per-symbol value that is not an array, a missing
    field or a malformed token are all a STOP -- never an observed minute with zero trades. A valid empty
    result is exactly {"trades": {"<SYMBOL>": []}, ...}."""
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise PilotStop("response_not_json") from None
    try:
        if type(payload) is not dict:
            raise PilotStop("response_schema", "page is not a JSON object")
        keys = set(payload)
        if not REQUIRED_PAGE_FIELDS <= keys:
            raise PilotStop("response_schema", f"page lacks required field(s) {sorted(REQUIRED_PAGE_FIELDS - keys)}")
        if not keys <= ALLOWED_PAGE_FIELDS:
            raise PilotStop("response_schema", f"page has undocumented field(s) {sorted(keys - ALLOWED_PAGE_FIELDS)}")
        if "currency" in payload and type(payload["currency"]) is not str:
            raise PilotStop("response_schema", "currency is not a string")
        trades = payload["trades"]
        if type(trades) is not dict or set(trades) != {symbol}:
            raise PilotStop("response_schema", "trades must be an object keyed by exactly the requested symbol")
        raw = trades[symbol]
        if type(raw) is not list:
            raise PilotStop("response_schema", "the symbol's trades are not an array")
        if len(raw) > C.PAGE_LIMIT:
            raise PilotStop("response_schema", "trade list longer than the page limit")
        token = payload["next_page_token"]
        if token is not None and (type(token) is not str or not _TOKEN.fullmatch(token)):
            raise PilotStop("response_schema", "malformed next_page_token")
        projected = [project_trade(t) for t in raw]
    finally:
        payload = None                   # drop the decoded page (it holds price/size) immediately
    return projected, token


def resolve_identities(trades: Sequence[ProjectedTrade]) -> None:
    """Trade-identity integrity of ONE complete interval retrieval (all pages together).

    Identity = (timestamp, trade id, exchange) as returned; the update flag `u` is NOT part of it, so a
    correction status can never make two otherwise identical identities independent. Three cases:
      A. exact duplicate record (all retained fields equal)                -> `duplicate_trade_record`
      B. the documented correction pair: exactly two records sharing (trade id, exchange), one with
         u=incorrect and one with u=corrected (timestamps may differ)      -> accepted; each record keeps
         its own documented meaning (incorrect = invalidated, corrected = valid)
      C. any other multiplicity: two records with the same identity, or an update-flagged record
         (canceled / incorrect / corrected) sharing (trade id, exchange) with any record outside a
         documented pair                                                    -> `trade_identity_conflict`
    The API provides no correction history beyond these flags, so none is inferred: an unresolved
    conflict makes the retrieval unusable (IntervalIncomplete), every minute of the interval becomes
    INCONCLUSIVE / CONTROL_INCONCLUSIVE, and no conflicting record can serve as eligibility evidence or
    let the control gate pass. Two unflagged records with the same (trade id, exchange) but different
    timestamps are treated as distinct trades (disclosed limitation)."""
    full = [(t.t_ns, t.i, t.x, t.c, t.z, t.u) for t in trades]
    if len(set(full)) != len(full):
        raise IntervalIncomplete("duplicate_trade_record")
    by_id: Dict[Tuple[int, str], List[ProjectedTrade]] = {}
    for t in trades:
        by_id.setdefault((t.i, t.x), []).append(t)
    pairs = set()
    for key, group in by_id.items():
        if len(group) == 1:
            continue
        if len(group) == 2 and sorted(str(t.u) for t in group) == ["corrected", "incorrect"]:
            pairs.add(key)
            continue
        if any(t.u is not None for t in group):
            raise IntervalIncomplete("trade_identity_conflict")
    seen = set()
    for t in trades:
        ident = (t.t_ns, t.i, t.x)
        if ident in seen and (t.i, t.x) not in pairs:
            raise IntervalIncomplete("trade_identity_conflict")
        seen.add(ident)


# --- the client ------------------------------------------------------------------------------------------------
@dataclass
class RequestRecord:
    seq: int
    interval_id: str
    symbol: str
    page: int
    attempt: int
    http_status: Optional[int]
    outcome: str
    n_trades: Optional[int] = None
    has_next_page: Optional[bool] = None
    next_token_sha256: Optional[str] = None
    body_sha256: Optional[str] = None
    body_bytes: Optional[int] = None


@dataclass
class TradesClient:
    transport: Transport
    credentials: Credentials
    allowed: Sequence[Interval]
    clock: Callable[[], float] = time.monotonic
    sleep: Callable[[float], None] = time.sleep
    wall: Callable[[], float] = time.time
    limits: Mapping[str, int] = field(default_factory=lambda: dict(C.REQUEST_LIMITS))
    log: List[RequestRecord] = field(default_factory=list)
    _last: Optional[float] = None

    def __post_init__(self):
        self._allowed = {(iv.interval_id, iv.window.symbol, iv.start_text, iv.end_text) for iv in self.allowed}

    @property
    def requests_sent(self) -> int:
        """Every attempt counts, whatever its outcome."""
        return len(self.log)

    def _space(self) -> None:
        gap = self.limits["min_request_spacing_ms"] / 1000.0
        if self._last is not None:
            wait = self._last + gap - self.clock()
            if wait > 0:
                self.sleep(wait)
        self._last = self.clock()

    def _params(self, iv: Interval, token: Optional[str]) -> Dict[str, str]:
        p = {"symbols": iv.window.symbol, "feed": C.FEED, "start": iv.start_text, "end": iv.end_text,
             "limit": str(self.limits["page_limit"]), "sort": C.SORT}
        if token is not None:
            p["page_token"] = token
        return p

    def _attempt(self, iv: Interval, page: int, token: Optional[str]) -> bytes:
        """One page with bounded retries. Returns the 200 body or raises."""
        n429 = ntransient = 0
        attempt = 0
        while True:
            attempt += 1
            if self.requests_sent >= self.limits["max_requests"]:
                raise RequestLimitReached()
            self._space()
            rec = RequestRecord(len(self.log) + 1, iv.interval_id, iv.window.symbol, page, attempt, None, "")
            self.log.append(rec)
            try:
                resp = self.transport.get(f"{C.BASE_URL}{C.TRADES_PATH}", self._params(iv, token),
                                          self.credentials.headers(), self.limits["max_response_bytes"],
                                          (self.limits["connect_timeout_seconds"], self.limits["read_timeout_seconds"]))
            except TransportError:
                rec.outcome = "transport_error"
                ntransient += 1
                if ntransient > self.limits["max_retries_transient"]:
                    raise IntervalIncomplete("transport_error") from None
                continue
            rec.http_status = resp.status
            if resp.status == 200:
                if resp.too_large:
                    rec.outcome = "response_too_large"
                    raise IntervalIncomplete("response_too_large")
                rec.body_sha256, rec.body_bytes = hashlib.sha256(resp.body).hexdigest(), len(resp.body)
                rec.outcome = "ok"
                return resp.body
            if resp.status in (401, 403):
                rec.outcome = "access_denied"
                raise AccessDenied(f"http_{resp.status}", "the trades endpoint refused the credentials or plan; "
                                                          "no fallback feed is attempted")
            if resp.status == 429:
                rec.outcome = "rate_limited"
                n429 += 1
                if n429 > self.limits["max_retries_429"]:
                    raise IntervalIncomplete("rate_limited")
                wait = 2.0 ** n429
                if resp.rate_limit_reset is not None:
                    wait = max(wait, resp.rate_limit_reset - self.wall())
                self.sleep(min(float(self.limits["max_wait_429_seconds"]), max(1.0, wait)))
                continue
            if 500 <= resp.status <= 599:
                rec.outcome = "server_error"
                ntransient += 1
                if ntransient > self.limits["max_retries_transient"]:
                    raise IntervalIncomplete("server_error")
                continue
            rec.outcome = "unexpected_status"
            raise PilotStop(f"http_status_{resp.status}", "status outside the documented contract")

    def fetch_interval(self, iv: Interval) -> List[ProjectedTrade]:
        """Every trade of one frozen interval, or IntervalIncomplete / AccessDenied / PilotStop."""
        if iv.window.symbol not in C.SYMBOLS or \
                (iv.interval_id, iv.window.symbol, iv.start_text, iv.end_text) not in self._allowed:
            raise PilotStop("interval_not_authorized", iv.interval_id)
        out: List[ProjectedTrade] = []
        tokens, bodies = set(), set()
        token: Optional[str] = None
        last_t = None
        for page in range(1, self.limits["max_pages_per_interval"] + 1):
            body = self._attempt(iv, page, token)
            digest = hashlib.sha256(body).hexdigest()
            if digest in bodies:
                self.log[-1].outcome = "duplicate_page"
                raise IntervalIncomplete("duplicate_page")
            bodies.add(digest)
            trades, token = parse_page(body, iv.window.symbol)
            body = b""
            rec = self.log[-1]
            rec.n_trades, rec.has_next_page = len(trades), token is not None
            rec.next_token_sha256 = hashlib.sha256(token.encode()).hexdigest() if token is not None else None
            for t in trades:
                if not iv.start_ns <= t.t_ns <= iv.end_ns:
                    raise PilotStop("response_out_of_range", f"a trade lies outside {iv.interval_id}")
                if last_t is not None and t.t_ns < last_t:
                    raise PilotStop("response_order", f"trades of {iv.interval_id} are not ascending")
                last_t = t.t_ns
            out.extend(trades)
            if token is None:
                resolve_identities(out)
                return out
            if token in tokens:
                rec.outcome = "repeated_page_token"
                raise IntervalIncomplete("repeated_page_token")
            tokens.add(token)
        raise IntervalIncomplete("page_limit")
