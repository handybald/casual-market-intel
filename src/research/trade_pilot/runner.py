"""Trade-eligibility pilot orchestration (POST-INVENTORY DIAGNOSTIC; M4-I2-D3).

Entry points (importing runs nothing, sends nothing):
  run_synthetic_pilot(transport, out_dir)   an injected (fake) transport; output OUTSIDE the repository
  run_real_pilot(out_dir, authorization_path)
      disabled without a separate, committed pilot authorization; the only path that constructs the
      network transport or reads credentials (from the process environment, after authorization)
Order: refuse an existing output -> (real) authorization -> frozen specification -> (real) frozen
timestamp-audit cross-check -> credentials -> fetch the 60 frozen intervals in order -> classify ->
control gate -> preregistered criteria -> publish atomically (never overwrite). The original NO GO,
the inventory and the timestamp audit are read-only references; nothing here changes them.
"""
from __future__ import annotations

import csv
import io
import os
import shutil
import tempfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Mapping, Optional

from . import contract as C
from .authorization import authorize_real, is_under, realpath
from .classify import (COUNT_FIELDS, IntervalResult, classify, control_gate, evaluate_criteria, outcome_counts)
from .client import Credentials, RequestsTransport, TradesClient, Transport
from .errors import AccessDenied, IntervalIncomplete, OutputError, PilotError, PilotRefused, PilotStop
from .provenance import provenance_record
from .serialize import csv_bytes, encode_code, encode_codes, json_bytes, ratio, sha256_bytes
from .spec import ROLE_MISSING, Spec, load_spec, minute_text

CODE_ROOT = Path(__file__).resolve().parents[3]
MANIFEST = "manifest.json"
REQUEST_LOG = "request_log.csv"
HEADERS = {
    REQUEST_LOG: ("seq", "interval_id", "symbol", "page", "attempt", "http_status", "outcome", "n_trades",
                  "has_next_page", "next_token_sha256", "body_sha256", "body_bytes"),
    "trade_metadata.csv": ("interval_id", "minute_id", "t_utc", "edge_distance_ns", "x", "z", "conditions", "u", "i",
                           "mapped", "minute_rule", "category", "boundary_1s", "boundary_10s"),
    "minute_classification.csv": ("minute_id", "interval_id", "stratum", "cluster_id", "symbol", "offset", "minute_utc",
                                  "role", "stored_bar_present", "interval_complete", "interval_reason", *COUNT_FIELDS,
                                  "outer_edge_unobserved", "outcome", "reasons"),
    "stratum_summary.csv": ("stratum", "minute_class", "outcome", "n", "share_of_stratum_class"),
    "window_summary.csv": ("stratum", "cluster_id", "symbol", "n_missing", *C.MISSING_OUTCOMES, "n_control",
                           C.CONTROL_COMPATIBLE),
    "condition_summary.csv": ("symbol", "minute_class", "z", "conditions", "minute_rule", "category", "n_trades"),
}
OUTPUT_FILES = tuple(sorted(HEADERS)) + (MANIFEST,)


@dataclass
class PilotResult:
    status: str
    reasons: List[str]
    out_dir: Path
    published: bool = False
    outputs: Dict[str, str] = field(default_factory=dict)


# --- publication ------------------------------------------------------------------------------------------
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


# --- entry points ---------------------------------------------------------------------------------------------
def run_synthetic_pilot(transport: Transport, out_dir, clock=None, sleep=None, wall=None) -> PilotResult:
    out_dir = Path(out_dir)
    if is_under(realpath(out_dir.parent) / out_dir.name, realpath(CODE_ROOT)):
        return PilotResult(C.REFUSED, ["synthetic_output_inside_repository"], out_dir)
    return _execute(transport, Credentials("synthetic-key-id", "synthetic-secret"), out_dir, "synthetic", None,
                    clock, sleep, wall)


def run_real_pilot(out_dir, authorization_path, environ: Optional[Mapping[str, str]] = None) -> PilotResult:
    """Real mode. No date/clock parameter and no injectable transport."""
    out_dir = Path(out_dir)
    if os.path.lexists(out_dir):
        return PilotResult(C.REFUSED, ["output_exists"], out_dir)
    try:
        ident = authorize_real(authorization_path, out_dir, CODE_ROOT)
        verify_audit_reference(load_spec(CODE_ROOT), CODE_ROOT)
        creds = Credentials.from_environment(os.environ if environ is None else environ)
    except (PilotRefused, PilotStop) as exc:
        return PilotResult(C.REFUSED, [exc.code], out_dir)
    return _execute(RequestsTransport(), creds, out_dir, "real", ident, None, None, None)


def verify_audit_reference(spec: Spec, repo: Path) -> None:
    """Cross-check the frozen sample against the verified timestamp-audit window table (local file;
    hash-bound; diagnostic metadata only)."""
    rel = f"{C.TIMESTAMP_AUDIT_REFERENCE['run_dir']}/window_coverage.csv"
    try:
        data = (repo / rel).read_bytes()
    except OSError:
        raise PilotRefused("audit_reference_missing", rel) from None
    if sha256_bytes(data) != C.TIMESTAMP_AUDIT_REFERENCE["window_coverage_sha256"]:
        raise PilotRefused("audit_reference_mismatch", rel)
    rows = {(r["cluster_id"], r["symbol"]): r for r in csv.DictReader(io.StringIO(data.decode("utf-8")))}
    for w in spec.windows:
        r = rows.get((w.cluster_id, w.symbol))
        if r is None or r["group"] != w.group or r["missing_offsets"] != ";".join(map(str, w.missing)):
            raise PilotRefused("audit_reference_mismatch", f"{w.cluster_id}/{w.symbol} differs from the audit")


# --- execution ---------------------------------------------------------------------------------------------------
def _base_manifest(mode: str, auth: Optional[dict], spec_ids: Optional[dict]) -> dict:
    return {"label": C.LABEL, "pilot_version": C.PILOT_VERSION, "pilot_scope": C.PILOT_SCOPE, "mode": mode,
            "authorization": auth, "code_fingerprint": provenance_record(CODE_ROOT), "specification": spec_ids,
            "references": {"inventory": dict(C.FROZEN_INVENTORY_REFERENCE, note="read-only; verdict unchanged"),
                           "timestamp_audit": dict(C.TIMESTAMP_AUDIT_REFERENCE)},
            "parameters": {"endpoint": C.ENDPOINT, "feed": C.FEED, "symbols": list(C.SYMBOLS),
                           "expected_tape": C.EXPECTED_TAPE, "request_limits": C.REQUEST_LIMITS,
                           "boundary_ns": C.BOUNDARY_NS, "sensitivity_boundary_ns": C.SENSITIVITY_BOUNDARY_NS},
            "data_minimization": {"persisted_trade_fields": ["t", "x", "c", "i", "z", "u"],
                                  "never_persisted_or_used": ["p", "s"],
                                  "raw_response_bodies": "not stored or logged; SHA-256 and length only"}}


def _request_log_bytes(client: TradesClient) -> bytes:
    return csv_bytes(HEADERS[REQUEST_LOG], [(r.seq, r.interval_id, r.symbol, r.page, r.attempt, r.http_status,
                                            r.outcome, r.n_trades, r.has_next_page, r.next_token_sha256,
                                            r.body_sha256, r.body_bytes) for r in client.log])


def _execute(transport, creds, out_dir: Path, mode: str, auth, clock, sleep, wall) -> PilotResult:
    if os.path.lexists(out_dir):
        return PilotResult(C.REFUSED, ["output_exists"], out_dir)
    try:
        spec = load_spec(CODE_ROOT)
    except PilotStop as exc:
        return PilotResult(C.REFUSED, [exc.code], out_dir)
    kw = {k: v for k, v in (("clock", clock), ("sleep", sleep), ("wall", wall)) if v is not None}
    client = TradesClient(transport, creds, spec.intervals, **kw)
    base = _base_manifest(mode, auth, spec.identities)
    try:
        results: Dict[str, IntervalResult] = {}
        limit_hit = False
        for iv in spec.intervals:
            if limit_hit:
                results[iv.interval_id] = IntervalResult(False, "request_limit_reached")
                continue
            try:
                results[iv.interval_id] = IntervalResult(True, None, tuple(client.fetch_interval(iv)))
            except IntervalIncomplete as exc:
                results[iv.interval_id] = IntervalResult(False, exc.reason)
                limit_hit = exc.reason == "request_limit_reached"
        files = _outputs(spec, results, client)
        trade_rows, minutes = files.pop("_classified")
        gate = control_gate(minutes)
        status = C.COMPLETE if gate["passed"] else C.METHOD_CHECK_FAILED
        criteria = evaluate_criteria(minutes, gate["passed"])
        outputs = {n: sha256_bytes(b) for n, b in files.items()}
        intervals_incomplete = sorted(i for i, r in results.items() if not r.complete)
        manifest = dict(base, outputs=outputs, status=status,
                        status_reasons=[] if gate["passed"] else ["control_gate_failed"],
                        requests={"sent": client.requests_sent, "limit": C.REQUEST_LIMITS["max_requests"],
                                  "outcomes": dict(sorted(Counter(r.outcome for r in client.log).items()))},
                        counts={"intervals": len(spec.intervals), "intervals_incomplete": len(intervals_incomplete),
                                "minutes": len(minutes), "trades_retained": len(trade_rows)},
                        intervals_incomplete=intervals_incomplete, control_gate=gate,
                        missing_outcomes=outcome_counts(minutes, control=False),
                        control_outcomes=outcome_counts(minutes, control=True),
                        outcomes_by_stratum={s: {"label": C.STRATUM_LABELS[s],
                                                 "missing": outcome_counts([m for m in minutes if m.minute.window.stratum == s], False),
                                                 "control": outcome_counts([m for m in minutes if m.minute.window.stratum == s], True)}
                                             for s in C.STRATA},
                        preregistered_pilot_criteria=criteria,
                        interpretation=["report per stratum; the pooled 110 minutes are a stratified pilot sample, "
                                        "not a random sample of the dataset, and imply no dataset prevalence",
                                        "NO_REPORTED_TRADES means Alpaca returned no trade, not that none occurred",
                                        "APPARENTLY_ELIGIBLE_NO_BAR is a source-level observation, not an ingestion failure",
                                        "no criterion authorizes a methodology revision, a data repair or a change to "
                                        "the original NO GO"])
        files[MANIFEST] = json_bytes(manifest)
        publish(out_dir, files)
        return PilotResult(status, manifest["status_reasons"], out_dir, True, outputs)
    except (AccessDenied, PilotStop) as exc:
        try:
            files = {REQUEST_LOG: _request_log_bytes(client)}
            manifest = dict(base, outputs={REQUEST_LOG: sha256_bytes(files[REQUEST_LOG])}, status=exc.status,
                            status_reasons=[exc.code], requests={"sent": client.requests_sent})
            files[MANIFEST] = json_bytes(manifest)
            publish(out_dir, files)
            return PilotResult(exc.status, [exc.code], out_dir, True)
        except OutputError as out_exc:
            return PilotResult(C.EXECUTION_FAILED, [out_exc.code], out_dir)
    except OutputError as exc:
        return PilotResult(C.EXECUTION_FAILED, [exc.code], out_dir)
    except PilotError as exc:
        return PilotResult(exc.status, [exc.code], out_dir)
    except Exception as exc:                                       # noqa: BLE001 -- never COMPLETE on surprise
        return PilotResult(C.EXECUTION_FAILED, [f"unexpected_error:{type(exc).__name__}"], out_dir)


def _outputs(spec: Spec, results: Dict[str, IntervalResult], client: TradesClient) -> dict:
    trade_rows, minutes = classify(spec, results)
    mid = {(m.interval_id, m.start_ns): m for m in spec.minutes}
    role_class = {m.minute_id: ("control" if m.is_control else "missing") for m in spec.minutes}
    files = {REQUEST_LOG: _request_log_bytes(client)}
    trows = []
    for r in trade_rows:
        m = mid[(r.interval_id, r.minute_ns)]
        frac = r.trade.t_ns % 1_000_000_000
        t_text = minute_text(r.minute_ns)[:-3] + f"{(r.trade.t_ns % 60_000_000_000) // 1_000_000_000:02d}.{frac:09d}Z"
        trows.append((r.interval_id, m.minute_id, t_text, r.edge_distance_ns, encode_code(r.trade.x),
                      encode_code(r.trade.z), encode_codes(r.trade.c), encode_code(r.trade.u) if r.trade.u else None,
                      r.trade.i, r.mapped, r.rule, r.category, r.boundary, r.boundary_10s))
    files["trade_metadata.csv"] = csv_bytes(HEADERS["trade_metadata.csv"], trows)
    files["minute_classification.csv"] = csv_bytes(HEADERS["minute_classification.csv"], [
        (m.minute.minute_id, m.minute.interval_id, m.minute.window.stratum, m.minute.window.cluster_id,
         m.minute.window.symbol, m.minute.offset, minute_text(m.minute.start_ns), m.minute.role, m.minute.is_control,
         m.complete, m.interval_reason, *[m.counts[k] for k in COUNT_FIELDS], m.outer_edge_unobserved, m.outcome,
         ";".join(m.reasons) or None) for m in minutes])
    srows = []
    for s in C.STRATA:
        for cls, names in (("missing", C.MISSING_OUTCOMES), ("control", C.CONTROL_OUTCOMES)):
            group = [m for m in minutes if m.minute.window.stratum == s and (m.minute.role == ROLE_MISSING) == (cls == "missing")]
            c = Counter(m.outcome for m in group)
            for n in names:
                srows.append((s, cls, n, c.get(n, 0), ratio(c.get(n, 0), len(group))))
    files["stratum_summary.csv"] = csv_bytes(HEADERS["stratum_summary.csv"], srows)
    wrows = []
    for w in spec.windows:
        ms = [m for m in minutes if m.minute.window == w]
        miss = Counter(m.outcome for m in ms if not m.minute.is_control)
        ctrl = [m for m in ms if m.minute.is_control]
        wrows.append((w.stratum, w.cluster_id, w.symbol, sum(miss.values()), *[miss.get(n, 0) for n in C.MISSING_OUTCOMES],
                      len(ctrl), sum(m.outcome == C.CONTROL_COMPATIBLE for m in ctrl)))
    files["window_summary.csv"] = csv_bytes(HEADERS["window_summary.csv"], wrows)
    cond = Counter((mid[(r.interval_id, r.minute_ns)].window.symbol, role_class[mid[(r.interval_id, r.minute_ns)].minute_id],
                    encode_code(r.trade.z), encode_codes(r.trade.c), r.rule, r.category) for r in trade_rows)
    files["condition_summary.csv"] = csv_bytes(HEADERS["condition_summary.csv"],
                                               [(*k, n) for k, n in sorted(cond.items())])
    files["_classified"] = (trade_rows, minutes)
    return files
