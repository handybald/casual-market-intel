"""Attempt pacing (Appendix P4.3; P4.9 item 10).

Clocks: a MONOTONIC clock (`clock`) measures attempt start times, spacing, the rolling window, backoff and
attempt durations; a UTC WALL clock (`wall`) is used only for `request_started_utc` and to convert the
epoch-valued `X-RateLimit-Reset` into a wait. Both are injected (tests use a controlled fake clock).

Rules enforced before EVERY attempt start (concurrency is 1: attempts are strictly sequential):
  * at least 1,000 ms after the previous attempt start;
  * fewer than 60 starts in the 60 s preceding the start (rolling window, checked explicitly);
  * the PROVIDER RESET DEADLINE: a response carrying `X-RateLimit-Remaining = 0`, or an HTTP 429 carrying
    `X-RateLimit-Reset`, sets "not before X-RateLimit-Reset + 1 s" (converted to the monotonic clock). The
    deadline stays active until the clock has actually passed it. Nothing else clears it: a skipped
    (`rate_wait_exceeded`) operation, a refused operation, a later page or a later interval leaves it in
    force, and a later response can only move it later. `acquire()` asserts that no attempt ever starts
    before it;
  * the retry backoff `wait_k = min(60 s, max(2 s * 4^(k-1), R))` measured from the previous operation of
    the page (the response receipt / outcome time of a started attempt, or the decision time of a skipped
    one), with R derived, AT ITS RECEIPT, from the failed response of the last STARTED attempt of the page
    (0 for an attempt without an HTTP response; an attempt over 30 s that did receive a response takes R
    from that response, P4.4; a skipped retry is not a response and leaves R unchanged). Every input of these rules is persisted (attempt_supervision.csv, response_evidence.csv)
    and recomputed by the Stage-B verifier.
A required wait above 60 s is never waited for: the pending operation is recorded as `rate_wait_exceeded`
(it consumes one budget reservation and one retry slot of the page, but no HTTP attempt is started).
With a provider reset more than 60 s away, every later operation is therefore skipped until the budget
is exhausted or the deadline has passed: the frozen maximum-wait rule then makes completion impossible
and the run fails closed (NOT VERIFIED); the reset is never discarded.
"""
from __future__ import annotations

import collections
from dataclasses import dataclass, field
from typing import Callable, Deque, Dict, List, Mapping, Optional, Tuple

from . import contract as C


def parse_header_int(value: Optional[str]) -> Optional[int]:
    """ASCII decimal digits only; anything else is treated as absent."""
    if value is None:
        return None
    v = value.strip()
    return int(v) if v and v.isascii() and v.isdigit() else None


def reset_wait_s(headers: Mapping[str, str], wall_now: float) -> Optional[float]:
    reset = parse_header_int(headers.get("x-ratelimit-reset"))
    if reset is None:
        return None
    return reset - wall_now + C.LIMITS["rate_limit_reset_margin_s"]


def retry_r_s(status: Optional[int], headers: Mapping[str, str], wall_now: float) -> float:
    """R of the backoff formula, from the failed response (P4.4 table)."""
    if status == 429:
        w = reset_wait_s(headers, wall_now)
        if w is not None:
            return w
    ra = parse_header_int(headers.get("retry-after"))
    if ra is not None:
        return float(ra)
    return 0.0


def header_evidence(headers: Mapping[str, str]) -> Tuple[str, ...]:
    """The persisted rate-header evidence (contract.EVIDENCE_HEADERS order): "" absent, the canonical decimal
    value, or "invalid" (present, not an ASCII decimal integer: parse_header_int treats it as absent). Header
    names are matched case-insensitively; no other header and no raw value is ever returned."""
    lower = {str(k).lower(): v for k, v in dict(headers).items()}
    out = []
    for name in C.EVIDENCE_HEADERS:
        if name not in lower:
            out.append("")
        else:
            v = parse_header_int(lower[name])
            out.append("invalid" if v is None else str(v))
    return tuple(out)


def evidence_headers_mapping(values: Tuple[str, ...]) -> Dict[str, str]:
    """Inverse of header_evidence for policy recomputation: absent and invalid values are omitted (they are
    equivalent to absent under parse_header_int)."""
    return {name: v for name, v in zip(C.EVIDENCE_HEADERS, values) if v not in ("", "invalid")}


def backoff_s(k: int, r_s: float) -> float:
    """Required wait before retry k (k = 1, 2), uncapped; the caller enforces the 60 s ceiling."""
    return max(float(C.LIMITS["backoff_base_s"] * C.LIMITS["backoff_factor"] ** (k - 1)), r_s)


@dataclass
class RateLimiter:
    clock: Callable[[], float]
    sleep: Callable[[float], None]
    spacing_s: float = C.LIMITS["min_start_spacing_ms"] / 1000.0
    window_s: float = float(C.LIMITS["rolling_window_s"])
    max_in_window: int = C.LIMITS["max_starts_in_rolling_window"]
    starts: Deque[float] = field(default_factory=collections.deque)
    all_starts: List[float] = field(default_factory=list)
    _not_before: Optional[float] = None          # the provider reset deadline (monotonic); None = none active

    def note_response(self, status: Optional[int], headers: Mapping[str, str], wall_now: float,
                      now: Optional[float] = None) -> Optional[float]:
        """Register the provider reset deadline carried by a received response; returns the deadline it
        set or extended (monotonic), else None. A deadline is only ever extended, never shortened.
        Anchors: `wall_now` and `now` are the wall and monotonic times of the response receipt."""
        if parse_header_int(headers.get("x-ratelimit-remaining")) == 0 or status == 429:
            w = reset_wait_s(headers, wall_now)
            if w is not None:
                nb = (self.clock() if now is None else now) + w
                if self._not_before is None or nb > self._not_before:
                    self._not_before = nb
                    return nb
        return None

    def active_reset(self, now: Optional[float] = None) -> Optional[float]:
        """The provider reset deadline if it has not yet expired (expiry: clock >= deadline)."""
        now = self.clock() if now is None else now
        if self._not_before is not None and now >= self._not_before:
            self._not_before = None
        return self._not_before

    def pending_reset_wait_s(self, now: Optional[float] = None) -> float:
        now = self.clock() if now is None else now
        nb = self.active_reset(now)
        return 0.0 if nb is None else nb - now

    def _earliest(self, extra_not_before: Optional[float]) -> float:
        t = self.clock()
        if self.all_starts:
            t = max(t, self.all_starts[-1] + self.spacing_s)
        while self.starts and self.starts[0] + self.window_s <= t:
            self.starts.popleft()
        if len(self.starts) >= self.max_in_window:
            t = max(t, self.starts[len(self.starts) - self.max_in_window] + self.window_s)
        for nb in (self._not_before, extra_not_before):
            if nb is not None:
                t = max(t, nb)
        return t

    def acquire(self, extra_not_before: Optional[float] = None) -> float:
        """Wait (via the injected sleep) until an attempt may start; record and return the start time."""
        while True:
            t = self._earliest(extra_not_before)
            now = self.clock()
            if t <= now:
                break
            self.sleep(t - now)
        while self.starts and self.starts[0] + self.window_s <= now:
            self.starts.popleft()
        if len(self.starts) >= self.max_in_window or (self.all_starts and self.all_starts[-1] + self.spacing_s > now) \
                or (self._not_before is not None and now < self._not_before):
            raise AssertionError("rate limiter invariant violated")     # unreachable; fail closed
        self.starts.append(now)
        self.all_starts.append(now)
        self.active_reset()                                             # expired (now >= deadline): cleared
        return now

    def compliance(self) -> dict:
        """Observed spacing and window maxima (monotonic), recorded in the manifest and re-verified."""
        s = self.all_starts
        gaps = [b - a for a, b in zip(s, s[1:])]
        max_in_window, j = 0, 0
        for i in range(len(s)):
            while s[j] + self.window_s <= s[i]:
                j += 1
            max_in_window = max(max_in_window, i - j + 1)
        return {"attempt_starts": len(s),
                "min_start_spacing_ms": None if not gaps else int(round(min(gaps) * 1000, 6)),
                "max_starts_in_rolling_window": max_in_window}
