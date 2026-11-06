"""Holm step-down adjustment of one validated confirmatory family (P1 §9; P2 §AC, §AD).

  sort by raw p ascending; exact ties ordered by test ID (P1 §9, PROPOSED: the canonical P1 §4.2 ID order);
  p̃_(k) = max_{j <= k} min(1, (13 - j) · p_(j))     (family size 12, ranks j = 1..12)
  reject H_(k) iff p̃_(k) <= 0.05.
Canonical representation (S2-E5, engineering, to be frozen at the S2 freeze): raw p-values are binary64; each product
(13 - j)·p_(j) is the IEEE-754 correctly rounded binary64 product (equal to the exact rational product rounded once),
min and the running max are exact on binary64 values, and the reported p̃ is that binary64 value. The decision compares
the REPORTED p̃ with the canonical binary64 of α = 1/20 (float(1/20) == 0.05) by <=, so reject is always consistent
with the reported p̃ and p̃ == 0.05 is rejected (the inclusive rule). No tolerance is involved. For candidate B,
p = k/2000 is published as float(k/2000); for every count k = 1..2000 and multiplier 1..12 the binary64 decision
equals the exact rule (13 - j)·k <= 100 (exhaustively verified in the tests), so the exact count decisions are
preserved. For exactly tied raw p the adjusted values and decisions do not depend on the tie order:
(13 - j)·p >= (12 - j)·p, so tied tests share one p̃. Output order: canonical P1 §4.2 test-ID order, with each test's
Holm rank.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence, Tuple

from . import frozen as F
from .family import FamilyMember, validate_family


@dataclass(frozen=True)
class HolmRow:
    test_id: str
    rank: int                  # position j in the sorted order (1-based)
    p_raw: float
    p_holm: float              # p̃, the canonical binary64 value
    reject: bool               # p_holm <= float(α)


def holm(symbol: str, members: Sequence[FamilyMember], spec: F.InferenceSpec = F.PROTOCOL_SPEC) -> Tuple[HolmRow, ...]:
    fam = validate_family(symbol, members, spec)
    alpha = float(spec.alpha)                             # canonical binary64 of 1/20: 0.05
    canon = {mb.test_id: i for i, mb in enumerate(fam)}
    ordered = sorted(fam, key=lambda mb: (mb.p_raw, canon[mb.test_id]))
    size = len(ordered)                                   # 12
    running = 0.0
    rows = {}
    for j, mb in enumerate(ordered, start=1):
        running = max(running, min(1.0, float(size + 1 - j) * mb.p_raw))
        rows[mb.test_id] = HolmRow(mb.test_id, j, mb.p_raw, running, running <= alpha)
    return tuple(rows[mb.test_id] for mb in fam)
