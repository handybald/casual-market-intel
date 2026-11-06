"""The canonical walk-forward schedule of design C (P2 §Y, §Z, §AB; P1 §4.3, §5.1-§5.3).

Inputs are the frozen sample (in S1: synthetic): the global scheduled calendar 𝒦 (v1 `Cluster`), the global boundary
table computed from 𝒦 alone (v1 `Block`, half-open [start, end)), and design-C panel_ok per (cluster, family, symbol).
Eligibility and the calendar are never recomputed or altered here; the boundary table is VERIFIED to be exactly the
frozen P1 §4.3 partition of the calendar (`validate_boundaries`).

For every panel (family f, symbol s) and age a -- each age is fitted separately -- and every outer step c with
panel_ok(c, f, s) (P1 §4.3 assertion (e)):
  * outer training set: the panel's eligible observations with instant < instant(c) (expanding window, P1 §5.1);
    every row must satisfy τ_j + a + 5 min <= instant(c) (asserted; a failure aborts);
  * inner folds k = 1..4 from the boundary rows (c, group(f)): T_k = training rows with instant < start_k,
    V_k = training rows with start_k <= instant < end_k; every row of T_k must satisfy τ_j + a + 5 min <= start_k;
  * the training contract n_train >= 24, |T_1| >= 12, |V_k| >= 2 (every k) is checked for every panel, age and step
    before any fit; a failure aborts (P1 §5.2, §5.3) -- a fold is never omitted, merged, shortened or re-bounded.
The resulting `StepPlan`s are the only source of target-access capabilities (targets.py).
"""
from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Dict, FrozenSet, List, Mapping, Sequence, Tuple

from src.research.predictive_value.inventory.calendar import Block, Cluster, compute_boundaries
from src.research.predictive_value.inventory.errors import InventoryStop
from src.research.predictive_value.inventory.feasibility import blocks_by_step

from . import frozen as F
from .frozen import PROTOCOL_SPEC, ProcedureSpec


@dataclass(frozen=True, order=True)
class ObsKey:
    """A decision-age observation (P1 §4.1): one (cluster, family, symbol, age). The full identity, always."""
    cluster_id: str
    family: str
    symbol: str
    age: int


class TrainingContractFailure(InventoryStop):
    def __init__(self, detail: str = ""):
        super().__init__("training_contract_failed", detail)


@dataclass(frozen=True)
class FrozenSample:
    clusters: Tuple[Cluster, ...]
    blocks: Tuple[Block, ...]
    panel_ok: Mapping[Tuple[str, str, str], bool]

    def __post_init__(self):
        ids = [c.cluster_id for c in self.clusters]
        if len(set(ids)) != len(ids):
            raise InventoryStop("calendar_invalid", "duplicate cluster_id")
        ns = [c.instant_ns for c in self.clusters]
        if any(b <= a for a, b in zip(ns, ns[1:])):
            raise InventoryStop("calendar_invalid", "clusters must be strictly increasing in instant")
        fams = {c.cluster_id: c.families for c in self.clusters}
        for c in self.clusters:
            if c.group not in F.GROUPS or any(F.GROUP_OF[f] != c.group for f in c.families):
                raise InventoryStop("calendar_invalid", f"{c.cluster_id}: a cluster belongs to exactly one group")
        for (cid, f, s), ok in self.panel_ok.items():
            if type(ok) is not bool or s not in F.SYMBOLS or f not in fams.get(cid, ()):
                raise InventoryStop("panel_ok_invalid", f"{cid}|{f}|{s}")

    def instants(self) -> Dict[str, int]:
        return {c.cluster_id: c.instant_ns for c in self.clusters}

    def eligible_keys(self) -> FrozenSet[ObsKey]:
        """Every eligible decision-age observation (panel_ok, all four ages)."""
        return frozenset(ObsKey(cid, f, s, a) for (cid, f, s), ok in self.panel_ok.items() if ok
                         for a in F.DECISION_AGES)

    def evaluation_keys(self) -> FrozenSet[ObsKey]:
        """Every eligible decision-age observation of an outer evaluation step (P1 §4.3 assertion (e))."""
        return frozenset(ObsKey(c.cluster_id, f, s, a) for c in self.clusters if c.is_eval_step
                         for f in c.families for s in F.SYMBOLS if self.panel_ok.get((c.cluster_id, f, s), False)
                         for a in F.DECISION_AGES)


def _invalid(detail: str) -> InventoryStop:
    return InventoryStop("boundary_table_invalid", detail)


def validate_boundaries(sample: FrozenSample, spec: ProcedureSpec = PROTOCOL_SPEC) -> None:
    """The supplied boundary table must be exactly the frozen P1 §4.3 partition of the sample's own scheduled calendar:
    for every outer step and group, K = 4 numbered, non-repeated, contiguous half-open blocks ending at the outer
    cutoff, and nothing else. The table is checked structurally and then compared row for row with the frozen
    `compute_boundaries` applied to the calendar; it is never accepted as its own proof. (Binding the real
    boundaries.csv to its frozen SHA-256 remains an obligation of the real runner.)"""
    k = spec.n_folds
    instant = sample.instants()
    eval_ids = [c.cluster_id for c in sample.clusters if c.is_eval_step]
    eval_set = set(eval_ids)
    seen: Dict[Tuple[str, str, int], Block] = {}
    for b in sample.blocks:
        key = (b.step_cluster_id, b.group, b.block)
        if b.step_cluster_id not in eval_set:
            raise _invalid(f"a block for {b.step_cluster_id}, which is not an outer evaluation step")
        if b.group not in F.GROUPS or not 1 <= b.block <= k:
            raise _invalid(f"block {key}: unknown group or block number")
        if key in seen:
            raise _invalid(f"block {key} is repeated")
        if not b.start_ns <= b.end_ns <= instant[b.step_cluster_id]:
            raise _invalid(f"block {key} is not a half-open interval inside the outer cutoff")
        seen[key] = b
    for c in eval_ids:
        for g in F.GROUPS:
            bl = [seen.get((c, g, i)) for i in range(1, k + 1)]
            if any(x is None for x in bl):
                raise _invalid(f"{c}/{g}: not exactly {k} blocks")
            for x, y in zip(bl, bl[1:]):
                if x.end_ns != y.start_ns:
                    raise _invalid(f"{c}/{g}: blocks {x.block} and {y.block} overlap or leave a gap")
            if bl[-1].end_ns != instant[c]:
                raise _invalid(f"{c}/{g}: the last block does not end at the outer cutoff")
    expected = compute_boundaries(sample.clusters, SimpleNamespace(thresholds=SimpleNamespace(n_folds=k),
                                                                   groups=F.GROUPS))
    as_rows = lambda bs: sorted((b.step_cluster_id, b.group, b.block, b.start_ns, b.end_ns) for b in bs)   # noqa: E731
    if as_rows(sample.blocks) != as_rows(expected):
        raise InventoryStop("boundary_table_mismatch", "the boundary table differs from the frozen P1 §4.3 partition "
                                                       "of the scheduled calendar")


@dataclass(frozen=True)
class Fold:
    block: int
    start_ns: int
    end_ns: int
    train: Tuple[ObsKey, ...]
    validation: Tuple[ObsKey, ...]


@dataclass(frozen=True)
class StepPlan:
    obs: ObsKey
    cutoff_ns: int
    train: Tuple[ObsKey, ...]
    folds: Tuple[Fold, ...]


def assert_complete(instants: Mapping[str, int], keys: Sequence[ObsKey], limit_ns: int, where: str = "") -> None:
    """P1 §5.1/§5.3: every training row needs τ_j + a + 5 min <= limit. Asserted; a failure aborts."""
    for k in keys:
        if instants[k.cluster_id] + (k.age + F.HORIZON_MINUTES) * F.NS_PER_MIN > limit_ns:
            raise InventoryStop("target_completion_violation", f"{where}: {k} is not complete at the cutoff")


def check_partition_and_roles(plans: Sequence[StepPlan]) -> None:
    """P1 §4.3 (b), (c): each fold's training set is everything before its block (T_k = T_1 ∪ V_1 ∪ ... ∪ V_{k-1}),
    the blocks partition the rest of the outer history, and every cluster has one role per (step, group, fold) in every
    panel and age -- so CPI and Core CPI (and SPY, QQQ, all ages) never disagree."""
    roles: Dict[Tuple[str, str, int, str], str] = {}
    for p in plans:
        acc = list(p.folds[0].train)
        for fd in p.folds:
            if list(fd.train) != acc:
                raise InventoryStop("fold_leakage", f"{p.obs} fold {fd.block}: T_k is not the history before block k")
            acc += list(fd.validation)
        if acc != list(p.train):
            raise InventoryStop("fold_leakage", f"{p.obs}: the folds do not partition the outer training history")
        g = F.GROUP_OF[p.obs.family]
        for fd in p.folds:
            for role, keys in (("train", fd.train), ("validation", fd.validation)):
                for k in keys:
                    if roles.setdefault((p.obs.cluster_id, g, fd.block, k.cluster_id), role) != role:
                        raise InventoryStop("fold_role_inconsistent", f"{k.cluster_id} at {p.obs.cluster_id} fold {fd.block}")


def plan_steps(sample: FrozenSample, spec: ProcedureSpec = PROTOCOL_SPEC) -> Tuple[StepPlan, ...]:
    """Every (panel, age, step) membership, with all target-completion assertions and the training contract,
    computed before any fit, in canonical P1 §4.2 order."""
    validate_boundaries(sample, spec)
    table = blocks_by_step(sample.blocks)
    instant = sample.instants()
    order = {c.cluster_id: i for i, c in enumerate(sample.clusters)}
    plans: List[StepPlan] = []
    failures: List[str] = []
    for f in F.FAMILIES:
        g = F.GROUP_OF[f]
        for s in F.SYMBOLS:
            eligible = [c for c in sample.clusters if sample.panel_ok.get((c.cluster_id, f, s), False)]
            for a in F.DECISION_AGES:
                for c in eligible:
                    if not c.is_eval_step:
                        continue
                    cutoff = c.instant_ns
                    train = tuple(ObsKey(t.cluster_id, f, s, a) for t in eligible if t.instant_ns < cutoff)
                    assert_complete(instant, train, cutoff, f"{f}/{s}/a{a} at {c.cluster_id}")
                    bl = table.get((c.cluster_id, g))
                    if bl is None or len(bl) != spec.n_folds:
                        raise InventoryStop("boundary_table_invalid", f"blocks for {c.cluster_id}/{g}")
                    folds = []
                    for b in bl:
                        t_k = tuple(k for k in train if instant[k.cluster_id] < b.start_ns)
                        v_k = tuple(k for k in train if b.start_ns <= instant[k.cluster_id] < b.end_ns)
                        if set(t_k) & set(v_k):                            # P1 §4.3 (c)
                            raise InventoryStop("fold_leakage", f"{f}/{s}/a{a} at {c.cluster_id} fold {b.block}")
                        assert_complete(instant, t_k, b.start_ns, f"{f}/{s}/a{a} at {c.cluster_id} fold {b.block}")
                        folds.append(Fold(b.block, b.start_ns, b.end_ns, t_k, v_k))
                    ok = (len(train) >= spec.n_min_train and len(folds[0].train) >= spec.min_fold1_train
                          and all(len(fd.validation) >= spec.min_val_block for fd in folds))
                    if not ok:
                        failures.append(f"{f}/{s}/a{a} at {c.cluster_id}: n_train {len(train)}, |T_1| "
                                        f"{len(folds[0].train)}, |V| {[len(fd.validation) for fd in folds]}")
                    plans.append(StepPlan(ObsKey(c.cluster_id, f, s, a), cutoff, train, tuple(folds)))
    if failures:
        raise TrainingContractFailure("; ".join(failures[:5]) + (f" (+{len(failures) - 5} more)" if len(failures) > 5 else ""))
    plans.sort(key=lambda p: (order[p.obs.cluster_id], F.FAMILIES.index(p.obs.family), F.SYMBOLS.index(p.obs.symbol),
                              p.obs.age))
    check_partition_and_roles(plans)
    return tuple(plans)
