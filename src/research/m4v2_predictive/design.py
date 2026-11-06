"""Paired F0/F1 design over one canonical observation index (PD2 §12; P2 §S, §AA; P1 §2.2, §4.2, §5.3, §7).

F0 = (Q*, U*, M*(a)); F1 = (Q*, U*, M*(a), S). Both read the same `FeatureRow` objects and the same index, so their
rows, order, targets and membership cannot diverge: F0's matrix is, by construction and by assertion, the first three
columns of F1's. Only F1 receives S, the frozen standardized surprise of the observation's own family (P2 §T).
CPI and Core CPI observations of one cluster-symbol share one window and therefore one FeatureRow; they differ only
in S (P1 §4.1-§4.3: one price path per cluster and symbol).
"""
from __future__ import annotations

import math
from typing import Dict, Iterable, Mapping, Sequence, Tuple

import numpy as np

from src.research.predictive_value.inventory.errors import InventoryStop

from . import frozen as F
from .features import FeatureRow, build_features
from .schedule import ObsKey
from .window import DecisionView, Window

_FAMILY_ORDER = {f: i for i, f in enumerate(F.FAMILIES)}
_SYMBOL_ORDER = {s: i for i, s in enumerate(F.SYMBOLS)}


def canonical_sort_key(obs: ObsKey, instant_ns: int) -> Tuple[int, int, int, int]:
    """P1 §4.2: cluster instant, then family, then symbol, then age."""
    return (instant_ns, _FAMILY_ORDER[obs.family], _SYMBOL_ORDER[obs.symbol], obs.age)


class PairedDesign:
    def __init__(self, rows: Mapping[ObsKey, FeatureRow], surprise: Mapping[ObsKey, float],
                 instants: Mapping[str, int]):
        if set(rows) != set(surprise):
            raise InventoryStop("design_alignment", "feature rows and surprise values cover different observations")
        for k, r in rows.items():
            if (r.cluster_id, r.symbol, r.age) != (k.cluster_id, k.symbol, k.age):
                raise InventoryStop("design_alignment", f"feature row of {k} belongs to another observation")
            s = surprise[k]
            if type(s) is not float or not math.isfinite(s):        # P1 §2.4: non-finite S aborts
                raise InventoryStop("non_finite_surprise", str(k))
        self._rows = dict(rows)
        self._s = dict(surprise)
        self._instants = dict(instants)
        self.index: Tuple[ObsKey, ...] = tuple(sorted(rows, key=lambda k: canonical_sort_key(k, self._instants[k.cluster_id])))

    def instant(self, obs: ObsKey) -> int:
        return self._instants[obs.cluster_id]

    def feature_row(self, obs: ObsKey) -> FeatureRow:
        return self._rows[obs]

    def matrix(self, model: str, keys: Sequence[ObsKey]) -> np.ndarray:
        """Rows in the given key order; columns FEATURES_OF[model]."""
        if model not in F.MODELS:
            raise InventoryStop("unknown_model", model)
        out = np.empty((len(keys), len(F.FEATURES_OF[model])), dtype=np.float64)
        for i, k in enumerate(keys):
            r = self._rows[k]
            out[i, 0:3] = r.values()
            if model == F.F1:
                out[i, 3] = self._s[k]
        return out

    def paired(self, keys: Sequence[ObsKey]) -> Tuple[np.ndarray, np.ndarray]:
        x0, x1 = self.matrix(F.F0, keys), self.matrix(F.F1, keys)
        if x0.shape[0] != x1.shape[0] or not np.array_equal(x0, x1[:, :3]):
            raise InventoryStop("design_alignment", "F0 is not the price-feature block of F1")
        return x0, x1


def build_design(windows: Mapping[Tuple[str, str], Window], eligible: Iterable[Tuple[str, str, str]],
                 surprise: Mapping[Tuple[str, str], float], instants: Mapping[str, int]) -> PairedDesign:
    """eligible: (cluster_id, family, symbol) with panel_ok; surprise: (cluster_id, family) -> S."""
    cache: Dict[Tuple[str, str, int], FeatureRow] = {}
    rows: Dict[ObsKey, FeatureRow] = {}
    s_of: Dict[ObsKey, float] = {}
    for c, f, s in sorted(set(eligible)):
        w = windows.get((c, s))
        if w is None:
            raise InventoryStop("missing_window", f"{c}|{s}")
        if (c, f) not in surprise:
            raise InventoryStop("missing_surprise", f"{c}|{f}")
        for a in F.DECISION_AGES:
            fr = cache.get((c, s, a))
            if fr is None:
                fr = cache[(c, s, a)] = build_features(DecisionView(w, a))
            k = ObsKey(c, f, s, a)
            rows[k] = fr
            s_of[k] = surprise[(c, f)]
    return PairedDesign(rows, s_of, instants)
