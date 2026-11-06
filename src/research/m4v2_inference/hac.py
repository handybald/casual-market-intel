"""HAC long-run variance and candidate A, the HAC t-test (P1 §10 shared quantities, §10.A).

  d̄ = (1/n) Σ d_t
  γ̂_l = (1/n) Σ_{t>l} (d_t - d̄)(d_{t-l} - d̄)                     (divisor n for every lag)
  L(n) = ⌊4 (n/100)^{2/9}⌋                                          (exact integer form below)
  Ω̂ = γ̂_0 + 2 Σ_{l=1}^{L} (1 - l/(L+1)) γ̂_l                       (Bartlett weights)
  s = √(Ω̂/n);   T = d̄/s;   p = 1 - F_{t,n-1}(T)
  two-sided 95% interval [d̄ - t_{0.975,n-1} s, d̄ + t_{0.975,n-1} s]; one-sided lower bound d̄ - t_{0.95,n-1} s
  degenerate sample Ω̂ <= 1e-30: p = 1, interval [d̄, d̄], flagged.

Exact bandwidth: L(n) = max{k >= 0 : 4^{-9} k^9 <= (n/100)^2}, i.e. k^9 · 100^2 <= 4^9 · n^2 in integers -- the same
integer as the floor, with no floating-point power.

`long_run_variance` works row-wise on a (rows, n) array with one fixed reduction order (row means, then each lag in
order 1..L), and is used for both the original series and every bootstrap resample, so candidate B studentizes with
exactly the estimator candidate A uses. Any non-finite intermediate -- including overflow from finite inputs -- is a
STOP; a negative Ω̂ from rounding falls under the degenerate rule (<= 1e-30), never under a replacement.

Unresolved (S2-U3, reported): P1 §10.A/§10.B give no one-sided lower bound or statistic for a degenerate sample; they are
returned as None (not computed) rather than invented.
"""
from __future__ import annotations

import math
from typing import Sequence

import numpy as np

from . import frozen as F
from .errors import InferenceStop
from .results import CandidateResult
from .tdist import t_sf, t_upper_quantile


def bandwidth(n: int, spec: F.InferenceSpec = F.PROTOCOL_SPEC) -> int:
    """L(n) = ⌊4 (n/100)^{2/9}⌋ by exact integer comparison."""
    if type(n) is not int or n < 1:
        raise InferenceStop("invalid_series_length", f"n = {n!r}")
    spec = F.checked_spec(spec)
    c, base = spec.bandwidth_scale, spec.bandwidth_base
    k = 0
    while (k + 1) ** 9 * base ** 2 <= c ** 9 * n ** 2:
        k += 1
    return k


def as_series(d: Sequence[float], min_n: int = 2) -> np.ndarray:
    """A validated finite float64 series of length >= min_n (chronological order is the caller's contract)."""
    arr = np.asarray(d, dtype=np.float64)
    if arr.ndim != 1 or arr.shape[0] < min_n:
        raise InferenceStop("invalid_series_length", f"a 1-D series of length >= {min_n} is required")
    if not np.all(np.isfinite(arr)):
        raise InferenceStop("non_finite_value", "the loss-difference series must be finite")
    return arr


def _finite(a, what: str) -> None:
    if not np.all(np.isfinite(a)):
        raise InferenceStop("non_finite_value", what)


def row_means(x: np.ndarray) -> np.ndarray:
    with np.errstate(over="ignore", invalid="ignore"):
        m = x.sum(axis=1) / x.shape[1]
    _finite(m, "series means")
    return m


def long_run_variance(x: np.ndarray, L: int) -> np.ndarray:
    """Ω̂ of every row of x (shape (rows, n)), with each row's own mean."""
    if x.ndim != 2 or not 0 <= L < x.shape[1]:
        raise InferenceStop("invalid_series_length", "bandwidth must be smaller than the series length")
    n = x.shape[1]
    m = row_means(x)
    with np.errstate(over="ignore", invalid="ignore"):
        dev = x - m[:, None]
        omega = (dev * dev).sum(axis=1) / n                            # γ̂_0
        for lag in range(1, L + 1):
            gamma = (dev[:, lag:] * dev[:, :n - lag]).sum(axis=1) / n  # γ̂_l, divisor n
            omega = omega + 2.0 * (1.0 - lag / (L + 1)) * gamma
    _finite(dev, "deviations")
    _finite(omega, "long-run variance")
    return omega


def candidate_a(d: Sequence[float], spec: F.InferenceSpec = F.PROTOCOL_SPEC) -> CandidateResult:
    spec = F.checked_spec(spec)
    x = as_series(d)
    n = int(x.shape[0])
    L = bandwidth(n, spec)
    d_bar = float(row_means(x[None, :])[0])
    omega = float(long_run_variance(x[None, :], L)[0])
    if omega <= spec.degenerate_tol:
        return CandidateResult(F.CANDIDATE_A, True, n, d_bar, None, 1.0, d_bar, d_bar, None, True,
                               {"L": L, "df": n - 1})
    s = math.sqrt(omega / n)
    if not (math.isfinite(s) and s > 0.0):                     # Ω̂/n can underflow to 0 when degenerate_tol = 0
        raise InferenceStop("non_finite_value", "standard error")
    T = d_bar / s
    if not math.isfinite(T):
        raise InferenceStop("non_finite_value", "statistic")
    p = t_sf(T, n - 1)
    q_hi = t_upper_quantile(float(1 - spec.two_sided_hi), n - 1)        # t_{0.975, n-1}
    q_one = t_upper_quantile(float(1 - spec.one_sided), n - 1)          # t_{0.95, n-1}
    lo, hi, lower = d_bar - q_hi * s, d_bar + q_hi * s, d_bar - q_one * s
    if not all(math.isfinite(v) for v in (lo, hi, lower)):
        raise InferenceStop("non_finite_value", "interval endpoints")
    return CandidateResult(F.CANDIDATE_A, True, n, d_bar, T, p, lo, hi, lower, False,
                           {"L": L, "df": n - 1, "s": s, "t_0.975": q_hi, "t_0.95": q_one})
