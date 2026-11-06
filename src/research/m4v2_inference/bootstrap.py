"""Candidate B, the studentized moving-block bootstrap (P1 §10.B, §10.D).

  original: d̄, Ω̂ (hac.long_run_variance with L(n)), s = √(Ω̂/n), T = d̄/s
  degenerate original sample (Ω̂ <= 1e-30): p = 1, interval [d̄, d̄], flagged; no resampling
  resamples b = 1..B (B = 1,999): moving blocks (blocks.py), d̄*_b, Ω̂*_b with the same estimator and L(n),
    s*_b = √(Ω̂*_b/n), T*_b = (d̄*_b - d̄)/s*_b  (centred at the original d̄)
    degenerate resample (Ω̂*_b <= 1e-30): T*_b = +∞ if d̄*_b - d̄ >= 0, otherwise -∞
  p = (1 + #{b : T*_b >= T})/(B + 1), compared in the extended reals
  quantiles: stable ascending sort on (value, b), keeping ties; q*_α = the ((B + 1)·α)-th order statistic (1-based)
  two-sided interval [d̄ - q*_{0.975} s, d̄ - q*_{0.025} s]; one-sided lower bound d̄ - q*_{0.95} s
  q = +∞ gives the endpoint -∞ and q = -∞ gives +∞ (s > 0 finite, d̄ finite: ∞ - ∞ cannot arise).
A NaN anywhere, or a non-finite T*_b from a NON-degenerate resample (overflow), is a STOP: infinities arise only from
the frozen degenerate rule. Likewise an endpoint is infinite only when its quantile is infinite: for a finite quantile
the endpoint is the binary64 value of d̄ - q·s (IEEE products and differences); if the product alone overflows, the same
two operations are evaluated on the halved operands 2·(d̄/2 - q·(s/2)) -- the identical rounded result without the
intermediate overflow -- and an endpoint whose value itself exceeds the binary64 range is a STOP (non_finite_value),
never clipped, saturated or reported as an extended-real infinity.
"""
from __future__ import annotations

import math
from fractions import Fraction
from typing import Optional, Sequence, Tuple

import numpy as np

from . import frozen as F
from .blocks import block_count, block_length, draw_starts, resample_indices
from .errors import InferenceStop
from .hac import as_series, bandwidth, long_run_variance, row_means
from .results import CandidateResult
from .seeds import rng_for, seed_key


def order_statistic(values: np.ndarray, k: int) -> float:
    """The k-th smallest (1-based) of `values` under a stable ascending sort on (value, index)."""
    if np.any(np.isnan(values)):
        raise InferenceStop("non_finite_value", "NaN among resample statistics")
    if not 1 <= k <= values.shape[0]:
        raise InferenceStop("invalid_quantile_index", f"k = {k}")
    order = np.argsort(values, kind="stable")
    return float(values[order[k - 1]])


def _endpoint(d_bar: float, q: float, s: float) -> float:
    """d̄ - q·s with s > 0 finite and d̄ finite: ∓∞ for q = ±∞ (P1 §10.D extended reals); finite or STOP otherwise."""
    if math.isinf(q):
        return -q
    e = d_bar - q * s
    if not math.isfinite(e):
        e = 2.0 * (0.5 * d_bar - q * (0.5 * s))           # only reached when d̄ - q·s overflowed
        if not math.isfinite(e):
            raise InferenceStop("non_finite_value", f"interval endpoint d̄ - q·s overflows binary64 (q = {q!r}, "
                                                    f"s = {s!r})")
    return e


def studentized_resamples(x: np.ndarray, d_bar: float, starts: np.ndarray, L: int,
                          spec: F.InferenceSpec) -> np.ndarray:
    spec = F.checked_spec(spec)
    n = x.shape[0]
    res = x[resample_indices(starts, n)]
    means = row_means(res)
    omega = long_run_variance(res, L)
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        s_star = np.sqrt(omega / n)
        t_star = (means - d_bar) / s_star
    degenerate = omega <= spec.degenerate_tol
    t_star = np.where(degenerate, np.where(means - d_bar >= 0.0, np.inf, -np.inf), t_star)
    if np.any(np.isnan(t_star)) or not np.all(np.isfinite(t_star[~degenerate])):
        raise InferenceStop("non_finite_value", "a non-degenerate resample statistic is not finite")
    return t_star


def candidate_b(d: Sequence[float], seed_parts: Tuple, spec: F.InferenceSpec = F.PROTOCOL_SPEC,
                starts: Optional[np.ndarray] = None) -> CandidateResult:
    """`seed_parts` names the test's stream (P1 §21); `starts` may inject (B, m) starts for oracle tests only."""
    spec = F.checked_spec(spec)
    x = as_series(d)
    n = int(x.shape[0])
    L, ell, m = bandwidth(n, spec), block_length(n), block_count(n)
    key = seed_key(seed_parts, spec)
    details = {"L": L, "block_length": ell, "block_count": m, "B": spec.n_bootstrap, "seed_key": key}
    d_bar = float(row_means(x[None, :])[0])
    omega = float(long_run_variance(x[None, :], L)[0])
    if omega <= spec.degenerate_tol:
        return CandidateResult(F.CANDIDATE_B, True, n, d_bar, None, 1.0, d_bar, d_bar, None, True, details)
    s = math.sqrt(omega / n)
    if not (math.isfinite(s) and s > 0.0):                     # Ω̂/n can underflow to 0 when degenerate_tol = 0
        raise InferenceStop("non_finite_value", "standard error")
    T = d_bar / s
    if not math.isfinite(T):
        raise InferenceStop("non_finite_value", "statistic")
    if starts is None:
        starts = draw_starts(rng_for(seed_parts, spec), n, spec.n_bootstrap)
    elif starts.shape != (spec.n_bootstrap, m):
        raise InferenceStop("invalid_bootstrap_dimensions", f"starts must have shape ({spec.n_bootstrap}, {m})")
    t_star = studentized_resamples(x, d_bar, starts, L, spec)
    exceed = int(np.count_nonzero(t_star >= T))
    p = Fraction(1 + exceed, spec.n_bootstrap + 1)
    q_lo = order_statistic(t_star, spec.quantile_index(spec.two_sided_lo))
    q_hi = order_statistic(t_star, spec.quantile_index(spec.two_sided_hi))
    q_one = order_statistic(t_star, spec.quantile_index(spec.one_sided))
    lo, hi, lower = _endpoint(d_bar, q_hi, s), _endpoint(d_bar, q_lo, s), _endpoint(d_bar, q_one, s)
    details.update({"s": s, "q_0.025": q_lo, "q_0.95": q_one, "q_0.975": q_hi, "exceedances": exceed})
    return CandidateResult(F.CANDIDATE_B, True, n, d_bar, T, float(p), lo, hi, lower, False, details)
