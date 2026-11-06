"""Candidate C, the block sign-flip, as a NON-SELECTABLE diagnostic on the exact branch only (P1 §10.C).

  contiguous blocks B_1..B_m of the series, ℓ = ℓ(n) and m = ⌈n/ℓ⌉ (the last block holds n - (m-1)ℓ observations),
  block sums D_b and sizes n_b;
  for every non-empty subset A of blocks: μ_A = Σ_{b∈A} D_b / Σ_{b∈A} n_b;
  p = (1 + #{A ≠ ∅ : μ_A <= 0}) / 2^m;
  k = ⌊0.025 · 2^m⌋ = ⌊2^m / 40⌋; interval [μ_(k), μ_(2^m - k)] with μ_(j) the j-th smallest of the 2^m - 1 subset
  means; if k = 0 the interval is (-∞, +∞).
Exact branch only (m <= 16): everything is computed in exact rational arithmetic on the binary64 inputs (comparisons
μ_A <= 0 and the order statistics are exact; endpoints are then rounded once to float64). m > 16 is the Monte-Carlo
branch, UNIMPLEMENTED / NOT ELIGIBLE: InferenceStop. The result is always `selectable=False`; C is NOT READY FOR
PRIMARY INFERENCE, is excluded from selection, scoring, gates and every confirmatory Holm family. P1 §10.C defines no
statistic and no one-sided bound, so both are None.
"""
from __future__ import annotations

import math
from fractions import Fraction
from typing import List, Sequence

from . import frozen as F
from .blocks import block_count, block_length
from .errors import InferenceStop
from .hac import as_series, row_means
from .results import CandidateResult


def candidate_c(d: Sequence[float], spec: F.InferenceSpec = F.PROTOCOL_SPEC) -> CandidateResult:
    spec = F.checked_spec(spec)
    x = as_series(d)
    n = int(x.shape[0])
    ell, m = block_length(n), block_count(n)
    if m > spec.c_max_blocks:
        raise InferenceStop("candidate_c_not_ready", f"m = {m} > {spec.c_max_blocks}: the Monte-Carlo branch is "
                                                     "unimplemented and not eligible")
    vals = [Fraction(float(v)) for v in x]
    sums: List[Fraction] = []
    sizes: List[int] = []
    for b in range(m):
        chunk = vals[b * ell:min((b + 1) * ell, n)]
        sums.append(sum(chunk, Fraction(0)))
        sizes.append(len(chunk))
    total = 1 << m
    means: List[Fraction] = []
    s_sum, s_n, prev = Fraction(0), 0, 0
    for i in range(1, total):                                 # Gray-code walk: each non-empty subset exactly once
        g = i ^ (i >> 1)
        bit = (g ^ prev).bit_length() - 1
        if g & (1 << bit):
            s_sum += sums[bit]
            s_n += sizes[bit]
        else:
            s_sum -= sums[bit]
            s_n -= sizes[bit]
        prev = g
        means.append(s_sum / s_n)
    p = Fraction(1 + sum(1 for mu in means if mu <= 0), total)
    k = total // 40                                           # ⌊0.025 · 2^m⌋ exactly
    if k == 0:
        lo, hi = -math.inf, math.inf
    else:
        ordered = sorted(means)
        lo, hi = float(ordered[k - 1]), float(ordered[total - k - 1])
    d_bar = float(row_means(x[None, :])[0])
    return CandidateResult(F.CANDIDATE_C, False, n, d_bar, None, float(p), lo, hi, None, False,
                           {"block_length": ell, "block_count": m, "k": k, "subsets": total - 1,
                            "status": "NOT READY FOR PRIMARY INFERENCE; non-selectable diagnostic"})
