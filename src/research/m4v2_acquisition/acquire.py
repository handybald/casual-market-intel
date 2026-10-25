"""Acquisition engine: one pass over the 500 planned logical intervals (Appendix P4.1-P4.5).

For every planned interval, in planned-table order (chronological cluster, then QQQ, SPY), pages are
requested until a page carries a null `next_page_token` (COMPLETE) or the interval FAILS. Every
operation consumes one reservation of the 1,500 budget and is logged (attempt_log.csv plus its
attempt_supervision.csv row): HTTP attempts that were actually STARTED (first attempts, continuations,
retries) and `rate_wait_exceeded` reservations, for which NO HTTP attempt was started (empty
request_started_utc, elapsed_ms and response fields; dispatch `not_started` with the skip reason and the
required wait). Concurrency is 1 (strictly sequential, single thread); with SupervisedTransport every
started attempt runs in its own worker process under the hard 30 s deadline (worker.py): the worker is
launched by `transport.prepare()` BEFORE the attempt start is recorded, so launch time is never part of an
attempt, and the post-outcome cleanup is recorded separately (mono_end_us vs mono_released_us). Every
received response also gets a response_evidence.csv row (allow-listed rate headers at the receipt anchors),
from which R and the provider reset deadline are computed here and recomputed by the verifier.

Per page: at most 3 attempts (2 additional retries). Attempt outcomes:
  accepted           HTTP 200, identity content encoding, within 30 s, valid JSON, valid schema, every bar
                     timestamp one of the interval's 70 planned bar starts, unique and ascending across
                     the interval's pages, symbol exactly the requested one;
  retryable_failure  HTTP 408/429/500/502/503/504, a RETRY transport class (transient DNS, refused, reset,
                     connection timeout, attempt timeout, truncated body), invalid JSON, or any attempt
                     whose measured duration exceeded 30 s;
  rate_wait_exceeded a required provider-reset or backoff wait above 60 s (no request started);
  aborted            anything that P4.4 maps to abort, and every local worker fault (WorkerFault).
A page whose attempts are exhausted makes the interval FAILED (reason: the last failure). A non-null
token on page 3 makes it FAILED (`page_cap_exceeded`). Budget exhaustion makes the current and every
later interval FAILED (`budget_exhausted`); no further attempt is made. An abort stops all attempts; the
current and later intervals are FAILED (`aborted`) and the cause is returned for the manifest.
Missing minutes inside a COMPLETE interval are not failures: COMPLETE means pagination completed.
Nothing here evaluates eligibility; bars are only checked against the request contract.
"""
from __future__ import annotations

import hashlib
import math
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Set
from urllib.parse import quote

from . import contract as C
from .errors import AcquisitionAbort, InvalidJson, SchemaViolation, TransportFailure, WorkerFault
from .parse import parse_body
from .ratelimit import RateLimiter, backoff_s, header_evidence, retry_r_s
from .serialize import csv_bytes, csv_line, sha256_bytes
from .store import AttemptJournal, Layout, write_once
from .transport import HttpResponse, Transport, failure
from .universe import PlannedInterval


def canonical_query(iv: PlannedInterval, page_token: Optional[str]) -> str:
    values = {"symbols": iv.symbol, "start": iv.request_start, "end": iv.request_end, **C.FIXED_QUERY}
    if page_token is not None:
        values["page_token"] = page_token
    return "&".join(f"{k}={quote(values[k], safe='')}" for k in C.QUERY_ORDER if k in values)


def request_url(query: str) -> str:
    return f"{C.BASE_URL}{C.BARS_PATH}?{query}"


def evidence_row(interval_id, page, attempt, status, response_sha, headers_received_mono_us, received_mono_us,
                 received_wall_us, headers):
    """A response_evidence.csv row; `evidence_sha256` = SHA-256 of the CSV line of the preceding fields.
    The completeness is "complete" exactly when a body digest exists; no body digest is ever fabricated."""
    completeness = C.RESPONSE_COMPLETE if response_sha else C.RESPONSE_HEADERS_ONLY
    fields = (interval_id, page, attempt, status, completeness, response_sha, headers_received_mono_us, received_mono_us,
              received_wall_us) + tuple(headers)
    return fields + (sha256_bytes(csv_line(fields)),)


def wall_text(wall_s: float) -> str:
    micros = int(round(wall_s * 1_000_000))
    secs, us = divmod(micros, 1_000_000)
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(secs)) + f".{us:06d}Z"


@dataclass
class IntervalResult:
    interval: PlannedInterval
    status: str
    failure_reason: Optional[str] = None
    n_pages: int = 0
    n_attempts: int = 0
    n_bars: Optional[int] = None
    terminal_page_index: Optional[int] = None

    def row(self):
        iv = self.interval
        return (iv.interval_id, iv.cluster_id, iv.symbol, iv.request_start, iv.request_end, self.n_pages,
                self.n_attempts, self.n_bars, self.terminal_page_index, self.status, self.failure_reason)


@dataclass
class RunOutcome:
    results: List[IntervalResult]
    attempts_used: int
    abort: Optional[Dict[str, str]]
    budget_exhausted: bool
    started_utc: str
    ended_utc: str
    rate_compliance: Dict[str, Optional[int]]
    attempt_log_rows: List[Sequence] = field(default_factory=list)
    operations: Dict[str, object] = field(default_factory=dict)


class _IntervalFailed(Exception):
    def __init__(self, reason: str):
        self.reason = reason


class _BudgetExhausted(Exception):
    pass


class _Abort(Exception):
    def __init__(self, code: str, detail: str = ""):
        self.code, self.detail = code, detail


class Acquisition:
    def __init__(self, intervals: Sequence[PlannedInterval], transport: Transport, layout: Layout,
                 request_headers: Mapping[str, str], clock: Callable[[], float] = time.monotonic,
                 wall: Callable[[], float] = time.time, sleep: Callable[[float], None] = time.sleep):
        self.intervals = tuple(intervals)
        self.transport = transport
        self.layout = layout
        self._headers = request_headers             # never logged, never persisted
        self.clock, self.wall, self.sleep = clock, wall, sleep
        self.limiter = RateLimiter(clock, sleep)
        self.used = 0                               # budget reservations (= attempt-log rows)
        self.started = 0                            # HTTP attempts actually started
        self.skipped: Dict[str, int] = {r: 0 for r in C.SKIP_REASONS}   # reservations without a network attempt
        self._planned = {iv.interval_id: iv for iv in self.intervals}
        self._classified: Set[str] = set()
        self._journal: Optional[AttemptJournal] = None
        self._supervision: Optional[AttemptJournal] = None
        self._evidence: Optional[AttemptJournal] = None
        self._prepare = getattr(transport, "prepare", None)      # supervised workers launch before the attempt
        self._origin = 0.0
        self._cur = None
        if len(self._planned) != len(self.intervals):
            raise AcquisitionAbort("interval_duplicate", "the planned table repeats an interval")

    # --- logging ---------------------------------------------------------------------------------------
    def _us(self, mono: Optional[float]) -> Optional[int]:
        return None if mono is None else int(round((mono - self._origin) * 1_000_000))

    def _log(self, iv, page, attempt, query, started_wall, elapsed_ms, status, resp_bytes, resp_sha,
             token_present, token_sha, reason, outcome, sup, evidence=None) -> None:
        """One attempt-log row, its supervision row and, for a received response, its evidence row (same
        key, same order)."""
        self._journal.append((iv.interval_id, iv.cluster_id, iv.symbol, page, attempt, iv.request_start,
                              iv.request_end, query, None if started_wall is None else wall_text(started_wall),
                              elapsed_ms, status, resp_bytes, resp_sha, token_present, token_sha, reason, outcome))
        self._supervision.append((iv.interval_id, page, attempt) + sup)
        if status is not None:
            self._evidence.append(evidence_row(iv.interval_id, page, attempt, status, resp_sha, *evidence))
        self._cur.n_attempts += 1

    def _sup_skip(self, skip_reason, required_s, at, reset_nb):
        return (C.DISPATCH_NOT_STARTED, skip_reason, int(math.ceil(required_s * 1000)), self._us(at), None, None,
                self._us(reset_nb), None, None, None, None, None, None, None, None)

    def _worker_evidence(self):
        if not hasattr(self.transport, "last_evidence"):            # an in-process (synthetic) transport
            return None, C.WORKER_MODE_IN_PROCESS
        return self.transport.last_evidence, C.WORKER_MODE_PROCESS

    def _sup_started(self, start, end, released, reset_nb, reset_set, timed_out):
        ev, mode = self._worker_evidence()
        if mode == C.WORKER_MODE_IN_PROCESS:
            term, rc, launch = "not_applicable", None, None
        elif ev is None:                                            # supervised, but no worker evidence
            term, rc, launch = None, None, None
        else:
            mode, term, rc = ev.mode, ev.termination, ev.returncode
            launch = int(round(getattr(ev, "launch_s", 0.0) * 1000))
        if mode == C.WORKER_MODE_IN_PROCESS:
            frame, ack = None, None
        else:
            frame = getattr(ev, "header_frame", "none") if ev is not None else "none"
            ack = getattr(ev, "ack_write", None) if frame == "accepted" else None
        return (C.DISPATCH_STARTED, None, None, self._us(start), self._us(end), self._us(released), self._us(reset_nb),
                self._us(reset_set), bool(timed_out), mode, term, rc, launch, frame, ack)

    def _times(self, start):
        """(end, wall_end, released): the HTTP outcome time (response receipt or deadline) in the engine's
        clocks, with the worker's post-outcome cleanup excluded, and the time the worker was released."""
        released, wall_released = self.clock(), self.wall()
        ev, _ = self._worker_evidence()
        cleanup = float(getattr(ev, "cleanup_s", 0.0) or 0.0) if ev is not None else 0.0
        end = max(start, released - cleanup)
        return end, wall_released - (released - end), released

    def _evidence_undetermined(self, timed_out: bool) -> bool:
        """An attempt that ended beyond the 30 s deadline without COMPLETE header evidence: whether headers had
        been received is not established, so no retry wait can be derived safely (abort)."""
        return bool(timed_out)

    def _headers_time(self, start, end):
        """Monotonic receipt time of the response headers in the engine's clock: from the supervised worker's
        accepted header evidence when available, else the outcome time (in-process transports)."""
        ev, _ = self._worker_evidence()
        h, go = getattr(ev, "headers_mono", None), getattr(ev, "go_mono", None)
        if h is None or go is None:
            return end
        return min(end, max(start, start + (h - go)))

    def _store_body(self, iv, page, attempt, body: bytes) -> str:
        rel = self.layout.raw_body_rel(iv.symbol, iv.cluster_key, page, attempt)
        write_once(self.layout.raw_dir / rel, body)
        return hashlib.sha256(body).hexdigest()

    # --- one interval ------------------------------------------------------------------------------------
    def _fetch(self, iv: PlannedInterval) -> IntervalResult:
        if iv.interval_id not in self._planned or self._planned[iv.interval_id] != iv or iv.symbol not in C.SYMBOLS:
            raise _Abort("unplanned_interval", iv.interval_id)
        if iv.interval_id in self._classified:
            raise _Abort("duplicate_interval_collection", iv.interval_id)
        planned_ts = set(iv.planned_bar_starts_ns())
        seen_tokens: Set[str] = set()
        seen_ts: Set[int] = set()
        last_ts: Optional[int] = None
        n_bars = 0
        token: Optional[str] = None
        L = C.LIMITS
        for page in range(1, L["max_pages_per_interval"] + 1):
            self._cur.n_pages = page
            query = canonical_query(iv, token)
            accepted = None
            last_reason: Optional[str] = None
            fail_r = 0.0                            # R of the last STARTED attempt's failed response (P4.4)
            last_end: Optional[float] = None        # end of the previous operation of this page
            for attempt in range(1, L["max_additional_retries_per_page"] + 2):
                if self.used >= L["global_attempt_budget"]:
                    raise _BudgetExhausted()
                extra_nb, skip, required = None, None, 0.0
                if attempt > 1:
                    need = backoff_s(attempt - 1, fail_r)
                    if need > L["max_wait_s"]:
                        skip, required = C.SKIP_RETRY_BACKOFF, need
                    else:
                        extra_nb = last_end + need
                now = self.clock()                          # one clock reading for the whole decision
                reset_nb = self.limiter.active_reset(now)
                if skip is None and self.limiter.pending_reset_wait_s(now) > L["max_wait_s"]:
                    skip, required = C.SKIP_PROVIDER_RESET, self.limiter.pending_reset_wait_s(now)
                if skip is not None:
                    # a budget reservation without any network attempt; the reset deadline stays active
                    at = now
                    self.used += 1
                    self.skipped[skip] += 1
                    self._log(iv, page, attempt, query, None, None, None, None, None, None, None,
                              C.REASON_RATE_WAIT_EXCEEDED, C.ATTEMPT_RATE_WAIT_EXCEEDED,
                              self._sup_skip(skip, required, at, reset_nb))
                    last_reason, last_end = C.REASON_RATE_WAIT_EXCEEDED, at
                    continue
                if self._prepare is not None:
                    try:                                    # launch the inert worker OUTSIDE the attempt
                        self._prepare()
                    except WorkerFault as e:                # no attempt started; no reservation consumed
                        raise _Abort(e.code)
                start = self.limiter.acquire(extra_nb)
                started_wall = self.wall()
                self.used += 1
                self.started += 1
                resp: Optional[HttpResponse] = None
                tf: Optional[TransportFailure] = None
                fault: Optional[str] = None
                fault_partial = None
                try:
                    resp = self.transport.get(request_url(query), self._headers, float(L["attempt_timeout_s"]),
                                              L["max_response_bytes"])
                    if not isinstance(resp, HttpResponse):
                        tf = failure("transport_unclassified")
                        resp = None
                except TransportFailure as e:
                    tf = e if e.transport_class in C.TRANSPORT_CLASSES else \
                        failure("transport_unclassified").with_partial(e.partial)
                except WorkerFault as e:
                    fault, fault_partial = e.code, e.partial
                except Exception:  # noqa: BLE001 -- unrecognized failures fail closed (abort)
                    tf = failure("transport_unclassified")
                except BaseException:                    # interruption: record the started attempt, then stop
                    end, _, released = self._times(start)
                    self._log(iv, page, attempt, query, started_wall, int(round((end - start) * 1000)),
                              None, None, None, None, None, "interrupted", C.ATTEMPT_ABORTED,
                              self._sup_started(start, end, released, reset_nb, None,
                                                (end - start) > L["attempt_timeout_s"]))
                    raise
                end, wall_end, released = self._times(start)
                elapsed_ms = int(round((end - start) * 1000))
                ev, _ = self._worker_evidence()
                timed_out = (end - start) > L["attempt_timeout_s"] or bool(getattr(ev, "deadline_exceeded", False))

                def sup(reset_set=None):
                    return self._sup_started(start, end, released, reset_nb, reset_set, timed_out)

                def evid(hdrs):
                    return (self._us(self._headers_time(start, end)), self._us(end), int(round(wall_end * 1_000_000)),
                            header_evidence(hdrs))

                if fault is not None:
                    if fault_partial is None:
                        self._log(iv, page, attempt, query, started_wall, elapsed_ms, None, None, None, None, None,
                                  fault, C.ATTEMPT_ABORTED, sup())
                    else:                                   # headers were received before the local fault
                        rs = self.limiter.note_response(fault_partial.status, fault_partial.headers, wall_end, now=end)
                        self._log(iv, page, attempt, query, started_wall, elapsed_ms, fault_partial.status, None, None,
                                  None, None, fault, C.ATTEMPT_ABORTED, sup(rs), evid(fault_partial.headers))
                    raise _Abort(fault)
                if resp is None:
                    part = tf.partial                       # status line and headers received before the failure
                    reason = "attempt_timeout" if timed_out and tf.action != C.ABORT else tf.transport_class
                    outcome = C.ATTEMPT_ABORTED if tf.action == C.ABORT else C.ATTEMPT_RETRYABLE
                    if part is not None and C.http_status_action(part.status) == C.ABORT:
                        reason, outcome = f"http_{part.status}", C.ATTEMPT_ABORTED   # the status decides first
                    if part is None and self._evidence_undetermined(timed_out):
                        # beyond the deadline without header evidence: not a proven pre-header failure
                        reason, outcome = "header_evidence_undetermined", C.ATTEMPT_ABORTED
                    if part is None:                        # explicitly reported failure before any header
                        self._log(iv, page, attempt, query, started_wall, elapsed_ms, None, None, None, None, None,
                                  reason, outcome, sup())
                        r_part = 0.0
                    else:                                   # never a success: headers only, no body digest
                        rs = self.limiter.note_response(part.status, part.headers, wall_end, now=end)
                        self._log(iv, page, attempt, query, started_wall, elapsed_ms, part.status, None, None, None,
                                  None, reason, outcome, sup(rs), evid(part.headers))
                        r_part = retry_r_s(part.status, part.headers, wall_end)   # P4.4 R from those headers
                    if outcome == C.ATTEMPT_ABORTED:
                        raise _Abort(reason)
                    last_reason, fail_r, last_end = reason, r_part, end
                    continue
                if resp.too_large or len(resp.body) > L["max_response_bytes"]:
                    # reading stopped at the cap; the (partial) body is not stored
                    rs = self.limiter.note_response(resp.status, resp.headers, wall_end, now=end)
                    self._log(iv, page, attempt, query, started_wall, elapsed_ms, resp.status, None, None, None, None,
                              "response_too_large", C.ATTEMPT_ABORTED, sup(rs), evid(resp.headers))
                    raise _Abort("response_too_large")
                body_sha = self._store_body(iv, page, attempt, resp.body)
                nbytes = len(resp.body)
                reset_set = self.limiter.note_response(resp.status, resp.headers, wall_end, now=end)
                resp_r = retry_r_s(resp.status, resp.headers, wall_end)       # R anchored at the receipt

                def log(reason, outcome, token_present=None, token_sha=None):
                    self._log(iv, page, attempt, query, started_wall, elapsed_ms, resp.status, nbytes, body_sha,
                              token_present, token_sha, reason, outcome, sup(reset_set), evid(resp.headers))

                enc = resp.headers.get("content-encoding")
                if enc is not None and enc.strip().lower() not in ("", "identity"):
                    log("unexpected_content_encoding", C.ATTEMPT_ABORTED)
                    raise _Abort("unexpected_content_encoding")
                if C.http_status_action(resp.status) == C.ABORT:   # before any timing rule: never retried
                    log(f"http_{resp.status}", C.ATTEMPT_ABORTED)
                    raise _Abort(f"http_{resp.status}")
                if timed_out:
                    log("attempt_timeout", C.ATTEMPT_RETRYABLE)
                    last_reason, fail_r, last_end = "attempt_timeout", resp_r, end    # P4.4: R from the response
                    continue
                if resp.status == 200:
                    try:
                        bars, next_token = parse_body(resp.body, iv.symbol)
                    except InvalidJson:
                        log("invalid_json", C.ATTEMPT_RETRYABLE)
                        last_reason, fail_r, last_end = "invalid_json", resp_r, end
                        continue
                    except SchemaViolation as sv:
                        log(sv.code, C.ATTEMPT_ABORTED)
                        raise _Abort(sv.code, sv.detail)
                    for b in bars:
                        code = None
                        if b.t_ns not in planned_ts:
                            code = "out_of_interval_timestamp"
                        elif b.t_ns in seen_ts:
                            code = "duplicate_timestamp"
                        elif last_ts is not None and b.t_ns < last_ts:
                            code = "response_order"
                        if code:
                            log(code, C.ATTEMPT_ABORTED)
                            raise _Abort(code)
                        seen_ts.add(b.t_ns)
                        last_ts = b.t_ns
                    log(None, C.ATTEMPT_ACCEPTED, next_token is not None,
                        hashlib.sha256(next_token.encode("utf-8")).hexdigest() if next_token is not None else None)
                    accepted = (bars, next_token)
                    break
                if resp.status in C.RETRYABLE_HTTP:
                    reason = f"http_{resp.status}"
                    log(reason, C.ATTEMPT_RETRYABLE)
                    last_reason, fail_r, last_end = reason, resp_r, end
                    continue
                log(f"http_{resp.status}", C.ATTEMPT_ABORTED)
                raise _Abort(f"http_{resp.status}")
            if accepted is None:
                raise _IntervalFailed(last_reason or "attempts_exhausted")
            bars, next_token = accepted
            n_bars += len(bars)
            if next_token is None:
                self._cur.status = C.COMPLETE
                self._cur.n_bars = n_bars
                self._cur.terminal_page_index = page
                return self._cur
            if next_token == token or next_token in seen_tokens:
                raise _Abort("repeated_page_token")
            seen_tokens.add(next_token)
            token = next_token
        raise _IntervalFailed(C.REASON_PAGE_CAP_EXCEEDED)

    # --- the run ---------------------------------------------------------------------------------------------
    def run(self) -> RunOutcome:
        self._origin = self.clock()
        started = wall_text(self.wall())
        self._journal = AttemptJournal(self.layout.attempt_log)
        self._supervision = AttemptJournal(self.layout.supervision, C.SUPERVISION_HEADER)
        self._evidence = AttemptJournal(self.layout.response_evidence, C.RESPONSE_EVIDENCE_HEADER)
        results: List[IntervalResult] = []
        abort: Optional[Dict[str, str]] = None
        exhausted = False
        try:
            for iv in self.intervals:
                self._cur = IntervalResult(iv, C.FAILED)
                if abort is not None or exhausted:
                    self._cur.failure_reason = C.REASON_ABORTED if abort is not None else C.REASON_BUDGET_EXHAUSTED
                else:
                    try:
                        self._fetch(iv)
                    except _IntervalFailed as f:
                        self._cur.status, self._cur.failure_reason = C.FAILED, f.reason
                    except _BudgetExhausted:
                        exhausted = True
                        self._cur.status, self._cur.failure_reason = C.FAILED, C.REASON_BUDGET_EXHAUSTED
                    except _Abort as a:
                        abort = {"code": a.code, "interval_id": iv.interval_id}
                        self._cur.status, self._cur.failure_reason = C.FAILED, C.REASON_ABORTED
                    except KeyboardInterrupt:
                        abort = {"code": "interrupted", "interval_id": iv.interval_id}
                        self._cur.status, self._cur.failure_reason = C.FAILED, C.REASON_ABORTED
                    except Exception as e:  # noqa: BLE001 -- recorded as an abort; never a partial success
                        abort = {"code": f"internal_error:{type(e).__name__}", "interval_id": iv.interval_id}
                        self._cur.status, self._cur.failure_reason = C.FAILED, C.REASON_ABORTED
                if self._cur.status != C.COMPLETE:
                    self._cur.n_bars = None
                    self._cur.terminal_page_index = None
                self._classified.add(iv.interval_id)
                results.append(self._cur)
        finally:
            close = getattr(self.transport, "close", None)
            try:
                if close is not None:
                    close()                                 # no ready worker outlives the run
            except WorkerFault as e:
                abort = abort or {"code": e.code, "interval_id": results[-1].interval.interval_id if results else ""}
            self._journal.close()
            self._supervision.close()
            self._evidence.close()
        write_once(self.layout.interval_record, csv_bytes(C.INTERVAL_RECORD_HEADER, (r.row() for r in results)))
        return RunOutcome(results, self.used, abort, exhausted, started, wall_text(self.wall()),
                          self.limiter.compliance(), list(self._journal.rows),
                          {"budget_reservations": self.used, "http_attempts_started": self.started,
                           "reservations_without_network_attempt": sum(self.skipped.values()),
                           "skip_reasons": dict(self.skipped),
                           "intervals_not_attempted": sum(r.n_attempts == 0 for r in results)})
