"""The frozen pilot specification: sample, request intervals, minute identifiers, rules, protocol.

The sample manifest is the canonical D2 CSV (identity `SAMPLE_MANIFEST_SHA256`, reported in M4-I2-D2).
Everything else is DERIVED from it by fixed, data-independent rules, and must equal the persisted bytes:

  * missing minutes = the sample's missing offsets (110);
  * controls (stored-bar minutes): for an incomplete window, every in-window offset adjacent (+-1) to a
    missing offset that is not itself missing; for a complete (group D) window, the fixed offsets
    WINDOW_CONTROL_OFFSETS (129 in total);
  * request intervals = maximal runs of consecutive offsets in (missing U controls), per window (60),
    queried as [HH:MM:00Z, HH:MM:59.999999999Z] of the run's first/last minute (both inclusive, as the
    trades endpoint documents `start` and `end`).
Selection used timestamp coverage only (D1); no predictive outcome or feasibility information enters.
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

from . import contract as C
from .errors import PilotStop
from .rules import rules_document
from .serialize import csv_bytes, json_bytes, sha256_bytes

NS_PER_MIN = 60_000_000_000
UTC = dt.timezone.utc
SAMPLE_HEADER = ("stratum", "cluster_id", "symbol", "group", "missing_offsets")
INTERVAL_HEADER = ("interval_id", "stratum", "cluster_id", "symbol", "first_offset", "last_offset",
                   "start_utc", "end_utc", "n_minutes", "n_missing", "n_control")
MINUTE_HEADER = ("minute_id", "interval_id", "stratum", "cluster_id", "symbol", "group", "offset", "minute_utc",
                 "role", "stored_bar_present")
ROLE_MISSING, ROLE_NEIGHBOR, ROLE_WINDOW = "missing", "control_neighbor", "control_window"
# D3-R1: the missing minutes whose outer neighbouring minute lies outside every frozen request interval.
D3_R1_OUTER_EDGE_MINUTES = ("2017-05-05T12:30:00Z|SPY|-31", "2017-12-08T13:30:00Z|SPY|-31", "2017-10-13T12:30:00Z|SPY|-31",
                            "2017-08-11T12:30:00Z|SPY|-31", "2016-09-02T12:30:00Z|QQQ|-31",
                            "2017-05-12T12:30:00Z|QQQ|+34", "2017-10-13T12:30:00Z|QQQ|+34",
                            "2018-10-05T12:30:00Z|SPY|-31")
_CLUSTER_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:00Z$")


@dataclass(frozen=True)
class SampleWindow:
    stratum: str
    cluster_id: str
    symbol: str
    group: str
    missing: Tuple[int, ...]

    @property
    def release_ns(self) -> int:
        return utc_ns(self.cluster_id)


@dataclass(frozen=True)
class Interval:
    interval_id: str
    window: SampleWindow
    first_offset: int
    last_offset: int

    @property
    def start_ns(self) -> int:
        return self.window.release_ns + self.first_offset * NS_PER_MIN

    @property
    def end_ns(self) -> int:                    # inclusive (last nanosecond of the last minute)
        return self.window.release_ns + (self.last_offset + 1) * NS_PER_MIN - 1

    @property
    def start_text(self) -> str:
        return minute_text(self.start_ns)

    @property
    def end_text(self) -> str:
        return minute_text(self.end_ns - (NS_PER_MIN - 1))[:-3] + "59.999999999Z"


@dataclass(frozen=True)
class Minute:
    minute_id: str
    interval_id: str
    window: SampleWindow
    offset: int
    role: str

    @property
    def start_ns(self) -> int:
        return self.window.release_ns + self.offset * NS_PER_MIN

    @property
    def is_control(self) -> bool:
        return self.role != ROLE_MISSING


@dataclass(frozen=True)
class Spec:
    windows: Tuple[SampleWindow, ...]
    intervals: Tuple[Interval, ...]
    minutes: Tuple[Minute, ...]
    identities: Dict[str, str]


def utc_ns(text: str) -> int:
    t = dt.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    return int(t.timestamp()) * 1_000_000_000


def minute_text(ns: int) -> str:
    if ns % NS_PER_MIN:
        raise ValueError("not minute-aligned")
    return dt.datetime.fromtimestamp(ns // 1_000_000_000, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_sample(data: bytes) -> Tuple[SampleWindow, ...]:
    try:
        lines = data.decode("utf-8").split("\n")
    except UnicodeDecodeError:
        raise PilotStop("spec_sample_invalid", "not UTF-8") from None
    if not data.endswith(b"\n") or lines[-1] != "" or tuple(lines[0].split(",")) != SAMPLE_HEADER:
        raise PilotStop("spec_sample_invalid", "header or line endings differ")
    out: List[SampleWindow] = []
    for line in lines[1:-1]:
        f = line.split(",")
        if len(f) != 5 or f[0] not in C.STRATA or f[2] not in C.SYMBOLS or f[3] not in ("CPI", "NFP") \
                or not _CLUSTER_RE.match(f[1]):
            raise PilotStop("spec_sample_invalid", "malformed sample row")
        try:
            miss = tuple(int(x) for x in f[4].split(";")) if f[4] else ()
        except ValueError:
            raise PilotStop("spec_sample_invalid", "malformed missing offsets") from None
        if list(miss) != sorted(set(miss)) or any(not C.WINDOW_FIRST <= o <= C.WINDOW_LAST for o in miss) \
                or (f[0] == "D") != (not miss):
            raise PilotStop("spec_sample_invalid", "missing offsets out of order, out of window or wrong stratum")
        out.append(SampleWindow(f[0], f[1], f[2], f[3], miss))
    if len(out) != C.EXPECTED_COUNTS["windows"] or len({(w.cluster_id, w.symbol) for w in out}) != len(out) \
            or any(sum(w.stratum == s for w in out) != 4 for s in C.STRATA):
        raise PilotStop("spec_sample_invalid", "the sample must hold 16 distinct windows, four per stratum")
    return tuple(out)


def derive(windows: Sequence[SampleWindow]) -> Tuple[Tuple[Interval, ...], Tuple[Minute, ...]]:
    intervals: List[Interval] = []
    minutes: List[Minute] = []
    for w in windows:
        miss = set(w.missing)
        if miss:
            ctrl = {o + d for o in miss for d in (-1, 1)
                    if C.WINDOW_FIRST <= o + d <= C.WINDOW_LAST and o + d not in miss}
            role_of = {**{o: ROLE_NEIGHBOR for o in ctrl}, **{o: ROLE_MISSING for o in miss}}
        else:
            role_of = {o: ROLE_WINDOW for o in C.WINDOW_CONTROL_OFFSETS}
        offs = sorted(role_of)
        runs: List[Tuple[int, int]] = []
        for o in offs:
            if runs and o == runs[-1][1] + 1:
                runs[-1] = (runs[-1][0], o)
            else:
                runs.append((o, o))
        for a, b in runs:
            iv = Interval(f"I{len(intervals) + 1:02d}", w, a, b)
            intervals.append(iv)
            for o in range(a, b + 1):
                minutes.append(Minute(f"{w.cluster_id}|{w.symbol}|{o:+d}", iv.interval_id, w, o, role_of[o]))
    return tuple(intervals), tuple(minutes)


def intervals_bytes(intervals: Sequence[Interval], minutes: Sequence[Minute]) -> bytes:
    rows = []
    for iv in intervals:
        mm = [m for m in minutes if m.interval_id == iv.interval_id]
        rows.append((iv.interval_id, iv.window.stratum, iv.window.cluster_id, iv.window.symbol, iv.first_offset,
                     iv.last_offset, iv.start_text, iv.end_text, len(mm), sum(not m.is_control for m in mm),
                     sum(m.is_control for m in mm)))
    return csv_bytes(INTERVAL_HEADER, rows)


def minutes_bytes(minutes: Sequence[Minute]) -> bytes:
    return csv_bytes(MINUTE_HEADER, [(m.minute_id, m.interval_id, m.window.stratum, m.window.cluster_id,
                                      m.window.symbol, m.window.group, m.offset, minute_text(m.start_ns), m.role,
                                      m.is_control) for m in minutes])


def protocol_document() -> dict:
    """Classification rules and preregistered decision criteria (pilot_protocol.json)."""
    return {
        "scope": C.PILOT_SCOPE, "label": C.LABEL, "endpoint": C.ENDPOINT, "feed": C.FEED,
        "symbols": list(C.SYMBOLS), "expected_tape": C.EXPECTED_TAPE, "request_limits": C.REQUEST_LIMITS,
        "strata": C.STRATUM_LABELS,
        "design": {"window_offsets": [C.WINDOW_FIRST, C.WINDOW_LAST],
                   "neighbor_controls": "in-window offsets adjacent (+-1) to a missing offset, not missing",
                   "window_control_offsets": list(C.WINDOW_CONTROL_OFFSETS),
                   "interval_rule": "maximal runs of consecutive offsets; start HH:MM:00Z and end HH:MM:59.999999999Z, "
                                    "both inclusive"},
        "minute_assignment": "a trade belongs to the minute floor(t / 60 s) of its returned timestamp `t`",
        "trade_categories": {
            "price_setting": "mapped, expected tape, update valid or corrected, combined minute rule price-setting",
            "boundary_sensitive": f"price-setting and within {C.BOUNDARY_NS} ns of either edge of its minute",
            "non_price_setting": "mapped, expected tape, update valid or corrected, not price-setting",
            "unmapped": "any condition (code, tape) pair absent from the minute rules, or no conditions",
            "invalidated": "mapped and price-setting but `u` is canceled or incorrect",
            "unknown_update": "`u` present with an undocumented value",
            "tape_mismatch": "tape differs from the symbol's listing tape",
        },
        "missing_minute_classification_order": [
            ["INCONCLUSIVE", "the interval holding the minute was not fetched completely (including a retrieval "
                             "rejected for trade-identity integrity; see retrieval_integrity)"],
            ["APPARENTLY_ELIGIBLE_NO_BAR", ">= 1 price-setting trade in the minute that is NOT boundary-sensitive "
                                           "(a source-level observation only; never by itself an ingestion failure)"],
            ["INCONCLUSIVE", "no robust price-setting trade, but the minute holds a boundary-sensitive, invalidated, "
                             "unmapped, unknown-update or tape-mismatch trade, or a fetched adjacent minute holds a "
                             f"price-setting trade within {C.BOUNDARY_NS} ns of this minute's edge, or the minute is "
                             "the first or last minute of its request interval (its outer neighbouring minute was not "
                             "requested, so a price-setting trade within that distance beyond the edge cannot be "
                             "ruled out; only a robust in-minute price-setting trade establishes a result for such "
                             "a minute)"],
            ["NON_PRICE_SETTING_TRADES_ONLY", ">= 1 trade returned, all mapped, valid and non-price-setting"],
            ["NO_REPORTED_TRADES", "the complete response holds no trade in the minute (Alpaca reported none; this is "
                                   "not proof that no trade occurred anywhere)"],
        ],
        "control_minute_classification_order": [
            ["CONTROL_INCONCLUSIVE", "the interval holding the minute was not fetched completely (including a "
                                     "retrieval rejected for trade-identity integrity)"],
            ["CONTROL_COMPATIBLE", ">= 1 price-setting trade in the minute (boundary-sensitive ones included)"],
            ["CONTROL_INCONCLUSIVE", "only invalidated, unmapped, unknown-update or tape-mismatch trades could set prices"],
            ["CONTROL_NON_PRICE_SETTING_ONLY", "trades returned, none can set prices"],
            ["CONTROL_NO_REPORTED_TRADES", "no trade returned for a minute that has a stored bar"],
        ],
        "amendments": [{
            "id": "D3-R1-outer-neighbor",
            "kind": "PRE-EXECUTION correction of the trade-eligibility pilot (before any real trade data is accessed); "
                    "NOT a change to the frozen M4 scientific methodology; the original M4 NO GO is unchanged",
            "approved_by": "handybald (project owner)",
            "approved_on": "2026-10-17",
            "original_protocol_sha256": "09bc21d87fd462ba11456fa349540e9d85dee61ef0ab66e04e75977721e800d8",
            "change": "missing minutes whose outer neighbouring minute was not requested (the 8 window-edge minutes at "
                      "offsets -31 / +34) are INCONCLUSIVE unless a robust in-minute price-setting trade exists",
            "affected_minutes": list(D3_R1_OUTER_EDGE_MINUTES),
            "rationale": [
                "a trade is placed in a minute by its returned timestamp, but bars use the SIP timestamp and the "
                "timestamp semantics of `t` are not documented; the declared edge-uncertainty model therefore lets a "
                f"price-setting trade within {C.BOUNDARY_NS} ns of a minute edge belong to the minute on either side",
                "for these 8 minutes the minute beyond the outer edge (07:58 ET before -31, 09:05 ET after +34) is "
                "outside every frozen request interval, so it was never observed",
                "NO_REPORTED_TRADES and NON_PRICE_SETTING_TRADES_ONLY both assert the ABSENCE of a price-setting trade "
                "that could belong to the minute; absence cannot be established when an edge-adjacent region is "
                "unobserved, so treating it as absent would turn missing evidence into evidence of no trade",
                "a price-setting trade inside the minute and at least the boundary distance from both edges is "
                "unambiguous in-minute evidence whatever the neighbour holds, so APPARENTLY_ELIGIBLE_NO_BAR is kept",
            ],
            "evidence_rule": "for an affected minute only APPARENTLY_ELIGIBLE_NO_BAR (a robust in-minute price-setting "
                             "trade) or INCONCLUSIVE (reason `outer_neighbor_unobserved`, together with any other "
                             "applicable reason) is possible; other minutes and all control minutes are unaffected",
            "unchanged": ["16 windows", "110 missing minutes", "129 control minutes", "60 request intervals",
                          "trade-condition mapping", "decision thresholds", "control gate", "endpoint, feed, symbols "
                          "and request limits", "output directory contract", "denominator 110"],
        }],
        "retrieval_integrity": {
            "status": "documentation of the conservative handling introduced with the D3 review corrections (no new "
                      "outcome, trade category, threshold or decision criterion)",
            "identity": "a trade's identity is (returned timestamp, trade id, exchange); the update flag `u` is not part "
                        "of it, so a correction status never makes two otherwise identical identities independent",
            "exact_duplicate": "two records with all retained fields equal -> the interval was not fetched completely "
                               "(`duplicate_trade_record`)",
            "documented_correction_pair": "exactly two records sharing (trade id, exchange), one u=incorrect and one "
                                          "u=corrected -> accepted; incorrect = invalidated, corrected = valid",
            "unresolved_conflict": "any other multiplicity (the same identity twice, or an update-flagged record "
                                   "sharing (trade id, exchange) with a record outside a documented pair) -> the "
                                   "interval was not fetched completely (`trade_identity_conflict`): every minute of the "
                                   "interval is INCONCLUSIVE / CONTROL_INCONCLUSIVE and the control gate cannot pass",
            "no_inference": "no correction history beyond the returned flags is inferred, and a conflicting record is "
                            "never used as price-setting evidence",
            "malformed_responses": "any response that is not exactly the documented shape and types stops the run "
                                   "(STOP-INTEGRITY); it is never read as a minute with zero trades",
        },
        "sensitivity": {"boundary_ns": C.SENSITIVITY_BOUNDARY_NS,
                        "use": "reported only; never changes a classification"},
        "control_gate": "every one of the 129 control minutes must be CONTROL_COMPATIBLE; otherwise the run status is "
                        "METHOD-CHECK-FAILED, results are published descriptively and no criterion is evaluated",
        "decision_criteria": {
            "population": "the 110 missing minutes (pilot sample; shares are NOT dataset prevalence)",
            "overall_inconclusive": {"rule": "n_INCONCLUSIVE / 110 > 1/5", "num": 1, "den": 5},
            "B_alternative_provider_precondition": {
                "rule": "n_APPARENTLY_ELIGIBLE_NO_BAR / 110 >= 1/5 and such minutes in >= 3 distinct windows; "
                        "final only if a separately authorized bar re-request does not recover them",
                "num": 1, "den": 5, "min_windows": 3},
            "A_ingestion_repair_precondition": {
                "rule": "any APPARENTLY_ELIGIBLE_NO_BAR minute requires a separately authorized bar re-request; "
                        "A is indicated only if that re-request now returns the stored-missing bar"},
            "C_protocol_revision_documentation": {
                "rule": "(n_NO_REPORTED_TRADES + n_NON_PRICE_SETTING_TRADES_ONLY) / 110 >= 4/5", "num": 4, "den": 5},
            "otherwise": "indeterminate: independent consolidated-tape (TAQ) check of the same minutes",
            "evaluation_order": ["control_gate", "overall_inconclusive", "criteria A/B/C (not mutually exclusive)"],
        },
        "interpretation": [
            "results are reported separately for strata A, B, C and D",
            "the pooled 110 minutes are a deliberately stratified pilot sample, not a random sample of the dataset",
            "meeting a preregistered criterion does NOT authorize a methodology revision, a data repair or any "
            "change to the original NO GO; every research decision remains separate",
        ],
        "data_minimization": {
            "persisted_trade_fields": ["t", "x", "c", "i", "z", "u"],
            "never_persisted_or_used": ["p", "s"],
            "raw_response_bodies": "never written or logged; only their SHA-256 and byte length are recorded",
        },
    }


def outer_edge_missing_minutes(intervals: Sequence[Interval], minutes: Sequence[Minute]) -> Tuple[str, ...]:
    """Missing minutes that are the first or last minute of their request interval (D3-R1)."""
    edge = {iv.interval_id: (iv.first_offset, iv.last_offset) for iv in intervals}
    return tuple(m.minute_id for m in minutes if not m.is_control and m.offset in edge[m.interval_id])


def spec_bytes(sample: bytes) -> Dict[str, bytes]:
    """Every persisted specification file, derived deterministically from the sample manifest bytes."""
    windows = parse_sample(sample)
    intervals, minutes = derive(windows)
    return {C.SAMPLE_MANIFEST: sample, C.REQUEST_INTERVALS: intervals_bytes(intervals, minutes),
            C.MINUTE_IDENTIFIERS: minutes_bytes(minutes), C.CONDITION_RULES: json_bytes(rules_document()),
            C.PILOT_PROTOCOL: json_bytes(protocol_document())}


def load_spec(repo_root, read=None) -> Spec:
    """Read the five persisted files, verify their frozen identities AND that they equal the bytes
    re-derived from the sample manifest and the code. Any difference is a STOP."""
    root = Path(repo_root)
    read = read or (lambda rel: (root / rel).read_bytes())
    data = {}
    for rel in C.SPEC_FILES:
        try:
            data[rel] = read(rel)
        except OSError:
            raise PilotStop("spec_missing", rel) from None
        if sha256_bytes(data[rel]) != C.SPEC_SHA256[rel]:
            raise PilotStop("spec_identity_mismatch", rel)
    derived = spec_bytes(data[C.SAMPLE_MANIFEST])
    for rel in C.SPEC_FILES:
        if derived[rel] != data[rel]:
            raise PilotStop("spec_derivation_mismatch", rel)
    windows = parse_sample(data[C.SAMPLE_MANIFEST])
    intervals, minutes = derive(windows)
    counts = {"windows": len(windows), "intervals": len(intervals),
              "missing_minutes": sum(not m.is_control for m in minutes),
              "control_minutes": sum(m.is_control for m in minutes), "minutes": len(minutes)}
    if counts != C.EXPECTED_COUNTS:
        raise PilotStop("spec_counts_mismatch", str(counts))
    if outer_edge_missing_minutes(intervals, minutes) != D3_R1_OUTER_EDGE_MINUTES:
        raise PilotStop("spec_amendment_mismatch", "D3-R1 affected minutes differ from the derived specification")
    return Spec(windows, intervals, minutes, {rel: sha256_bytes(b) for rel, b in data.items()})
