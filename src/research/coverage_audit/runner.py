"""Coverage-audit orchestration (POST-INVENTORY DIAGNOSTIC; M4-I2-C2).

Entry points (importing runs nothing):
  run_synthetic_audit(fixture_root, out_dir, expected_inputs=None)   fixtures OUTSIDE the repository
  run_real_audit(out_dir, authorization_path)                        disabled without a separate,
                                                                     committed audit authorization
Order: refuse an existing output -> (real) authorization -> under the access guard: open + hash every
input once, verify bound identities, parse from those bytes (timestamps and symbol only) -> analyse ->
build manifest -> publish atomically (never overwrite). The original NO GO inventory is read-only
input; nothing here changes an eligibility rule, a verdict or an inventory artifact.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import pandas_market_calendars
import yaml

from src.data.market_exceptions import MarketExceptionRegistry, RegistryError

from . import contract as C
from .access import TimestampReader, access_guard, canonical_path, is_under, load_inputs, realpath
from .analysis import (SymbolIndex, coverage_domain, daily_rows, file_rows, offset_rows, parse_bar_status,
                       parse_calendar, window_rows)
from .authorization import authorize_real
from .errors import AuditError, AuditRefused, AuditStop, DataAccessDenied, OutputError
from .provenance import provenance_record
from .serialize import CSV_FILES, MANIFEST, csv_bytes, json_bytes, sha256_bytes
from .timegrid import calendar_version

CODE_ROOT = Path(__file__).resolve().parents[3]
_CALENDAR_PRELOADED = pandas_market_calendars.__version__   # imported before the access guard is active


@dataclass
class AuditResult:
    status: str
    reasons: List[str]
    out_dir: Path
    published: bool = False
    outputs: Dict[str, str] = field(default_factory=dict)


# --- publication --------------------------------------------------------------------------------------
def publish(out_dir: Path, files: Dict[str, bytes]) -> None:
    if os.path.lexists(out_dir):
        raise OutputError("output_exists", "the output directory already exists; outputs are never overwritten")
    parent = out_dir.parent
    try:
        parent.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=f".{out_dir.name}.partial-", dir=str(parent)))
    except OSError:
        raise OutputError("output_write_failed", "cannot create a staging directory") from None
    try:
        for name in sorted(n for n in files if n != MANIFEST) + ([MANIFEST] if MANIFEST in files else []):
            with open(staging / name, "xb") as fh:
                fh.write(files[name])
                fh.flush()
                os.fsync(fh.fileno())
        if sorted(os.listdir(staging)) != sorted(files) or \
                any(sha256_bytes((staging / n).read_bytes()) != sha256_bytes(b) for n, b in files.items()):
            raise OutputError("output_verification_failed", "staged outputs differ from the computed bytes")
        os.rename(staging, out_dir)
    except OutputError:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    except Exception as exc:                                      # noqa: BLE001 -- fail closed
        shutil.rmtree(staging, ignore_errors=True)
        raise OutputError("output_write_failed", type(exc).__name__) from None


# --- entry points ---------------------------------------------------------------------------------------
def run_synthetic_audit(fixture_root, out_dir, expected_inputs: Optional[Dict[str, str]] = None) -> AuditResult:
    root, repo = realpath(fixture_root), realpath(CODE_ROOT)
    out_dir = Path(out_dir)
    if not root.is_dir() or is_under(root, repo) or is_under(repo, root):
        return AuditResult(C.REFUSED, ["synthetic_root_invalid"], out_dir)
    return _execute(root, out_dir, expected_inputs, "synthetic", None)


def run_real_audit(out_dir, authorization_path) -> AuditResult:
    """Real mode. There is deliberately NO date/clock parameter: authorization validity is evaluated
    against the system's current New York date (authorization._today)."""
    out_dir = Path(out_dir)
    if os.path.lexists(out_dir):
        return AuditResult(C.REFUSED, ["output_exists"], out_dir)
    try:
        expected, ident = authorize_real(authorization_path, out_dir, CODE_ROOT)
    except AuditRefused as exc:
        return AuditResult(C.REFUSED, [exc.code], out_dir)
    return _execute(realpath(CODE_ROOT), out_dir, expected, "real", ident)


# --- execution --------------------------------------------------------------------------------------------
def _base_manifest(mode: str, auth: Optional[dict]) -> dict:
    return {"label": C.LABEL, "audit_version": C.AUDIT_VERSION, "audit_scope": C.AUDIT_SCOPE, "mode": mode,
            "authorization": auth, "code_fingerprint": provenance_record(CODE_ROOT),
            "original_inventory": dict(C.FROZEN_INVENTORY_REFERENCE, note="read-only input; verdict unchanged"),
            "parameters": {"window_offsets": [C.WINDOW_FIRST, C.WINDOW_LAST], "window_bar_count": 66,
                           "symbols": list(C.SYMBOLS), "bar_years": list(C.BAR_YEARS),
                           "allowed_bar_columns": list(C.ALLOWED_BAR_COLUMNS),
                           "expected_bar_column_names": sorted(C.EXPECTED_BAR_COLUMN_NAMES),
                           "ny_timezone": C.NY_TIMEZONE, "nyse_calendar": f"pandas_market_calendars {calendar_version()}",
                           "provider": C.PROVIDER, "feed": C.FEED}}


def _execute(root: Path, out_dir: Path, expected, mode: str, auth: Optional[dict]) -> AuditResult:
    if os.path.lexists(out_dir):
        return AuditResult(C.REFUSED, ["output_exists"], out_dir)
    if is_under(realpath(out_dir.parent) / out_dir.name, root / C.INVENTORY_RUN_DIR):
        return AuditResult(C.REFUSED, ["output_inside_original_inventory"], out_dir)
    inputs: List[dict] = []
    try:
        base = _base_manifest(mode, auth)
        try:
            allowed = [canonical_path(root, rel) for rel in C.input_paths()]
            with access_guard(allowed, [root / "data"]):
                blobs = load_inputs(root, C.input_paths(), expected)
                inputs = [{"bytes": len(blobs[r].data), "byte_sha256": blobs[r].sha256, "path": r}
                          for r in C.input_paths()]
                files, extra = _compute(blobs, mode)
        except DataAccessDenied:
            raise AuditStop("data_access_policy", "a non-allowlisted file open was refused") from None
        outputs = {n: sha256_bytes(b) for n, b in files.items()}
        status = C.INCONSISTENT if extra["inventory_consistency"]["mismatch"] else C.COMPLETE
        reasons = ["inventory_bar_status_disagreement"] if status == C.INCONSISTENT else []
        manifest = dict(base, inputs=inputs, outputs=outputs, status=status, status_reasons=reasons, **extra)
        files[MANIFEST] = json_bytes(manifest)
        publish(out_dir, files)
        return AuditResult(status, reasons, out_dir, True, outputs)
    except AuditStop as exc:
        try:
            manifest = dict(_base_manifest(mode, auth), inputs=inputs, outputs={}, status=C.STOP_INTEGRITY,
                            status_reasons=[exc.code])
            publish(out_dir, {MANIFEST: json_bytes(manifest)})
            return AuditResult(C.STOP_INTEGRITY, [exc.code], out_dir, True)
        except OutputError as out_exc:
            return AuditResult(C.EXECUTION_FAILED, [out_exc.code], out_dir)
    except OutputError as exc:
        return AuditResult(C.EXECUTION_FAILED, [exc.code], out_dir)
    except AuditError as exc:
        return AuditResult(exc.status, [exc.code], out_dir)
    except Exception as exc:                                       # noqa: BLE001 -- never COMPLETE on surprise
        return AuditResult(C.EXECUTION_FAILED, [f"unexpected_error:{type(exc).__name__}"], out_dir)


def _compute(blobs, mode: str):
    inv = {n: blobs[f"{C.INVENTORY_RUN_DIR}/{n}"] for n in C.INVENTORY_FILES}
    try:
        inv_manifest = json.loads(inv["manifest.json"].data.decode("utf-8"))
        recorded = inv_manifest["outputs"]
    except (UnicodeDecodeError, ValueError, KeyError, TypeError):
        raise AuditStop("malformed_inventory_artifact", "run-01 manifest is unreadable") from None
    for n in ("calendar.csv", "bar_status.csv"):
        if not isinstance(recorded, dict) or recorded.get(n) != inv[n].sha256:
            raise AuditStop("inventory_artifact_mismatch", f"{n} differs from the run-01 manifest")
    if mode == "real":
        ref = C.FROZEN_INVENTORY_REFERENCE
        if (inv["manifest.json"].sha256, inv["calendar.csv"].sha256, inv["bar_status.csv"].sha256) != \
                (ref["manifest_sha256"], ref["calendar_sha256"], ref["bar_status_sha256"]) or \
                inv_manifest.get("verdict") != ref["verdict"] or inv_manifest.get("estar_fingerprint") != ref["estar_fingerprint"]:
            raise AuditStop("inventory_artifact_mismatch", "run-01 differs from the frozen NO GO reference")
    research_end = (((inv_manifest.get("parameters") or {}).get("frozen_constants") or {}).get("scientific") or {}
                    ).get("research_end")
    if mode == "real" and research_end != C.FROZEN_RESEARCH_END:
        raise AuditStop("inventory_artifact_mismatch", "run-01 research_end differs from the frozen value")
    clusters = parse_calendar(inv["calendar.csv"].data)
    bar_status = parse_bar_status(inv["bar_status.csv"].data, clusters)
    try:
        registry = MarketExceptionRegistry.from_dict(yaml.safe_load(blobs[C.REGISTRY_PATH].data.decode("utf-8")),
                                                     C.REGISTRY_PATH)
    except (RegistryError, yaml.YAMLError, UnicodeDecodeError, ValueError, TypeError) as exc:
        raise AuditStop("registry_invalid", type(exc).__name__) from None

    per_file = []
    arrays: Dict[str, list] = {s: [] for s in C.SYMBOLS}
    for s in C.SYMBOLS:
        for y in C.BAR_YEARS:
            rel = C.BARS_TEMPLATE.format(symbol=s, year=y)
            bt = TimestampReader(blobs[rel]).timestamps(s)
            per_file.append((rel, s, y, blobs[rel].sha256, bt.ns))
            arrays[s].append(bt.ns)
    idx = {s: SymbolIndex.build(s, arrays[s]) for s in C.SYMBOLS}
    try:
        descriptor = json.loads(blobs[C.DESCRIPTOR_PATH].data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise AuditStop("coverage_domain_undefined", "dataset descriptor is unreadable") from None
    domain = coverage_domain(descriptor, research_end, {(s, y): blobs[C.BARS_TEMPLATE.format(symbol=s, year=y)].sha256
                                                        for s in C.SYMBOLS for y in C.BAR_YEARS},
                             C.BARS_TEMPLATE, C.BAR_YEARS,
                             C.FROZEN_MARKET_DATASET_FINGERPRINT if mode == "real" else None)
    outside = [c.cluster_id for c in clusters if not (domain.start <= c.ny_date <= domain.end)]
    if outside:
        raise AuditStop("calendar_outside_coverage_domain", f"{len(outside)} cluster(s) outside the declared domain")
    release_days: Dict[dt.date, str] = {}
    for c in clusters:
        release_days[c.ny_date] = ";".join(sorted(set(filter(None, release_days.get(c.ny_date, "").split(";"))) | {c.group}))

    windows, consistency = window_rows(clusters, idx, bar_status, registry)
    daily, profile, per_year, ood = [], [], {}, []
    for s in C.SYMBOLS:
        st = daily_rows(s, idx[s], domain, release_days, registry)
        daily += st.rows
        profile += st.profile
        ood += st.out_of_domain
        per_year[s] = st.per_year
    files = {"window_coverage.csv": csv_bytes("window_coverage.csv", windows),
             "offset_coverage.csv": csv_bytes("offset_coverage.csv", offset_rows(windows)),
             "daily_coverage.csv": csv_bytes("daily_coverage.csv", daily),
             "session_minute_profile.csv": csv_bytes("session_minute_profile.csv", profile),
             "file_inventory.csv": csv_bytes("file_inventory.csv", file_rows(per_file, per_year)),
             "out_of_domain_dates.csv": csv_bytes("out_of_domain_dates.csv", ood)}
    assert set(files) == set(CSV_FILES)
    extra = {"inventory_consistency": consistency,
             "coverage_domain": {"rule": "[descriptor.benchmark.requested_start, min(descriptor.benchmark.evaluation_end,"
                                         " run-01 research_end)]; NYSE sessions over that interval",
                                 "start": domain.start.isoformat(), "end": domain.end.isoformat(),
                                 "declared_end": domain.declared_end.isoformat(),
                                 "research_end": domain.research_end.isoformat(),
                                 "declared_years": list(domain.declared_years),
                                 "nyse_sessions": len(domain.sessions)},
             "counts": {"clusters": len(clusters), "windows": len(windows), "bar_files": len(per_file)},
             "inventory_artifacts_verified": {n: inv[n].sha256 for n in C.INVENTORY_FILES}}
    return files, extra
