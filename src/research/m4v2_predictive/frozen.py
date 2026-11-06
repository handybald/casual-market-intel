"""Frozen S1 constants of the M4-v2 predictive core, each traced to its source.

Sources: P2 = docs/research/m4_v2_methodology_protocol.md (tag m4-v2-methodology-protocol -> 39be98f);
PD2 = docs/research/m4_v2_research_problem_definition.md; P1 = docs/research/m4_methodology_protocol_v1.md
(tag m4-methodology-protocol-v1 -> f7731b0), inherited by P2 §A "unchanged except where stated".

Numerical procedure values marked INHERITED-PROPOSED are the P1 PROPOSED values that P2 restates (§AA, §AB). P1 §22
requires them to be finalized in a committed calibration configuration before calibration execution; they are
therefore carried in `ProcedureSpec` (defaults = the protocol values) rather than hard-wired into the algorithms.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

from src.research.m4v2_inventory import frozen as D14

# --- scope (S1) ------------------------------------------------------------------------------------------------------
DESIGN = D14.DESIGN_C                               # P2 §J: design C is the sole confirmatory design
G = D14.G_OF[DESIGN]                                # = 4
N_MIN_CHAIN = D14.N_MIN[G]                          # P2 §R condition 4: n >= 15 for G = 4
MAX_GAP = G + 1                                     # P2 §R condition 3

# --- time alignment (P2 §E, §G, §O, §P; PD2 §10) --------------------------------------------------------------------
WINDOW: Tuple[int, int] = D14.WINDOW                # K_ext = [-35, 34]
WINDOW_LENGTH = D14.WINDOW_LENGTH                   # 70
DECISION_AGES: Tuple[int, ...] = D14.DECISION_AGES  # (1, 5, 15, 30)
HORIZON_MINUTES = D14.HORIZON_MINUTES               # Δ = 5
ANCHOR_OFFSETS = D14.ANCHOR_OFFSETS                 # a - 1
ENDPOINT_OFFSETS = D14.ENDPOINT_OFFSETS             # a + 4
CHAIN_RANGE = D14.CHAIN_RANGE                       # (-30, -1)
NS_PER_MIN = 60_000_000_000

# --- panels (PD2 §7-§9; P1 §4.1-§4.2) -------------------------------------------------------------------------------
FAMILIES: Tuple[str, ...] = ("CPI_MOM", "CORE_CPI_MOM", "NFP")      # P1 §4.2 family order
GROUP_OF: Dict[str, str] = {"CPI_MOM": "CPI", "CORE_CPI_MOM": "CPI", "NFP": "NFP"}
GROUPS: Tuple[str, ...] = ("CPI", "NFP")
SYMBOLS: Tuple[str, ...] = ("SPY", "QQQ")                          # P1 §4.2 symbol order

# --- models (PD2 §12; P2 §S, §AA) ----------------------------------------------------------------------------------
F0, F1 = "F0", "F1"
MODELS: Tuple[str, ...] = (F0, F1)
F0_FEATURES: Tuple[str, ...] = ("Q_star", "U_star", "M_star")
F1_FEATURES: Tuple[str, ...] = F0_FEATURES + ("S",)
FEATURES_OF: Dict[str, Tuple[str, ...]] = {F0: F0_FEATURES, F1: F1_FEATURES}


def lambda_grid(n_points: int = 25) -> Tuple[float, ...]:
    """P2 §AA / P1 §6.4: Λ = {10^(-3 + 6k/24) : k = 0..24}, ascending. 6k/24 = k/4 is exact in binary64."""
    return tuple(10.0 ** (-3.0 + 6.0 * k / 24.0) for k in range(n_points))


@dataclass(frozen=True)
class ProcedureSpec:
    """The inherited nested-ridge procedure parameters (P2 §AA, §AB; P1 §5.1-§5.3, §6.3-§6.6, §12.7(B))."""
    n_folds: int = 4                       # K = 4 inner folds (P2 §AA)
    n_min_train: int = 24                  # n_train >= 24 at every step (P2 §AB)          INHERITED-PROPOSED
    min_fold1_train: int = 12              # |T_1| >= 12                                  INHERITED-PROPOSED
    min_val_block: int = 2                 # |V_k| >= 2 for every k                       INHERITED-PROPOSED
    lambdas: Tuple[float, ...] = lambda_grid()
    tie_rel_tol: float = 1e-12             # largest λ with objective <= (1 + tol) * min (P1 §5.3, §6.5)
    sd_abs_tol: float = 1e-12              # abort if SD <= max(abs, rel * |mean|) (P1 §6.3)
    sd_rel_tol: float = 1e-4
    cond_max: float = 1e12                 # condition number of G + λI (P1 §6.6)
    gram_tol: float = 1e-12                # |G_ij| <= 1 + tol (P1 §12.7(B))
    eig_floor_fraction: float = 0.5        # eigenvalues of G + λI >= λ/2 (P1 §12.7(B))

    def __post_init__(self):
        if len(self.lambdas) < 1 or list(self.lambdas) != sorted(self.lambdas) or len(set(self.lambdas)) != len(self.lambdas):
            raise ValueError("the λ grid must be strictly ascending")
        if self.n_folds < 1:
            raise ValueError("n_folds must be positive")


PROTOCOL_SPEC = ProcedureSpec()
assert len(PROTOCOL_SPEC.lambdas) == 25 and PROTOCOL_SPEC.lambdas[0] == 1e-3 and PROTOCOL_SPEC.lambdas[-1] == 1e3
