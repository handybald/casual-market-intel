"""Deterministic mapping Phi: inventory outputs -> E* (§17.3), bound to its configuration.

`load_estar(out_dir, config_path, profile, trusted)` trusts NO stored derived value and NO
self-declared identity. `trusted` (a `TrustedContext`) must be supplied by the loading context and
carries the TRUSTED HISTORICAL EXECUTION IDENTITY, established outside the artifact: behavior-code
and test-file aggregates, third-party versions and the dependency-scope declaration (for a real E*:
exactly the values bound in its committed authorization, `trusted_context_from_authorization`),
plus the expected input identities (an explicit file-byte SHA-256 map, or an inputs root whose
files are re-hashed as opaque bytes). Three things are kept distinct: provenance RECORDED in the
manifest at execution time, provenance EXPECTED by the trusted context, and the CURRENT load-time
environment. The manifest must equal the expected identity; the current environment is never
required to match (a historical inventory may be loaded under different library versions).
Without a complete trusted context the loader fails closed. Execution provenance is a separate
acceptance condition: a valid E* fingerprint is necessary, never sufficient.
It fails closed (`EstarUnsupported`) unless, in order:
  1. the configuration file passes frozen validation for `profile`;
  2. the manifest verdict is GO-ELIGIBLE and every CSV matches its manifest hash; the E* fingerprint
     and identifier recompute exactly;
  3. the manifest has exactly the required fields with the required types and complete content, and
     its configuration SHA-256/profile, frozen-constant snapshot, data identity, protocol /
     problem-definition identities, code provenance and input identities equal the TRUSTED values;
  4. calendar semantics recompute from the canonical UTC instant: NY date (frozen timezone), group of
     each family, family order, strict chronological order, evaluation membership, research-end
     bound; regimes and N4 offsets derive from the verified NY date; provisional bar status agrees
     with the frozen rule; the GLOBAL boundary table recomputed from the calendar equals
     boundaries.csv byte for byte;
  5. panel eligibility recomputed from the two masks equals panel_eligibility.csv;
  6. counts, contract_ok, panel summaries and the overall verdict recomputed from calendar + masks +
     boundaries equal counts.csv / panel_summary.csv / the manifest verdict and reasons.
It reads only the inventory outputs and the configuration, never source data.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, FrozenSet, List, Mapping, Optional, Tuple
from zoneinfo import ZoneInfo

from . import frozen as F
from .bars import BAR_STATUSES, PROVISIONAL, VALID
from .calendar import NS_PER_MIN, Block, Cluster, compute_boundaries, datetime_to_ns, format_instant, ny_date
from .config import InventoryConfig, load_config, parse_utc_instant
from .errors import GO_ELIGIBLE, ExecutionRefused, InventoryStop
from .feasibility import overall_verdict, panel_summaries, step_counts
from .provenance import DEPENDENCY_SCOPE, TEST_FILES, VERSION_KEYS, aggregate_sha256
from .serialize import CSV_FILES, MANIFEST, OUTPUT_FILES, estar_fingerprint, estar_id, parse_csv, sha256_bytes
from .tables import (parse_boundaries, render_boundaries, render_calendar, render_counts, render_panel_eligibility,
                     render_panel_summary)


class EstarUnsupported(Exception):
    """NO GO: E* is unavailable, unsupported, inconsistent, or bound to a different configuration."""


_HEX64 = re.compile(r"^[0-9a-f]{64}$")
MANIFEST_KEYS = frozenset({"code_fingerprint", "estar_fingerprint", "estar_id", "inputs", "inventory_version",
                           "manifest_version", "outputs", "parameters", "problem_definition", "protocol", "verdict",
                           "verdict_reasons"})
CODE_KEYS = frozenset({"behavior_code", "configuration", "dependency_scope", "frozen_references", "test_files",
                       "third_party_versions"})


FILE_SET_KEYS = frozenset({"aggregate_sha256", "file_count", "files"})


@dataclass(frozen=True)
class TrustedContext:
    """Trusted historical execution identity, supplied by the loading context -- never taken from
    the manifest itself. All four code/environment identities are required."""
    behavior_code_sha256: str
    test_files_sha256: str
    third_party_versions: Mapping[str, str]
    dependency_scope: str
    input_byte_sha256: Optional[Mapping[str, str]] = None   # explicit expected input identities, or ...
    inputs_root: Optional[Path] = None                      # ... a root whose inputs are re-hashed (bytes)
    expected_estar_id: Optional[str] = None
    configuration_sha256: Optional[str] = None              # authorized configuration identity, when bound


def _check_trusted(t) -> None:
    if not isinstance(t, TrustedContext):
        _fail("no trusted identity context supplied: refusing to trust the manifest")
    for name in ("behavior_code_sha256", "test_files_sha256"):
        if not isinstance(getattr(t, name), str) or not _HEX64.match(getattr(t, name)):
            _fail(f"trusted context incomplete: {name} is not a SHA-256 digest")
    v = t.third_party_versions
    if not isinstance(v, Mapping) or tuple(sorted(v)) != VERSION_KEYS or \
            not all(isinstance(x, str) and x for x in v.values()):
        _fail("trusted context incomplete: third_party_versions must give exactly " + ", ".join(VERSION_KEYS))
    if not isinstance(t.dependency_scope, str) or not t.dependency_scope:
        _fail("trusted context incomplete: dependency_scope missing")
    if t.input_byte_sha256 is None and t.inputs_root is None:
        _fail("no trusted input identity: supply input_byte_sha256 or inputs_root")
    if t.configuration_sha256 is not None and not _HEX64.match(str(t.configuration_sha256)):
        _fail("trusted context incomplete: configuration_sha256 is not a SHA-256 digest")


def regime_of(ny: dt.date) -> int:
    """Real-calendar regimes by NY month (§12.1(c)): 1 before 2020-03, 2 to 2021-12, 3 from 2022-01."""
    if (ny.year, ny.month) < (2020, 3):
        return 1
    if (ny.year, ny.month) < (2022, 1):
        return 2
    return 3


def n4_offset(ny: dt.date) -> int:
    """N4 slot offset p = 12*(year - 2023) + (month - 1) of the NY date (§12.1(c))."""
    return 12 * (ny.year - 2023) + (ny.month - 1)


@dataclass(frozen=True)
class Estar:
    estar_id: str
    fingerprint: str
    configuration_sha256: str
    profile: str
    calendar: Tuple[Cluster, ...]
    bar_valid: Mapping[Tuple[str, str], bool]
    family_ok: Mapping[Tuple[str, str], bool]
    panel_ok: Mapping[Tuple[str, str, str], bool]
    evaluation: FrozenSet[Tuple[str, str, str]]
    outer_steps: Tuple[str, ...]
    boundaries: Mapping[Tuple[str, str], Tuple[Block, ...]]
    counts: Mapping[Tuple[str, str, str], Tuple[int, int, Tuple[int, ...], bool]]
    panel_verdicts: Mapping[Tuple[str, str], str]
    regimes: Mapping[str, int]
    n4_offsets: Mapping[str, int]

    def training_history(self, family: str, symbol: str, step_cluster_id: str) -> Tuple[str, ...]:
        """{c' : panel_ok(c', f, s) and instant(c') < instant(c)} -- the frozen rule, in order."""
        step = next(c for c in self.calendar if c.cluster_id == step_cluster_id)
        return tuple(c.cluster_id for c in self.calendar
                     if c.instant_ns < step.instant_ns and self.panel_ok.get((c.cluster_id, family, symbol), False))


def _fail(msg: str) -> None:
    raise EstarUnsupported(msg)


def _bool(text: str) -> bool:
    if text not in ("true", "false"):
        _fail("boolean field is not true/false")
    return text == "true"


def _trusted_inputs(cfg: InventoryConfig, trusted: TrustedContext) -> Dict[str, str]:
    from .authorization import file_sha256
    from .paths import canonical_input
    if trusted.input_byte_sha256 is not None:
        expected = dict(trusted.input_byte_sha256)
    elif trusted.inputs_root is not None:
        expected = {rel: file_sha256(canonical_input(Path(trusted.inputs_root), rel)) for rel in cfg.input_paths()}
    else:
        _fail("no trusted input identity: supply input_byte_sha256 or inputs_root")
    if set(expected) != set(cfg.input_paths()):
        _fail("trusted input identities do not cover exactly the inventory inputs")
    return expected


def _require_manifest_fields(m) -> None:
    if not isinstance(m, dict) or set(m) != MANIFEST_KEYS:
        _fail("manifest fields differ from the required set")


def _validate_manifest(m, cfg: InventoryConfig, trusted: TrustedContext) -> None:
    _require_manifest_fields(m)
    if m["inventory_version"] != F.INVENTORY_VERSION or not isinstance(m["manifest_version"], int):
        _fail("manifest version fields invalid")
    if not isinstance(m["verdict_reasons"], list) or not all(isinstance(r, str) for r in m["verdict_reasons"]):
        _fail("verdict_reasons must be a list of strings")
    if not isinstance(m["outputs"], dict) or set(m["outputs"]) != set(CSV_FILES) or \
            not all(isinstance(v, str) and _HEX64.match(v) for v in m["outputs"].values()):
        _fail("outputs must map exactly the eight CSV files to SHA-256 digests")
    code = m["code_fingerprint"]
    if not isinstance(code, dict) or set(code) != CODE_KEYS:
        _fail("code_fingerprint is missing or incomplete")
    _check_file_set(code["behavior_code"], "behavior_code", trusted.behavior_code_sha256, None)
    _check_file_set(code["test_files"], "test_files", trusted.test_files_sha256, list(TEST_FILES))
    versions = code["third_party_versions"]
    if not isinstance(versions, dict) or tuple(sorted(versions)) != VERSION_KEYS or \
            not all(isinstance(x, str) and x for x in versions.values()):
        _fail("third_party_versions must map exactly " + ", ".join(VERSION_KEYS) + " to non-empty strings")
    if versions != dict(trusted.third_party_versions):
        _fail("third_party_versions differ from the trusted historical execution identity")
    if not isinstance(code["dependency_scope"], str) or not code["dependency_scope"]:
        _fail("dependency_scope must be a non-empty string")
    if code["dependency_scope"] != trusted.dependency_scope:
        _fail("dependency_scope differs from the trusted historical execution identity")
    if code["configuration"] != {"path": cfg.source_label, "sha256": cfg.source_sha256}:
        _fail("code_fingerprint configuration identity differs")
    if code["frozen_references"] != {"amendment_path": F.AMENDMENT_PATH, "problem_definition": F.PROBLEM_DEFINITION,
                                     "protocol": F.PROTOCOL}:
        _fail("code_fingerprint frozen references differ")
    inputs = m["inputs"]
    if not isinstance(inputs, list) or not inputs:
        _fail("inputs field is missing or empty")
    by_path = {}
    for r in inputs:
        if not isinstance(r, dict) or not isinstance(r.get("path"), str) or not _HEX64.match(str(r.get("byte_sha256"))):
            _fail("input record malformed")
        by_path[r["path"]] = r
    if sorted(by_path) != sorted(cfg.input_paths()) or len(by_path) != len(inputs):
        _fail("inputs do not list exactly the inventory input files")
    if by_path[cfg.exception_registry].get("verified_content_sha256") != cfg.registry_content_sha256:
        _fail("registry content identity differs")
    expected = _trusted_inputs(cfg, trusted)
    if {k: v["byte_sha256"] for k, v in by_path.items()} != expected:
        _fail("input file identities differ from the trusted identities")


def _check_file_set(rec, label: str, trusted_aggregate: str, expected_paths) -> None:
    """{files, file_count, aggregate_sha256}: exact keys, typed non-empty records, canonical order,
    aggregate recomputed by the one provenance formula, and equal to the TRUSTED aggregate."""
    if not isinstance(rec, dict) or set(rec) != FILE_SET_KEYS:
        _fail(f"{label} provenance is missing or incomplete")
    files = rec["files"]
    if not isinstance(files, list) or not files or type(rec["file_count"]) is not int or \
            rec["file_count"] != len(files):
        _fail(f"{label} provenance is missing or incomplete")
    for f in files:
        if not isinstance(f, dict) or set(f) != {"path", "sha256"} or not isinstance(f["path"], str) or \
                not f["path"] or not isinstance(f["sha256"], str) or not _HEX64.match(f["sha256"]):
            _fail(f"{label} file record malformed")
    paths = [f["path"] for f in files]
    if expected_paths is not None and paths != expected_paths:
        _fail(f"{label} does not list exactly the expected files")
    if expected_paths is None and (paths != sorted(paths) or len(set(paths)) != len(paths)):
        _fail(f"{label} file list is not canonical (sorted, unique)")
    if not isinstance(rec["aggregate_sha256"], str) or rec["aggregate_sha256"] != aggregate_sha256(files):
        _fail(f"{label} aggregate does not match its file list")
    if rec["aggregate_sha256"] != trusted_aggregate:
        _fail(f"{label} differs from the trusted historical execution identity")


def _validate_calendar(calendar, bar_status, cfg: InventoryConfig) -> None:
    """Never trust derived calendar columns: recompute them from the canonical UTC instant."""
    zone = ZoneInfo(cfg.ny_timezone)
    eval_start = datetime_to_ns(cfg.evaluation_start)
    rank = {f: i for i, f in enumerate(cfg.families)}
    previous = None
    for c in calendar:
        if c.cluster_id != format_instant(c.instant_ns) or c.instant_ns % NS_PER_MIN:
            _fail("cluster_id is not the canonical minute-aligned UTC instant")
        if previous is not None and c.instant_ns <= previous:
            _fail("calendar is not in strict chronological order")
        previous = c.instant_ns
        if c.ny_date != ny_date(c.instant_ns, zone):
            _fail(f"ny_date of {c.cluster_id} differs from the NY date of its UTC instant")
        if c.ny_date > cfg.research_end:
            _fail("calendar cluster beyond the research end")
        fams = list(c.families)
        if not fams or len(set(fams)) != len(fams) or any(f not in rank for f in fams) or \
                fams != sorted(fams, key=rank.__getitem__):
            _fail(f"families_present of {c.cluster_id} invalid")
        if {cfg.group_of[f] for f in fams} != {c.group}:
            _fail(f"group of {c.cluster_id} differs from the frozen group of its families")
        if c.is_eval_step != (c.instant_ns >= eval_start):
            _fail(f"evaluation membership of {c.cluster_id} differs from the frozen evaluation boundary")
        last_bar = c.instant_ns + cfg.window_last * NS_PER_MIN
        provisional = ny_date(last_bar, zone) > cfg.research_end
        for s in cfg.symbols:
            if (bar_status[(c.cluster_id, s)] == PROVISIONAL) != provisional:
                _fail(f"provisional status of {c.cluster_id}/{s} contradicts the research end rule")


def trusted_context_for_current_code(inputs_root=None, input_byte_sha256=None) -> TrustedContext:
    """Synthetic/test convenience ONLY: trust the code, test files and library versions present in the
    CURRENT environment (valid when the loader runs where the inventory just ran). Computed from the
    repository and environment, never from a manifest. A real E* must be loaded with
    `trusted_context_from_authorization` instead."""
    from .authorization import CODE_ROOT
    from .provenance import _hash_files, behavior_files, third_party_versions
    return TrustedContext(
        behavior_code_sha256=_hash_files(CODE_ROOT, behavior_files(CODE_ROOT))["aggregate_sha256"],
        test_files_sha256=_hash_files(CODE_ROOT, [t for t in TEST_FILES if (CODE_ROOT / t).is_file()])["aggregate_sha256"],
        third_party_versions=third_party_versions(), dependency_scope=DEPENDENCY_SCOPE,
        input_byte_sha256=input_byte_sha256, inputs_root=inputs_root)


def trusted_context_from_authorization(authorization_commit, authorization_path, repo_root=None, inputs_root=None,
                                       expected_record_blob=None, refs=None) -> TrustedContext:
    """Trusted historical execution identity for a real E*. The loading context names the trust
    anchor -- the full commit id holding the authorization record (and optionally the record's blob
    id) -- independently of the manifest. The record is read from that commit's git objects and must
    pass the SAME semantic validation as a real execution authorization, evaluated at that commit
    (`authorization.historical_authorization`); a committed but invalid record is rejected. The
    identities then come from the validated record, never from the manifest, and the recorded
    library versions are the historical environment (not compared with the current one). Input
    identities come from the record's `expected_input_byte_sha256` when bound, otherwise from
    re-hashing `inputs_root`."""
    from .authorization import historical_authorization
    try:
        ident = historical_authorization(authorization_commit, authorization_path, repo_root,
                                         expected_record_blob=expected_record_blob, refs=refs)
    except ExecutionRefused as exc:
        raise EstarUnsupported(f"trusted execution record invalid: {exc.code}") from None
    bound_inputs = ident["expected_input_byte_sha256"]
    ctx = TrustedContext(
        behavior_code_sha256=ident["behavior_code_sha256"], test_files_sha256=ident["test_files_sha256"],
        third_party_versions=dict(ident["third_party_versions"]), dependency_scope=ident["dependency_scope"],
        input_byte_sha256=dict(bound_inputs) if bound_inputs is not None else None,
        inputs_root=None if bound_inputs is not None else inputs_root,
        configuration_sha256=ident["configuration_sha256"])
    _check_trusted(ctx)
    return ctx


def load_estar(out_dir, config_path, profile: str, trusted: Optional[TrustedContext] = None) -> Estar:
    out_dir = Path(out_dir)
    _check_trusted(trusted)
    try:
        cfg = load_config(config_path, profile)                                      # 1
    except ExecutionRefused as exc:
        raise EstarUnsupported(f"configuration rejected: {exc.code}") from None
    try:
        return _load(out_dir, cfg, trusted)
    except InventoryStop as exc:                                                     # malformed artifact
        raise EstarUnsupported(f"artifact malformed: {exc.code}") from None
    except (KeyError, ValueError, TypeError, AttributeError) as exc:
        raise EstarUnsupported(f"artifact inconsistent: {type(exc).__name__}") from None


def _load(out_dir: Path, cfg: InventoryConfig, trusted: TrustedContext) -> Estar:
    try:
        manifest = json.loads((out_dir / MANIFEST).read_bytes().decode("utf-8"))  # 2
        data = {n: (out_dir / n).read_bytes() for n in CSV_FILES}
    except (OSError, ValueError):
        _fail("inventory artifacts missing or unreadable")
    if sorted(p.name for p in out_dir.iterdir()) != sorted(OUTPUT_FILES):
        _fail("artifact set differs from the nine canonical files")
    _require_manifest_fields(manifest)
    if manifest.get("verdict") != GO_ELIGIBLE:
        _fail(f"inventory verdict is {manifest.get('verdict')!r}: E* unsupported")
    for name, raw in data.items():
        if sha256_bytes(raw) != manifest["outputs"].get(name):
            _fail(f"{name} does not match the manifest hash")
    fp = estar_fingerprint({n: sha256_bytes(b) for n, b in data.items()})
    if fp != manifest.get("estar_fingerprint") or estar_id(fp) != manifest.get("estar_id"):
        _fail("E* fingerprint or identifier does not recompute")
    if trusted.expected_estar_id is not None and estar_id(fp) != trusted.expected_estar_id:
        _fail("E* identifier differs from the trusted expected identifier")
    params = manifest.get("parameters", {})                                         # 3
    conf = params.get("configuration", {})
    if conf.get("sha256") != cfg.source_sha256 or conf.get("profile") != cfg.profile:
        _fail("E* is bound to a different configuration")
    if trusted.configuration_sha256 is not None and cfg.source_sha256 != trusted.configuration_sha256:
        _fail("configuration differs from the trusted authorized configuration identity")
    if params.get("frozen_constants") != F.scientific_snapshot():
        _fail("E* frozen constants differ from the frozen code")
    if params.get("frozen_data_identity") != dict(cfg.raw["frozen_hashes"]):
        _fail("E* data identity differs from the configuration")
    if manifest.get("protocol") != F.PROTOCOL or manifest.get("problem_definition") != F.PROBLEM_DEFINITION:
        _fail("E* protocol identity differs from the frozen references")
    _validate_manifest(manifest, cfg, trusted)

    rows = {n: parse_csv(n, b) for n, b in data.items()}                             # 4
    calendar = [Cluster(cluster_id=r["cluster_id"], instant_ns=datetime_to_ns(parse_utc_instant(r["instant_utc"])),
                        group=r["group"], ny_date=dt.date.fromisoformat(r["ny_date"]),
                        families=tuple(r["families_present"].split(";")), is_eval_step=_bool(r["is_eval_step"]))
                for r in rows["calendar.csv"]]
    if render_calendar(calendar) != data["calendar.csv"]:
        _fail("calendar.csv is not canonical")
    bar_status_rows = {(r["cluster_id"], r["symbol"]): r["status"] for r in rows["bar_status.csv"]}
    if set(bar_status_rows) != {(c.cluster_id, s) for c in calendar for s in cfg.symbols}:
        _fail("bar_status.csv does not cover the calendar exactly")
    _validate_calendar(calendar, bar_status_rows, cfg)
    if render_boundaries(compute_boundaries(calendar, cfg)) != data["boundaries.csv"]:
        _fail("boundaries.csv differs from the global boundary table recomputed from the calendar")

    bar_status = {(r["cluster_id"], r["symbol"]): r["status"] for r in rows["bar_status.csv"]}   # 5
    if set(bar_status.values()) - set(BAR_STATUSES):
        _fail("unknown bar status")
    family_ok = {(r["cluster_id"], r["event_family"]): _bool(r["family_ok"]) for r in rows["family_status.csv"]}
    expected_keys = {(c.cluster_id, f) for c in calendar for f in c.families}
    if set(family_ok) != expected_keys or set(bar_status) != {(c.cluster_id, s) for c in calendar for s in cfg.symbols}:
        _fail("mask tables do not cover the calendar exactly")
    panel_ok = {(c.cluster_id, f, s): family_ok[(c.cluster_id, f)] and bar_status[(c.cluster_id, s)] == VALID
                for c in calendar for f in c.families for s in cfg.symbols}
    if render_panel_eligibility(calendar, panel_ok, cfg) != data["panel_eligibility.csv"]:
        _fail("panel_eligibility.csv does not follow from the masks")

    counts = step_counts(calendar, panel_ok, parse_boundaries(data["boundaries.csv"]), cfg)        # 6
    if render_counts(counts, cfg) != data["counts.csv"]:
        _fail("counts.csv (incl. contract_ok) does not recompute")
    panels = panel_summaries(counts, cfg)
    if render_panel_summary(panels) != data["panel_summary.csv"]:
        _fail("panel_summary.csv does not recompute")
    verdict, reasons = overall_verdict([], panels)
    if verdict != GO_ELIGIBLE or reasons != manifest.get("verdict_reasons"):
        _fail("recomputed verdict differs from the manifest")

    is_eval = {c.cluster_id: c.is_eval_step for c in calendar}
    boundaries: Dict[Tuple[str, str], List[Block]] = {}
    for b in parse_boundaries(data["boundaries.csv"]):
        boundaries.setdefault((b.step_cluster_id, b.group), []).append(b)
    return Estar(
        estar_id=manifest["estar_id"], fingerprint=fp, configuration_sha256=cfg.source_sha256, profile=cfg.profile,
        calendar=tuple(calendar), bar_valid={k: v == VALID for k, v in bar_status.items()}, family_ok=family_ok,
        panel_ok=panel_ok, evaluation=frozenset(k for k, ok in panel_ok.items() if ok and is_eval[k[0]]),
        outer_steps=tuple(c.cluster_id for c in calendar if c.is_eval_step),
        boundaries={k: tuple(sorted(v, key=lambda x: x.block)) for k, v in boundaries.items()},
        counts={(r.family, r.symbol, r.step_cluster_id): (r.n_train, r.n_fold1_train, r.n_val, r.contract_ok)
                for r in counts},
        panel_verdicts={(p.family, p.symbol): p.panel_verdict for p in panels},
        regimes={c.cluster_id: regime_of(c.ny_date) for c in calendar},
        n4_offsets={c.cluster_id: n4_offset(c.ny_date) for c in calendar})


def verify_reproduction(stored_dir, rerun_dir) -> Tuple[bool, List[str]]:
    """§17.4 (1): a rerun must reproduce every stored output byte for byte. Returns (ok, mismatches)."""
    stored_dir, rerun_dir = Path(stored_dir), Path(rerun_dir)
    bad = []
    for name in OUTPUT_FILES:
        a, b = stored_dir / name, rerun_dir / name
        if not (a.is_file() and b.is_file()) or a.read_bytes() != b.read_bytes():
            bad.append(name)
    return (not bad), bad
