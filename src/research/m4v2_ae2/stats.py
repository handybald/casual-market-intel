"""Exact §AE2 statistics (clarification C4-C8). Pure functions; no data access; no floating-point rounding decision.

* sign(S) in {-1, 0, 1}; -0.0 is 0 (C4, C3.14).
* |S|: both infinities map to +inf, which ranks above every finite |S|; equal values (exact binary64 equality) tie.
* Quartiles (C5): order by (|S| ascending, cluster_id ascending); n = 4q + r -> sizes q+1 for the first r quartiles,
  q for the rest; consecutive assignment from Q1. The cluster_id tie-break is used for quartiles only.
* Spearman (C6-C8): ascending mid-ranks of both variables (doubled to integers), Pearson correlation of the ranks via
  Sxy, Sxx, Syy; undefined (None) when n < 2 or Sxx == 0 or Syy == 0; otherwise
  rho_e6 = round_half_even(1e6 * Sxy / sqrt(Sxx * Syy)) decided by exact integer comparisons only.
"""
from __future__ import annotations

from math import isqrt
from typing import Dict, List, Optional, Sequence, Tuple


def sign(s: float) -> int:
    return -1 if s < 0 else (1 if s > 0 else 0)


def abs_value(s: float) -> float:
    return abs(s)                       # abs(-inf) == inf; abs(-0.0) == 0.0


def doubled_midranks(values: Sequence) -> List[int]:
    """2 x the ascending mid-rank of each value (an integer): tied values share the average of their positions."""
    n = len(values)
    order = sorted(range(n), key=lambda i: values[i])
    out = [0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and values[order[j + 1]] == values[order[i]]:
            j += 1
        doubled = (i + 1) + (j + 1)     # 2 x average of positions i+1 .. j+1
        for k in range(i, j + 1):
            out[order[k]] = doubled
        i = j + 1
    return out


def rank_sums(rx: Sequence[int], ry: Sequence[int]) -> Tuple[int, int, int]:
    n = len(rx)
    sx, sy = sum(rx), sum(ry)
    sxy = n * sum(a * b for a, b in zip(rx, ry)) - sx * sy
    sxx = n * sum(a * a for a in rx) - sx * sx
    syy = n * sum(b * b for b in ry) - sy * sy
    return sxy, sxx, syy


def round_half_even_scaled(num: int, den: int) -> int:
    """round_half_even(num / sqrt(den)) for integers num and den > 0, by integer comparisons (C8.3)."""
    if den <= 0:
        raise ValueError("den must be positive")
    n2 = num * num
    k = isqrt(n2 // den)
    while (k + 1) * (k + 1) * den <= n2:
        k += 1
    while k * k * den > n2:
        k -= 1
    lhs, rhs = (2 * k + 1) * (2 * k + 1) * den, 4 * n2
    if lhs < rhs or (lhs == rhs and k % 2 == 1):
        k += 1
    return -k if num < 0 else k


def spearman_rho_e6(x: Sequence, y: Sequence) -> Optional[int]:
    """None when undefined (C7); otherwise the exact signed integer rho_e6 (C8)."""
    if len(x) != len(y):
        raise ValueError("paired inputs must have equal length")
    if len(x) < 2:
        return None
    sxy, sxx, syy = rank_sums(doubled_midranks(x), doubled_midranks(y))
    if sxx == 0 or syy == 0:
        return None
    return round_half_even_scaled(1_000_000 * sxy, sxx * syy)


def quartile_sizes(n: int) -> Tuple[int, int, int, int]:
    q, r = divmod(n, 4)
    return tuple(q + 1 if i < r else q for i in range(4))


def quartile_labels(members: Sequence[Tuple[float, str]]) -> Dict[str, int]:
    """members: (|S|, cluster_id). Returns cluster_id -> quartile 1..4."""
    ids = [c for _a, c in members]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate cluster_id in a quartile population")
    order = sorted(members, key=lambda m: (m[0], m[1]))
    out: Dict[str, int] = {}
    pos = 0
    for q, size in enumerate(quartile_sizes(len(order)), start=1):
        for _a, cid in order[pos:pos + size]:
            out[cid] = q
        pos += size
    return out
