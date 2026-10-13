"""Rendering of the canonical CSV artifacts (§17.2 L), shared by the runner and the E* verifier.

Each renderer fixes the frozen row order. The E* loader re-renders the derived tables (boundaries,
counts, panel summary) from the calendar and masks and compares bytes, so the stored files can
never be trusted on their own.
"""
from __future__ import annotations

from typing import Dict, List, Sequence, Tuple

from .calendar import Block, Cluster, datetime_to_ns, format_instant
from .config import InventoryConfig, parse_utc_instant
from .serialize import csv_bytes, parse_csv


def render_calendar(clusters: Sequence[Cluster]) -> bytes:
    return csv_bytes("calendar.csv", [(c.cluster_id, c.cluster_id, c.group, c.ny_date, ";".join(c.families),
                                       c.is_eval_step) for c in clusters])


def render_unplaceable(rows: Sequence[Tuple[str, str, str]]) -> bytes:
    return csv_bytes("unplaceable.csv", rows)


def render_bar_status(clusters, bar_status: Dict, cfg: InventoryConfig) -> bytes:
    return csv_bytes("bar_status.csv", [(c.cluster_id, s, bar_status[(c.cluster_id, s)])
                                        for c in clusters for s in cfg.symbols])


def render_family_status(clusters, family_ok: Dict) -> bytes:
    return csv_bytes("family_status.csv", [
        (c.cluster_id, f, family_ok[(c.cluster_id, f)][2], family_ok[(c.cluster_id, f)][0], family_ok[(c.cluster_id, f)][1])
        for c in clusters for f in c.families])


def render_panel_eligibility(clusters, panel_ok: Dict, cfg: InventoryConfig) -> bytes:
    return csv_bytes("panel_eligibility.csv", [(c.cluster_id, f, s, panel_ok[(c.cluster_id, f, s)])
                                               for c in clusters for f in c.families for s in cfg.symbols])


def render_boundaries(blocks: Sequence[Block]) -> bytes:
    return csv_bytes("boundaries.csv", [(b.step_cluster_id, b.group, b.block, format_instant(b.start_ns),
                                         format_instant(b.end_ns)) for b in blocks])


def parse_boundaries(data: bytes) -> List[Block]:
    return [Block(r["step_cluster_id"], r["group"], int(r["block"]),
                  datetime_to_ns(parse_utc_instant(r["block_start_utc"])),
                  datetime_to_ns(parse_utc_instant(r["block_end_utc"])))
            for r in parse_csv("boundaries.csv", data)]


def render_counts(counts, cfg: InventoryConfig) -> bytes:
    fam_rank = {f: i for i, f in enumerate(cfg.families)}
    ordered = sorted(counts, key=lambda r: (fam_rank[r.family], cfg.symbols.index(r.symbol), r.step_cluster_id))
    return csv_bytes("counts.csv", [(r.family, r.symbol, r.step_cluster_id, r.n_train, r.n_fold1_train, *r.n_val,
                                     r.contract_ok) for r in ordered])


def render_panel_summary(panels) -> bytes:
    return csv_bytes("panel_summary.csv", [(p.family, p.symbol, p.n_eval, p.n_train_first_step, p.min_n_train,
                                            p.min_fold1_train, p.min_val_block, p.contract_ok, p.n_eval_ok,
                                            p.panel_verdict) for p in panels])
