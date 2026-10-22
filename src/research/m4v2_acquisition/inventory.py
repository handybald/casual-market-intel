"""Outcome-free inventory admission: the METADATA-ONLY snapshot loader (P4.7 "Separation of price-bearing data").

This is the only interface through which the confirmatory M4-v2 inventory may consume the acquisition. It
is separate from Stage-B full verification (snapshot.verify_snapshot), which reads raw responses.

WHAT IT READS: the snapshot manifest, the binding record, the dataset descriptor, the interval record and
the inventory projection -- interval, attempt and page METADATA, timestamps and symbol identifiers. It
never opens a raw response body (data/raw/.../{symbol}/...), never opens a normalized Parquet file and never
parses an open, high, low, close, volume, VWAP or trade-count value. Its import closure excludes the
parsing, normalization, verification, acquisition and transport modules (asserted by the tests).

TRUST ROOT: the snapshot's own fingerprint proves only internal consistency (an attacker can rewrite and
rehash everything). Admission therefore requires an EXTERNALLY TRUSTED expected fingerprint from the
separately bound Stage-B verification record `config/m4v2_stage_b_verification_v1.yaml`
(STAGE_B_RECORD_PATH): created only AFTER the acquisition and a passed snapshot.verify_snapshot, reviewed,
set to `bound: true` and committed by the owner. Nothing here infers it from the snapshot, and nothing in
Stage A requires it in advance. `load_trusted_stage_b` reads it only when committed and unmodified.

ADMISSION (`admit_for_inventory`) refuses unless:
  * the trusted record is bound, for `mode: real`, for the preassigned acquisition_id;
  * SHA-256 of the manifest bytes equals the trusted fingerprint and manifest digest;
  * the manifest is canonical, mode "real" (a synthetic snapshot is never production research data),
    verdict VERIFIED with every check passed, and its Stage-A identities equal the trusted ones, carry an
    execution authorization and bind the expected universe (calendar, cluster list, planned intervals);
  * the binding record and the descriptor equal their derivation from the manifest;
  * the interval record and the projection have the SHA-256 recorded in the manifest and in the trusted
    record; every planned interval is COMPLETE exactly once in plan order; every projection row belongs to
    a planned interval with its symbol and cluster, lies on one of its 70 planned bar starts, is unique,
    in order, cites a page/raw digest recorded in the manifest, and the per-interval count equals n_bars.
It returns timestamps and identifiers only. No eligibility rule is introduced here.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Tuple

from . import contract as C
from . import strict_yaml as Y
from .errors import AcquisitionRefused, SnapshotNotVerified
from .gitcheck import committed
from .identity import binding_bytes, descriptor_bytes, fingerprint_of
from .serialize import json_bytes, parse_csv, sha256_bytes
from .store import Layout
from .universe import Universe, parse_cluster_id

STAGE_B_KEY = "m4v2_stage_b_verification"
_DOC = {"url": str, "retrieved_utc": Y.utc_seconds, "sha256": Y.hex64}
STAGE_A_SCHEMA = {
    "acquisition_id": str, "methodology_commit": Y.hex40, "calendar_sha256": Y.hex64, "cluster_list_sha256": Y.hex64,
    "planned_interval_table_sha256": Y.hex64, "configuration_sha256": Y.hex64, "acquisition_code_sha256": Y.hex64,
    "acquisition_test_sha256": Y.hex64, "third_party_versions": Y.MapOf(Y.text),
    "authorization": {"path": str, "sha256": Y.hex64, "commit": Y.hex40, "approved_by": Y.text,
                      "approval_date": Y.iso_date, "expires_on": Y.iso_date,
                      "documentation_snapshots": Y.ListOf(_DOC, length=len(C.MILESTONE2_DOCUMENTATION_EVIDENCE)),
                      "stage_a_tag": str, "stage_a_manifest_sha256": Y.hex64},
}
STAGE_B_SCHEMA = {
    "bound": bool, "acquisition_id": str, "acquisition_scope": str, "mode": str,
    "final_dataset_fingerprint": Y.fingerprint, "manifest_sha256": Y.hex64, "inventory_projection_sha256": Y.hex64,
    "interval_record_sha256": Y.hex64, "stage_a": STAGE_A_SCHEMA,
    "verified_by": Y.text, "verification_date": Y.iso_date, "statement": Y.text,
}
_TS = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:00Z$")
_I = {n: i for i, n in enumerate(C.INTERVAL_RECORD_HEADER)}
_P = {n: i for i, n in enumerate(C.PROJECTION_HEADER)}


@dataclass(frozen=True)
class TrustedStageB:
    """The externally trusted Stage-B binding (parsed from the committed record)."""
    acquisition_id: str
    mode: str
    final_dataset_fingerprint: str
    manifest_sha256: str
    inventory_projection_sha256: str
    interval_record_sha256: str
    stage_a: Mapping[str, object]
    verified_by: str
    verification_date: str
    record_sha256: str


@dataclass(frozen=True)
class AdmittedInterval:
    interval_id: str
    cluster_id: str
    symbol: str
    timestamps_ns: Tuple[int, ...]          # bar starts present in the snapshot (no values)


@dataclass(frozen=True)
class InventoryAdmission:
    acquisition_id: str
    final_dataset_fingerprint: str
    manifest_sha256: str
    stage_a: Mapping[str, object]
    intervals: Tuple[AdmittedInterval, ...]  # plan order


def _refuse_record(code: str, detail: str = "") -> None:
    raise AcquisitionRefused(code, detail)


def parse_stage_b_record(data: bytes) -> TrustedStageB:
    try:
        raw = Y.load(data)
    except Y.YamlRejected as e:
        _refuse_record("stage_b_record_malformed", str(e))
    if type(raw) is not dict or set(raw) != {STAGE_B_KEY}:
        _refuse_record("stage_b_record_schema", f"the root must hold exactly the key '{STAGE_B_KEY}'")
    rec = raw[STAGE_B_KEY]
    if type(rec) is dict and "mode" in rec and rec["mode"] != "real":
        _refuse_record("stage_b_not_production", "only a real acquisition can be bound for research use")
    try:
        Y.check_schema(rec, STAGE_B_SCHEMA, STAGE_B_KEY)
    except Y.SchemaMismatch as e:
        _refuse_record("stage_b_record_schema", f"{e.path} has an unexpected structure or type")
    if rec["bound"] is not True:
        _refuse_record("stage_b_not_bound")
    if rec["acquisition_id"] != C.ACQUISITION_ID or rec["acquisition_scope"] != C.ACQUISITION_SCOPE:
        _refuse_record("stage_b_identity_mismatch", "acquisition_id or scope")
    if rec["mode"] != "real":
        _refuse_record("stage_b_not_production", "only a real acquisition can be bound for research use")
    if rec["stage_a"]["acquisition_id"] != C.ACQUISITION_ID or rec["stage_a"]["methodology_commit"] != C.METHODOLOGY_COMMIT:
        _refuse_record("stage_b_identity_mismatch", "stage_a acquisition_id or methodology commit")
    return TrustedStageB(rec["acquisition_id"], rec["mode"], rec["final_dataset_fingerprint"], rec["manifest_sha256"],
                         rec["inventory_projection_sha256"], rec["interval_record_sha256"], rec["stage_a"],
                         rec["verified_by"], rec["verification_date"], sha256_bytes(data))


def load_trusted_stage_b(repo_root) -> TrustedStageB:
    """The committed, unmodified Stage-B verification record (none exists before the acquisition)."""
    repo = Path(repo_root).resolve()
    p = repo / C.STAGE_B_RECORD_PATH
    if not p.is_file() or p.is_symlink():
        _refuse_record("stage_b_record_missing", "no bound Stage-B verification record")
    committed(repo, C.STAGE_B_RECORD_PATH, code="stage_b_record_uncommitted")
    return parse_stage_b_record(p.read_bytes())


def stage_b_record_template(verification) -> Dict[str, object]:
    """Field values for the owner's Stage-B record, from a passed snapshot.verify_snapshot result. NOT a
    binding: `bound` is false, and the reviewer fields are empty until the owner fills them and commits."""
    return {STAGE_B_KEY: {
        "bound": False, "acquisition_id": verification.acquisition_id, "acquisition_scope": C.ACQUISITION_SCOPE,
        "mode": verification.mode, "final_dataset_fingerprint": verification.final_dataset_fingerprint,
        "manifest_sha256": verification.manifest_sha256,
        "inventory_projection_sha256": verification.inventory_projection_sha256,
        "interval_record_sha256": verification.interval_record_sha256, "stage_a": dict(verification.stage_a),
        "verified_by": None, "verification_date": None, "statement": None}}


# --- admission -------------------------------------------------------------------------------------------------
def _refuse(code: str, detail: str = "") -> None:
    raise SnapshotNotVerified(code, detail)


def _read(path: Path, what: str) -> bytes:
    if not path.is_file() or path.is_symlink():
        _refuse("artifact_missing", what)
    return path.read_bytes()


def _no_dup(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            _refuse("manifest_malformed", "duplicate key")
        out[k] = v
    return out


def admit_for_inventory(root, trusted: TrustedStageB, universe: Universe) -> InventoryAdmission:
    """Metadata-only admission of a VERIFIED, externally bound real snapshot (see the module docstring)."""
    if not isinstance(trusted, TrustedStageB):
        _refuse("trusted_fingerprint_missing", "a TrustedStageB from the committed Stage-B record is required")
    if trusted.mode != "real" or trusted.acquisition_id != C.ACQUISITION_ID or not Y.fingerprint(trusted.final_dataset_fingerprint):
        _refuse("trusted_record_invalid")
    layout = Layout(Path(root))
    mbytes = _read(layout.manifest, "manifest")
    if fingerprint_of(mbytes) != trusted.final_dataset_fingerprint or sha256_bytes(mbytes) != trusted.manifest_sha256:
        _refuse("fingerprint_untrusted", "the manifest does not match the externally bound fingerprint")
    try:
        m = json.loads(mbytes.decode("utf-8"), object_pairs_hook=_no_dup)
    except (UnicodeDecodeError, ValueError):
        _refuse("manifest_malformed")
    if type(m) is not dict or json_bytes(m) != mbytes or m.get("acquisition_id") != C.ACQUISITION_ID:
        _refuse("manifest_malformed")
    if m.get("mode") != "real":
        _refuse("synthetic_snapshot", "a synthetic snapshot is never production research data")
    ver = m.get("verification") or {}
    if ver.get("verdict") != C.VERIFIED or not ver.get("checks") or not all(v is True for v in ver["checks"].values()):
        _refuse("not_verified")
    stage_a = m.get("stage_a") or {}
    if stage_a != dict(trusted.stage_a) or not stage_a.get("authorization"):
        _refuse("stage_a_mismatch", "manifest Stage-A identities differ from the bound record")
    ident = universe.identities()
    if any(stage_a.get(k) != v for k, v in ident.items()):
        _refuse("universe_mismatch", "the snapshot does not bind the expected Stage-A universe")
    for path, expected in ((layout.binding, binding_bytes(layout, mbytes)),
                           (layout.descriptor, descriptor_bytes(layout, mbytes, (m.get("artifacts") or {}).get("normalized", [])))):
        if _read(path, layout.rel(path)) != expected:
            _refuse("binding_mismatch", f"{layout.rel(path)} does not bind this manifest")
    art = m.get("artifacts") or {}
    rec_bytes = _read(layout.interval_record, "interval record")
    proj_bytes = _read(layout.projection, "inventory projection")
    for data, key, trusted_sha, rel in ((rec_bytes, "interval_record", trusted.interval_record_sha256, layout.interval_record),
                                        (proj_bytes, "inventory_projection", trusted.inventory_projection_sha256, layout.projection)):
        entry = art.get(key) or {}
        if entry.get("path") != layout.rel(rel) or sha256_bytes(data) != entry.get("sha256") or sha256_bytes(data) != trusted_sha:
            _refuse("artifact_identity_mismatch", key)
    records = parse_csv(rec_bytes, C.INTERVAL_RECORD_HEADER)
    plan = list(universe.intervals)
    if len(records) != len(plan) or len(plan) != C.EXPECTED_UNIVERSE["intervals"]:
        _refuse("interval_record_mismatch", "the interval record does not list every planned interval")
    n_bars: Dict[str, int] = {}
    for r, iv in zip(records, plan):
        if (r[_I["interval_id"]], r[_I["cluster_id"]], r[_I["symbol"]], r[_I["final_status"]]) != \
                (iv.interval_id, iv.cluster_id, iv.symbol, C.COMPLETE) or not r[_I["n_bars"]].isdigit():
            _refuse("interval_record_mismatch", iv.interval_id)
        n_bars[iv.interval_id] = int(r[_I["n_bars"]])
    raw_digests = {b.get("sha256") for b in art.get("raw_bodies") or []}
    by_id = {iv.interval_id: iv for iv in plan}
    planned = {iv.interval_id: set(iv.planned_bar_starts_ns()) for iv in plan}
    found: Dict[str, List[int]] = {iv.interval_id: [] for iv in plan}
    last: Dict[str, Optional[int]] = {s: None for s in C.SYMBOLS}
    sym_pos = {s: i for i, s in enumerate(C.SYMBOLS)}
    cur_sym = 0
    for row in parse_csv(proj_bytes, C.PROJECTION_HEADER):
        iid, sym, ts = row[_P["interval_id"]], row[_P["symbol"]], row[_P["timestamp_utc"]]
        iv = by_id.get(iid)
        if iv is None or sym != iv.symbol or row[_P["cluster_id"]] != iv.cluster_id or not _TS.match(ts):
            _refuse("projection_mismatch", "a projection row does not belong to a planned interval")
        t_ns = parse_cluster_id(ts) * 1_000_000_000
        if t_ns not in planned[iid] or row[_P["raw_page_sha256"]] not in raw_digests \
                or row[_P["page_index"]] not in {str(i) for i in range(1, C.LIMITS["max_pages_per_interval"] + 1)}:
            _refuse("projection_mismatch", f"{iid}: timestamp or provenance outside the snapshot")
        if sym_pos[sym] < cur_sym or (last[sym] is not None and t_ns <= last[sym]):
            _refuse("projection_mismatch", "projection rows out of order or duplicated")
        cur_sym, last[sym] = sym_pos[sym], t_ns
        found[iid].append(t_ns)
    for iid, ts in found.items():
        if len(ts) != n_bars[iid]:
            _refuse("projection_mismatch", f"{iid}: bar count differs from the interval record")
    return InventoryAdmission(C.ACQUISITION_ID, trusted.final_dataset_fingerprint, sha256_bytes(mbytes), dict(stage_a),
                              tuple(AdmittedInterval(iv.interval_id, iv.cluster_id, iv.symbol, tuple(found[iv.interval_id]))
                                    for iv in plan))


def admit_bound_snapshot(repo_root) -> InventoryAdmission:
    """Production entry: the committed Stage-B record, the frozen universe and the repository snapshot."""
    from .universe import frozen_universe
    trusted = load_trusted_stage_b(repo_root)
    return admit_for_inventory(repo_root, trusted, frozen_universe(repo_root))
