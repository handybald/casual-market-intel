"""Stage B: post-acquisition snapshot freeze (Appendix P4.8) and full re-verification (P4.6).

Freeze order (P4.8), `finalize`: (1) the engine has closed the attempt log, the supervision journal and the
interval record; (2) the accepted pages of COMPLETE intervals are normalized and the price-free inventory
projection is derived from exactly the normalized rows; (3)-(4) every check of verify.CHECKS is evaluated
FROM THE FILES ON DISK and the verdict is determined; (5) the snapshot manifest is written once as
canonical JSON; (6) final dataset fingerprint = "sha256:" + SHA-256(canonical manifest bytes); (7) only if
VERIFIED, the binding record and the dataset descriptor are written (identity.py).

Every manifest field that the supporting records determine (interval classification, operation counters,
budget flag, rate compliance, artifact identities, check results) is DERIVED by verify.evaluate; the only
facts taken from the run itself are its wall-clock bounds and the abort cause, and those are checked
against the records. Non-circularity: normalized files and the projection carry the preassigned
acquisition_id only; the manifest never carries the fingerprint; only the binding record and the descriptor
do, and they are not inputs to it.

TWO SEPARATE INTERFACES (the scientific boundary):
  * `verify_snapshot` -- STAGE-B FULL INTEGRITY VERIFICATION. It reads everything, including the
    price-bearing raw responses (solely to verify acquisition and normalization), re-derives the manifest
    and requires byte equality. It computes no target, predictor, outcome or eligibility. Its result
    (StageBVerification) does NOT admit the snapshot to research use; it is what the owner reviews before
    committing the separately bound Stage-B verification record.
  * `inventory.admit_for_inventory` -- the OUTCOME-FREE, METADATA-ONLY loader, which never reads a raw body
    or a normalized price column and requires the externally trusted fingerprint of that record.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Mapping, Optional

from . import contract as C
from .acquire import RunOutcome
from .errors import SnapshotNotVerified
from .identity import binding_bytes, descriptor_bytes, fingerprint_of
from .normalize import derive_outputs
from .serialize import json_bytes, parse_csv, sha256_bytes
from .store import Layout, write_once
from .universe import Universe
from .verify import CHECKS, Evaluation, evaluate

MANIFEST_SCHEMA_VERSION = 2
MODES = ("real", "synthetic")
__all__ = ["CHECKS", "MANIFEST_SCHEMA_VERSION", "SnapshotResult", "StageBVerification", "build_manifest", "finalize",
           "fingerprint_of", "run_record_of", "verify_snapshot"]


@dataclass
class SnapshotResult:
    verdict: str
    checks: Dict[str, bool]
    failures: Dict[str, str]
    manifest_path: Path
    manifest_sha256: str
    final_dataset_fingerprint: str
    binding_path: Optional[Path]
    descriptor_path: Optional[Path]


@dataclass(frozen=True)
class StageBVerification:
    """The result of a full Stage-B re-verification. Input to the owner-bound Stage-B record; NOT an
    admission to research use."""
    acquisition_id: str
    mode: str
    final_dataset_fingerprint: str
    manifest_sha256: str
    inventory_projection_sha256: str
    interval_record_sha256: str
    stage_a: Mapping[str, object]


def run_record_of(outcome: RunOutcome) -> Dict[str, object]:
    """The only run facts that no file carries: wall-clock bounds and the abort cause."""
    return {"started_utc": outcome.started_utc, "ended_utc": outcome.ended_utc, "abort": outcome.abort}


def build_manifest(recorded_stage_a: Mapping, run_record: Mapping, ev: Evaluation, mode: str) -> bytes:
    d = ev.derived
    manifest = {
        "manifest_schema_version": MANIFEST_SCHEMA_VERSION,
        "acquisition_id": C.ACQUISITION_ID,
        "acquisition_scope": C.ACQUISITION_SCOPE,
        "mode": mode,
        "stage_a": dict(recorded_stage_a),
        "run": {"started_utc": run_record.get("started_utc"), "ended_utc": run_record.get("ended_utc"),
                "abort": run_record.get("abort"), "attempt_budget": C.LIMITS["global_attempt_budget"],
                "budget_exhausted": d["budget_exhausted"], "operations": d["operations"],
                "rate_compliance": d["rate_compliance"]},
        "artifacts": dict(ev.artifacts),
        "intervals": d["intervals"],
        "verification": {"verdict": C.VERIFIED if ev.verified else C.NOT_VERIFIED,
                         "checks": {k: bool(ev.checks[k]) for k in CHECKS}, "failures": dict(ev.failures)},
    }
    return json_bytes(manifest)


def finalize(layout: Layout, universe: Universe, expected_stage_a: Mapping, recorded_stage_a: Mapping,
             outcome: RunOutcome, mode: str) -> SnapshotResult:
    """Stage B for a finished (possibly failed or aborted) acquisition. Writes, never overwrites."""
    if mode not in MODES:
        raise ValueError("mode")
    records = parse_csv(layout.interval_record.read_bytes(), C.INTERVAL_RECORD_HEADER)
    attempts = parse_csv(layout.attempt_log.read_bytes(), C.ATTEMPT_LOG_HEADER)
    by_id = {iv.interval_id: iv for iv in universe.intervals}
    try:                                                         # step 2: normalize COMPLETE intervals
        files, projection = derive_outputs(layout, by_id, attempts, records)
        for s, (data, _) in files.items():
            write_once(layout.normalized(s), data)
        write_once(layout.projection, projection)
    except Exception:  # noqa: BLE001 -- recorded by the raw_to_normalized check; never a partial success
        pass
    run_record = run_record_of(outcome)
    ev = evaluate(layout, universe, expected_stage_a, recorded_stage_a, run_record, mode, finalized=False,
                  outcome_record={"attempts_used": outcome.attempts_used, "operations": outcome.operations,
                                  "budget_exhausted": outcome.budget_exhausted})
    manifest = build_manifest(recorded_stage_a, run_record, ev, mode)
    write_once(layout.manifest, manifest)
    binding = descriptor = None
    if ev.verified:
        binding = layout.binding
        write_once(binding, binding_bytes(layout, manifest))
        descriptor = layout.descriptor
        write_once(descriptor, descriptor_bytes(layout, manifest, ev.artifacts["normalized"]))
    return SnapshotResult(C.VERIFIED if ev.verified else C.NOT_VERIFIED, ev.checks, ev.failures, layout.manifest,
                          sha256_bytes(manifest), fingerprint_of(manifest), binding, descriptor)


def _refuse(code: str, detail: str = "") -> None:
    raise SnapshotNotVerified(code, detail)


def _no_duplicates(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            _refuse("manifest_malformed", "duplicate key")
        out[k] = v
    return out


def read_manifest(layout: Layout) -> tuple:
    """(manifest bytes, parsed manifest) of a canonical, duplicate-free manifest; refuses anything else."""
    p = layout.manifest
    if not p.is_file() or p.is_symlink():
        _refuse("manifest_missing")
    mbytes = p.read_bytes()
    try:
        manifest = json.loads(mbytes.decode("utf-8"), object_pairs_hook=_no_duplicates)
    except (UnicodeDecodeError, ValueError):
        _refuse("manifest_malformed")
    if type(manifest) is not dict or json_bytes(manifest) != mbytes:
        _refuse("manifest_not_canonical")
    if manifest.get("manifest_schema_version") != MANIFEST_SCHEMA_VERSION or manifest.get("acquisition_id") != C.ACQUISITION_ID:
        _refuse("manifest_schema", "unexpected manifest schema or acquisition_id")
    if manifest.get("mode") not in MODES:
        _refuse("manifest_schema", "unknown mode")
    return mbytes, manifest


def verify_snapshot(root, universe: Universe, expected_stage_a: Mapping) -> StageBVerification:
    """STAGE-B FULL INTEGRITY VERIFICATION from disk (reads raw responses; see the module docstring)."""
    layout = Layout(Path(root))
    mbytes, manifest = read_manifest(layout)
    if (manifest.get("verification") or {}).get("verdict") != C.VERIFIED:
        _refuse("not_verified", "the snapshot verdict is NOT VERIFIED")
    run = manifest.get("run") or {}
    run_record = {k: run.get(k) for k in ("started_utc", "ended_utc", "abort")}
    stage_a = manifest.get("stage_a") or {}
    ev = evaluate(layout, universe, expected_stage_a, stage_a, run_record, manifest["mode"], finalized=True)
    if not ev.verified:
        _refuse("reverification_failed", "; ".join(f"{k}: {v}" for k, v in sorted(ev.failures.items())))
    if build_manifest(stage_a, run_record, ev, manifest["mode"]) != mbytes:
        _refuse("manifest_mismatch", "the manifest does not equal its re-derivation from the records")
    fp = fingerprint_of(mbytes)
    if fp.split(":", 1)[1].encode() in mbytes:
        _refuse("circular_fingerprint")
    for path, expected in ((layout.binding, binding_bytes(layout, mbytes)),
                           (layout.descriptor, descriptor_bytes(layout, mbytes, ev.artifacts["normalized"]))):
        if not path.is_file() or path.is_symlink() or path.read_bytes() != expected:
            _refuse("binding_mismatch", f"{layout.rel(path)} does not bind this manifest")
    return StageBVerification(C.ACQUISITION_ID, manifest["mode"], fp, sha256_bytes(mbytes),
                              ev.artifacts["inventory_projection"]["sha256"], ev.artifacts["interval_record"]["sha256"],
                              dict(stage_a))
