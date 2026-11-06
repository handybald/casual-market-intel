"""Expanding-window, nested walk-forward evaluation for design C (P2 §Y, §Z, §AA, §AB; P1 §4.3, §5.1-§5.3, §7, §8).

The schedule (membership, folds, completion assertions, training contract, validated boundary table) is the canonical
one derived by the target store from the frozen sample (schedule.py, targets.py); this module never builds its own.
For every canonical step, and for each model separately (F0 and F1 use identical T_k, V_k, grid, objective, tie rule
and guards; P1 §5.3 "Symmetry"):
  * standardize and fit on each T_k only, predict V_k for every λ, pooled MSE over all validation rows, select λ
    (largest within the tie band), standardize and refit on the outer training set, predict the observation at c,
    and persist the prediction -- targets come only from the step's store capability (outer set, T_k, V_k, k = 1..4);
  * only after both F0 and F1 are persisted is the target at c released, and the paired losses are formed (P1 §8).
No p-value, interval or test is computed here.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

import numpy as np

from src.research.predictive_value.inventory.errors import InventoryStop

from . import frozen as F
from .design import PairedDesign
from .frozen import PROTOCOL_SPEC, ProcedureSpec
from .ridge import Standardizer, fit_path, select_lambda
from .schedule import (Fold, FrozenSample, ObsKey, StepPlan, TrainingContractFailure, check_partition_and_roles,
                       plan_steps, validate_boundaries)
from .targets import TargetStore

_check_partition_and_roles = check_partition_and_roles
__all__ = ["Fold", "FrozenSample", "ObsKey", "StepPlan", "TrainingContractFailure", "check_partition_and_roles",
           "plan_steps", "validate_boundaries", "FitTrace", "LossRecord", "WalkForwardResult", "run_walkforward",
           "PanelSummary", "summarize"]


@dataclass(frozen=True)
class FitTrace:
    obs: ObsKey
    model: str
    fold_standardizers: Tuple[Standardizer, ...]
    fold_intercepts: Tuple[float, ...]   # training-only ȳ of each T_k
    objectives: Tuple[float, ...]
    lambda_index: int
    outer_standardizer: Standardizer


@dataclass(frozen=True)
class LossRecord:
    obs: ObsKey
    n_train: int
    lambda_index_f0: int
    lambda_index_f1: int
    yhat_f0: float
    yhat_f1: float
    yhat_g1: float                       # G1 constant historical baseline (descriptive; PD1 §G)
    y: float
    d: float                             # (Y - ŷ0)² - (Y - ŷ1)²  (P1 §8; positive favours F1)
    mae_diff: float                      # |Y - ŷ0| - |Y - ŷ1|   (P1 §8; secondary, descriptive)


@dataclass(frozen=True)
class WalkForwardResult:
    plans: Tuple[StepPlan, ...]
    losses: Tuple[LossRecord, ...]
    traces: Tuple[FitTrace, ...]


def _fit_model(plan: StepPlan, model: str, design: PairedDesign, targets: TargetStore,
               spec: ProcedureSpec) -> Tuple[float, int, float, FitTrace]:
    access = targets.session(plan.obs)                                 # the step's canonical capability
    if access.plan is not plan:
        raise InventoryStop("design_alignment", f"{plan.obs}: not the store's canonical plan")
    sq = np.zeros(len(spec.lambdas), dtype=np.float64)
    n_val = 0
    fold_st, fold_ybar = [], []
    for fd in plan.folds:
        path = fit_path(design.matrix(model, fd.train), access.fold_training(fd.block), spec)
        fold_st.append(path.standardizer)
        fold_ybar.append(path.intercept)
        y_val = np.asarray(access.validation(fd.block), dtype=np.float64)
        pred = path.predict(design.matrix(model, fd.validation))       # (len λ, |V_k|)
        with np.errstate(over="ignore", invalid="ignore"):
            sq += ((y_val[None, :] - pred) ** 2).sum(axis=1)
        n_val += len(fd.validation)
    objectives = sq / n_val                                            # non-finite values abort in select_lambda
    idx = select_lambda(objectives, spec)
    outer = fit_path(design.matrix(model, plan.train), access.outer_training(), spec)
    yhat = float(outer.predict(design.matrix(model, (plan.obs,)))[idx, 0])
    trace = FitTrace(plan.obs, model, tuple(fold_st), tuple(fold_ybar), tuple(float(v) for v in objectives), idx,
                     outer.standardizer)
    return yhat, idx, outer.intercept, trace


def run_walkforward(sample: FrozenSample, design: PairedDesign, targets: TargetStore,
                    spec: ProcedureSpec = PROTOCOL_SPEC) -> WalkForwardResult:
    if len(targets.ledger):                                            # one store, one ledger, one run
        raise InventoryStop("target_store_reused", "a target store already holds persisted predictions")
    if targets.spec != spec:
        raise InventoryStop("design_alignment", "the target store was built for another procedure specification")
    if targets.evaluation_keys != sample.evaluation_keys():
        raise InventoryStop("design_alignment", "the target store's evaluation observations differ from the sample's")
    plans = targets.plans()                                            # canonical; contract checked before any fit
    if plans != plan_steps(sample, spec):
        raise InventoryStop("design_alignment", "the target store was built from another sample")
    indexed = set(design.index)
    for p in plans:
        for k in (p.obs,) + p.train:
            if k not in indexed:
                raise InventoryStop("design_alignment", f"{k} has no design row")
    ledger = targets.ledger
    losses: List[LossRecord] = []
    traces: List[FitTrace] = []
    for p in plans:
        out = {}
        for m in F.MODELS:
            yhat, idx, ybar, tr = _fit_model(p, m, design, targets, spec)
            ledger.persist(p.obs, m, yhat, idx)
            out[m] = (yhat, idx, ybar)
            traces.append(tr)
        y = targets.evaluation(p.obs)                                  # released only after both are persisted
        (y0, i0, ybar0), (y1, i1, ybar1) = out[F.F0], out[F.F1]
        if ybar0 != ybar1:
            raise InventoryStop("design_alignment", f"{p.obs}: F0 and F1 trained on different targets")
        d = (y - y0) ** 2 - (y - y1) ** 2
        mae = abs(y - y0) - abs(y - y1)
        if not (math.isfinite(d) and math.isfinite(mae)):
            raise InventoryStop("non_finite_loss", str(p.obs))
        losses.append(LossRecord(p.obs, len(p.train), i0, i1, y0, y1, ybar0, y, d, mae))
    return WalkForwardResult(plans, tuple(losses), tuple(traces))


@dataclass(frozen=True)
class PanelSummary:
    family: str
    symbol: str
    age: int
    n_eval: int
    delta_l_hat: float                   # mean d (P1 §7-§8), a point estimate only
    mae_diff_mean: float


def summarize(losses: Sequence[LossRecord]) -> Tuple[PanelSummary, ...]:
    by: Dict[Tuple[str, str, int], List[LossRecord]] = {}
    for r in losses:
        by.setdefault((r.obs.family, r.obs.symbol, r.obs.age), []).append(r)
    out = []
    for f in F.FAMILIES:
        for s in F.SYMBOLS:
            for a in F.DECISION_AGES:
                rs = by.get((f, s, a), [])
                if rs:
                    n = len(rs)
                    out.append(PanelSummary(f, s, a, n, math.fsum(r.d for r in rs) / n,
                                            math.fsum(r.mae_diff for r in rs) / n))
    return tuple(out)
