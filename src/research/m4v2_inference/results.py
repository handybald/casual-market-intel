"""Candidate result records and their canonical, deterministic serialization (for later immutable result binding).

Fields are exactly those reported by P1 §9-§10: candidate, selectability, n, d̄, statistic, raw p, two-sided interval,
one-sided lower bound and the degenerate flag, plus `details` with the frozen intermediate parameters that determine the
computation (L, ℓ, m, df, s, critical values or quantiles, seed key). No other inferential quantity is added.
Canonical form: floats as shortest round-trip repr, ±∞ as "inf"/"-inf", None as null, sorted keys, LF.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from .errors import InferenceStop


@dataclass(frozen=True)
class CandidateResult:
    candidate: str
    selectable: bool                       # False only for the candidate-C diagnostic (P1 §10.C)
    n: int
    d_bar: float
    statistic: Optional[float]             # None for a degenerate sample (S2-U3)
    p_raw: float
    interval_lo: float
    interval_hi: float
    lower_bound: Optional[float]           # None for a degenerate sample (S2-U3) and for C (not defined by §10.C)
    degenerate: bool
    details: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not (isinstance(self.p_raw, float) and 0.0 <= self.p_raw <= 1.0):
            raise InferenceStop("invalid_p_value", f"{self.p_raw!r}")
        for v in (self.d_bar, self.statistic, self.interval_lo, self.interval_hi, self.lower_bound):
            if v is not None and (not isinstance(v, float) or math.isnan(v)):
                raise InferenceStop("non_finite_value", "result fields must be floats and never NaN")
        if not math.isfinite(self.d_bar):
            raise InferenceStop("non_finite_value", "d̄")
        if not self.interval_lo <= self.interval_hi:
            raise InferenceStop("invalid_interval", f"[{self.interval_lo}, {self.interval_hi}]")


def _canon(v):
    if isinstance(v, bool) or v is None or isinstance(v, (int, str)):
        return v
    if isinstance(v, float):
        if math.isnan(v):
            raise InferenceStop("non_finite_value", "NaN cannot be serialized")
        return "inf" if v == math.inf else "-inf" if v == -math.inf else repr(v)
    if isinstance(v, dict):
        return {str(k): _canon(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_canon(x) for x in v]
    raise InferenceStop("unserializable_value", type(v).__name__)


def as_record(r: CandidateResult) -> Dict[str, Any]:
    return {k: _canon(getattr(r, k)) for k in ("candidate", "selectable", "n", "d_bar", "statistic", "p_raw",
                                                "interval_lo", "interval_hi", "lower_bound", "degenerate", "details")}


def canonical_bytes(obj) -> bytes:
    return (json.dumps(_canon(obj), sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
