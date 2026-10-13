"""Eligibility, exclusions and the training/validation feasibility contract (§5.2-§5.3, §17.2 G-K, O).

No model is trained. Counts are computed per panel (family x symbol) at EVERY evaluation step at
which the panel predicts, and for EVERY inner fold; no step or fold is skipped or merged. Roles are
assigned from the shared boundary table only, so all observations of one release instant receive
the same role in every panel (§4.3 (b)).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from .bars import VALID
from .calendar import NS_PER_MIN, Block, CalendarResult, Cluster, Event
from .config import InventoryConfig
from .errors import GO_ELIGIBLE, NO_GO, QQQ_INFEASIBLE, InventoryStop


def family_reason(ev: Event, cfg: InventoryConfig) -> Tuple[bool, str]:
    """Frozen filters.usable_std_surprise semantics, checked in its own order:
    event_status == usable, then surprise_std_status == ok, then surprise_std notna (null or NaN fails)."""
    if ev.event_status != cfg.usable_event_status:
        return False, f"event_status:{'null' if ev.event_status is None else ev.event_status}"
    if ev.surprise_std_status != cfg.usable_surprise_std_status:
        return False, f"surprise_std_status:{'null' if ev.surprise_std_status is None else ev.surprise_std_status}"
    if not ev.surprise_value_usable:
        return False, "surprise_std_null"
    return True, "usable"


@dataclass(frozen=True)
class StepCounts:
    family: str
    symbol: str
    step_cluster_id: str
    n_train: int
    n_fold1_train: int
    n_val: Tuple[int, ...]
    contract_ok: bool


@dataclass(frozen=True)
class PanelSummary:
    family: str
    symbol: str
    n_eval: int
    n_train_first_step: Optional[int]
    min_n_train: Optional[int]
    min_fold1_train: Optional[int]
    min_val_block: Optional[int]
    contract_ok: bool
    n_eval_ok: bool
    panel_verdict: str


def panel_eligibility(cal: CalendarResult, bar_status: Dict[tuple, str], cfg: InventoryConfig):
    family_ok: Dict[Tuple[str, str], Tuple[bool, str, str]] = {}
    panel_ok: Dict[Tuple[str, str, str], bool] = {}
    for c in cal.clusters:
        for f in c.families:
            ev = cal.events_by_cluster[c.cluster_id][f]
            ok, reason = family_reason(ev, cfg)
            family_ok[(c.cluster_id, f)] = (ok, reason, ev.event_id)
            for s in cfg.symbols:
                panel_ok[(c.cluster_id, f, s)] = ok and bar_status[(c.cluster_id, s)] == VALID
    return family_ok, panel_ok


def blocks_by_step(blocks: Sequence[Block]) -> Dict[Tuple[str, str], List[Block]]:
    out: Dict[Tuple[str, str], List[Block]] = {}
    for b in blocks:
        out.setdefault((b.step_cluster_id, b.group), []).append(b)
    for key, bl in out.items():
        bl.sort(key=lambda x: x.block)
        if [x.block for x in bl] != list(range(1, len(bl) + 1)):
            raise InventoryStop("boundary_table_invalid", f"block numbering broken at {key}")
    return out


def check_target_completion(train_ns: Sequence[int], limit_ns: int, minutes: int, where: str) -> None:
    """Every training row's target (tau + a + 5 min, a <= 30) must complete by `limit_ns`."""
    for ns in train_ns:
        if ns + minutes * NS_PER_MIN > limit_ns:
            raise InventoryStop("target_completion_violation", f"{where}: a training target is incomplete at the cutoff")


def step_counts(clusters: Sequence[Cluster], panel_ok: Dict[Tuple[str, str, str], bool], blocks: Sequence[Block],
                cfg: InventoryConfig) -> List[StepCounts]:
    th = cfg.thresholds
    table = blocks_by_step(blocks)
    instant = {c.cluster_id: c.instant_ns for c in clusters}
    out: List[StepCounts] = []
    for f in cfg.families:
        g = cfg.group_of[f]
        for s in cfg.symbols:
            eligible = [c.instant_ns for c in clusters if panel_ok.get((c.cluster_id, f, s), False)]
            for c in clusters:
                if not (c.is_eval_step and panel_ok.get((c.cluster_id, f, s), False)):
                    continue
                cutoff = instant[c.cluster_id]
                train = [ns for ns in eligible if ns < cutoff]
                check_target_completion(train, cutoff, cfg.target_completion_minutes, f"{f}/{s} at {c.cluster_id}")
                bl = table.get((c.cluster_id, g))
                if bl is None or len(bl) != th.n_folds:
                    raise InventoryStop("boundary_table_invalid", f"missing blocks for {c.cluster_id}/{g}")
                fold1 = [ns for ns in train if ns < bl[0].start_ns]
                vals = []
                for b in bl:
                    if not (b.start_ns <= b.end_ns <= cutoff):
                        raise InventoryStop("boundary_table_invalid", f"block outside the cutoff at {c.cluster_id}")
                    t_k = [ns for ns in train if ns < b.start_ns]
                    v_k = [ns for ns in train if b.start_ns <= ns < b.end_ns]
                    check_target_completion(t_k, b.start_ns, cfg.target_completion_minutes,
                                            f"{f}/{s} at {c.cluster_id} fold {b.block}")
                    if set(t_k) & set(v_k):                         # §4.3 (c): no train/validation overlap
                        raise InventoryStop("fold_leakage", f"{f}/{s} at {c.cluster_id} fold {b.block}")
                    vals.append(len(v_k))
                ok = (len(train) >= th.n_min_train and len(fold1) >= th.min_fold1_train
                      and all(v >= th.min_val_block for v in vals))
                out.append(StepCounts(f, s, c.cluster_id, len(train), len(fold1), tuple(vals), ok))
    return out


def panel_summaries(counts: Sequence[StepCounts], cfg: InventoryConfig) -> List[PanelSummary]:
    th = cfg.thresholds
    out: List[PanelSummary] = []
    for f in cfg.families:
        for s in cfg.symbols:
            rows = [r for r in counts if r.family == f and r.symbol == s]
            n_eval = len(rows)
            contract_ok = all(r.contract_ok for r in rows)
            n_eval_ok = n_eval >= th.min_n_eval
            passed = contract_ok and n_eval_ok
            verdict = GO_ELIGIBLE if passed else (NO_GO if s == cfg.primary_symbol else QQQ_INFEASIBLE)
            out.append(PanelSummary(
                family=f, symbol=s, n_eval=n_eval,
                n_train_first_step=rows[0].n_train if rows else None,
                min_n_train=min(r.n_train for r in rows) if rows else None,
                min_fold1_train=min(r.n_fold1_train for r in rows) if rows else None,
                min_val_block=min(min(r.n_val) for r in rows) if rows else None,
                contract_ok=contract_ok, n_eval_ok=n_eval_ok, panel_verdict=verdict))
    return out


def overall_verdict(both_group_clusters: Sequence[str], panels: Sequence[PanelSummary]) -> Tuple[str, List[str]]:
    reasons: List[str] = []
    for cid in both_group_clusters:
        reasons.append(f"both_groups_at_cluster:{cid}")
    for p in panels:
        if p.panel_verdict == GO_ELIGIBLE:
            continue
        why = []
        if not p.n_eval_ok:
            why.append("n_eval")
        if not p.contract_ok:
            why.append("contract")
        tag = "no_go_panel" if p.panel_verdict == NO_GO else "qqq_infeasible_panel"
        reasons.append(f"{tag}:{p.family}:{p.symbol}:{'+'.join(why)}")
    no_go = bool(both_group_clusters) or any(p.panel_verdict == NO_GO for p in panels)
    return (NO_GO if no_go else GO_ELIGIBLE), sorted(reasons)
