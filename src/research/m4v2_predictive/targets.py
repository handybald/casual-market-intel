"""Sealed outcome store and the prediction ledger (P2 §U, §P, §Z; P1 §3, §5.1, §5.3, §7).

Target (P2 §U, inherited formula): Y(a) = C(a + 4) / C(a - 1) - 1, from the strict anchor bar b(a - 1) (§O) and the
strict endpoint bar b(a + 4) (§P). The target is never shortened, filled or forward-filled (P1 §3): a missing anchor or
endpoint on an input marked eligible is STOP, and a non-finite target aborts (P1 §2.4).

Capability model. The store is built from the frozen sample. It holds one value per ELIGIBLE FULL OBSERVATION
IDENTITY (cluster, family, symbol, age) -- CPI and Core CPI share a market target, but their keys are not
interchangeable -- and it derives the canonical walk-forward schedule itself (schedule.plan_steps: validated boundary
table, training contract, completion assertions). Callers never name keys, times or intervals:
  * `session(obs)` returns the capability of the canonical step whose evaluation observation is exactly `obs`;
  * `outer_training()`, `fold_training(k)` and `validation(k)` release the targets of the plan's own outer training set,
    T_k and V_k (k = 1..4 only), in canonical order. Each release re-checks the completion inequality
    τ_j + a + 5 min <= limit (P1 §5.1, §5.3) and refuses the WHOLE set if any member is an evaluation observation
    whose F0 and F1 predictions are not both persisted -- so an earlier step's target becomes training data only after
    that step was predicted (the frozen expanding-window chronology), whichever session asks;
  * `evaluation(obs)` releases a canonical evaluation target only after both of its predictions are persisted in the
    store's own append-only ledger, which accepts only canonical evaluation observations.
Every refusal is `TargetAccessRefused` (STOP-INTEGRITY). The feature builder never receives this store.
"""
from __future__ import annotations

import math
from typing import AbstractSet, Dict, FrozenSet, Iterable, Mapping, Optional, Tuple

from src.research.predictive_value.inventory.errors import InventoryStop

from . import frozen as F
from .frozen import PROTOCOL_SPEC, ProcedureSpec
from .schedule import FrozenSample, ObsKey, StepPlan, assert_complete, plan_steps
from .window import Window

__all__ = ["ObsKey", "TargetAccessRefused", "PredictionLedger", "TargetStore", "StepTargets", "target_value"]


class TargetAccessRefused(InventoryStop):
    def __init__(self, detail: str = ""):
        super().__init__("target_access_refused", detail)


def target_value(w: Window, a: int) -> float:
    if a not in F.DECISION_AGES:
        raise InventoryStop("unknown_decision_age", str(a))
    lo, hi = a - 1, a + F.HORIZON_MINUTES - 1                  # anchor a - 1 and endpoint a + 4
    if not (w.E(lo) and w.E(hi)):
        raise InventoryStop("missing_target_endpoint", f"{w.cluster_id}|{w.symbol}|a{a}: no fill is permitted")
    y = w.C(hi) / w.C(lo) - 1.0
    if not math.isfinite(y):
        raise InventoryStop("non_finite_target", f"{w.cluster_id}|{w.symbol}|a{a}")
    return y


class PredictionLedger:
    """Append-only record of persisted predictions of canonical evaluation observations, keyed by (obs, model)."""

    def __init__(self, allowed: Iterable[ObsKey]):
        self._allowed: FrozenSet[ObsKey] = frozenset(allowed)
        self._rows: Dict[Tuple[ObsKey, str], Tuple[float, int]] = {}

    def persist(self, obs: ObsKey, model: str, yhat: float, lambda_index: int) -> None:
        if obs not in self._allowed:
            raise TargetAccessRefused(f"{obs} is not a canonical evaluation observation")
        if model not in F.MODELS:
            raise InventoryStop("unknown_model", model)
        if (obs, model) in self._rows:
            raise InventoryStop("prediction_already_persisted", f"{obs} {model}")
        if not math.isfinite(yhat):
            raise InventoryStop("non_finite_prediction", f"{obs} {model}")
        self._rows[(obs, model)] = (yhat, lambda_index)

    def has_pair(self, obs: ObsKey) -> bool:
        return all((obs, m) in self._rows for m in F.MODELS)

    def get(self, obs: ObsKey, model: str) -> Tuple[float, int]:
        return self._rows[(obs, model)]

    def __len__(self) -> int:
        return len(self._rows)


class TargetStore:
    __slots__ = ("__values", "__sample", "__spec", "__evaluation", "__ledger", "__plans")

    def __init__(self, values: Mapping[ObsKey, float], sample: FrozenSample, spec: ProcedureSpec = PROTOCOL_SPEC):
        eligible = sample.eligible_keys()
        if set(values) != set(eligible):
            raise InventoryStop("target_store_invalid", "targets must cover exactly the eligible observations")
        ev = sample.evaluation_keys()
        object.__setattr__(self, "_TargetStore__values", dict(values))
        object.__setattr__(self, "_TargetStore__sample", sample)
        object.__setattr__(self, "_TargetStore__spec", spec)
        object.__setattr__(self, "_TargetStore__evaluation", ev)
        object.__setattr__(self, "_TargetStore__ledger", PredictionLedger(ev))
        object.__setattr__(self, "_TargetStore__plans", None)

    def __setattr__(self, name, value):
        raise AttributeError("TargetStore is sealed")

    @classmethod
    def build(cls, windows: Mapping[Tuple[str, str], Window], sample: FrozenSample,
              spec: ProcedureSpec = PROTOCOL_SPEC) -> "TargetStore":
        market: Dict[Tuple[str, str, int], float] = {}
        values: Dict[ObsKey, float] = {}
        for k in sorted(sample.eligible_keys()):
            mk = (k.cluster_id, k.symbol, k.age)
            if mk not in market:
                w = windows.get((k.cluster_id, k.symbol))
                if w is None:
                    raise InventoryStop("missing_window", f"{k.cluster_id}|{k.symbol}")
                market[mk] = target_value(w, k.age)
            values[k] = market[mk]                             # shared market target, distinct observation identity
        return cls(values, sample, spec)

    @property
    def ledger(self) -> PredictionLedger:
        return self.__ledger

    @property
    def spec(self) -> ProcedureSpec:
        return self.__spec

    @property
    def evaluation_keys(self) -> AbstractSet[ObsKey]:
        return self.__evaluation

    def instant(self, cluster_id: str) -> int:
        try:
            return self.__sample.instants()[cluster_id]
        except KeyError:
            raise InventoryStop("unknown_cluster", cluster_id) from None

    def plans(self) -> Tuple[StepPlan, ...]:
        """The canonical schedule (computed once, before any fit; contract failures abort here)."""
        if self.__plans is None:
            plans = plan_steps(self.__sample, self.__spec)
            if {p.obs for p in plans} != set(self.__evaluation):
                raise InventoryStop("design_alignment", "the schedule does not cover exactly the evaluation observations")
            object.__setattr__(self, "_TargetStore__plans", {p.obs: p for p in plans})
        return tuple(self.__plans.values())

    def session(self, obs: ObsKey) -> "StepTargets":
        if obs not in self.__evaluation:
            raise TargetAccessRefused(f"{obs} is not a canonical evaluation observation")
        self.plans()
        return StepTargets(self, self.__plans[obs])

    def __release(self, plan: StepPlan, part: str, block: Optional[int]) -> Tuple[float, ...]:
        """Release one canonical set of `plan`. `part` selects the set; no caller-provided key, time or interval."""
        if self.__plans is None or self.__plans.get(plan.obs) is not plan:
            raise TargetAccessRefused(f"{plan.obs}: not a store-issued plan")
        if part == "outer":
            keys, limit = plan.train, plan.cutoff_ns
        else:
            if type(block) is not int or not 1 <= block <= len(plan.folds):
                raise TargetAccessRefused(f"{plan.obs}: block {block!r} is not a canonical validation block")
            fd = plan.folds[block - 1]
            keys, limit = (fd.train, fd.start_ns) if part == "fold" else (fd.validation, plan.cutoff_ns)
        for k in keys:
            if k not in self.__values:                          # full identity, before any value lookup
                raise TargetAccessRefused(f"{k} is not an eligible observation")
            if k in self.__evaluation and not self.__ledger.has_pair(k):
                raise TargetAccessRefused(f"{plan.obs}: {k} is an evaluation observation that has not been predicted")
        assert_complete(self.__sample.instants(), keys, limit, f"{plan.obs} {part}")
        return tuple(self.__values[k] for k in keys)

    def evaluation(self, obs: ObsKey) -> float:
        if obs not in self.__evaluation:
            raise TargetAccessRefused(f"{obs} is not a canonical evaluation observation")
        if not self.__ledger.has_pair(obs):
            raise TargetAccessRefused(f"{obs}: both F0 and F1 predictions must be persisted first")
        return self.__values[obs]


class StepTargets:
    """Target capability of one canonical walk-forward step. It names no keys and accepts no times."""

    __slots__ = ("_store", "plan")

    def __init__(self, store: TargetStore, plan: StepPlan):
        object.__setattr__(self, "_store", store)
        object.__setattr__(self, "plan", plan)

    def __setattr__(self, name, value):
        raise AttributeError("StepTargets is read-only")

    @property
    def cutoff_ns(self) -> int:
        return self.plan.cutoff_ns

    def outer_training(self) -> Tuple[float, ...]:
        return self._store._TargetStore__release(self.plan, "outer", None)

    def fold_training(self, block: int) -> Tuple[float, ...]:
        return self._store._TargetStore__release(self.plan, "fold", block)

    def validation(self, block: int) -> Tuple[float, ...]:
        return self._store._TargetStore__release(self.plan, "validation", block)
