"""Frozen S2 constants and the inherited PROPOSED inference parameters.

Sources: P1 = docs/research/m4_methodology_protocol_v1.md (tag m4-methodology-protocol-v1 -> f7731b0), inherited by
P2 = docs/research/m4_v2_methodology_protocol.md §A, §AC, §AD (tag m4-v2-methodology-protocol -> 39be98f);
PD2 = docs/research/m4_v2_research_problem_definition.md §15-§16.

The P1 §10 numbers are INHERITED-PROPOSED: P1 §22 requires them to be confirmed in a committed calibration
configuration before calibration execution. They are carried in `InferenceSpec` (defaults = the protocol values);
representing them here does not select or finalize anything.

Engineering conventions (S2-E1, S2-E2; to be frozen at the S2 implementation freeze):
  * candidate labels used in seed keys and outputs: "A" (HAC t, P1 §10.A), "B" (block bootstrap, P1 §10.B),
    "C" (block sign-flip diagnostic, P1 §10.C) -- the letters of P1 §10 and §14;
  * test IDs: P1 §9 fixes `H1-SPY-<family>-a<age>`; the QQQ replication family (P2 §AD, "the same 12 hypotheses")
    uses the same pattern with QQQ: `H1-QQQ-<family>-a<age>`.

Configuration domains (validated at construction AND again by `checked_spec` at every public entry point that takes a
spec, so a spec altered after construction is refused before any result is formed; every violation is
InferenceStop("invalid_inference_spec")). Only the frozen contract and unavoidable mathematics are enforced:
  * n_bootstrap: an int (not bool) >= 1, with (B + 1)·level an integer order-statistic position in 1..B for each of
    the three quantile levels (P1 §10.D);
  * degenerate_tol: a finite float >= 0 (a negative value would admit Ω̂ = 0, i.e. s = 0; 0 is mathematically
    admissible: degenerate iff Ω̂ <= 0);
  * alpha: a Fraction in (0, 1);
  * two_sided_lo, two_sided_hi, one_sided: Fractions with two_sided_lo = 1 - two_sided_hi (the equal-tailed interval
    shared by candidates A and B) and ½ < two_sided_hi, one_sided < 1 (candidate A's upper-tail critical values);
  * bandwidth_scale, bandwidth_base: ints >= 1; bandwidth_exponent: exactly Fraction(2, 9) (the exact integer rule);
  * c_max_blocks: an int >= 1; min_n_confirmatory: an int >= 2 (ν = n - 1 >= 1);
  * seed_prefix: a non-empty str.
No range beyond these is recoverable from the contract (e.g. upper limits on B, the bandwidth constants or
c_max_blocks); none is invented. The PROPOSED protocol values are unchanged.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Tuple

from .errors import InferenceStop

# --- candidates (P1 §10, §14) ---------------------------------------------------------------------------------------
CANDIDATE_A, CANDIDATE_B, CANDIDATE_C = "A", "B", "C"
SELECTABLE_CANDIDATES: Tuple[str, ...] = (CANDIDATE_A, CANDIDATE_B)      # C is NOT READY and never selectable
CANDIDATES: Tuple[str, ...] = (CANDIDATE_A, CANDIDATE_B, CANDIDATE_C)

# --- the confirmatory family (P1 §4.2, §9; P2 §AC, §AD; PD2 §15) -----------------------------------------------------
FAMILIES: Tuple[str, ...] = ("CPI_MOM", "CORE_CPI_MOM", "NFP")          # P1 §4.2 family order
DECISION_AGES: Tuple[int, ...] = (1, 5, 15, 30)
SYMBOLS: Tuple[str, ...] = ("SPY", "QQQ")                               # SPY primary; QQQ separate replication
CONFIRMATORY_DESIGN = "C"                                               # P2 §J: sole confirmatory design
FAMILY_SIZE = len(FAMILIES) * len(DECISION_AGES)                        # 12


def make_test_id(symbol: str, family: str, age: int) -> str:
    return f"H1-{symbol}-{family}-a{age}"


def canonical_test_ids(symbol: str) -> Tuple[str, ...]:
    """The 12 test IDs of one symbol family in P1 §4.2 order (family, then age)."""
    return tuple(make_test_id(symbol, f, a) for f in FAMILIES for a in DECISION_AGES)


@dataclass(frozen=True)
class InferenceSpec:
    """Inherited-PROPOSED P1 §9-§10, §21 parameters."""
    n_bootstrap: int = 1999                              # B (P1 §10.B)
    degenerate_tol: float = 1e-30                        # Ω̂ <= 1e-30 is degenerate (P1 §10)
    alpha: Fraction = Fraction(1, 20)                    # Holm level 0.05, the real number 1/20 (P1 §9)
    two_sided_lo: Fraction = Fraction(1, 40)             # 0.025 (P1 §10.A-§10.D)
    two_sided_hi: Fraction = Fraction(39, 40)            # 0.975
    one_sided: Fraction = Fraction(19, 20)               # 0.95
    bandwidth_scale: int = 4                             # L = floor(4 (n/100)^(2/9)) (P1 §10)
    bandwidth_base: int = 100
    bandwidth_exponent: Fraction = Fraction(2, 9)
    c_max_blocks: int = 16                               # candidate C exact branch: m <= 16 (P1 §10.C)
    min_n_confirmatory: int = 24                         # n_eval >= 24 (P2 §AB)
    seed_prefix: str = "m4_predictive_value|v1|"         # P1 §21

    def __post_init__(self):
        _validate(self)

    def quantile_index(self, level: Fraction) -> int:
        """P1 §10.D: q*_α is the ((B + 1)·α)-th order statistic (1-based)."""
        if type(level) is not Fraction:
            raise InferenceStop("invalid_inference_spec", f"quantile level {level!r} must be a Fraction")
        k = (self.n_bootstrap + 1) * level
        if k.denominator != 1 or not 1 <= k <= self.n_bootstrap:
            raise InferenceStop("invalid_inference_spec", f"no integral order statistic for level {level}")
        return int(k)


def _bad(field: str, value, why: str) -> InferenceStop:
    return InferenceStop("invalid_inference_spec", f"{field} = {value!r}: {why}")


def _validate(spec: "InferenceSpec") -> None:
    for name in ("n_bootstrap", "bandwidth_scale", "bandwidth_base", "c_max_blocks"):
        v = getattr(spec, name)
        if type(v) is not int or v < 1:
            raise _bad(name, v, "must be an int >= 1")
    if type(spec.min_n_confirmatory) is not int or spec.min_n_confirmatory < 2:
        raise _bad("min_n_confirmatory", spec.min_n_confirmatory, "must be an int >= 2")
    tol = spec.degenerate_tol
    if not isinstance(tol, float) or not math.isfinite(tol) or tol < 0.0:
        raise _bad("degenerate_tol", tol, "must be a finite float >= 0")
    for name in ("alpha", "two_sided_lo", "two_sided_hi", "one_sided"):
        v = getattr(spec, name)
        if type(v) is not Fraction or not 0 < v < 1:
            raise _bad(name, v, "must be a Fraction in (0, 1)")
    if spec.two_sided_lo != 1 - spec.two_sided_hi:
        raise _bad("two_sided_lo", spec.two_sided_lo, "must equal 1 - two_sided_hi (equal-tailed interval)")
    for name in ("two_sided_hi", "one_sided"):
        if not getattr(spec, name) > Fraction(1, 2):
            raise _bad(name, getattr(spec, name), "must exceed 1/2 (upper-tail critical value)")
    for q in (spec.two_sided_lo, spec.two_sided_hi, spec.one_sided):
        spec.quantile_index(q)                        # P1 §10.D: (B + 1)·level is an order-statistic position
    if type(spec.bandwidth_exponent) is not Fraction or spec.bandwidth_exponent != Fraction(2, 9):
        raise _bad("bandwidth_exponent", spec.bandwidth_exponent, "the exact integer rule is implemented for 2/9 only")
    if type(spec.seed_prefix) is not str or not spec.seed_prefix:
        raise _bad("seed_prefix", spec.seed_prefix, "must be a non-empty str")


def checked_spec(spec) -> "InferenceSpec":
    """Re-validate `spec` at a public entry point (it may have been altered after construction)."""
    if not isinstance(spec, InferenceSpec):
        raise InferenceStop("invalid_inference_spec", f"not an InferenceSpec: {type(spec).__name__}")
    _validate(spec)
    return spec


PROTOCOL_SPEC = InferenceSpec()
assert [PROTOCOL_SPEC.quantile_index(q) for q in (Fraction(1, 40), Fraction(1, 20), Fraction(19, 20), Fraction(39, 40))] \
    == [50, 100, 1900, 1950]
