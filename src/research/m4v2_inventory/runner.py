"""M4-v2 outcome-free inventory orchestration (methodology §AE, §AH; inherited v1 §4.3, §5, §17).

Entry points:
  run_synthetic_inventory(fixture, out_dir)          disposable synthetic fixtures only (tests)
  run_real_inventory(out_dir, authorization_path)    the real bound snapshot; refused unless a committed,
                                                     valid inventory execution authorization exists (none does)
Both funnel into `_execute`.

Processing order (asserted): inputs read (allowlisted, guarded; the snapshot only through the production admission)
-> scheduled calendar -> shared tables byte-identical to run-01 (§C, §Y) -> GLOBAL boundary table fingerprinted
before any eligibility (v1 §4.3 (4)) -> policy-C pairs (§M) -> eligibility A', B, C (§L) -> same-snapshot nesting
(§AE item 2) -> design-C panels (§W) -> §AB counts at every panel, step and fold -> verdict (§AG) -> outputs.
Nothing here reads a price, volume, return or surprise value, computes a feature, or fits a model.
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from src.research.predictive_value.inventory import calendar as V1CAL
from src.research.predictive_value.inventory import config as V1CFG
from src.research.predictive_value.inventory import feasibility as V1FEAS
from src.research.predictive_value.inventory import tables as V1T
from src.research.predictive_value.inventory.errors import (EXECUTION_FAILED, GO_ELIGIBLE, REFUSED, STOP_INTEGRITY,
                                                            DataAccessPolicyError, ExecutionRefused, InventoryStop,
                                                            OutputPublicationError)
from src.research.predictive_value.inventory.publish import publish
from src.research.predictive_value.inventory.serialize import parse_csv as v1_parse_csv

from . import eligibility as EL
from . import frozen as F
from . import outputs as O
from . import sources as SRC
from .provenance import provenance_record

log = logging.getLogger("m4v2.inventory")
STAGES = ("inputs_read", "calendar", "shared_tables_identical", "boundaries_fingerprinted", "pairs", "eligibility",
          "nesting", "panel_eligibility", "counts", "verdict")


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


def inherited_config(profile: str, registry_content_sha256: str) -> V1CFG.InventoryConfig:
    """The v1 configuration object carrying exactly the INHERITED constants (built by the v1 builder from the v1
    frozen module; no YAML file is involved). Only the inherited fields are consumed by the reused v1 functions."""
    raw = {"frozen_hashes": {"registry_content_sha256": registry_content_sha256}}
    return V1CFG._build(raw, profile, "src/research/m4v2_inventory/frozen.py", "0" * 64)


# --- entry points ----------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class SyntheticFixture:
    root: Path
    universe: object
    trusted: object                         # m4v2_acquisition.inventory.TrustedStageB (parsed fixture record)
    registry_content_sha256: str
    run01_sha256: Dict[str, str]
    non_session_dates: frozenset
    historical_binding: SRC.HistoricalBinding


def run_synthetic_inventory(fixture: SyntheticFixture, out_dir) -> InventoryResult:
    from src.research.m4v2_acquisition import inventory as INV
    out_dir, root = Path(out_dir), Path(os.path.realpath(fixture.root))
    for p in (root, Path(os.path.realpath(out_dir.parent))):
        if p == SRC.REPO_ROOT or SRC.REPO_ROOT in p.parents:
            return InventoryResult(REFUSED, ["synthetic_inside_repository"], out_dir)
    if set(fixture.run01_sha256) != set(F.RUN01_SHA256):
        return InventoryResult(REFUSED, ["synthetic_reference_set"], out_dir)
    trusted = fixture.trusted
    profile = SRC.Profile(
        name="synthetic", root=root, registry_content_sha256=fixture.registry_content_sha256,
        run01_sha256=dict(fixture.run01_sha256), trusted_acquisition_id=trusted.acquisition_id,
        trusted_fingerprint=trusted.final_dataset_fingerprint,
        admit=lambda: INV.admit_for_inventory(root, trusted, fixture.universe),
        historical_binding=lambda cfg: fixture.historical_binding,
        is_session=lambda d: d not in fixture.non_session_dates)
    return _execute(profile, out_dir, revalidate=None, authorization=None)


def run_real_inventory(out_dir, authorization_path, repo_root=None) -> InventoryResult:
    from src.research.m4v2_acquisition import inventory as INV
    from . import authorization as AUTH
    repo = Path(repo_root).resolve() if repo_root is not None else SRC.REPO_ROOT
    out_dir = Path(out_dir)
    try:
        authorization = AUTH.authorize_real(authorization_path, repo, out_dir)
    except ExecutionRefused as exc:
        return InventoryResult(REFUSED, [exc.code], out_dir)
    profile = SRC.Profile(
        name="real", root=repo, registry_content_sha256=F.REGISTRY_CONTENT_SHA256, run01_sha256=dict(F.RUN01_SHA256),
        trusted_acquisition_id=F.TRUSTED_ACQUISITION_ID, trusted_fingerprint=F.TRUSTED_FINGERPRINT,
        admit=lambda: INV.admit_bound_snapshot(repo),
        historical_binding=lambda cfg: SRC.load_c3_binding(repo, cfg), is_session=None)
    return _execute(profile, out_dir, revalidate=lambda: AUTH.authorize_real(authorization_path, repo, out_dir),
                    authorization=authorization)


# --- execution boundary ------------------------------------------------------------------------------------------------
def _base_manifest(profile: SRC.Profile, authorization) -> dict:
    return {"execution_authorization": authorization, "inventory_version": F.INVENTORY_VERSION,
            "manifest_version": F.MANIFEST_VERSION, "profile": profile.name,
            "protocol": dict(F.PROTOCOL), "problem_definition": dict(F.PROBLEM_DEFINITION),
            "recovery_amendment": dict(F.RECOVERY_AMENDMENT), "parameters": F.snapshot(),
            "code_fingerprint": provenance_record(SRC.REPO_ROOT)}


def _failed(code: str, out_dir: Path) -> InventoryResult:
    log.error("inventory EXECUTION-FAILED: %s", code)
    return InventoryResult(EXECUTION_FAILED, [code], out_dir)


def _execute(profile: SRC.Profile, out_dir: Path, revalidate, authorization) -> InventoryResult:
    """Revalidate (real) -> refuse an existing output -> compute -> manifest -> atomic publish. Nothing unexpected
    can produce GO-ELIGIBLE, and nothing partial is ever published."""
    if revalidate is not None:
        try:
            if revalidate() != authorization:
                return InventoryResult(REFUSED, ["authorization_changed"], out_dir)
        except ExecutionRefused as exc:
            return InventoryResult(REFUSED, [exc.code], out_dir)
    if os.path.lexists(out_dir):
        return InventoryResult(EXECUTION_FAILED, ["output_exists"], out_dir)
    stage = "compute"
    try:
        try:
            comp = _compute(profile)
        except (InventoryStop, DataAccessPolicyError) as exc:
            code = exc.code if isinstance(exc, InventoryStop) else "data_access_policy"
            log.error("inventory STOP-INTEGRITY: %s", code)
            stage = "stop_manifest"
            manifest = dict(_base_manifest(profile, authorization), estar_fingerprint=None, estar_id=None, inputs=[], outputs={},
                            trusted_snapshot=None, historical_binding=None, verdict=STOP_INTEGRITY,
                            verdict_reasons=[code])
            stage = "publish"
            publish(out_dir, {O.MANIFEST: O.json_bytes(manifest)}, [O.MANIFEST])
            return InventoryResult(STOP_INTEGRITY, [code], out_dir, published=True)
        stage = "manifest"
        files = dict(comp["files"])
        outputs = {n: O.sha256_bytes(b) for n, b in sorted(files.items())}
        fp = O.estar_fingerprint(outputs) if files else None
        eid = O.estar_id(fp) if (fp and comp["verdict"] == GO_ELIGIBLE) else None
        manifest = dict(_base_manifest(profile, authorization), estar_fingerprint=fp, estar_id=eid, inputs=comp["inputs"],
                        outputs=outputs, trusted_snapshot=comp["trusted_snapshot"],
                        historical_binding=comp["historical_binding"], accounting=comp["accounting"],
                        nesting_verified=comp["nesting_verified"], verdict=comp["verdict"],
                        verdict_reasons=comp["reasons"])
        files[O.MANIFEST] = O.json_bytes(manifest)
        stage = "publish"
        publish(out_dir, files, O.OUTPUT_FILES if fp else [O.MANIFEST])
    except OutputPublicationError as exc:
        return _failed(exc.code, out_dir)
    except Exception as exc:                                       # noqa: BLE001 -- never GO on surprise
        code = "unexpected_error" if stage == "compute" else f"{stage}_construction_failed"
        return _failed(f"{code}:{type(exc).__name__}", out_dir)
    return InventoryResult(comp["verdict"], comp["reasons"], out_dir, True, eid, fp, comp["accounting"], comp["stages"])


def _trusted_snapshot(adm, stage_b_sha) -> dict:
    sa = adm.stage_a
    auth = sa.get("authorization") or {}
    return {"acquisition_id": adm.acquisition_id, "final_dataset_fingerprint": adm.final_dataset_fingerprint,
            "manifest_sha256": adm.manifest_sha256, "stage_b_record_path": SRC.AC.STAGE_B_RECORD_PATH,
            "stage_b_record_sha256": stage_b_sha,
            "stage_a": {"calendar_sha256": sa.get("calendar_sha256"), "cluster_list_sha256": sa.get("cluster_list_sha256"),
                        "planned_interval_table_sha256": sa.get("planned_interval_table_sha256"),
                        "authorization_commit": auth.get("commit"), "authorization_sha256": auth.get("sha256"),
                        "stage_a_manifest_sha256": auth.get("stage_a_manifest_sha256"),
                        "stage_a_tag": auth.get("stage_a_tag")}}


def _compute(profile: SRC.Profile) -> dict:
    cfg = inherited_config(profile.name, profile.registry_content_sha256)
    stages: List[str] = []
    src = SRC.read_sources(profile, cfg)
    stages.append("inputs_read")
    cal = src.calendar
    stages.append("calendar")
    base = {"inputs": src.input_records, "accounting": src.accounting,
            "trusted_snapshot": _trusted_snapshot(src.admission, src.stage_b_record_sha256),
            "historical_binding": src.historical.record()}
    if cal.both_group_clusters:
        verdict, reasons = V1FEAS.overall_verdict(cal.both_group_clusters, [])
        return dict(base, files={}, verdict=verdict, reasons=reasons, stages=stages, nesting_verified=False)

    # shared tables (§C, §Y, §AH): byte-identical to the frozen run-01 tables
    family_ok = {(c.cluster_id, f): (*V1FEAS.family_reason(cal.events_by_cluster[c.cluster_id][f], cfg),
                                     cal.events_by_cluster[c.cluster_id][f].event_id)
                 for c in cal.clusters for f in c.families}
    boundaries_csv = V1T.render_boundaries(V1CAL.compute_boundaries(cal.clusters, cfg))
    shared = {"calendar.csv": V1T.render_calendar(cal.clusters), "unplaceable.csv": V1T.render_unplaceable(cal.unplaceable),
              "family_status.csv": V1T.render_family_status(cal.clusters, family_ok), "boundaries.csv": boundaries_csv}
    for name in F.SHARED_TABLES:
        if shared[name] != src.run01[name]:
            raise InventoryStop("shared_table_mismatch", name)
    if src.admission.stage_a.get("calendar_sha256") != O.sha256_bytes(shared["calendar.csv"]):
        raise InventoryStop("snapshot_calendar_mismatch", "the snapshot was not planned from the shared calendar")
    stages.append("shared_tables_identical")
    boundary_hash = O.sha256_bytes(boundaries_csv)
    stages.append("boundaries_fingerprinted")

    # policy-C pairs (§M) and eligibility (§L)
    is_session = profile.is_session or SRC.nyse_is_session([c.ny_date for c in cal.clusters])
    pairs, intervals = SRC.build_pairs(cal, src.admission, is_session, cfg)
    stages.append("pairs")
    obs = EL.evaluate_all([pairs[k] for k in sorted(pairs)], src.registry)
    stages.append("eligibility")
    EL.check_nesting(obs)
    stages.append("nesting")
    if stages.index("boundaries_fingerprinted") > stages.index("eligibility"):
        raise InventoryStop("processing_order", "boundaries must precede eligibility")

    # design C panels (§W) and the §AB contract (inherited v1 functions, unchanged)
    panel = design_c_panels(cal, {(c, s): obs[(c, s, F.DESIGN_C)].status for (c, s) in pairs}, boundaries_csv, cfg)
    if panel["family_ok"] != family_ok:
        raise InventoryStop("family_status_inconsistent", "family eligibility changed between stages")
    stages += ["panel_eligibility", "counts"]
    panel_ok, blocks, counts, panels = panel["panel_ok"], panel["blocks"], panel["counts"], panel["panels"]
    verdict, reasons = panel["verdict"], panel["reasons"]
    stages.append("verdict")
    if tuple(stages) != STAGES:
        raise InventoryStop("processing_order", "unexpected processing order")

    files = O.render_v1_tables(cal, family_ok, panel_ok, boundaries_csv, counts, panels, cfg)
    for d in F.DESIGNS:
        files[O.BAR_STATUS_FILES[d]] = O.render_bar_status(d, cal.clusters, obs)
    files["observation_detail.csv"] = O.render_observation_detail(cal.clusters, obs)
    files["existence_C.csv"] = O.render_existence_c(cal.clusters, obs, pairs)
    files["provenance_coverage.csv"] = O.render_provenance(cal.clusters, pairs, intervals, src.admission.acquisition_id)
    files["cross_version_reconciliation.csv"] = O.render_reconciliation(
        _reconciliation(cal, pairs, obs, intervals, src, cfg))
    files["status_summary.csv"] = O.render_status_summary(cal.clusters, obs, family_ok)
    files["diagnostics.csv"] = O.render_diagnostics(cal.clusters, obs, pairs)
    files["good_friday.csv"] = O.render_good_friday(cal.clusters, blocks, SRC.non_session_ids(pairs))
    if O.sha256_bytes(files["boundaries.csv"]) != boundary_hash:
        raise InventoryStop("boundary_hash_changed", "boundary table changed before publication")
    if set(files) != set(O.CSV_FILES):
        raise InventoryStop("output_format", "output set differs from the §AH contract")
    return dict(base, files=files, verdict=verdict, reasons=reasons, stages=stages, nesting_verified=True)


def design_c_panels(cal, bar_status_c, boundaries_csv: bytes, cfg) -> dict:
    """§W panel_ok_C(c, f, s) = family_ok(c, f) and bar_status_C(c, s) = valid; §AB at every panel, outer step and
    inner fold from the parsed shared boundary table (identical for SPY and QQQ); §AG verdict: NO GO if any SPY panel
    fails §AB (or a both-group cluster), QQQ-INFEASIBLE per failing QQQ panel. All inherited v1 functions."""
    family_ok, panel_ok = V1FEAS.panel_eligibility(cal, bar_status_c, cfg)
    blocks = V1T.parse_boundaries(boundaries_csv)
    counts = V1FEAS.step_counts(cal.clusters, panel_ok, blocks, cfg)
    if V1T.render_boundaries(blocks) != boundaries_csv:
        raise InventoryStop("boundary_hash_changed", "boundary table changed during panel construction")
    panels = V1FEAS.panel_summaries(counts, cfg)
    verdict, reasons = V1FEAS.overall_verdict([], panels)
    return {"family_ok": family_ok, "panel_ok": panel_ok, "blocks": blocks, "counts": counts, "panels": panels,
            "verdict": verdict, "reasons": reasons}


def _reconciliation(cal, pairs, obs, intervals, src: SRC.Sources, cfg) -> list:
    """§AH cross-version diagnostic (policy C): every (c, s) whose run-01 status differs from its A' status on the
    bound snapshot. Diagnostic only: never a STOP by itself. No explanation code is defined by the protocol beyond
    `unknown`, so none other is asserted."""
    old = {(r["cluster_id"], r["symbol"]): r["status"] for r in v1_parse_csv("bar_status.csv", src.run01["bar_status.csv"])}
    if set(old) != set(pairs):
        raise InventoryStop("run01_reference_mismatch", "run-01 bar_status does not cover the shared calendar")
    hb = src.historical
    rows = []
    for c in cal.clusters:
        for s in cfg.symbols:
            o, n = old[(c.cluster_id, s)], obs[(c.cluster_id, s, F.A_PRIME)].status
            if o == n:
                continue
            p, iv = pairs[(c.cluster_id, s)], intervals.get((c.cluster_id, s))
            old_bits = SRC.historical_pattern(src.historical_minutes[s], p.tau_s)
            new_bits = EL.reconciliation_pattern(p)
            for bits in (old_bits, new_bits):
                if len(bits) != F.WINDOW_LENGTH or set(bits) - {"0", "1"}:
                    raise InventoryStop("reconciliation_pattern_invalid", f"{c.cluster_id}|{s}")
            year_file = cfg.bar_path(s, c.ny_date.year)
            rows.append((c.cluster_id, s, hb.dataset_id, src.admission.acquisition_id, o, n, old_bits, new_bits,
                         f"dataset_fingerprint:{hb.dataset_fingerprint}|binding:{hb.source_path}@{hb.source_commit}"
                         f"|file_sha256:{hb.files[year_file]}",
                         f"interval:{iv.interval_id}:{p.retrieval}" if iv else f"interval:none:{p.retrieval}",
                         "unknown"))
    return rows
