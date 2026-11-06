"""Independent reference implementations for the S2 inference tests. None of them calls the production code.

  * Student-t: the closed-form finite series for integer ν (Abramowitz & Stegun 26.7.3 for odd ν, 26.7.4 for even ν)
    in Decimal at a caller-chosen precision, with Decimal arctan and π (Machin) written here;
  * HAC: exact rational arithmetic (fractions.Fraction) on the binary64 inputs;
  * bandwidth and block length: exact rational / integer forms written differently from the production code;
  * bootstrap: explicit index loops, exact rational resample means and long-run variances, and the exceedance test
    T*_b >= T decided exactly by comparing squares with signs;
  * candidate C: brute-force enumeration of block subsets with itertools;
  * Holm: the definition evaluated literally for every k, with the input representation explicit: (i) on binary64 raw
    p-values, exact rational products and running maxima rounded ONCE to binary64 (the canonical reported p̃), compared
    with the binary64 of 1/20; (ii) on candidate-B exceedance counts, the exact mathematical rule on k/2000;
  * binary64 rounding with an unbounded exponent (integer round-half-even, no float()), for interval endpoints.
"""
from __future__ import annotations

import hashlib
import itertools
from decimal import Decimal, getcontext, localcontext
from fractions import Fraction
from typing import List, Sequence, Tuple

import numpy as np


# --- Student-t (closed form) ----------------------------------------------------------------------------------------
def _atan_small(x: Decimal) -> Decimal:
    total, term, k, x2 = Decimal(0), x, 0, x * x
    eps = Decimal(10) ** (-(getcontext().prec + 5))
    while True:
        contrib = term / (2 * k + 1)
        if abs(contrib) < eps:
            return total
        total += contrib if k % 2 == 0 else -contrib
        term *= x2
        k += 1


def dec_pi() -> Decimal:
    return 16 * _atan_small(Decimal(1) / 5) - 4 * _atan_small(Decimal(1) / 239)


def dec_atan(x: Decimal) -> Decimal:
    if x < 0:
        return -dec_atan(-x)
    if x > 1:
        return dec_pi() / 2 - dec_atan(1 / x)
    doublings = 0
    while x > Decimal("0.01"):
        x = x / (1 + (1 + x * x).sqrt())
        doublings += 1
    return _atan_small(x) * (2 ** doublings)


def t_abs_prob(t: Decimal, nu: int) -> Decimal:
    """A(t|ν) = P(|T| <= t) for t >= 0 (A&S 26.7.3-26.7.4)."""
    r = (Decimal(nu) + t * t).sqrt()
    s, c = t / r, Decimal(nu).sqrt() / r
    if nu % 2 == 0:
        term, total = Decimal(1), Decimal(1)
        for k in range(1, (nu - 2) // 2 + 1):
            term = term * (2 * k - 1) / (2 * k) * c * c
            total += term
        return s * total
    theta = dec_atan(t / Decimal(nu).sqrt())
    if nu == 1:
        return 2 * theta / dec_pi()
    term, total = c, c
    for k in range(1, (nu - 3) // 2 + 1):
        term = term * (2 * k) / (2 * k + 1) * c * c
        total += term
    return 2 * (theta + s * total) / dec_pi()


def t_sf_ref(t: float, nu: int, prec: int = 60) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = prec
        td = Decimal(repr(float(t)))
        if td >= 0:
            return (1 - t_abs_prob(td, nu)) / 2
        return (1 + t_abs_prob(-td, nu)) / 2


def t_sf_ref_exact(t: float, nu: int) -> Decimal:
    """SF at the EXACT binary64 value of t (Decimal(t), not its repr), with enough digits that the deviation from ½
    is resolved to about 60 significant digits even for subnormal t (the Decimal arctan series stops on an absolute
    epsilon, so the precision grows with -log10|t|)."""
    t = float(t)
    extra = 0 if t == 0 else max(0, -Decimal(abs(t)).adjusted())
    with localcontext() as ctx:
        ctx.prec = 60 + extra
        td = Decimal(t)
        if td >= 0:
            return (1 - t_abs_prob(td, nu)) / 2
        return (1 + t_abs_prob(-td, nu)) / 2


def t_upper_quantile_ref(upper: Fraction, nu: int, prec: int = 50, digits: int = 30) -> Decimal:
    """Bisection on the closed-form SF to about `digits` significant digits."""
    with localcontext() as ctx:
        ctx.prec = prec
        target = Decimal(upper.numerator) / Decimal(upper.denominator)
        lo, hi = Decimal(0), Decimal(1)
        while (1 - t_abs_prob(hi, nu)) / 2 > target:
            lo, hi = hi, hi * 2
        tol = Decimal(10) ** (-digits)
        while hi - lo > tol * hi:
            mid = (lo + hi) / 2
            if (1 - t_abs_prob(mid, nu)) / 2 > target:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2


# --- HAC, bandwidth, blocks ----------------------------------------------------------------------------------------
def bandwidth_ref(n: int) -> int:
    """max k with (k/4)^9 <= (n/100)^2, i.e. k <= 4 (n/100)^{2/9}."""
    k = 0
    while Fraction(k + 1, 4) ** 9 <= Fraction(n, 100) ** 2:
        k += 1
    return k


def block_length_ref(n: int) -> int:
    for ell in itertools.count(1):
        if ell * ell * ell >= n:
            return ell


def hac_exact(d: Sequence[float], L: int) -> Tuple[Fraction, Fraction]:
    x = [Fraction(float(v)) for v in d]
    n = len(x)
    mean = sum(x, Fraction(0)) / n
    gamma = [sum(((x[t] - mean) * (x[t - l] - mean) for t in range(l, n)), Fraction(0)) / n for l in range(L + 1)]
    omega = gamma[0] + 2 * sum((Fraction(1) - Fraction(l, L + 1)) * gamma[l] for l in range(1, L + 1))
    return mean, omega


# --- bootstrap ------------------------------------------------------------------------------------------------------
def seed_ref(parts: Tuple) -> int:
    key = "m4_predictive_value|v1|" + "|".join(str(p) for p in parts)
    return int.from_bytes(hashlib.sha256(key.encode("utf-8")).digest()[:8], "big")


def starts_ref(parts: Tuple, n: int, B: int) -> np.ndarray:
    ell = block_length_ref(n)
    m = -(-n // ell)
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence(seed_ref(parts))))
    return rng.integers(0, n - ell + 1, size=(B, m), dtype=np.int64)


def resample_ref(d: Sequence[float], starts_row: Sequence[int], n: int) -> List[float]:
    ell = block_length_ref(n)
    out: List[float] = []
    for s in starts_row:
        for j in range(ell):
            out.append(d[int(s) + j])
    return out[:n]


def exceeds_exact(a_num: Fraction, omega_star: Fraction, b_num: Fraction, omega: Fraction) -> bool:
    """Exact test of a/√ω* >= b/√ω (ω, ω* > 0): T*_b >= T with a = d̄* - d̄ and b = d̄."""
    lhs_sign, rhs_sign = (a_num > 0) - (a_num < 0), (b_num > 0) - (b_num < 0)
    if lhs_sign != rhs_sign:
        return lhs_sign > rhs_sign
    if lhs_sign == 0:
        return True
    lhs, rhs = a_num * a_num * omega, b_num * b_num * omega_star          # compare a²ω with b²ω*
    return lhs >= rhs if lhs_sign > 0 else lhs <= rhs


def bootstrap_ref(d: Sequence[float], starts: np.ndarray, degenerate_tol: float = 1e-30):
    """Exact exceedance count, the float T*_b list (via high-precision square roots) and degenerate flags."""
    n = len(d)
    L = bandwidth_ref(n)
    mean, omega = hac_exact(d, L)
    count, tstars = 0, []
    with localcontext() as ctx:
        ctx.prec = 50
        s = (Decimal(omega.numerator) / Decimal(omega.denominator) / n).sqrt()
        T = Decimal(mean.numerator) / Decimal(mean.denominator) / s
        for row in starts:
            r = resample_ref(d, row, n)
            m_star, om_star = hac_exact(r, L)
            a = m_star - mean
            if om_star <= Fraction(degenerate_tol):
                ts = float("inf") if a >= 0 else float("-inf")
                count += ts >= float(T)
            else:
                count += exceeds_exact(a, om_star, mean, omega)
                ss = (Decimal(om_star.numerator) / Decimal(om_star.denominator) / n).sqrt()
                ts = float((Decimal(a.numerator) / Decimal(a.denominator)) / ss)
            tstars.append(ts)
    return count, tstars, float(T), float(s)


def order_statistic_ref(values: Sequence[float], k: int) -> float:
    return sorted(((v, b) for b, v in enumerate(values)))[k - 1][0]


# --- candidate C -----------------------------------------------------------------------------------------------------
def candidate_c_ref(d: Sequence[float]):
    n = len(d)
    ell = block_length_ref(n)
    m = -(-n // ell)
    blocks = [[Fraction(float(v)) for v in d[b * ell:(b + 1) * ell]] for b in range(m)]
    means = []
    for size in range(1, m + 1):
        for subset in itertools.combinations(range(m), size):
            means.append(sum((sum(blocks[b]) for b in subset), Fraction(0)) / sum(len(blocks[b]) for b in subset))
    p = Fraction(1 + sum(1 for mu in means if mu <= 0), 2 ** m)
    k = (2 ** m) // 40
    ordered = sorted(means)
    interval = (float("-inf"), float("inf")) if k == 0 else (float(ordered[k - 1]), float(ordered[2 ** m - k - 1]))
    return p, interval, m


# --- Holm ------------------------------------------------------------------------------------------------------------
BINARY64_MAX = Fraction((2 ** 53 - 1) * 2 ** 971)


def round_binary64_unbounded(x: Fraction) -> Fraction:
    """x rounded to 53 significant bits, ties to even, with an unbounded exponent (integer arithmetic only)."""
    if x == 0:
        return Fraction(0)
    sign, a = (1, x) if x > 0 else (-1, -x)
    e = a.numerator.bit_length() - a.denominator.bit_length() - 53
    while True:                                               # find e with 2^52 <= a / 2^e < 2^53
        scaled = a / (Fraction(2) ** e)
        if scaled < 2 ** 52:
            e -= 1
        elif scaled >= 2 ** 53:
            e += 1
        else:
            break
    q, r = divmod(scaled.numerator, scaled.denominator)
    frac = Fraction(r, scaled.denominator)
    if frac > Fraction(1, 2) or (frac == Fraction(1, 2) and q % 2 == 1):
        q += 1
    return sign * q * Fraction(2) ** e


def endpoint_ref(d_bar: float, q: float, s: float):
    """The binary64 formula d̄ - q·s (two IEEE roundings) with an unbounded exponent; None if it overflows binary64
    (IEEE 754: the unbounded-exponent rounded result exceeds the largest finite value)."""
    prod = round_binary64_unbounded(Fraction(q) * Fraction(s))
    e = round_binary64_unbounded(Fraction(d_bar) - prod)
    return None if abs(e) > BINARY64_MAX else e


def holm_ref(pairs: Sequence[Tuple[str, float]], id_order: Sequence[str]):
    """pairs: (test_id, binary64 p). Literal definition p̃_(k) = max_{j<=k} min(1, (13 - j) p_(j)) in exact rationals
    on the binary64 inputs, rounded once to binary64 (the canonical reported value); reject iff that value <= the
    binary64 of 1/20. Returns {test_id: (rank, exact p̃, canonical binary64 p̃, reject)}."""
    rank = {t: i for i, t in enumerate(id_order)}
    srt = sorted(pairs, key=lambda tp: (Fraction(tp[1]), rank[tp[0]]))
    alpha64 = float(Fraction(1, 20))
    out = {}
    for k in range(1, len(srt) + 1):
        val = max(min(Fraction(1), (13 - j) * Fraction(srt[j - 1][1])) for j in range(1, k + 1))
        canon = float(val)
        out[srt[k - 1][0]] = (k, val, canon, canon <= alpha64)
    return out


def holm_count_ref(pairs: Sequence[Tuple[str, int]], id_order: Sequence[str], b_plus_one: int = 2000):
    """pairs: (test_id, k) with candidate-B p = k/(B + 1) exactly. The exact mathematical rule: p̃ in rationals,
    reject iff p̃ <= 1/20. Returns {test_id: (rank, exact p̃, reject)}."""
    rank = {t: i for i, t in enumerate(id_order)}
    srt = sorted(pairs, key=lambda tk: (tk[1], rank[tk[0]]))
    out = {}
    for k in range(1, len(srt) + 1):
        val = max(min(Fraction(1), Fraction((13 - j) * srt[j - 1][1], b_plus_one)) for j in range(1, k + 1))
        out[srt[k - 1][0]] = (k, val, val <= Fraction(1, 20))
    return out
