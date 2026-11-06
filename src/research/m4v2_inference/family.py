"""Confirmatory test-family validation (P1 §4.2, §9, §19; P2 §J, §AB, §AC, §AD, §AG; PD2 §15-§16).

A family is the 12 tests H1-<symbol>-<family>-a<age> of ONE symbol (SPY, the confirmatory family; or QQQ, the
separate replication family -- never pooled), design C only, each with n >= 24 evaluation steps, one selectable
candidate (A or B) for the whole family, and a finite raw p in [0, 1]. Exactly the 12 canonical IDs are required:
the policy for an incomplete QQQ family (a QQQ-INFEASIBLE panel) is unresolved (S2-U2), so anything other than the
complete family is refused, never adjusted with a smaller multiplier. Design B (G = 0), design A′ and candidate-C
diagnostic rows can never enter (P2 §AG; P1 §10.C).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence, Tuple

from . import frozen as F
from .errors import InferenceStop
from .results import CandidateResult


@dataclass(frozen=True)
class FamilyMember:
    test_id: str
    symbol: str
    family: str
    age: int
    design: str
    n: int
    candidate: str
    p_raw: float


def member(symbol: str, family: str, age: int, design: str, result: CandidateResult) -> FamilyMember:
    if not result.selectable or result.candidate not in F.SELECTABLE_CANDIDATES:
        raise InferenceStop("non_selectable_candidate", f"candidate {result.candidate} cannot enter a Holm family")
    return FamilyMember(F.make_test_id(symbol, family, age), symbol, family, age, design, result.n, result.candidate,
                        result.p_raw)


def validate_family(symbol: str, members: Sequence[FamilyMember],
                    spec: F.InferenceSpec = F.PROTOCOL_SPEC) -> Tuple[FamilyMember, ...]:
    """Return the members in canonical P1 §4.2 order, or STOP."""
    spec = F.checked_spec(spec)
    if symbol not in F.SYMBOLS:
        raise InferenceStop("invalid_family", f"unknown symbol {symbol!r}")
    ids = F.canonical_test_ids(symbol)
    seen = {}
    for mb in members:
        if not isinstance(mb, FamilyMember):
            raise InferenceStop("invalid_family", "members must be FamilyMember records")
        if mb.test_id in seen:
            raise InferenceStop("duplicate_test", mb.test_id)
        if mb.symbol != symbol:
            raise InferenceStop("mixed_symbols", f"{mb.test_id} in the {symbol} family")
        if mb.test_id not in ids or mb.test_id != F.make_test_id(mb.symbol, mb.family, mb.age):
            raise InferenceStop("invalid_test_id", mb.test_id)
        if mb.design != F.CONFIRMATORY_DESIGN:
            raise InferenceStop("non_confirmatory_design", f"{mb.test_id}: design {mb.design!r}")
        if mb.candidate not in F.SELECTABLE_CANDIDATES:
            raise InferenceStop("non_selectable_candidate", f"{mb.test_id}: candidate {mb.candidate!r}")
        if type(mb.n) is not int or mb.n < spec.min_n_confirmatory:
            raise InferenceStop("insufficient_evaluation_steps", f"{mb.test_id}: n = {mb.n!r}")
        if not (isinstance(mb.p_raw, float) and math.isfinite(mb.p_raw) and 0.0 <= mb.p_raw <= 1.0):
            raise InferenceStop("invalid_p_value", f"{mb.test_id}: {mb.p_raw!r}")
        seen[mb.test_id] = mb
    if set(seen) != set(ids):
        missing = [i for i in ids if i not in seen]
        raise InferenceStop("incomplete_family", f"{len(seen)} of {F.FAMILY_SIZE} tests; missing {missing}")
    if len({mb.candidate for mb in seen.values()}) != 1:
        raise InferenceStop("mixed_candidates", "one selected candidate must serve the whole family")
    return tuple(seen[i] for i in ids)
