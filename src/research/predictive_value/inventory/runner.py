"""Inventory orchestration: allowlisted inputs -> the nine canonical artifacts (§17).

Public entry points:
  run_synthetic_inventory(fixture_root, out_dir)     test / dry-run path (synthetic grant)
  run_real_inventory(out_dir, authorization_path)    real path; disabled without a valid authorization
Both funnel into `_execute`, which refuses to run without a valid grant (§ authorization.py).

Processing order (asserted): inputs read -> scheduled calendar -> GLOBAL boundary table built from
the calendar alone, serialized and fingerprinted -> bar status -> family/panel eligibility ->
per-panel counts from the parsed boundary table (identical bytes for SPY and QQQ) -> verdicts.
Nothing here trains a model or reads prices, returns or surprise values; importing runs nothing.
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import yaml

from src.data.market_exceptions import MarketExceptionRegistry, RegistryError

from . import frozen as F
from .access import (EVENT_ALLOWED_COLUMNS, EVENT_READ_COLUMNS, EVENT_SCHEMA, EVENT_VALIDITY_ONLY_COLUMNS,
                     ProjectedParquetReader, data_access_guard)
from .authorization import CODE_ROOT, REPO_ROOT, authorize_real, file_sha256, revalidate_grant, synthetic_grant
from .bars import bar_status_table, load_bar_minutes
from .calendar import build_calendar, compute_boundaries, reduce_events
from .config import InventoryConfig
from .errors import (EXECUTION_FAILED, GO_ELIGIBLE, REFUSED, STOP_INTEGRITY, DataAccessPolicyError,
                     ExecutionRefused, InventoryStop, OutputPublicationError)
from .feasibility import overall_verdict, panel_eligibility, panel_summaries, step_counts
from .paths import canonical_input
from .provenance import provenance_record
from .publish import publish
from .serialize import CSV_FILES, MANIFEST, OUTPUT_FILES, estar_fingerprint, estar_id, json_bytes, sha256_bytes
from .tables import (parse_boundaries, render_bar_status, render_boundaries, render_calendar, render_counts,
                     render_family_status, render_panel_eligibility, render_panel_summary, render_unplaceable)

log = logging.getLogger("m4.inventory")
MANIFEST_VERSION = 2
STAGES = ("inputs_read", "calendar", "boundaries_fingerprinted", "bar_status", "panel_eligibility", "counts", "verdict")


@dataclass
class InventoryResult:
    status: str
    reasons: List[str]
    out_dir: Path
    published: bool = False
    estar_id: Optional[str] = None
    estar_fingerprint: Optional[str] = None
    accounting: Dict[str, int] = field(default_factory=dict)
    stages: List[str] = field(default_factory=list)

    @property
    def verdict(self) -> str:
        return self.status


def run_synthetic_inventory(fixture_root, out_dir) -> InventoryResult:
    try:
        grant, cfg = synthetic_grant(fixture_root)
    except ExecutionRefused as exc:
        return InventoryResult(REFUSED, [exc.code], Path(out_dir))
    return _execute(grant, cfg, out_dir)


def run_real_inventory(out_dir, authorization_path) -> InventoryResult:
    try:
        grant, cfg = authorize_real(authorization_path)
    except ExecutionRefused as exc:
        return InventoryResult(REFUSED, [exc.code], Path(out_dir))
    return _execute(grant, cfg, out_dir)


def _base_manifest(cfg: InventoryConfig) -> dict:
    return {"code_fingerprint": provenance_record(CODE_ROOT, cfg.source_label, cfg.source_sha256),
            "inventory_version": F.INVENTORY_VERSION, "manifest_version": MANIFEST_VERSION,
            "parameters": {"configuration": {"path": cfg.source_label, "profile": cfg.profile,
                                             "sha256": cfg.source_sha256},
                           "frozen_constants": F.scientific_snapshot(),
                           "frozen_data_identity": dict(cfg.raw["frozen_hashes"])},
            "problem_definition": dict(F.PROBLEM_DEFINITION), "protocol": dict(F.PROTOCOL)}


def _failed(code: str, out_dir: Path, stages=None) -> InventoryResult:
    log.error("inventory EXECUTION-FAILED: %s", code)
    return InventoryResult(EXECUTION_FAILED, [code], out_dir, stages=list(stages or []))


def _execute(grant, cfg: InventoryConfig, out_dir) -> InventoryResult:
    """The execution boundary. Order: revalidate grant + configuration -> refuse an existing output ->
    compute -> build manifest -> publish atomically. Every step after revalidation runs inside a
    structured failure boundary: nothing unexpected can produce GO-ELIGIBLE, and nothing partial is
    ever published."""
    out_dir = Path(out_dir)
    try:
        cfg = revalidate_grant(grant, cfg)
    except ExecutionRefused as exc:
        return InventoryResult(REFUSED, [exc.code], out_dir)
    except Exception as exc:                                       # noqa: BLE001
        return _failed(f"revalidation_error:{type(exc).__name__}", out_dir)
    if os.path.lexists(out_dir):
        return InventoryResult(EXECUTION_FAILED, ["output_exists"], out_dir)
    stage = "compute"
    try:
        try:
            comp = _compute(Path(grant.root), cfg, grant)
        except (InventoryStop, DataAccessPolicyError) as exc:
            code = exc.code if isinstance(exc, InventoryStop) else "data_access_policy"
            log.error("inventory STOP-INTEGRITY: %s", code)
            stage = "stop_manifest"
            manifest = dict(_base_manifest(cfg), estar_fingerprint=None, estar_id=None, inputs=[], outputs={},
                            verdict=STOP_INTEGRITY, verdict_reasons=[code])
            payload = {MANIFEST: json_bytes(manifest)}
            stage = "publish"
            publish(out_dir, payload, [MANIFEST])
            return InventoryResult(STOP_INTEGRITY, [code], out_dir, published=True)
        stage = "manifest"
        files = dict(comp["files"])
        outputs = {n: sha256_bytes(b) for n, b in files.items()}
        fp = estar_fingerprint(outputs) if set(outputs) == set(CSV_FILES) else None
        eid = estar_id(fp) if (fp and comp["verdict"] == GO_ELIGIBLE) else None
        manifest = dict(_base_manifest(cfg), estar_fingerprint=fp, estar_id=eid, inputs=comp["inputs"],
                        outputs=outputs, verdict=comp["verdict"], verdict_reasons=comp["reasons"])
        files[MANIFEST] = json_bytes(manifest)
        stage = "publish"
        publish(out_dir, files, OUTPUT_FILES if fp else [MANIFEST])
    except OutputPublicationError as exc:
        return _failed(exc.code, out_dir)
    except Exception as exc:                                       # noqa: BLE001 -- never GO on surprise
        code = "unexpected_error" if stage == "compute" else f"{stage}_construction_failed"
        return _failed(f"{code}:{type(exc).__name__}", out_dir)
    log.info("inventory verdict %s (%d reasons)", comp["verdict"], len(comp["reasons"]))
    return InventoryResult(comp["verdict"], comp["reasons"], out_dir, True, eid, fp, comp["accounting"], comp["stages"])


def _resolve_inputs(root: Path, cfg: InventoryConfig) -> Dict[str, Path]:
    resolved = {rel: canonical_input(root, rel) for rel in cfg.input_paths()}
    for rel, p in resolved.items():
        if not p.is_file():
            raise InventoryStop("missing_input_file", f"{rel} does not exist")
    return resolved


def _compute(root: Path, cfg: InventoryConfig, grant) -> dict:
    stages: List[str] = []
    inputs = _resolve_inputs(root, cfg)
    with data_access_guard(inputs.values(), [root / "data", REPO_ROOT / "data"]):
        records = [{"byte_sha256": file_sha256(inputs[rel]), "path": rel} for rel in sorted(inputs)]
        if grant.expected_input_byte_sha256 is not None:
            if tuple((r["path"], r["byte_sha256"]) for r in records) != grant.expected_input_byte_sha256:
                raise InventoryStop("input_identity_mismatch", "input files differ from the authorized identities")
        try:
            with open(inputs[cfg.research_config], "r", encoding="utf-8") as fh:
                research = yaml.safe_load(fh)
        except (yaml.YAMLError, UnicodeDecodeError):
            raise InventoryStop("malformed_yaml", cfg.research_config) from None
        end = str(((research or {}).get("split") or {}).get("research_end")) if isinstance(research, dict) else None
        if end != cfg.research_end.isoformat():
            raise InventoryStop("research_end_mismatch", "split.research_end differs from the frozen research end")
        try:
            registry = MarketExceptionRegistry.load(inputs[cfg.exception_registry])
        except (RegistryError, yaml.YAMLError, UnicodeDecodeError, ValueError, TypeError) as exc:
            raise InventoryStop("registry_invalid", type(exc).__name__) from None
        content = registry.content_sha256()
        if content != cfg.registry_content_sha256:
            raise InventoryStop("registry_hash_mismatch", "registry content SHA-256 differs from the bound value")
        for r in records:
            if r["path"] == cfg.exception_registry:
                r["verified_content_sha256"] = content
        reader = ProjectedParquetReader(inputs[cfg.event_table], "event_table", EVENT_ALLOWED_COLUMNS,
                                        EVENT_VALIDITY_ONLY_COLUMNS, EVENT_SCHEMA)
        table = reader.read(EVENT_READ_COLUMNS)
        usable, valid_nan = reader.validity_flags("surprise_std")
        minutes = {s: load_bar_minutes(inputs, cfg, s) for s in cfg.symbols}
    stages.append("inputs_read")

    events, out_of_scope = reduce_events(table, usable, cfg, valid_nan)
    del table, usable, valid_nan
    cal = build_calendar(events, cfg, out_of_scope)
    stages.append("calendar")
    placed = sum(len(v) for v in cal.events_by_cluster.values())
    accounting = {"in_scope_events": len(events), "placed_in_calendar": placed, "unplaceable": len(cal.unplaceable),
                  "after_research_end": len(cal.after_research_end),
                  "in_both_group_clusters": len(events) - placed - len(cal.unplaceable) - len(cal.after_research_end),
                  "out_of_scope_events": out_of_scope}
    log.info("event accounting: %s", accounting)
    if cal.both_group_clusters:
        # Unsupported structure: the scheduled calendar is ill-defined, so no E* tables are produced.
        verdict, reasons = overall_verdict(cal.both_group_clusters, [])
        return {"files": {}, "verdict": verdict, "reasons": reasons, "accounting": accounting, "inputs": records,
                "stages": stages}

    # §4.3 (4): the GLOBAL boundary table, from the scheduled calendar alone, before any eligibility.
    boundaries_csv = render_boundaries(compute_boundaries(cal.clusters, cfg))
    boundary_hash = sha256_bytes(boundaries_csv)
    stages.append("boundaries_fingerprinted")

    bar_status = bar_status_table(cal.clusters, minutes, registry, cfg)
    stages.append("bar_status")
    if stages.index("boundaries_fingerprinted") > stages.index("bar_status"):
        raise InventoryStop("processing_order", "boundaries must precede eligibility")
    family_ok, panel_ok = panel_eligibility(cal, bar_status, cfg)
    stages.append("panel_eligibility")

    shared = parse_boundaries(boundaries_csv)          # every panel (SPY and QQQ) reads this one table
    counts = step_counts(cal.clusters, panel_ok, shared, cfg)
    if sha256_bytes(boundaries_csv) != boundary_hash or sha256_bytes(render_boundaries(shared)) != boundary_hash:
        raise InventoryStop("boundary_hash_changed", "boundary table changed during panel construction")
    stages.append("counts")
    panels = panel_summaries(counts, cfg)
    verdict, reasons = overall_verdict([], panels)
    stages.append("verdict")
    if tuple(stages) != STAGES:
        raise InventoryStop("processing_order", "unexpected processing order")

    files = {"calendar.csv": render_calendar(cal.clusters), "unplaceable.csv": render_unplaceable(cal.unplaceable),
             "bar_status.csv": render_bar_status(cal.clusters, bar_status, cfg),
             "family_status.csv": render_family_status(cal.clusters, family_ok),
             "panel_eligibility.csv": render_panel_eligibility(cal.clusters, panel_ok, cfg),
             "boundaries.csv": boundaries_csv, "counts.csv": render_counts(counts, cfg),
             "panel_summary.csv": render_panel_summary(panels)}
    return {"files": files, "verdict": verdict, "reasons": reasons, "accounting": accounting, "inputs": records,
            "stages": stages}
