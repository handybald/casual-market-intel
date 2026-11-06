"""Design-C (G = 4) decision-time features Q*, U*, M*(a) (P2 §H, §I, §Q, §R, §S; P1 §2.4).

All are computed in float64 exactly as written in the protocol, from a `DecisionView` only (offsets <= a - 1):
  * j*_G(k) = max { j : k-1-G <= j <= k-1, E(j) = 1, s(j) >= σ(τ) }  -- the frozen D14 `j_star` (§H);
  * R0 = C(j*_G(0)), R-30 = C(j*_G(-30)) (§H);
  * J_G = {j*_G(-30)} ∪ {j ∈ -30..-1 : E(j) = 1}, j_0 < ... < j_n  -- the frozen D14 `chain` (§Q);
    Δ_m = j_m - j_{m-1}; r_m = C(j_m)/C(j_{m-1}) - 1; T = j_n - j_0; μ̂ = Σ r_m / T;
    SSR = Σ (r_m - μ̂ Δ_m)²; D = T - Σ Δ_m² / T; U* = sqrt(SSR / D) (§Q);
  * Q* = R0 / R-30 - 1; M*(a) = A(a) / R0 - 1 with A(a) = C(a - 1), requiring E(a - 1) = 1 (§O, §S).
Observation ages are computed for provenance only and are never returned as model inputs (§I).

The features are defined for eligible design-C pairs. Eligibility itself is the frozen E*-v2 input and is never
re-decided here: if an input marked eligible violates a §R coverage condition, a reference or the anchor is missing,
or a value is non-finite, the core raises STOP (it never drops or repairs the observation).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Tuple

from src.research.m4v2_inventory.eligibility import chain as frozen_chain
from src.research.m4v2_inventory.eligibility import j_star as frozen_j_star
from src.research.predictive_value.inventory.errors import InventoryStop

from . import frozen as F
from .window import DecisionView


@dataclass(frozen=True)
class FeatureRow:
    cluster_id: str
    symbol: str
    age: int
    Q_star: float
    U_star: float
    M_star: float
    # provenance / diagnostics only (P2 §I) -- never model inputs
    j_star_0: int
    j_star_minus_30: int
    chain_bars: Tuple[int, ...]

    def values(self) -> Tuple[float, float, float]:
        return (self.Q_star, self.U_star, self.M_star)


def _stop(code: str, view: DecisionView, detail: str = "") -> InventoryStop:
    return InventoryStop(code, f"{view.cluster_id}|{view.symbol}|a{view.age}{': ' + detail if detail else ''}")


def u_star(closes: Tuple[float, ...], bars: Tuple[int, ...]) -> float:
    """§Q estimator on chain bars j_0 < ... < j_n with closes C(j_m), exactly as written."""
    n = len(bars) - 1
    if n < 2:
        raise InventoryStop("u_star_undefined", "the U* chain needs n >= 2 (D > 0)")
    gaps = [bars[m] - bars[m - 1] for m in range(1, n + 1)]
    r = [closes[m] / closes[m - 1] - 1.0 for m in range(1, n + 1)]
    T = bars[-1] - bars[0]
    mu = sum(r) / T
    ssr = sum((r[m] - mu * gaps[m]) ** 2 for m in range(n))
    D = T - sum(g * g for g in gaps) / T
    return math.sqrt(ssr / D)


def build_features(view: DecisionView) -> FeatureRow:
    p = view.pair_input()
    j0 = frozen_j_star(p, 0, F.G)
    j30 = frozen_j_star(p, -30, F.G)
    if j0 is None or j30 is None:                                   # §R conditions 1-2 (P6)
        raise _stop("ineligible_input_stale_reference", view)
    ch = frozen_chain(p, F.G)
    if ch is None or ch.bars[0] != j30:
        raise _stop("ineligible_input_chain", view)
    if ch.bars[-1] != j0:                                           # §R: consequently j_n = j*_G(0)
        raise _stop("ineligible_input_chain_end", view, f"j_n = {ch.bars[-1]}, j*(0) = {j0}")
    if ch.largest_gap is None or ch.largest_gap > F.MAX_GAP or ch.n < F.N_MIN_CHAIN:   # §R conditions 3-4 (P7)
        raise _stop("ineligible_input_coverage", view, f"n = {ch.n}, largest gap = {ch.largest_gap}")
    if any(view.s(j) < view.sigma_s for j in ch.bars):              # §Q: no return across sessions
        raise _stop("chain_crosses_session_start", view)
    anchor = view.age - 1
    if not view.E(anchor):                                          # §O: A(a) = C(a - 1), E(a - 1) = 1
        raise _stop("ineligible_input_anchor", view)
    closes = tuple(view.C(j) for j in ch.bars)
    r0, r30 = view.C(j0), view.C(j30)
    q = r0 / r30 - 1.0
    u = u_star(closes, ch.bars)
    m = view.C(anchor) / r0 - 1.0
    if not all(math.isfinite(x) for x in (q, u, m)):                # P1 §2.4: any non-finite feature aborts
        raise _stop("non_finite_feature", view)
    return FeatureRow(view.cluster_id, view.symbol, view.age, q, u, m, j0, j30, ch.bars)
