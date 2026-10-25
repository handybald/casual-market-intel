"""Stage-B full integrity verification (Appendix P4.5-P4.7), recomputed FROM THE FILES ON DISK.

This module may read the price-bearing raw responses, solely to verify acquisition and normalization. It
computes no research target, predictor, outcome or eligibility, and it never compares a price with
anything. Nothing here trusts a summary counter: every manifest field that can be derived from the
supporting records is derived here, and `snapshot.verify_snapshot` requires the stored manifest to equal
its re-derivation byte for byte.

`evaluate` reconstructs, independently:
  * the plan: the interval record lists every planned interval once, in order, with its exact window;
  * the attempt log: contiguous rows per interval in plan order, page indices 1..n (<= 3), attempt indices
    1..k (<= 3) per page, an accepted attempt only as the last attempt of its page, field rules per outcome
    (a `rate_wait_exceeded` row has no start time, duration, status, body or token), retry reasons
    consistent with the stored status/body, interval-record counts and failure reasons, the budget;
  * the supervision journal: one row per attempt-log row (same key, same order); `not_started` exactly for
    `rate_wait_exceeded`; durations equal to `elapsed_ms`; the 30 s deadline flag; worker evidence (a
    real-mode snapshot must come from supervised worker processes; an accepted page only from a worker
    that exited with status 0 before the deadline);
  * the raw responses: every logged body present with its logged SHA-256 and size, nothing else in the raw
    namespace; every accepted page re-parsed (HTTP 200, documented schema, requested symbol, timestamps
    among the 70 planned bar starts, unique and ascending across pages in original page order); the
    pagination chain from the PARSED tokens (each continuation's canonical request carries exactly the
    previous page's token; token presence and SHA-256 equal the log; no repeat; terminal token null);
  * normalization: the normalized files and the inventory projection re-derive byte for byte from the raw
    pages; the interim namespace holds exactly the allowed files;
  * the response-header evidence (response_evidence.csv): one row per received response, allow-listed rate
    headers only, intact row digests, receipt anchors consistent with the supervision journal;
  * rate and retry evidence from the monotonic supervision timings: >= 1,000 ms start spacing, <= 60 starts
    in any rolling 60 s window, no overlapping attempts (against worker release), and EVERY pacing decision
    recomputed from the header evidence: R and the required backoff of each retry, each skip reason and
    required wait, and the provider reset deadlines (rebuilt from the headers; the stored reset_set_us must
    equal them; a deadline is never cleared before it expires and no attempt starts before it);
  * the run record (abort cause, wall-clock bounds) against the records.
Tolerances: 2 microseconds on monotonic comparisons (integer-microsecond rounding), +-1 ms between
`elapsed_ms` and the monotonic duration, 5 s between wall-clock and monotonic elapsed time (a larger
wall-clock step during the run makes the snapshot NOT VERIFIED; fail closed).
"""
from __future__ import annotations

import calendar
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Set, Tuple
from urllib.parse import unquote

from . import contract as C
from .acquire import canonical_query
from .errors import InvalidJson, SchemaViolation
from .normalize import derive_outputs
from .parse import decode_json, parse_body
from .serialize import csv_line, parse_csv, sha256_bytes
from .store import Layout
from .universe import Universe

CHECKS: Tuple[str, ...] = (
    "stage_a_identities",            # the recorded Stage-A identities equal the expected (authorized) ones
    "interval_record_matches_plan",  # every planned interval exactly once, in order, with its exact window
    "all_intervals_complete",        # 500/500 COMPLETE
    "attempt_log_consistent",        # structure, order, indices, outcomes, reasons, counts, budget
    "supervision_consistent",        # dispatch, durations, deadline and worker evidence per attempt-log row
    "response_evidence",             # rate-header evidence for every received response: complete, exact, bound
    "raw_identities",                # every logged body stored with its SHA-256; raw namespace exact
    "raw_responses_valid",           # accepted pages re-parse; symbol, boundaries, uniqueness, order
    "pagination_chains_terminated",  # token chain from the parsed raw pages; no repeat; null terminal
    "no_unresolved_failures",        # every failed attempt followed by an accepted retry of the same page
    "no_abort",
    "raw_to_normalized",             # normalized bytes re-derive exactly from the raw pages
    "inventory_projection",          # the metadata projection re-derives exactly
    "interim_inventory",             # the interim namespace holds exactly the allowed files
    "rate_compliance",               # spacing, window, no overlap; backoff R and reset deadlines from the headers
    "run_record_consistent",         # abort cause and wall-clock bounds agree with the records
)
_A = {n: i for i, n in enumerate(C.ATTEMPT_LOG_HEADER)}
_S = {n: i for i, n in enumerate(C.SUPERVISION_HEADER)}
_E = {n: i for i, n in enumerate(C.RESPONSE_EVIDENCE_HEADER)}
_HDR_VALUE = re.compile(r"^(?:|invalid|0|[1-9][0-9]*)$")
_I = {n: i for i, n in enumerate(C.INTERVAL_RECORD_HEADER)}
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_WALL = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})\.([0-9]{6})Z$")
_INT = re.compile(r"^(0|[1-9][0-9]*)$")
US = 1_000_000
TOL_US = 2
WALL_TOLERANCE_S = 5.0
_RETRY_TRANSPORT = frozenset(k for k, v in C.TRANSPORT_CLASSES.items() if v == C.RETRY)


@dataclass
class Evaluation:
    checks: Dict[str, bool]
    failures: Dict[str, str]
    artifacts: Dict[str, object]
    derived: Dict[str, object]           # budget_exhausted, operations, rate_compliance

    @property
    def verified(self) -> bool:
        return all(self.checks[k] for k in CHECKS)


class _Bad(Exception):
    pass


def _need(cond, detail):
    if not cond:
        raise _Bad(detail)


def _int(s: str) -> Optional[int]:
    if s == "":
        return None
    _need(_INT.match(s) is not None, f"not a non-negative integer: {s[:20]}")
    return int(s)


def wall_epoch(text: str) -> float:
    m = _WALL.match(text)
    _need(m is not None, "request_started_utc is not YYYY-MM-DDTHH:MM:SS.ffffffZ")
    y, mo, d, h, mi, s, us = (int(g) for g in m.groups())
    _need(1 <= mo <= 12 and 1 <= d <= 31 and h < 24 and mi < 60 and s < 60, "invalid wall-clock time")
    return calendar.timegm((y, mo, d, h, mi, s, 0, 0, 0)) + us / US


def _file_meta(layout: Layout, path: Path) -> Dict[str, object]:
    ok = path.is_file() and not path.is_symlink()
    data = path.read_bytes() if ok else b""
    return {"path": layout.rel(path), "sha256": sha256_bytes(data) if ok else None, "bytes": len(data) if ok else None}


def _listing(base: Path) -> Tuple[Set[str], Set[str], bool]:
    """(files, directories, has_symlink_or_special) below base, as POSIX paths relative to base."""
    files, dirs, odd = set(), set(), False
    if not base.exists():
        return files, dirs, False
    for dirpath, dnames, fnames in os.walk(base):
        rel_dir = Path(dirpath).relative_to(base).as_posix()
        for d in dnames:
            p = Path(dirpath, d)
            odd |= p.is_symlink()
            dirs.add(p.relative_to(base).as_posix())
        for f in fnames:
            p = Path(dirpath, f)
            odd |= p.is_symlink() or not p.is_file()
            files.add(f if rel_dir == "." else f"{rel_dir}/{f}")
    return files, dirs, odd


def _parents(rels: Set[str]) -> Set[str]:
    out = set()
    for r in rels:
        parts = r.split("/")[:-1]
        for i in range(1, len(parts) + 1):
            out.add("/".join(parts[:i]))
    return out


class _Evaluator:
    def __init__(self, layout: Layout, universe: Universe, mode: str, finalized: bool):
        self.layout, self.universe, self.mode, self.finalized = layout, universe, mode, finalized
        self.plan = list(universe.intervals)
        self.by_id = {iv.interval_id: iv for iv in self.plan}
        self.checks = {k: False for k in CHECKS}
        self.why: Dict[str, str] = {}

    def result(self, name: str, fn) -> None:
        try:
            fn()
            self.checks[name] = True
        except _Bad as e:
            self.checks[name] = False
            self.why[name] = str(e)
        except Exception as e:  # noqa: BLE001 -- any failure to verify is a failed check (fail closed)
            self.checks[name] = False
            self.why[name] = f"verification error: {getattr(e, 'code', type(e).__name__)}"

    # --- records ------------------------------------------------------------------------------------------
    def load(self) -> bool:
        lay = self.layout
        try:
            for p in (lay.attempt_log, lay.supervision, lay.response_evidence, lay.interval_record):
                _need(p.is_file() and not p.is_symlink(), f"{p.name} missing")
            self.attempts = parse_csv(lay.attempt_log.read_bytes(), C.ATTEMPT_LOG_HEADER)
            self.sup = parse_csv(lay.supervision.read_bytes(), C.SUPERVISION_HEADER)
            self.evidence = parse_csv(lay.response_evidence.read_bytes(), C.RESPONSE_EVIDENCE_HEADER)
            self.records = parse_csv(lay.interval_record.read_bytes(), C.INTERVAL_RECORD_HEADER)
            return True
        except Exception as e:  # noqa: BLE001
            detail = str(e) if isinstance(e, _Bad) else f"provenance records unreadable: {getattr(e, 'code', type(e).__name__)}"
            for k in CHECKS:
                if k != "stage_a_identities":
                    self.checks[k] = False
                    self.why[k] = detail
            return False

    def check_plan(self) -> None:
        _need(len(self.records) == len(self.plan), f"{len(self.records)} interval rows for {len(self.plan)} planned")
        for r, iv in zip(self.records, self.plan):
            _need((r[_I["interval_id"]], r[_I["cluster_id"]], r[_I["symbol"]], r[_I["start"]], r[_I["end"]]) ==
                  (iv.interval_id, iv.cluster_id, iv.symbol, iv.request_start, iv.request_end),
                  f"{r[0]}: interval record differs from the planned-interval table")
            status = r[_I["final_status"]]
            _need(status in (C.COMPLETE, C.FAILED), f"{iv.interval_id}: unknown final_status")
            n_pages, n_att = _int(r[_I["n_pages"]]), _int(r[_I["n_attempts"]])
            _need(n_pages is not None and n_att is not None, f"{iv.interval_id}: counts missing")
            if status == C.COMPLETE:
                _need(r[_I["failure_reason"]] == "" and _int(r[_I["n_bars"]]) is not None
                      and _int(r[_I["terminal_page_index"]]) == n_pages and n_pages >= 1,
                      f"{iv.interval_id}: COMPLETE row fields inconsistent")
            else:
                _need(r[_I["failure_reason"]] != "" and r[_I["n_bars"]] == "" and r[_I["terminal_page_index"]] == "",
                      f"{iv.interval_id}: FAILED row fields inconsistent")
        self.rec_by_id = {r[_I["interval_id"]]: r for r in self.records}

    # --- attempt log ----------------------------------------------------------------------------------------
    def group(self) -> None:
        """interval_id -> {page_index: [row index, ...]}; validates the global order."""
        self.groups: Dict[str, Dict[int, List[int]]] = {}
        order: List[str] = []
        for i, r in enumerate(self.attempts):
            iid = r[_A["interval_id"]]
            _need(iid in self.by_id, f"row {i + 1}: attempt for an unplanned interval")
            if not order or order[-1] != iid:
                _need(iid not in self.groups, f"{iid}: rows are not contiguous (collected in more than one pass)")
                order.append(iid)
                self.groups[iid] = {}
            page, att = _int(r[_A["page_index"]]), _int(r[_A["attempt_index"]])
            _need(page is not None and att is not None, f"row {i + 1}: page/attempt index missing")
            pages = self.groups[iid]
            if page not in pages:
                _need(page == len(pages) + 1, f"{iid}: page {page} out of order")
                pages[page] = []
            else:
                _need(page == len(pages), f"{iid}: page {page} rows are not contiguous")
            _need(att == len(pages[page]) + 1, f"{iid}: page {page} attempt {att} out of order")
            pages[page].append(i)
        plan_pos = {iv.interval_id: k for k, iv in enumerate(self.plan)}
        _need([plan_pos[i] for i in order] == sorted(plan_pos[i] for i in order), "intervals collected out of plan order")

    def check_attempt_log(self) -> None:
        self.group()
        _need(len(self.attempts) <= C.LIMITS["global_attempt_budget"], "attempt budget exceeded")
        L = C.LIMITS
        for iid, pages in self.groups.items():
            iv, rec = self.by_id[iid], self.rec_by_id[iid]
            _need(len(pages) <= L["max_pages_per_interval"], f"{iid}: more than {L['max_pages_per_interval']} pages")
            n_rows = sum(len(v) for v in pages.values())
            _need(_int(rec[_I["n_attempts"]]) == n_rows and _int(rec[_I["n_pages"]]) == len(pages),
                  f"{iid}: interval record counts differ from the attempt log")
            for p, idx in pages.items():
                _need(len(idx) <= L["max_additional_retries_per_page"] + 1, f"{iid}: page {p} exceeds the retry cap")
                for k, i in enumerate(idx):
                    r = self.attempts[i]
                    self._row_fields(iv, r, f"{iid} p{p} a{k + 1}")
                    if r[_A["attempt_outcome"]] == C.ATTEMPT_ACCEPTED:
                        _need(k == len(idx) - 1, f"{iid}: page {p} has an attempt after its accepted attempt")
                acc = self.attempts[idx[-1]][_A["attempt_outcome"]] == C.ATTEMPT_ACCEPTED
                _need(acc or p == len(pages), f"{iid}: page {p} was continued without an accepted attempt")
            status, reason = rec[_I["final_status"]], rec[_I["failure_reason"]]
            last_page = pages[len(pages)]
            last = self.attempts[last_page[-1]]
            if status == C.COMPLETE:
                _need(last[_A["attempt_outcome"]] == C.ATTEMPT_ACCEPTED, f"{iid}: COMPLETE without an accepted last page")
            elif reason not in (C.REASON_ABORTED, C.REASON_BUDGET_EXHAUSTED, C.REASON_PAGE_CAP_EXCEEDED):
                _need(last[_A["attempt_outcome"]] in (C.ATTEMPT_RETRYABLE, C.ATTEMPT_RATE_WAIT_EXCEEDED)
                      and len(last_page) == L["max_additional_retries_per_page"] + 1
                      and reason == last[_A["retry_reason"]], f"{iid}: failure reason differs from the attempt log")
            elif reason == C.REASON_PAGE_CAP_EXCEEDED:
                _need(len(pages) == L["max_pages_per_interval"] and last[_A["attempt_outcome"]] == C.ATTEMPT_ACCEPTED
                      and last[_A["next_token_present"]] == "true", f"{iid}: page_cap_exceeded not evidenced")
        stop = None
        for r, iv in zip(self.records, self.plan):
            if r[_I["final_status"]] == C.COMPLETE:
                _need(iv.interval_id in self.groups, f"{iv.interval_id}: COMPLETE without attempt records")
            if stop is not None:
                _need(iv.interval_id not in self.groups, f"{iv.interval_id}: attempted after the run stopped")
                _need(r[_I["final_status"]] == C.FAILED and r[_I["failure_reason"]] == stop,
                      f"{iv.interval_id}: interval after a stop is not FAILED ({stop})")
            elif r[_I["failure_reason"]] in (C.REASON_ABORTED, C.REASON_BUDGET_EXHAUSTED):
                stop = r[_I["failure_reason"]]
        n_budget = sum(r[_I["failure_reason"]] == C.REASON_BUDGET_EXHAUSTED for r in self.records)
        if n_budget:
            _need(len(self.attempts) == C.LIMITS["global_attempt_budget"], "budget_exhausted before the budget was used")

    def _row_fields(self, iv, r, where: str) -> None:
        _need((r[_A["cluster_id"]], r[_A["symbol"]], r[_A["requested_start_utc"]], r[_A["requested_end_utc"]]) ==
              (iv.cluster_id, iv.symbol, iv.request_start, iv.request_end), f"{where}: request window differs from the plan")
        q = r[_A["request_params"]]
        token = unquote(q.split("&page_token=", 1)[1]) if "&page_token=" in q else None
        _need(q == canonical_query(iv, token), f"{where}: request parameters are not the canonical request")
        outcome, reason = r[_A["attempt_outcome"]], r[_A["retry_reason"]]
        _need(outcome in C.ATTEMPT_OUTCOMES, f"{where}: unknown attempt outcome")
        started, elapsed = r[_A["request_started_utc"]], r[_A["elapsed_ms"]]
        status, nbytes, sha = r[_A["http_status"]], r[_A["response_bytes"]], r[_A["response_sha256"]]
        tp, tsha = r[_A["next_token_present"]], r[_A["next_token_sha256"]]
        if outcome == C.ATTEMPT_RATE_WAIT_EXCEEDED:
            _need(reason == C.REASON_RATE_WAIT_EXCEEDED and (started, elapsed, status, nbytes, sha, tp, tsha) == ("",) * 7,
                  f"{where}: a rate_wait_exceeded reservation carries attempt fields")
            return
        epoch = wall_epoch(started)
        _need(epoch >= iv.tau_s + 60 * C.REQUEST_END_OFFSET_MIN + C.PROVIDER_RECENCY_RESTRICTION_S,
              f"{where}: request_started_utc precedes the provider recency boundary")
        _need(_int(elapsed) is not None, f"{where}: elapsed_ms missing")
        if nbytes != "" or sha != "":
            _need(_int(nbytes) is not None and _HEX64.match(sha) is not None and status != "",
                  f"{where}: response identity incomplete")
            _need(_int(nbytes) <= C.LIMITS["max_response_bytes"], f"{where}: response above the size cap")
        if status != "":
            _need(re.match(r"^[1-5][0-9][0-9]$", status) is not None, f"{where}: malformed http_status")
            if C.http_status_action(int(status)) == C.ABORT:      # status precedence: never a retry or success
                _need(outcome == C.ATTEMPT_ABORTED, f"{where}: HTTP {status} is an abort status but was not aborted")
        if outcome == C.ATTEMPT_ACCEPTED:
            _need(status == "200" and sha != "" and reason == "", f"{where}: accepted attempt without HTTP 200 and a body")
            _need((tp == "true" and _HEX64.match(tsha) is not None) or (tp == "false" and tsha == ""),
                  f"{where}: token fields malformed")
            return
        _need(tp == "" and tsha == "", f"{where}: token fields on a non-accepted attempt")
        if outcome == C.ATTEMPT_RETRYABLE:
            if reason.startswith("http_"):
                _need(status != "" and reason == f"http_{status}" and int(status) in C.RETRYABLE_HTTP and sha != "",
                      f"{where}: retry reason differs from the stored status")
            elif reason == "invalid_json":
                _need(status == "200" and sha != "", f"{where}: invalid_json without an HTTP 200 body")
            elif reason == "attempt_timeout":
                # complete response over 30 s (status and body), headers-only (status, no body) or no response
                _need(sha == "" or status != "", f"{where}: attempt_timeout fields inconsistent")
            else:
                # a transport failure: before any header (no status) or after the headers (status, no body)
                _need(reason in _RETRY_TRANSPORT and sha == "", f"{where}: retry reason is not a retryable transport class")

    # --- supervision ------------------------------------------------------------------------------------------
    def check_supervision(self) -> None:
        _need(len(self.sup) == len(self.attempts), "supervision rows differ from attempt-log rows")
        T = C.LIMITS["attempt_timeout_s"] * US
        prev_mark = None
        for i, (a, s) in enumerate(zip(self.attempts, self.sup)):
            where = f"row {i + 1}"
            _need((s[_S["interval_id"]], s[_S["page_index"]], s[_S["attempt_index"]]) ==
                  (a[_A["interval_id"]], a[_A["page_index"]], a[_A["attempt_index"]]), f"{where}: supervision key differs")
            at = _int(s[_S["mono_at_us"]])
            _need(at is not None, f"{where}: mono_at_us missing")
            if prev_mark is not None:
                _need(at >= prev_mark - TOL_US, f"{where}: operations out of time order")
            reset_nb = _int(s[_S["reset_not_before_us"]])
            if a[_A["attempt_outcome"]] == C.ATTEMPT_RATE_WAIT_EXCEEDED:
                _need(s[_S["dispatch"]] == C.DISPATCH_NOT_STARTED and s[_S["skip_reason"]] in C.SKIP_REASONS,
                      f"{where}: a reservation is not recorded as not_started with a skip reason")
                req = _int(s[_S["required_wait_ms"]])
                _need(req is not None and req > C.LIMITS["max_wait_s"] * 1000, f"{where}: required wait not above 60 s")
                _need(all(s[_S[k]] == "" for k in ("mono_end_us", "mono_released_us", "reset_set_us", "deadline_exceeded",
                                                   "worker_mode", "worker_termination", "worker_returncode", "launch_ms",
                                                   "header_frame", "ack_write")),
                      f"{where}: a not_started reservation carries attempt evidence")
                if s[_S["skip_reason"]] == C.SKIP_PROVIDER_RESET:
                    _need(reset_nb is not None and abs((reset_nb - at) - req * 1000) <= 1000 + TOL_US,
                          f"{where}: provider_reset_wait not evidenced by the active reset deadline")
                else:
                    _need(int(a[_A["attempt_index"]]) >= 2, f"{where}: retry_backoff_wait on a first attempt")
                prev_mark = at
                continue
            _need(s[_S["dispatch"]] == C.DISPATCH_STARTED and s[_S["skip_reason"]] == "" and s[_S["required_wait_ms"]] == "",
                  f"{where}: a started attempt is not recorded as started")
            end, released = _int(s[_S["mono_end_us"]]), _int(s[_S["mono_released_us"]])
            _need(end is not None and end >= at, f"{where}: attempt end missing or before its start")
            _need(released is not None and released >= end, f"{where}: worker release missing or before the outcome")
            _need(abs(int(a[_A["elapsed_ms"]]) * 1000 - (end - at)) <= 1000, f"{where}: elapsed_ms differs from the monotonic duration")
            dl = s[_S["deadline_exceeded"]]
            _need(dl in ("true", "false"), f"{where}: deadline flag malformed")
            _need((dl == "true") == (end - at > T) or abs((end - at) - T) <= TOL_US, f"{where}: deadline flag differs from the duration")
            outcome, reason = a[_A["attempt_outcome"]], a[_A["retry_reason"]]
            if dl == "true":
                _need(outcome == C.ATTEMPT_ABORTED or (outcome == C.ATTEMPT_RETRYABLE and reason == "attempt_timeout"),
                      f"{where}: an attempt over 30 s is not an attempt_timeout")
                if a[_A["http_status"]] == "":                # no header evidence: not a proven pre-header failure
                    _need(outcome == C.ATTEMPT_ABORTED and reason == "header_evidence_undetermined",
                          f"{where}: an attempt beyond the deadline without header evidence was not aborted "
                          f"(header_evidence_undetermined)")
            mode, term, rc = s[_S["worker_mode"]], s[_S["worker_termination"]], s[_S["worker_returncode"]]
            _need(mode in (C.WORKER_MODE_PROCESS, C.WORKER_MODE_IN_PROCESS), f"{where}: unknown worker mode")
            if self.mode == "real":
                _need(mode == C.WORKER_MODE_PROCESS, f"{where}: a real-mode attempt without a supervised worker")
            if mode == C.WORKER_MODE_IN_PROCESS:
                _need(term == "not_applicable" and rc == "" and s[_S["launch_ms"]] == "" and released == end
                      and s[_S["header_frame"]] == "" and s[_S["ack_write"]] == "", f"{where}: in-process evidence malformed")
            else:
                hf, aw = s[_S["header_frame"]], s[_S["ack_write"]]
                _need(hf in ("accepted", "none") and (aw in ("complete", "incomplete") if hf == "accepted" else aw == ""),
                      f"{where}: header-frame / ACK-write provenance malformed")
                if aw == "incomplete":                        # the worker was never released into the body
                    _need(outcome == C.ATTEMPT_ABORTED and reason == "header_ack_incomplete",
                          f"{where}: an incomplete ACK write was not aborted (header_ack_incomplete)")
                if outcome != C.ATTEMPT_ABORTED:
                    _need(term in C.WORKER_TERMINATIONS and re.match(r"^-?[0-9]+$", rc) is not None
                          and _int(s[_S["launch_ms"]]) is not None, f"{where}: worker termination not confirmed")
                    if outcome == C.ATTEMPT_ACCEPTED or (outcome == C.ATTEMPT_RETRYABLE and reason != "attempt_timeout"):
                        _need(term == "exited" and rc == "0", f"{where}: a result from a worker that did not exit cleanly")
            if outcome == C.ATTEMPT_ACCEPTED:
                _need(dl == "false", f"{where}: accepted attempt beyond the deadline")
            prev_mark = released

    # --- response-header evidence -------------------------------------------------------------------------------
    def check_response_evidence(self) -> None:
        """Every attempt-log row with an http_status has exactly one evidence row (same key, order, status and
        body digest), with well-formed allow-listed header values, an intact row digest and receipt anchors
        that agree with the supervision journal and the request start time."""
        self.ev_by_row: Dict[int, Tuple[int, int, int, Tuple[Optional[int], ...]]] = {}
        rows = [i for i, a in enumerate(self.attempts) if a[_A["http_status"]] != ""]
        _need(len(rows) == len(self.evidence), f"{len(self.evidence)} evidence rows for {len(rows)} received responses")
        for i, e in zip(rows, self.evidence):
            a, s = self.attempts[i], self.sup[i]
            where = f"row {i + 1}"
            _need((e[_E["interval_id"]], e[_E["page_index"]], e[_E["attempt_index"]], e[_E["http_status"]],
                   e[_E["response_sha256"]]) == (a[_A["interval_id"]], a[_A["page_index"]], a[_A["attempt_index"]],
                                                 a[_A["http_status"]], a[_A["response_sha256"]]),
                  f"{where}: response evidence does not match the attempt")
            complete = e[_E["response_completeness"]]
            _need(complete == (C.RESPONSE_COMPLETE if a[_A["response_sha256"]] else C.RESPONSE_HEADERS_ONLY),
                  f"{where}: response completeness contradicts the stored body")
            if complete == C.RESPONSE_HEADERS_ONLY:
                _need(a[_A["attempt_outcome"]] in (C.ATTEMPT_RETRYABLE, C.ATTEMPT_ABORTED),
                      f"{where}: an incomplete response recorded as a success")
            if s[_S["worker_mode"]] == C.WORKER_MODE_PROCESS:
                if complete == C.RESPONSE_HEADERS_ONLY or self.mode == "real":
                    _need(s[_S["header_frame"]] == "accepted",
                          f"{where}: header evidence not received through the worker protocol")
            _need(e[_E["evidence_sha256"]] == sha256_bytes(csv_line(e[:-1])), f"{where}: response evidence digest mismatch")
            hdrs = [e[_E[k]] for k in ("retry_after", "x_ratelimit_limit", "x_ratelimit_remaining", "x_ratelimit_reset")]
            _need(all(_HDR_VALUE.match(v) for v in hdrs), f"{where}: malformed header evidence")
            mono, wall = _int(e[_E["received_mono_us"]]), _int(e[_E["received_wall_us"]])
            hmono = _int(e[_E["headers_received_mono_us"]])
            _need(mono is not None and wall is not None and hmono is not None, f"{where}: receipt anchors missing")
            _need(mono == _int(s[_S["mono_end_us"]]), f"{where}: receipt time differs from the supervision journal")
            _need(_int(s[_S["mono_at_us"]]) <= hmono <= mono, f"{where}: header receipt time outside the attempt")
            started = wall_epoch(a[_A["request_started_utc"]])
            _need(abs((wall / US - started) - int(a[_A["elapsed_ms"]]) / 1000) <= WALL_TOLERANCE_S,
                  f"{where}: receipt wall time differs from the attempt timing")
            vals = tuple(None if v in ("", "invalid") else int(v) for v in hdrs)
            self.ev_by_row[i] = (int(a[_A["http_status"]]), mono, wall, vals)
        for i, s in enumerate(self.sup):                     # every accepted header frame was persisted
            if s[_S["header_frame"]] == "accepted":
                _need(i in self.ev_by_row, f"row {i + 1}: accepted header evidence missing from response_evidence")

    def _r_us(self, i: int) -> int:
        """R (P4.4) of row i's failed response, recomputed from its header evidence at the receipt anchor."""
        status, _, wall, (retry_after, _, _, reset) = self.ev_by_row[i]
        if status == 429 and reset is not None:
            return reset * US - wall + C.LIMITS["rate_limit_reset_margin_s"] * US
        if retry_after is not None:
            return retry_after * US
        return 0

    def _reset_from_evidence(self, i: int) -> Optional[int]:
        """The provider reset deadline (monotonic us) that row i's response sets, from its header evidence."""
        if i not in self.ev_by_row:
            return None
        status, mono, wall, (_, _, remaining, reset) = self.ev_by_row[i]
        if (remaining == 0 or status == 429) and reset is not None:
            return mono + reset * US - wall + C.LIMITS["rate_limit_reset_margin_s"] * US
        return None

    # --- raw store ----------------------------------------------------------------------------------------------
    def check_raw_identities(self) -> None:
        expected: Set[str] = set()
        self.bodies: Dict[int, bytes] = {}
        art = []
        for i, r in enumerate(self.attempts):
            sha = r[_A["response_sha256"]]
            if not sha:
                continue
            iv = self.by_id[r[_A["interval_id"]]]
            rel = self.layout.raw_body_rel(iv.symbol, iv.cluster_key, int(r[_A["page_index"]]), int(r[_A["attempt_index"]]))
            _need(rel not in expected, f"{rel} logged twice")
            expected.add(rel)
            p = self.layout.raw_dir / rel
            _need(p.is_file() and not p.is_symlink(), f"{rel} missing")
            data = p.read_bytes()
            _need(sha256_bytes(data) == sha and str(len(data)) == r[_A["response_bytes"]], f"{rel} differs from its logged identity")
            self.bodies[i] = data
            art.append({"path": f"{C.RAW_DIR}/{rel}", "sha256": sha, "bytes": len(data)})
        self.raw_art = sorted(art, key=lambda b: b["path"])
        files, dirs, odd = _listing(self.layout.raw_dir)
        allowed = expected | {C.ATTEMPT_LOG, C.INTERVAL_RECORD, C.ATTEMPT_SUPERVISION, C.RESPONSE_EVIDENCE}
        _need(not odd, "the raw namespace contains a symlink or special file")
        _need(files == allowed, f"raw namespace differs from the logged bodies: "
              f"{len(files - allowed)} unexpected, {len(allowed - files)} missing")
        _need(dirs == _parents(expected), "the raw namespace contains unexpected directories")

    def check_raw_responses(self) -> None:
        self.tokens: Dict[str, Dict[int, Optional[str]]] = {}
        self.bar_counts: Dict[str, int] = {}
        for i, r in enumerate(self.attempts):            # stored bodies of non-accepted rows
            if i in self.bodies and r[_A["attempt_outcome"]] == C.ATTEMPT_RETRYABLE and r[_A["retry_reason"]] == "invalid_json":
                try:
                    decode_json(self.bodies[i])
                    raise _Bad(f"row {i + 1}: invalid_json but the stored body is valid JSON")
                except InvalidJson:
                    pass
        for iid, pages in self.groups.items():
            iv = self.by_id[iid]
            planned = set(iv.planned_bar_starts_ns())
            seen: Set[int] = set()
            last: Optional[int] = None
            n = 0
            self.tokens[iid] = {}
            for p in sorted(pages):
                i = pages[p][-1]
                r = self.attempts[i]
                if r[_A["attempt_outcome"]] != C.ATTEMPT_ACCEPTED:
                    continue
                try:
                    bars, token = parse_body(self.bodies[i], iv.symbol)
                except (InvalidJson, SchemaViolation) as e:
                    raise _Bad(f"{iid}: accepted page {p} does not parse ({getattr(e, 'code', 'invalid_json')})")
                for b in bars:
                    _need(b.t_ns in planned, f"{iid}: page {p} bar outside the 70 planned bar starts")
                    _need(b.t_ns not in seen, f"{iid}: duplicate bar timestamp")
                    _need(last is None or b.t_ns > last, f"{iid}: bars out of ascending page order")
                    seen.add(b.t_ns)
                    last = b.t_ns
                n += len(bars)
                self.tokens[iid][p] = token
            self.bar_counts[iid] = n

    def check_chains(self) -> None:
        for iid, pages in self.groups.items():
            iv, rec = self.by_id[iid], self.rec_by_id[iid]
            prev: Optional[str] = None
            seen: Set[str] = set()
            for p in sorted(pages):
                for i in pages[p]:
                    _need(self.attempts[i][_A["request_params"]] == canonical_query(iv, prev),
                          f"{iid}: page {p} does not carry the previous page's token")
                r = self.attempts[pages[p][-1]]
                if r[_A["attempt_outcome"]] != C.ATTEMPT_ACCEPTED:
                    continue
                token = self.tokens[iid][p]
                _need(r[_A["next_token_present"]] == ("true" if token is not None else "false"),
                      f"{iid}: page {p} token flag differs from the raw page")
                _need(r[_A["next_token_sha256"]] == (sha256_bytes(token.encode("utf-8")) if token is not None else ""),
                      f"{iid}: page {p} token digest differs from the raw page")
                if token is not None:
                    _need(token not in seen and token != prev, f"{iid}: repeated page token")
                    seen.add(token)
                    _need(p < len(pages) or rec[_I["final_status"]] != C.COMPLETE, f"{iid}: terminal page token is not null")
                else:
                    _need(p == len(pages), f"{iid}: pages after a null token")
                prev = token
            if rec[_I["final_status"]] == C.COMPLETE:
                _need(self.tokens[iid].get(len(pages), "missing") is None, f"{iid}: chain did not terminate with a null token")

    def check_resolved(self) -> None:
        for r in self.records:
            _need(r[_I["final_status"]] == C.COMPLETE, f"{r[_I['interval_id']]}: FAILED ({r[_I['failure_reason']]})")
        for iid, pages in self.groups.items():
            for p, idx in pages.items():
                _need(self.attempts[idx[-1]][_A["attempt_outcome"]] == C.ATTEMPT_ACCEPTED, f"{iid}: page {p} unresolved")

    def check_no_abort(self, run_record: Mapping) -> None:
        _need(run_record.get("abort") is None, f"acquisition aborted: {run_record.get('abort')}")
        _need(not any(r[_A["attempt_outcome"]] == C.ATTEMPT_ABORTED for r in self.attempts), "an aborted attempt")
        _need(not any(r[_I["failure_reason"]] == C.REASON_ABORTED for r in self.records), "an interval FAILED (aborted)")

    # --- normalization -------------------------------------------------------------------------------------------
    def check_normalized(self) -> None:
        files, projection = derive_outputs(self.layout, self.by_id, self.attempts, self.records)
        self.derived_projection = projection
        for s in C.SYMBOLS:
            p = self.layout.normalized(s)
            _need(p.is_file() and not p.is_symlink() and p.read_bytes() == files[s][0],
                  f"{self.layout.rel(p)} does not re-derive from the raw pages")
        self.norm_rows = {s: files[s][1] for s in C.SYMBOLS}
        for rec in self.records:
            if rec[_I["final_status"]] == C.COMPLETE:
                _need(_int(rec[_I["n_bars"]]) == self.bar_counts.get(rec[_I["interval_id"]]),
                      f"{rec[_I['interval_id']]}: n_bars differs from the raw bars")

    def check_projection(self) -> None:
        p = self.layout.projection
        _need(p.is_file() and not p.is_symlink(), "inventory projection missing")
        _need(p.read_bytes() == self.derived_projection, "inventory projection does not re-derive from the snapshot")

    def check_interim(self) -> None:
        files, dirs, odd = _listing(self.layout.interim_dir)
        allowed = {C.NORMALIZED_FILE.format(symbol=s) for s in C.SYMBOLS} | {C.INVENTORY_PROJECTION}
        if self.finalized:
            allowed |= {C.MANIFEST}
            if self.layout.binding.exists():
                allowed |= {C.BINDING_RECORD}
        _need(not odd and not dirs, "the interim namespace contains a directory, symlink or special file")
        _need(files == allowed, f"interim namespace differs from the allowed files: "
              f"unexpected {sorted(files - allowed)[:3]}, missing {sorted(allowed - files)[:3]}")

    # --- rate and retry evidence -------------------------------------------------------------------------------------
    def check_rate(self) -> None:
        """Recompute every pacing decision from the persisted evidence. Nothing derived is trusted: the reset
        deadline and R are rebuilt from response_evidence.csv; reset_set_us must equal the rebuilt value."""
        L = C.LIMITS
        max_wait = L["max_wait_s"] * US
        starts: List[int] = []
        prev_released: Optional[int] = None
        active: Optional[int] = None                           # provider reset deadline rebuilt from headers
        page: Dict[Tuple[str, str], Dict[str, int]] = {}        # per page: R of the last started failure, mark
        window = L["rolling_window_s"] * US
        for i, (a, s) in enumerate(zip(self.attempts, self.sup)):
            where = f"row {i + 1}"
            at = int(s[_S["mono_at_us"]])
            k = int(a[_A["attempt_index"]])
            st = page.setdefault((a[_A["interval_id"]], a[_A["page_index"]]), {"r_us": 0, "mark": -1})
            need = None
            if k >= 2:
                _need(st["mark"] >= 0, f"{where}: retry without a preceding operation")
                need = max(L["backoff_base_s"] * L["backoff_factor"] ** (k - 2) * US, st["r_us"])
            recorded = _int(s[_S["reset_not_before_us"]])
            if s[_S["dispatch"]] == C.DISPATCH_NOT_STARTED:
                if active is not None and at >= active:
                    active = None                              # expired by elapsed time only
                _need(recorded is None if active is None else (recorded is not None and abs(recorded - active) <= TOL_US),
                      f"{where}: reset deadline cleared or altered before it expired")
                if s[_S["skip_reason"]] == C.SKIP_RETRY_BACKOFF:
                    _need(need is not None and need > max_wait - TOL_US,
                          f"{where}: retry_backoff_wait although the required backoff is not above 60 s")
                    _need(abs(int(s[_S["required_wait_ms"]]) * 1000 - need) <= 1000 + TOL_US,
                          f"{where}: required wait differs from the recomputed backoff")
                else:
                    _need(need is None or need <= max_wait + TOL_US,
                          f"{where}: provider_reset_wait recorded where the backoff rule applies")
                    _need(active is not None and active - at > max_wait - TOL_US,
                          f"{where}: provider_reset_wait while the reset was not more than 60 s away")
                st["mark"] = at
                continue
            end, released = int(s[_S["mono_end_us"]]), int(s[_S["mono_released_us"]])
            if need is not None:
                _need(need <= max_wait + TOL_US, f"{where}: an HTTP retry started although its required wait exceeds 60 s")
                _need(at >= st["mark"] + need - TOL_US, f"{where}: retry started before its required backoff "
                      f"({need / US:.3f} s from the header evidence)")
            if active is not None:
                _need(at >= active - TOL_US, f"{where}: an HTTP attempt started before the provider reset deadline")
                _need(recorded is None or abs(recorded - active) <= TOL_US, f"{where}: reset deadline altered")
            else:
                _need(recorded is None, f"{where}: unknown reset deadline")
            if starts:
                _need(at - starts[-1] >= L["min_start_spacing_ms"] * 1000 - TOL_US, f"{where}: start spacing below 1,000 ms")
                _need(at >= prev_released - TOL_US, f"{where}: overlapping HTTP attempts")
            j = 0
            while j < len(starts) and starts[j] + window <= at + TOL_US:
                j += 1
            _need(len(starts) - j + 1 <= L["max_starts_in_rolling_window"], f"{where}: more than 60 starts in 60 s")
            expected_set = self._reset_from_evidence(i)
            rs = _int(s[_S["reset_set_us"]])
            _need((rs is None) == (expected_set is None) and (rs is None or abs(rs - expected_set) <= TOL_US),
                  f"{where}: reset_set_us differs from the response header evidence")
            active = expected_set                              # from the evidence, never from the stored value
            outcome = a[_A["attempt_outcome"]]
            st["r_us"] = self._r_us(i) if (i in self.ev_by_row and outcome == C.ATTEMPT_RETRYABLE) else 0
            st["mark"] = end
            starts.append(at)
            prev_released = released
        self.started_starts = starts

    # --- derived run summary -----------------------------------------------------------------------------------------
    def derived(self) -> Dict[str, object]:
        disp = [s[_S["dispatch"]] for s in self.sup] if len(self.sup) == len(self.attempts) else []
        skips = {r: 0 for r in C.SKIP_REASONS}
        for s in self.sup:
            if s[_S["dispatch"]] == C.DISPATCH_NOT_STARTED and s[_S["skip_reason"]] in skips:
                skips[s[_S["skip_reason"]]] += 1
        attempted = {r[_A["interval_id"]] for r in self.attempts}
        started = [(int(s[_S["mono_at_us"]]), int(s[_S["mono_end_us"]]), int(s[_S["mono_released_us"]])) for s in self.sup
                   if s[_S["dispatch"]] == C.DISPATCH_STARTED and all(_INT.match(s[_S[k]] or "x") for k in
                                                                     ("mono_at_us", "mono_end_us", "mono_released_us"))]
        gaps = [b[0] - a[0] for a, b in zip(started, started[1:])]
        max_win, j = 0, 0
        window = C.LIMITS["rolling_window_s"] * US
        for i in range(len(started)):
            while started[j][0] + window <= started[i][0]:
                j += 1
            max_win = max(max_win, i - j + 1)
        reasons: Dict[str, int] = {}
        for r in self.records:
            if r[_I["final_status"]] != C.COMPLETE:
                reasons[r[_I["failure_reason"]]] = reasons.get(r[_I["failure_reason"]], 0) + 1
        return {
            "intervals": {"planned": len(self.plan),
                          "complete": sum(r[_I["final_status"]] == C.COMPLETE for r in self.records),
                          "failed": sum(r[_I["final_status"]] != C.COMPLETE for r in self.records),
                          "failure_reasons": reasons,
                          "classification": [[r[_I["interval_id"]], r[_I["final_status"]], r[_I["failure_reason"]] or None]
                                             for r in self.records]},
            "budget_exhausted": any(r[_I["failure_reason"]] == C.REASON_BUDGET_EXHAUSTED for r in self.records),
            "operations": {"budget_reservations": len(self.attempts),
                           "http_attempts_started": sum(d == C.DISPATCH_STARTED for d in disp),
                           "reservations_without_network_attempt": sum(d == C.DISPATCH_NOT_STARTED for d in disp),
                           "skip_reasons": skips,
                           "intervals_not_attempted": sum(iv.interval_id not in attempted for iv in self.plan)},
            "rate_compliance": {"attempt_starts": len(started),
                                "min_start_spacing_us": min(gaps) if gaps else None,
                                "max_starts_in_rolling_window": max_win,
                                "max_attempt_duration_us": max((e - s for s, e, _ in started), default=None),
                                "max_worker_cleanup_us": max((r - e for _, e, r in started), default=None),
                                "overlapping_attempts": sum(b[0] < a[2] for a, b in zip(started, started[1:]))},
        }

    def check_run_record(self, run_record: Mapping, outcome_record: Optional[Mapping]) -> None:
        abort = run_record.get("abort")
        aborted = [r for r in self.records if r[_I["failure_reason"]] == C.REASON_ABORTED]
        if abort is None:
            _need(not aborted, "intervals FAILED (aborted) without a recorded abort cause")
        else:
            _need(type(abort) is dict and set(abort) == {"code", "interval_id"} and type(abort["code"]) is str,
                  "abort record malformed")
            _need(bool(aborted) and aborted[0][_I["interval_id"]] == abort["interval_id"],
                  "abort record does not name the first aborted interval")
            rows = self.groups.get(abort["interval_id"], {}) if hasattr(self, "groups") else {}
            if rows:
                last = self.attempts[rows[len(rows)][-1]]
                if last[_A["attempt_outcome"]] == C.ATTEMPT_ABORTED:
                    _need(last[_A["retry_reason"]] == abort["code"], "abort cause differs from the aborted attempt")
        t0, t1 = wall_epoch(run_record.get("started_utc") or ""), wall_epoch(run_record.get("ended_utc") or "")
        _need(t0 <= t1, "run ended before it started")
        walls = [wall_epoch(r[_A["request_started_utc"]]) for r in self.attempts if r[_A["request_started_utc"]]]
        if walls:
            _need(t0 - WALL_TOLERANCE_S <= walls[0] and walls[-1] <= t1 + WALL_TOLERANCE_S,
                  "attempt times lie outside the run's wall-clock bounds")
            monos = [int(s[_S["mono_at_us"]]) for s in self.sup if s[_S["dispatch"]] == C.DISPATCH_STARTED]
            if len(monos) == len(walls):
                for w, m in zip(walls, monos):
                    _need(abs((w - walls[0]) - (m - monos[0]) / US) <= WALL_TOLERANCE_S,
                          "request_started_utc differs from the monotonic attempt timings")
        if outcome_record is not None:
            d = self.derived()
            _need(outcome_record.get("attempts_used") == len(self.attempts), "attempt count differs from the run")
            _need(outcome_record.get("operations") == d["operations"], "operation counters differ from the logs")
            _need(outcome_record.get("budget_exhausted") == d["budget_exhausted"], "budget flag differs from the records")


def evaluate(layout: Layout, universe: Universe, expected_stage_a: Mapping, recorded_stage_a: Mapping,
             run_record: Mapping, mode: str, finalized: bool, outcome_record: Optional[Mapping] = None) -> Evaluation:
    """Every Stage-B check, from the files on disk. `run_record` supplies only the facts that no file can
    carry (started_utc, ended_utc, abort cause); `outcome_record` (finalize only) is the engine's in-process
    record, which must agree with the logs. `finalized`: the manifest has been written (re-verification)."""
    ev = _Evaluator(layout, universe, mode, finalized)
    ev.checks["stage_a_identities"] = dict(recorded_stage_a) == dict(expected_stage_a)
    if not ev.checks["stage_a_identities"]:
        ev.why["stage_a_identities"] = "recorded Stage-A identities differ from the expected ones"
    art: Dict[str, object] = {}
    if ev.load():
        ev.result("interval_record_matches_plan", ev.check_plan)
        plan_ok = ev.checks["interval_record_matches_plan"]
        if plan_ok:
            n_complete = sum(r[_I["final_status"]] == C.COMPLETE for r in ev.records)
            ev.checks["all_intervals_complete"] = n_complete == len(ev.plan) == C.EXPECTED_UNIVERSE["intervals"]
            if not ev.checks["all_intervals_complete"]:
                ev.why["all_intervals_complete"] = f"{n_complete}/{len(ev.plan)} COMPLETE"
            ev.result("attempt_log_consistent", ev.check_attempt_log)
        else:
            for k in ("all_intervals_complete", "attempt_log_consistent"):
                ev.why[k] = "interval record differs from the plan"
        log_ok = plan_ok and ev.checks["attempt_log_consistent"]
        ev.result("supervision_consistent", ev.check_supervision)
        if log_ok and ev.checks["supervision_consistent"]:
            ev.result("response_evidence", ev.check_response_evidence)
        else:
            ev.why["response_evidence"] = "attempt log or supervision journal inconsistent"
        ev.result("raw_identities", ev.check_raw_identities)
        raw_ok = log_ok and ev.checks["raw_identities"]
        for name, fn in (("raw_responses_valid", ev.check_raw_responses), ("pagination_chains_terminated", ev.check_chains),
                         ("no_unresolved_failures", ev.check_resolved)):
            if raw_ok and (name != "pagination_chains_terminated" or ev.checks["raw_responses_valid"]):
                ev.result(name, fn)
            else:
                ev.why[name] = "attempt log or raw store inconsistent"
        ev.result("no_abort", lambda: ev.check_no_abort(run_record))
        if raw_ok and ev.checks["raw_responses_valid"]:
            ev.result("raw_to_normalized", ev.check_normalized)
        else:
            ev.why["raw_to_normalized"] = "raw pages unverified"
        if ev.checks["raw_to_normalized"]:
            ev.result("inventory_projection", ev.check_projection)
        else:
            ev.why["inventory_projection"] = "normalized files unverified"
        ev.result("interim_inventory", ev.check_interim)
        if log_ok and ev.checks["supervision_consistent"] and ev.checks["response_evidence"]:
            ev.result("rate_compliance", ev.check_rate)
        else:
            ev.why["rate_compliance"] = "attempt log, supervision journal or response evidence inconsistent"
        ev.result("run_record_consistent", lambda: ev.check_run_record(run_record, outcome_record))
        art = {"attempt_log": _file_meta(layout, layout.attempt_log),
               "attempt_supervision": _file_meta(layout, layout.supervision),
               "response_evidence": _file_meta(layout, layout.response_evidence),
               "interval_record": _file_meta(layout, layout.interval_record),
               "raw_bodies": getattr(ev, "raw_art", []),
               "normalized": [dict(_file_meta(layout, layout.normalized(s)), symbol=s,
                                   rows=getattr(ev, "norm_rows", {}).get(s)) for s in C.SYMBOLS],
               "inventory_projection": _file_meta(layout, layout.projection)}
        derived = ev.derived()
    else:
        derived = {"intervals": None, "budget_exhausted": None, "operations": None, "rate_compliance": None}
    for k in CHECKS:
        if not ev.checks[k]:
            ev.why.setdefault(k, "not verified")
    return Evaluation(dict(ev.checks), dict(ev.why), art, derived)
