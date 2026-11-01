"""Existence-based eligibility of M4-v2 (methodology §D-§L, §N, §O, §P, §R, §V, §X; nesting §AE item 2, §AH).

Pure functions of METADATA only: the cluster instant tau, the NY session flag and session start sigma(tau),
the policy-C retrieval status, the 70 existence flags E(k), k = -35..34, and the exception registry. No price,
volume, return or surprise value is an input, so no eligibility decision can depend on a price movement.

Conventions (frozen):
  * s(k) = tau + 60 k seconds is the start of bar b(k) (§E). E(k) = 1 iff exactly one bar starts at s(k) (§F).
  * j*_G(k) = max { j : k-1-G <= j <= k-1, E(j) = 1, s(j) >= sigma(tau) } (§H); undefined if the set is empty.
    Only k in {0, -30} is used: R0 = P(0) and R-30 = P(-30). Ages g_G(k) = (k-1) - j*_G(k) (§I).
  * Regions (§L): F = [-31, 34]; L_G = [j*_G(-30), -32] if j*_G(-30) < -31; empty if j*_G(-30) = -31 or G = 0;
    [-31-G, -32] if j*_G(-30) is undefined (reason labelling only). A' examines F only.
  * An entry intersects [a, b] iff entry.start_utc < s(b+1) and entry.end_utc > s(a) -- exactly
    MarketExceptionRegistry.query_window(symbol, s(a), s(b+1), provider="alpaca", feed="sip"), whose
    applicability is MarketException.applies_to (active, symbol or '*', provider '*'/alpaca, feed '*'/sip).
  * Precedence P0-P7 (§L); the first failure is the status. Every later failing step is also recorded in the
    reason (audit flags); an observation is counted once, under its status.
  * U* chain (§Q, §R): J_G = {j*_G(-30)} U {j in -30..-1 : E(j) = 1}; n = |J_G| - 1 gaps; T = j_n - j_0;
    conditions 3 (every gap <= G + 1) and 4 (n >= n_min(G): 15 for G = 4, 30 for G = 0).

Integrity stops (STOP-INTEGRITY, §L): an existing bar of the examined region F u L_G whose start lies in
[start_utc, end_utc) of an applicable provider_gap, exchange_closed, market_wide_halt or legitimate_no_trade_interval
entry that intersects that region (registry intervals are over bar START times). Evaluated for every
(c, s, design) that reaches the region (P0 passed). Entries outside every examined region are never evaluated, and
lookback minutes below the bar actually used are not examined (§G).
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from src.data.market_exceptions import ExceptionClass, MarketExceptionRegistry
from src.research.predictive_value.inventory.errors import InventoryStop

from . import frozen as F

UTC = dt.timezone.utc
PROVIDER, FEED = "alpaca", "sip"                       # frozen evaluation context of applies_to (§L)
_GAP = {ExceptionClass.PROVIDER_GAP, ExceptionClass.TEMPORARY_FETCH_FAILURE}
_CLOSED = {ExceptionClass.EXCHANGE_CLOSED}
_HALT = {ExceptionClass.MARKET_WIDE_HALT, ExceptionClass.LEGITIMATE_NO_TRADE_INTERVAL}
_NO_BAR_ALLOWED = {ExceptionClass.PROVIDER_GAP, ExceptionClass.EXCHANGE_CLOSED, ExceptionClass.MARKET_WIDE_HALT,
                   ExceptionClass.LEGITIMATE_NO_TRADE_INTERVAL}
_KNOWN = _GAP | _CLOSED | _HALT


@dataclass(frozen=True)
class PairInput:
    """One (cluster, symbol). `existence` is None exactly when there is no collection interval (non-session)."""
    cluster_id: str
    symbol: str
    tau_s: int
    session: bool
    sigma_s: int
    s34_after_research_end: bool
    retrieval: str
    existence: Optional[Tuple[bool, ...]]

    def __post_init__(self):
        if self.tau_s % 60:
            raise InventoryStop("cluster_not_minute_aligned", self.cluster_id)
        if self.existence is not None and len(self.existence) != F.WINDOW_LENGTH:
            raise InventoryStop("existence_length", f"{self.cluster_id}|{self.symbol}")

    def s(self, k: int) -> int:
        return self.tau_s + 60 * k

    def E(self, k: int) -> bool:
        if not F.WINDOW[0] <= k <= F.WINDOW[1]:
            raise InventoryStop("offset_outside_window", f"E({k}) is outside [-35, 34]")
        return bool(self.existence[k - F.WINDOW[0]])

    def pattern(self) -> Optional[str]:
        return None if self.existence is None else "".join("1" if e else "0" for e in self.existence)


@dataclass(frozen=True)
class Chain:
    bars: Tuple[int, ...]               # j_0 < j_1 < ... < j_n
    n: int
    T: int
    largest_gap: Optional[int]


@dataclass(frozen=True)
class Observation:
    cluster_id: str
    symbol: str
    design: str
    status: str
    reason: str
    j_star_0: Optional[int] = None
    j_star_minus_30: Optional[int] = None
    age_0: Optional[int] = None
    age_minus_30: Optional[int] = None
    n: Optional[int] = None
    T: Optional[int] = None
    largest_gap: Optional[int] = None


# --- references and chain ------------------------------------------------------------------------------------------
def j_star(p: PairInput, k: int, g: int) -> Optional[int]:
    """§H. The most recent existing bar in [k-1-G, k-1] that starts at or after the session start."""
    for j in range(k - 1, k - 2 - g, -1):
        if p.E(j) and p.s(j) >= p.sigma_s:
            return j
    return None


def age(k: int, j: Optional[int]) -> Optional[int]:
    return None if j is None else (k - 1) - j


def chain(p: PairInput, g: int) -> Optional[Chain]:
    """§Q. Defined only when j*_G(-30) is defined (it is j_0)."""
    j0 = j_star(p, -30, g)
    if j0 is None:
        return None
    bars = (j0,) + tuple(j for j in range(F.CHAIN_RANGE[0], F.CHAIN_RANGE[1] + 1) if p.E(j))
    gaps = [b - a for a, b in zip(bars, bars[1:])]
    return Chain(bars, len(gaps), bars[-1] - bars[0], max(gaps) if gaps else None)


def examined_region(design: str, j_m30: Optional[int]) -> Tuple[int, int]:
    """F u L_G as one contiguous offset range [lo, 34] (§L)."""
    lo = F.F_REGION[0]
    if design != F.A_PRIME and F.G_OF[design] > 0:
        g = F.G_OF[design]
        if j_m30 is None:
            lo = -31 - g                     # L_G = [-31-G, -32]: reason labelling only
        elif j_m30 < -31:
            lo = j_m30                       # L_G = [j*(-30), -32]
    return lo, F.F_REGION[1]


def _instant(sec: int) -> dt.datetime:
    return dt.datetime.fromtimestamp(sec, tz=UTC)


def region_entries(p: PairInput, registry: MarketExceptionRegistry, lo: int, hi: int):
    """Applicable entries intersecting [lo, hi] (start_utc < s(hi+1) and end_utc > s(lo))."""
    report = registry.query_window(p.symbol, _instant(p.s(lo)), _instant(p.s(hi + 1)), provider=PROVIDER, feed=FEED)
    entries = [h.entry for h in report.hits]
    for e in entries:
        if e.classification not in _KNOWN:
            raise InventoryStop("unknown_exception_class", e.id)
    return sorted(entries, key=lambda e: e.id)


def check_integrity(p: PairInput, entries: Iterable, lo: int, hi: int) -> None:
    """§L: an existing bar inside an applicable no-bar entry that intersects the examined region -> STOP. Only bars
    of the examined region [lo, hi] are examined (§G: offsets -35..-32 only down to the bar actually used)."""
    for e in entries:
        if e.classification not in _NO_BAR_ALLOWED:
            continue
        lo_s, hi_s = int(e.start_utc.timestamp()), int(e.end_utc.timestamp())
        for k in range(lo, hi + 1):
            if p.E(k) and lo_s <= p.s(k) < hi_s:
                raise InventoryStop("existing_bar_in_exception",
                                    f"{p.cluster_id}|{p.symbol}: bar at offset {k} inside {e.id}")


# --- precedence -----------------------------------------------------------------------------------------------------
def _ids(entries) -> str:
    return "|".join(e.id for e in entries)


def evaluate(p: PairInput, design: str, registry: MarketExceptionRegistry) -> Observation:
    if design not in F.DESIGNS:
        raise InventoryStop("unknown_design", design)
    if not p.session:                                                           # P0 (§X): nothing further
        if p.existence is not None:
            raise InventoryStop("retrieval_undeterminable", f"{p.cluster_id}|{p.symbol}: interval for a non-session cluster")
        return Observation(p.cluster_id, p.symbol, design, F.EXCHANGE_CLOSED_SESSION, F.EXCHANGE_CLOSED_SESSION)
    if p.existence is None:
        raise InventoryStop("retrieval_undeterminable", f"{p.cluster_id}|{p.symbol}: no interval for a session cluster")
    fields = {}
    g = F.G_OF.get(design)
    ch = None
    if g is not None:
        j0, j30 = j_star(p, 0, g), j_star(p, -30, g)
        ch = chain(p, g)
        fields = dict(j_star_0=j0, j_star_minus_30=j30, age_0=age(0, j0), age_minus_30=age(-30, j30),
                      n=None if ch is None else ch.n, T=None if ch is None else ch.T,
                      largest_gap=None if ch is None else ch.largest_gap)
    lo, hi = examined_region(design, fields.get("j_star_minus_30"))
    entries = region_entries(p, registry, lo, hi)
    check_integrity(p, entries, lo, hi)
    flags: List[str] = []
    if p.s34_after_research_end:                                                # P1
        flags.append(F.PROVISIONAL)
    gaps = [e for e in entries if e.classification in _GAP]                     # P2
    if gaps:
        flags.append(f"{F.PROVIDER_GAP_IN_WINDOW}:{_ids(gaps)}")
    if p.retrieval != F.COMPLETE:
        flags.append(f"{F.RETRIEVAL_INCOMPLETE}:{p.retrieval}")
    closed = [e for e in entries if e.classification in _CLOSED]                # P3
    if closed:
        flags.append(f"{F.EXCHANGE_CLOSED}:{_ids(closed)}")
    halts = [e for e in entries if e.classification in _HALT]                   # P4
    if halts:
        flags.append(f"{F.HALT_OR_NO_TRADE}:{_ids(halts)}")
    if design == F.A_PRIME:                                                     # P5, A'
        missing = [k for k in range(F.F_REGION[0], F.F_REGION[1] + 1) if not p.E(k)]
        if missing:
            flags.append(f"{F.INSUFFICIENT_MARKET_WINDOW}:{'|'.join(map(str, missing))}")
    else:
        missing = [k for k in F.K_END if not p.E(k)]                            # P5, B and C
        if missing:
            flags.append(f"{F.INSUFFICIENT_ENDPOINT}:{'|'.join(map(str, missing))}")
        stale = [name for name, j in (("R0", fields["j_star_0"]), ("R-30", fields["j_star_minus_30"])) if j is None]
        if stale:                                                               # P6
            flags.append(f"{F.STALE_REFERENCE}:{'|'.join(stale)}")
        else:                                                                   # P7 (§R; 1-2 hold by P6)
            failed = []
            if ch.largest_gap is None or ch.largest_gap > g + 1:
                failed.append("max_gap")
            if ch.n < F.N_MIN[g]:
                failed.append("n_min")
            if failed:
                flags.append(f"{F.INSUFFICIENT_VOLATILITY_COVERAGE}:{'|'.join(failed)}")
            elif ch.bars[-1] != fields["j_star_0"]:                             # §R consequence of condition 2
                raise InventoryStop("chain_inconsistent", f"{p.cluster_id}|{p.symbol}: j_n != j*(0)")
    status = flags[0].split(":", 1)[0] if flags else F.VALID
    if status == F.VALID and entries:                                           # §R condition 5 / P2-P4
        raise InventoryStop("chain_inconsistent", f"{p.cluster_id}|{p.symbol}: valid with an intersecting entry")
    return Observation(p.cluster_id, p.symbol, design, status, ";".join(flags) if flags else F.VALID, **fields)


def evaluate_all(pairs: Sequence[PairInput], registry: MarketExceptionRegistry) -> Dict[Tuple[str, str, str], Observation]:
    return {(p.cluster_id, p.symbol, d): evaluate(p, d, registry) for p in pairs for d in F.DESIGNS}


def reconciliation_pattern(p: PairInput) -> str:
    """§AH Comparison B: the new version's 70-character 0/1 existence pattern over [-35, 34]. A frozen non-session
    cluster has no collection interval (§M, §X), so the new snapshot holds no bar there: 70 zeros, with provenance
    `no_interval_non_session`. This is a statement about the snapshot only -- no bar is fabricated and no market
    no-trade condition is inferred. A session pair without an interval is never zero-filled: it is UNDETERMINABLE."""
    if p.existence is not None:
        return p.pattern()
    if not p.session and p.retrieval == F.NO_INTERVAL_NON_SESSION:
        return "0" * F.WINDOW_LENGTH
    raise InventoryStop("retrieval_undeterminable", f"{p.cluster_id}|{p.symbol}: no interval for a session pair")


def check_nesting(obs: Dict[Tuple[str, str, str], Observation]) -> None:
    """§AE item 2, §AH: valid under A' => valid under B => valid under C, for every (c, s). Else STOP."""
    pairs = sorted({(c, s) for (c, s, _d) in obs})
    for c, s in pairs:
        v = {d: obs[(c, s, d)].status == F.VALID for d in F.DESIGNS}
        if (v[F.A_PRIME] and not v[F.DESIGN_B]) or (v[F.DESIGN_B] and not v[F.DESIGN_C]):
            raise InventoryStop("nesting_violation", f"{c}|{s}")
