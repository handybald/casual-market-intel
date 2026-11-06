"""Student-t right-tail probabilities and quantiles in float64, without third-party dependencies (S2-E4).

P1 §10.A needs p = 1 - F_{t,ν}(T) and the critical values t_{0.975,ν}, t_{0.95,ν}, with ν = n - 1 a positive integer.

Survival function. For t >= 0, 1 - F_ν(t) = ½·I_x(ν/2, ½) with x = ν/(ν + t²), where I is the regularized incomplete
beta function, evaluated by its continued fraction (modified Lentz) on whichever side converges; for t < 0 it is
1 - SF(|t|) >= ½ (no small value is ever obtained by subtraction from a number near 1). Logarithms of x and 1 - x are
formed directly from r = t/√ν (log1p), so neither tail loses precision through cancellation. When r² underflows (zero
or subnormal, |t| below about 1.5e-154·√ν) ln(1 - x) = 2 ln t - ln ν - log1p(r²) is formed from ln t instead of
ln r², so a tiny nonzero t never takes the logarithm of zero; there SF = ½ - O(t) rounds to exactly ½ (the deviation is
more than 1e130 times smaller than the binary64 spacing at ½), symmetric for -t. The series must converge
to relative 1e-16 within 10,000 iterations; otherwise, and for any non-finite intermediate, InferenceStop.

Quantile. t_p (0 < upper-tail probability < ½) is found by deterministic bisection over float64 on the monotone SF,
returning the smallest float t with SF(t) <= upper-tail probability once the bracketing floats are adjacent.

Acceptance (S2-E4): relative error <= 1e-12 against independent closed-form high-precision references, over ν = 1..120
and survival probabilities down to 1e-250 (tests/_m4v2_inference_oracles.py).
"""
from __future__ import annotations

import math
import sys

from .errors import InferenceStop

_MAXIT = 10_000
_EPS = 1e-16
_FPMIN = 1e-300


def _check_df(df) -> float:
    if type(df) is not int or df < 1:
        raise InferenceStop("invalid_degrees_of_freedom", f"ν = {df!r}")
    return float(df)


def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for I_x(a, b) (modified Lentz)."""
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < _FPMIN:
        d = _FPMIN
    d = 1.0 / d
    h = d
    for m in range(1, _MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = _FPMIN if abs(d) < _FPMIN else d
        c = 1.0 + aa / c
        c = _FPMIN if abs(c) < _FPMIN else c
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = _FPMIN if abs(d) < _FPMIN else d
        c = 1.0 + aa / c
        c = _FPMIN if abs(c) < _FPMIN else c
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < _EPS:
            if not math.isfinite(h):
                raise InferenceStop("t_distribution_non_finite", "continued fraction")
            return h
    raise InferenceStop("t_distribution_no_convergence", f"a = {a}, b = {b}, x = {x}")


def _upper_tail_nonnegative(t: float, nu: float) -> float:
    """SF(t) for t >= 0 finite: ½·I_x(ν/2, ½), x = ν/(ν + t²)."""
    if t == 0.0:
        return 0.5
    r = t / math.sqrt(nu)
    if r <= 1e150:
        r2 = r * r
        log_x = -math.log1p(r2)                      # ln(ν/(ν + t²))
        if r2 >= sys.float_info.min:
            log_y = math.log(r2) - math.log1p(r2)    # ln(t²/(ν + t²))
        else:                                        # r² underflows (zero or subnormal): ln r² = 2 ln t - ln ν
            log_y = 2.0 * math.log(t) - math.log(nu) - math.log1p(r2)
    else:
        inv = 1.0 / r
        log_x = -2.0 * math.log(r) - math.log1p(inv * inv)
        log_y = -math.log1p(inv * inv)
    a, b = nu / 2.0, 0.5
    x = math.exp(log_x)
    y = -math.expm1(log_x)                           # 1 - x without cancellation
    log_beta = math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)
    front_log = a * log_x + b * log_y - log_beta
    if x < (a + 1.0) / (a + b + 2.0):                 # the continued fraction converges directly for I_x(a, b)
        ix = math.exp(front_log) * _betacf(a, b, x) / a
    else:                                            # x near 1 means t small: SF near ½, no tail precision at stake
        ix = 1.0 - math.exp(front_log) * _betacf(b, a, y) / b
    sf = 0.5 * ix
    if not (math.isfinite(sf) and 0.0 <= sf <= 0.5):
        raise InferenceStop("t_distribution_non_finite", f"SF({t}; ν = {nu}) = {sf!r}")
    return sf


def t_sf(t: float, df: int) -> float:
    """1 - F_{t,df}(t), the right-tail probability, for real t (±∞ allowed; NaN is a STOP)."""
    nu = _check_df(df)
    t = float(t)
    if math.isnan(t):
        raise InferenceStop("non_finite_value", "the t statistic is NaN")
    if t == math.inf:
        return 0.0
    if t == -math.inf:
        return 1.0
    if t >= 0.0:
        return _upper_tail_nonnegative(t, nu)
    return 1.0 - _upper_tail_nonnegative(-t, nu)


def t_upper_quantile(upper: float, df: int) -> float:
    """The t with SF(t) = `upper` (0 < upper < ½): the smallest float64 t >= 0 with SF(t) <= upper."""
    _check_df(df)
    if not (0.0 < upper < 0.5):
        raise InferenceStop("invalid_quantile_level", f"upper-tail probability {upper!r}")
    lo, hi = 0.0, 1.0
    while t_sf(hi, df) > upper:
        lo, hi = hi, hi * 2.0
        if hi > 1e300:
            raise InferenceStop("t_distribution_no_convergence", "quantile bracket")
    while True:
        mid = lo + (hi - lo) / 2.0
        if mid <= lo or mid >= hi:
            return hi
        if t_sf(mid, df) > upper:
            lo = mid
        else:
            hi = mid


def t_quantile(p: float, df: int) -> float:
    """F^{-1}_{t,df}(p) for ½ < p < 1 (the levels needed by P1 §10.A: 0.95 and 0.975)."""
    if not (0.5 < p < 1.0):
        raise InferenceStop("invalid_quantile_level", f"p = {p!r}")
    return t_upper_quantile(1.0 - p, df)
