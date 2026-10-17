"""Minute classification, the control gate and the preregistered pilot decision criteria.

Inputs are projected trades only (timestamp, trade id, exchange, conditions, tape, update flag). A
missing stored bar is never called an ingestion failure here: APPARENTLY_ELIGIBLE_NO_BAR records a
source-level observation that requires separate follow-up. All arithmetic is integer; shares are exact
ratios. Results are reported per stratum; the pooled 110 minutes are a stratified pilot sample, not a
random sample of the dataset, and meeting a criterion authorizes nothing.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from . import contract as C
from .client import ProjectedTrade, resolve_identities
from .errors import IntervalIncomplete
from .rules import evaluate_trade
from .spec import NS_PER_MIN, Minute, Spec

PS, PS_INVALIDATED, NON_PS, UNMAPPED, UNKNOWN_UPDATE, TAPE_MISMATCH = (
    "price_setting", "invalidated", "non_price_setting", "unmapped", "unknown_update", "tape_mismatch")


@dataclass(frozen=True)
class TradeRow:
    interval_id: str
    minute_ns: int
    trade: ProjectedTrade
    category: str
    rule: str                       # combined minute rule, e.g. "GGG"; "" when unmapped
    mapped: bool
    corrected: bool
    edge_distance_ns: int
    boundary: bool                  # price-setting and within BOUNDARY_NS of a minute edge
    boundary_10s: bool              # sensitivity only


@dataclass(frozen=True)
class IntervalResult:
    complete: bool
    reason: Optional[str]
    trades: Tuple[ProjectedTrade, ...] = ()


@dataclass
class MinuteResult:
    minute: Minute
    complete: bool
    interval_reason: Optional[str]
    counts: Dict[str, int]
    outer_edge_unobserved: bool
    outcome: str
    reasons: Tuple[str, ...]


def categorize(symbol: str, interval_id: str, t: ProjectedTrade) -> TradeRow:
    ev = evaluate_trade(symbol, t.z, t.c, t.u)
    if not ev.tape_ok:
        cat = TAPE_MISMATCH
    elif ev.update == "unknown":
        cat = UNKNOWN_UPDATE
    elif not ev.mapped:
        cat = UNMAPPED
    elif ev.price_setting:
        cat = PS_INVALIDATED if ev.update == "invalidated" else PS
    else:
        cat = NON_PS
    minute_ns = t.t_ns - t.t_ns % NS_PER_MIN
    edge = min(t.t_ns - minute_ns, minute_ns + NS_PER_MIN - t.t_ns)
    return TradeRow(interval_id, minute_ns, t, cat, ev.rule_text, ev.mapped, ev.update == "corrected", edge,
                    cat == PS and edge < C.BOUNDARY_NS, cat == PS and edge < C.SENSITIVITY_BOUNDARY_NS)


def _counts(rows: Sequence[TradeRow]) -> Dict[str, int]:
    return {"n_trades": len(rows),
            "n_price_setting": sum(r.category == PS for r in rows),
            "n_price_setting_boundary": sum(r.boundary for r in rows),
            "n_price_setting_boundary_10s": sum(r.boundary_10s for r in rows),
            "n_non_price_setting": sum(r.category == NON_PS for r in rows),
            "n_unmapped": sum(r.category == UNMAPPED for r in rows),
            "n_invalidated": sum(r.category == PS_INVALIDATED for r in rows),
            "n_unknown_update": sum(r.category == UNKNOWN_UPDATE for r in rows),
            "n_tape_mismatch": sum(r.category == TAPE_MISMATCH for r in rows),
            "n_corrected": sum(r.corrected for r in rows)}


COUNT_FIELDS = tuple(_counts([]).keys()) + ("n_adjacent_boundary_price_setting",)


def classify_missing(complete: bool, reason: Optional[str], k: Dict[str, int],
                     outer_neighbor_unobserved: bool = False) -> Tuple[str, Tuple[str, ...]]:
    """`outer_neighbor_unobserved`: the minute is the first or last minute of its request interval, so
    the neighbouring minute beyond that edge was never requested. Under the declared edge-uncertainty
    model (BOUNDARY_NS), a price-setting trade just beyond that edge could belong to this minute, so
    absence of in-minute price-setting evidence cannot be established: only a robust in-minute
    price-setting trade (APPARENTLY_ELIGIBLE_NO_BAR) is independent of the unobserved neighbour; every
    other result for such a minute is INCONCLUSIVE (`outer_neighbor_unobserved`)."""
    if not complete:
        return C.INCONCLUSIVE, (f"request_incomplete:{reason}",)
    if k["n_price_setting"] - k["n_price_setting_boundary"] >= 1:
        return C.APPARENTLY_ELIGIBLE_NO_BAR, ()
    why = [name for name, key in (("boundary_sensitive_price_setting", "n_price_setting_boundary"),
                                  ("invalidated_price_setting", "n_invalidated"),
                                  ("unmapped_conditions", "n_unmapped"), ("unknown_update", "n_unknown_update"),
                                  ("tape_mismatch", "n_tape_mismatch"),
                                  ("adjacent_boundary_price_setting", "n_adjacent_boundary_price_setting"))
           if k[key]]
    if outer_neighbor_unobserved:
        why.append("outer_neighbor_unobserved")
    if why:
        return C.INCONCLUSIVE, tuple(why)
    if k["n_trades"]:
        return C.NON_PRICE_SETTING_TRADES_ONLY, ()
    return C.NO_REPORTED_TRADES, ()


def classify_control(complete: bool, reason: Optional[str], k: Dict[str, int]) -> Tuple[str, Tuple[str, ...]]:
    if not complete:
        return C.CONTROL_INCONCLUSIVE, (f"request_incomplete:{reason}",)
    if k["n_price_setting"]:
        return C.CONTROL_COMPATIBLE, ()
    why = [name for name, key in (("invalidated_price_setting", "n_invalidated"), ("unmapped_conditions", "n_unmapped"),
                                  ("unknown_update", "n_unknown_update"), ("tape_mismatch", "n_tape_mismatch")) if k[key]]
    if why:
        return C.CONTROL_INCONCLUSIVE, tuple(why)
    if k["n_trades"]:
        return C.CONTROL_NON_PRICE_SETTING_ONLY, ()
    return C.CONTROL_NO_REPORTED_TRADES, ()


def classify(spec: Spec, results: Dict[str, IntervalResult]) -> Tuple[List[TradeRow], List[MinuteResult]]:
    if set(results) != {iv.interval_id for iv in spec.intervals}:
        raise ValueError("every frozen interval needs a result")
    trade_rows: List[TradeRow] = []
    by_minute: Dict[Tuple[str, int], List[TradeRow]] = {}
    results = dict(results)
    for iv in spec.intervals:
        res = results[iv.interval_id]
        if res.complete:                 # defense in depth: the client already refuses these retrievals
            try:
                resolve_identities(res.trades)
            except IntervalIncomplete as exc:
                res = results[iv.interval_id] = IntervalResult(False, exc.reason)
        rows = sorted((categorize(iv.window.symbol, iv.interval_id, t) for t in res.trades),
                      key=lambda r: (r.trade.t_ns, r.trade.i, r.trade.x, r.trade.c, r.trade.z, r.trade.u or ""))
        trade_rows += rows
        for r in rows:
            by_minute.setdefault((iv.interval_id, r.minute_ns), []).append(r)
    first_last = {iv.interval_id: (iv.first_offset, iv.last_offset) for iv in spec.intervals}
    out: List[MinuteResult] = []
    for m in spec.minutes:
        res = results[m.interval_id]
        rows = by_minute.get((m.interval_id, m.start_ns), [])
        k = _counts(rows)
        adjacent = 0
        for d, edge in ((-1, m.start_ns), (1, m.start_ns + NS_PER_MIN)):
            for r in by_minute.get((m.interval_id, m.start_ns + d * NS_PER_MIN), []):
                if r.category == PS and abs(r.trade.t_ns - edge) < C.BOUNDARY_NS:
                    adjacent += 1
        k["n_adjacent_boundary_price_setting"] = adjacent
        a, b = first_last[m.interval_id]
        outer = m.offset in (a, b)
        if m.is_control:
            outcome, why = classify_control(res.complete, res.reason, k)
        else:
            outcome, why = classify_missing(res.complete, res.reason, k, outer)
        out.append(MinuteResult(m, res.complete, res.reason, k, outer, outcome, why))
    return trade_rows, out


# --- gate and preregistered criteria ---------------------------------------------------------------------------
def control_gate(minutes: Sequence[MinuteResult]) -> dict:
    ctrl = [m for m in minutes if m.minute.is_control]
    failing = [m.minute.minute_id for m in ctrl if m.outcome != C.CONTROL_COMPATIBLE]
    return {"rule": "every control minute is CONTROL_COMPATIBLE", "n_controls": len(ctrl),
            "n_compatible": len(ctrl) - len(failing), "passed": not failing and len(ctrl) == C.EXPECTED_COUNTS["control_minutes"],
            "failing_minutes": failing}


def outcome_counts(minutes: Sequence[MinuteResult], control: bool) -> Dict[str, int]:
    names = C.CONTROL_OUTCOMES if control else C.MISSING_OUTCOMES
    c = Counter(m.outcome for m in minutes if m.minute.is_control == control)
    return {n: c.get(n, 0) for n in names}


def evaluate_criteria(minutes: Sequence[MinuteResult], gate_passed: bool) -> dict:
    """The D2 thresholds, unchanged, as PREREGISTERED PILOT CRITERIA. Integer arithmetic only."""
    miss = [m for m in minutes if not m.minute.is_control]
    n = len(miss)
    k = outcome_counts(minutes, control=False)
    elig_windows = sorted({(m.minute.window.cluster_id, m.minute.window.symbol) for m in miss
                           if m.outcome == C.APPARENTLY_ELIGIBLE_NO_BAR})
    base = {"population": f"{n} missing minutes (pilot sample shares; not dataset prevalence)",
            "counts": k, "disclaimer": "meeting a preregistered pilot criterion does NOT authorize a methodology "
                                       "revision, a data repair or any change to the original NO GO"}
    if not gate_passed:
        return dict(base, evaluated=False, reason="control gate not passed")
    inconclusive = k[C.INCONCLUSIVE] * 5 > n
    b_pre = k[C.APPARENTLY_ELIGIBLE_NO_BAR] * 5 >= n and len(elig_windows) >= 3
    c_ind = (k[C.NO_REPORTED_TRADES] + k[C.NON_PRICE_SETTING_TRADES_ONLY]) * 5 >= 4 * n
    a_needed = k[C.APPARENTLY_ELIGIBLE_NO_BAR] > 0
    if inconclusive:
        summary = "OVERALL-INCONCLUSIVE"
    elif b_pre or c_ind:
        summary = "+".join(x for x, f in (("B-PRECONDITION-MET", b_pre), ("C-INDICATED", c_ind)) if f)
    else:
        summary = "INDETERMINATE"
    return dict(base, evaluated=True,
                overall_inconclusive={"rule": "INCONCLUSIVE/n > 1/5", "value": f"{k[C.INCONCLUSIVE]}/{n}", "met": inconclusive},
                B_alternative_provider_precondition={
                    "rule": "APPARENTLY_ELIGIBLE_NO_BAR/n >= 1/5 in >= 3 windows; final only after a separately "
                            "authorized bar re-request fails to recover them",
                    "value": f"{k[C.APPARENTLY_ELIGIBLE_NO_BAR]}/{n}", "windows": len(elig_windows),
                    "met": b_pre and not inconclusive},
                A_ingestion_repair_precondition={
                    "rule": "any APPARENTLY_ELIGIBLE_NO_BAR minute needs a separately authorized bar re-request; "
                            "A is indicated only if that re-request returns the stored-missing bar",
                    "bar_recheck_required": a_needed, "evaluable_in_this_pilot": False},
                C_protocol_revision_documentation={
                    "rule": "(NO_REPORTED_TRADES + NON_PRICE_SETTING_TRADES_ONLY)/n >= 4/5",
                    "value": f"{k[C.NO_REPORTED_TRADES] + k[C.NON_PRICE_SETTING_TRADES_ONLY]}/{n}",
                    "met": c_ind and not inconclusive},
                summary=summary,
                otherwise="indeterminate -> independent consolidated-tape (TAQ) check of the same minutes")
