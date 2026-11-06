"""Block geometry and moving-block resampling indices (P1 §10 shared quantities, §10.B, §10.C).

  ℓ(n) = the smallest integer ℓ with ℓ³ >= n         (P1 §10's exact integer form of ⌈n^{1/3}⌉)
  m(n) = ⌈n/ℓ⌉

Moving-block resampling (candidate B): each of the B resamples draws m starts uniformly from {1, ..., n - ℓ + 1};
blocks are overlapping, non-circular windows of ℓ consecutive observations; they are concatenated and truncated to n.

Draw convention (S2-E3, engineering, to be frozen at the S2 freeze): ONE call
    rng.integers(0, n - ℓ + 1, size=(B, m), dtype=np.int64)
on the generator of the test's seed key (seeds.py), i.e. 0-based starts in {0, ..., n - ℓ} (= 1-based {1, ..., n-ℓ+1});
row b (0-based) is resample b + 1, its blocks in column order. Index of position j in resample b:
starts[b, j // ℓ] + j % ℓ, for j = 0..n-1.
"""
from __future__ import annotations

import numpy as np

from .errors import InferenceStop


def block_length(n: int) -> int:
    if type(n) is not int or n < 1:
        raise InferenceStop("invalid_series_length", f"n = {n!r}")
    ell = 1
    while ell ** 3 < n:
        ell += 1
    return ell


def block_count(n: int) -> int:
    ell = block_length(n)
    return -(-n // ell)


def draw_starts(rng: np.random.Generator, n: int, n_resamples: int) -> np.ndarray:
    ell, m = block_length(n), block_count(n)
    if type(n_resamples) is not int or n_resamples < 1:
        raise InferenceStop("invalid_bootstrap_dimensions", f"B = {n_resamples!r}")
    return rng.integers(0, n - ell + 1, size=(n_resamples, m), dtype=np.int64)


def resample_indices(starts: np.ndarray, n: int) -> np.ndarray:
    """(B, n) indices from (B, m) 0-based starts: concatenate the ℓ-blocks and truncate to n."""
    ell, m = block_length(n), block_count(n)
    if starts.ndim != 2 or starts.shape[1] != m or starts.dtype.kind not in "iu":
        raise InferenceStop("invalid_bootstrap_dimensions", f"starts must have shape (B, {m})")
    if starts.size and (starts.min() < 0 or starts.max() > n - ell):
        raise InferenceStop("invalid_bootstrap_dimensions", "a block start lies outside {0, ..., n - ℓ}")
    j = np.arange(n)
    return starts[:, j // ell] + (j % ell)[None, :]
