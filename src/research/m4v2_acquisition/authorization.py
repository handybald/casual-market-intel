"""Fail-closed execution authorization for the REAL Alternative C acquisition (milestone 2 -> execution).

No such authorization exists and this package never writes one. A real run is refused -- before any
credential is read, any transport is constructed or any request is sent -- unless the record:
  * is exactly `config/m4v2_acquisition_authorization_v2.yaml` (contract.AUTHORIZATION_PATH; the consumed acq-v1
    record `..._v1.yaml` is never accepted), symlink-free, tracked and unmodified,
    with EXACTLY the fields of AUTH_FIELDS under the root key `m4v2_acquisition_authorization`;
  * says `authorized: true`, the acquisition scope and the preassigned acquisition_id;
  * binds the frozen methodology (commit, both annotated tags pointing at it, both document hashes);
  * runs under the acquisition recovery amendment 01, bound separately (check_recovery_amendment: its annotated
    tag points at the bound commit, an ancestor of HEAD; the document has the bound SHA-256 at that commit and in
    the working tree; the record binds it through `configuration_sha256`, whose configuration carries it);
  * binds the Stage-A identities, each recomputed now and compared: calendar, cluster list, planned-
    interval table (also equal to the committed spec files), configuration (the committed configuration
    file must equal the contract's canonical configuration), acquisition code and test aggregates
    (from the committed, unmodified tree, with no untracked file in scope) and third-party versions;
  * binds the endpoint, `feed: sip`, the symbols, every operational limit, the credential variable NAMES
    (never values) and the output paths, all equal to the contract;
  * binds the documentation evidence EXACTLY as frozen at Stage A
    (contract.BOUND_DOCUMENTATION_EVIDENCE, the Stage-A v3 re-verification: three URLs, retrieval times, digests);
  * binds the frozen Stage-A manifest (`stage_a_manifest_sha256`): the committed manifest must equal its
    regeneration from the current tree and runtime and the manifest at the annotated tag
    contract.STAGE_A_TAG (`m4-v2-acquisition-stage-a-v3`), whose commit must be an ancestor of HEAD and must
    itself descend from the recovery amendment commit: amendment -> Stage-A v3 -> HEAD (check_stage_a,
    check_amendment_precedes_stage_a). Any git execution error (git_unavailable), unresolved reference or
    nonzero status refuses; an empty git output counts as "nothing found" only after a zero exit status;
  * has an approver, an approval date, an expiry at most MAX_VALIDITY_DAYS later and a statement.
The output namespaces must not exist (outputs are never overwritten), so a record permits at most one
acquisition unless its outputs are deliberately removed -- procedural, not a security boundary.
VALIDITY CLOCK: today's New York date from the system clock via the private `_today()`.

PARSING (fail closed, strict_yaml): one YAML document; no duplicate keys at any depth, no anchors, aliases,
merge keys or explicit tags; `authorized` must be the literal `true` (`yes`, `True`, `"true"`, 1 are refused);
the root must hold EXACTLY the one key `m4v2_acquisition_authorization`, and every nested field must match
AUTH_SCHEMA exactly (keys and types). Dates are `YYYY-MM-DD` strings (the loader never builds date objects).

RUNTIME: the gate also refuses an unsupported interpreter (provenance.runtime_problems: CPython 3.12 over
OpenSSL, never LibreSSL) before any credential, transport, worker, DNS, socket or output is touched.
The gate returns a RealExecutionGrant; worker.SupervisedTransport refuses the real target without it.
"""
from __future__ import annotations

import datetime as dt
import os
import re
import subprocess
from pathlib import Path
from typing import Dict

from zoneinfo import ZoneInfo

from . import contract as C
from . import strict_yaml as Y
from .errors import AcquisitionRefused
from .provenance import (TEST_FILES, VERSION_KEYS, acquisition_files, provenance_record, runtime_problems,
                         third_party_versions)
from .serialize import json_bytes, sha256_bytes
from .universe import check_spec_files, frozen_universe

AUTH_KEY = "m4v2_acquisition_authorization"
AUTH_FIELDS = frozenset({
    "authorized", "acquisition_scope", "acquisition_id", "methodology", "calendar_sha256", "cluster_list_sha256",
    "planned_interval_table_sha256", "configuration_sha256", "acquisition_code_sha256", "acquisition_test_sha256",
    "third_party_versions", "endpoint", "feed", "symbols", "limits", "credential_env_vars", "output_paths",
    "documentation_snapshots", "stage_a_manifest_sha256", "approved_by", "approval_date", "expires_on", "statement"})
OUTPUT_PATHS = {"raw_dir": C.RAW_DIR, "interim_dir": C.INTERIM_DIR, "descriptor": C.DESCRIPTOR_PATH}
SCOPE_PATHS = ("src/research/m4v2_acquisition", "scripts/run_m4v2_acquisition.py", *TEST_FILES, C.SPEC_DIR,
               C.CONFIGURATION_PATH)
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_HEX40 = re.compile(r"^[0-9a-f]{40}$")
_UTC = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
DOC_SNAPSHOT_SCHEMA = {"url": str, "retrieved_utc": Y.utc_seconds, "sha256": Y.hex64}
AUTH_SCHEMA = {
    "authorized": bool, "acquisition_scope": str, "acquisition_id": str,
    "methodology": {"commit": Y.hex40, "tags": Y.ListOf(str), "documents": Y.MapOf(Y.hex64)},
    "calendar_sha256": Y.hex64, "cluster_list_sha256": Y.hex64, "planned_interval_table_sha256": Y.hex64,
    "configuration_sha256": Y.hex64, "acquisition_code_sha256": Y.hex64, "acquisition_test_sha256": Y.hex64,
    "third_party_versions": Y.MapOf(Y.text, keys=VERSION_KEYS),
    "endpoint": str, "feed": str, "symbols": Y.ListOf(str), "limits": Y.MapOf(int, keys=C.LIMITS),
    "credential_env_vars": Y.ListOf(str), "output_paths": Y.MapOf(str, keys=("raw_dir", "interim_dir", "descriptor")),
    "documentation_snapshots": Y.ListOf(DOC_SNAPSHOT_SCHEMA, length=len(C.BOUND_DOCUMENTATION_EVIDENCE)),
    "stage_a_manifest_sha256": Y.hex64,
    "approved_by": Y.text, "approval_date": Y.iso_date, "expires_on": Y.iso_date, "statement": Y.text,
}
assert set(AUTH_SCHEMA) == AUTH_FIELDS


class RealExecutionGrant:
    """Issued only by authorize_real after every check has passed; required to build the real worker."""
    __slots__ = ("_token", "stage_a_sha256")

    def __init__(self, token: object, stage_a_sha256: str):
        if token is not _GRANT_TOKEN:
            raise AcquisitionRefused("grant_forged", "a RealExecutionGrant is issued by authorize_real only")
        self._token = token
        self.stage_a_sha256 = stage_a_sha256

    def __repr__(self) -> str:
        return "RealExecutionGrant(<issued>)"


_GRANT_TOKEN = object()
_ISSUED = set()


def grant_is_valid(grant: object) -> bool:
    return isinstance(grant, RealExecutionGrant) and getattr(grant, "_token", None) is _GRANT_TOKEN \
        and id(grant) in _ISSUED


def _issue_grant(stage_a: Dict[str, object]) -> RealExecutionGrant:
    g = RealExecutionGrant(_GRANT_TOKEN, sha256_bytes(json_bytes(stage_a)))
    _ISSUED.add(id(g))
    return g


def _refuse(code: str, detail: str = "") -> None:
    raise AcquisitionRefused(code, detail)


def _today() -> dt.date:
    return dt.datetime.now(ZoneInfo(C.NY_TIMEZONE)).date()


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    """Read-only git query. A git execution error (OSError, ValueError) refuses at once (git_unavailable): it is
    never converted into a result, so an empty stdout always comes from a git process that ran. Each caller
    still judges the exit status itself before interpreting stdout."""
    try:
        return subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True)
    except (OSError, ValueError) as e:
        _refuse("git_unavailable", f"git {args[0] if args else ''} could not be executed: {type(e).__name__}")


def _committed(repo: Path, rel: str) -> None:
    from .gitcheck import committed
    committed(repo, rel)


def _hex64(v, what):
    if type(v) is not str or not _HEX64.match(v):
        _refuse("authorization_schema", f"{what} must be a SHA-256 hex digest")
    return v


def _date(v, what) -> dt.date:
    if type(v) is dt.date:
        return v
    if type(v) is not str:
        _refuse("authorization_schema", f"{what} must be YYYY-MM-DD")
    try:
        return dt.date.fromisoformat(v)
    except ValueError:
        _refuse("authorization_schema", f"{what} must be YYYY-MM-DD")


def _text(v, what):
    if type(v) is not str or not v.strip():
        _refuse("authorization_schema", f"{what} must be a non-empty string")


def parse_record(data: bytes) -> dict:
    """Strict parse (see PARSING above). Refusal codes: authorization_malformed (YAML level) and
    authorization_schema (root key, field set, nested fields or types)."""
    try:
        raw = Y.load(data)
    except Y.YamlRejected as e:
        _refuse("authorization_malformed", str(e))
    if type(raw) is not dict or set(raw) != {AUTH_KEY}:
        _refuse("authorization_schema", f"the root must hold exactly the key '{AUTH_KEY}'")
    rec = raw[AUTH_KEY]
    if type(rec) is not dict or set(rec) != AUTH_FIELDS:
        _refuse("authorization_schema", f"expected exactly {sorted(AUTH_FIELDS)} under '{AUTH_KEY}'")
    try:
        Y.check_schema(rec, AUTH_SCHEMA, AUTH_KEY)
    except Y.SchemaMismatch as e:
        _refuse("authorization_schema", f"{e.path} has an unexpected structure or type")
    return rec


def expected_methodology() -> dict:
    return {"commit": C.METHODOLOGY_COMMIT, "tags": list(C.METHODOLOGY_TAGS), "documents": dict(C.METHODOLOGY_DOCUMENTS)}


def check_record_fields(rec: dict, today: dt.date) -> None:
    """Checks that need no repository access. Private use: `today` comes from `_today()` only."""
    if rec["authorized"] is not True:
        _refuse("authorization_not_granted")
    for fld, want in (("acquisition_scope", C.ACQUISITION_SCOPE), ("acquisition_id", C.ACQUISITION_ID),
                      ("endpoint", C.ENDPOINT), ("feed", C.FIXED_QUERY["feed"])):
        if type(rec[fld]) is not str or rec[fld] != want:
            _refuse(f"{fld}_mismatch", f"{fld} must be exactly {want!r}")
    if rec["methodology"] != expected_methodology():
        _refuse("methodology_mismatch", "the record does not bind the frozen M4-v2 methodology")
    if type(rec["symbols"]) is not list or rec["symbols"] != list(C.SYMBOLS):
        _refuse("symbol_scope", f"symbols must be exactly {list(C.SYMBOLS)}")
    lim = rec["limits"]
    if type(lim) is not dict or set(lim) != set(C.LIMITS) or any(type(lim[k]) is not int or lim[k] != v
                                                                   for k, v in C.LIMITS.items()):
        _refuse("limits_mismatch", "limits must equal the frozen operational limits exactly")
    if rec["credential_env_vars"] != list(C.CREDENTIAL_ENV_VARS):
        _refuse("credential_scope", "credential_env_vars must name exactly the frozen variables")
    if rec["output_paths"] != OUTPUT_PATHS:
        _refuse("output_paths_mismatch", "output paths must be the frozen acquisition namespaces")
    for fld in ("calendar_sha256", "cluster_list_sha256", "planned_interval_table_sha256", "configuration_sha256",
                "acquisition_code_sha256", "acquisition_test_sha256"):
        _hex64(rec[fld], fld)
    if rec["calendar_sha256"] != C.CALENDAR_SHA256:
        _refuse("calendar_identity_mismatch")
    docs = rec["documentation_snapshots"]
    if type(docs) is not list or len(docs) != len(C.DOCUMENTATION_EVIDENCE) or any(
            type(d) is not dict or set(d) != {"url", "retrieved_utc", "sha256"} or d["url"] != e["url"]
            or type(d["retrieved_utc"]) is not str or not _UTC.match(d["retrieved_utc"])
            for d, e in zip(docs, C.DOCUMENTATION_EVIDENCE)):
        _refuse("documentation_evidence", "documentation_snapshots must list the three documented pages")
    for d in docs:
        _hex64(d["sha256"], "documentation sha256")
    if docs != [dict(d) for d in C.BOUND_DOCUMENTATION_EVIDENCE]:
        _refuse("documentation_evidence", "documentation_snapshots must equal the documentation evidence bound at Stage A")
    _hex64(rec["stage_a_manifest_sha256"], "stage_a_manifest_sha256")
    v = rec["third_party_versions"]
    if type(v) is not dict or tuple(sorted(v)) != VERSION_KEYS or not all(type(x) is str and x.strip() for x in v.values()):
        _refuse("dependency_mismatch", "third_party_versions must map exactly " + ", ".join(VERSION_KEYS))
    approved, expires = _date(rec["approval_date"], "approval_date"), _date(rec["expires_on"], "expires_on")
    if expires < approved or (expires - approved).days > C.MAX_VALIDITY_DAYS:
        _refuse("authorization_schema", f"validity must be 0..{C.MAX_VALIDITY_DAYS} days")
    if today > expires:
        _refuse("authorization_expired", f"authorization expired on {expires.isoformat()}")
    if today < approved:
        _refuse("authorization_not_yet_valid")
    _text(rec["approved_by"], "approved_by")
    _text(rec["statement"], "statement")


def check_methodology(repo: Path) -> None:
    for tag in C.METHODOLOGY_TAGS:
        if _git(repo, "cat-file", "-t", f"refs/tags/{tag}").stdout.strip() != "tag":
            _refuse("methodology_tag_missing", f"{tag} is not an annotated tag")
        if _git(repo, "rev-parse", f"{tag}^{{commit}}").stdout.strip() != C.METHODOLOGY_COMMIT:
            _refuse("methodology_tag_moved", f"{tag} does not point at the frozen methodology commit")
    for rel, sha in C.METHODOLOGY_DOCUMENTS.items():
        blob = subprocess.run(["git", "show", f"{C.METHODOLOGY_COMMIT}:{rel}"], cwd=str(repo), capture_output=True)
        if blob.returncode != 0 or sha256_bytes(blob.stdout) != sha:
            _refuse("methodology_document_mismatch", rel)
        if not (repo / rel).is_file() or sha256_bytes((repo / rel).read_bytes()) != sha:
            _refuse("methodology_document_mismatch", f"{rel} differs in the working tree")


def check_recovery_amendment(repo: Path) -> None:
    """The acquisition recovery amendment, bound separately from the unchanged methodology: an annotated tag
    pointing at the bound commit, which is an ancestor of HEAD, and the document with the bound SHA-256 at that
    commit and (tracked, unmodified) in the working tree."""
    am = C.RECOVERY_AMENDMENT
    if _git(repo, "cat-file", "-t", f"refs/tags/{am['tag']}").stdout.strip() != "tag":
        _refuse("amendment_tag_missing", f"{am['tag']} is not an annotated tag")
    if _git(repo, "rev-parse", f"{am['tag']}^{{commit}}").stdout.strip() != am["commit"]:
        _refuse("amendment_tag_moved", f"{am['tag']} does not point at the bound amendment commit")
    if _git(repo, "merge-base", "--is-ancestor", am["commit"], "HEAD").returncode != 0:
        _refuse("amendment_not_ancestor", "the recovery amendment commit is not an ancestor of HEAD")
    blob = subprocess.run(["git", "show", f"{am['commit']}:{am['path']}"], cwd=str(repo), capture_output=True)
    if blob.returncode != 0 or sha256_bytes(blob.stdout) != am["sha256"]:
        _refuse("amendment_document_mismatch", am["path"])
    p = repo / am["path"]
    if not p.is_file() or p.is_symlink() or sha256_bytes(p.read_bytes()) != am["sha256"]:
        _refuse("amendment_document_mismatch", f"{am['path']} differs in the working tree")
    _committed(repo, am["path"])


def check_amendment_precedes_stage_a(repo: Path) -> str:
    """Recovery amendment -> Stage-A v3: the bound amendment commit must be an ancestor of the commit of the
    annotated Stage-A tag (both being ancestors of HEAD is not enough: a fork-and-merge history satisfies that).
    Returns the Stage-A commit. Exit status 0 is required; 1 (not an ancestor), any other status, an unresolved
    reference or a git execution error refuses."""
    amendment = C.RECOVERY_AMENDMENT["commit"]
    if type(amendment) is not str or not _HEX40.match(amendment):
        _refuse("amendment_not_in_stage_a", "the bound recovery amendment commit is malformed")
    res = _git(repo, "rev-parse", "--verify", "--quiet", f"refs/tags/{C.STAGE_A_TAG}^{{commit}}")
    stage_a_commit = res.stdout.strip()
    if res.returncode != 0 or not _HEX40.match(stage_a_commit):
        _refuse("stage_a_tag_missing", f"{C.STAGE_A_TAG} does not resolve to a commit")
    anc = _git(repo, "merge-base", "--is-ancestor", amendment, stage_a_commit)
    if anc.returncode == 1:
        _refuse("amendment_not_in_stage_a", f"the recovery amendment is not an ancestor of {C.STAGE_A_TAG}")
    if anc.returncode != 0:
        _refuse("amendment_ancestry_undetermined", (anc.stderr or "").strip()[:200])
    return stage_a_commit


def check_stage_a(repo: Path, rec: dict) -> str:
    """The frozen Stage-A identities: the committed Stage-A manifest must equal its regeneration from the
    current tree and runtime, equal the manifest at the annotated Stage-A tag (whose commit is an ancestor of
    HEAD and descends from the recovery amendment commit), and carry the digest bound by the record. Returns the
    manifest SHA-256."""
    from .stage_a import stage_a_manifest_bytes
    p = repo / C.STAGE_A_MANIFEST
    if not p.is_file() or p.is_symlink():
        _refuse("stage_a_missing", f"{C.STAGE_A_MANIFEST} does not exist")
    data = p.read_bytes()
    if stage_a_manifest_bytes(repo) != data:
        _refuse("stage_a_mismatch", "the Stage-A manifest does not equal its regeneration from this tree and runtime")
    if _git(repo, "cat-file", "-t", f"refs/tags/{C.STAGE_A_TAG}").stdout.strip() != "tag":
        _refuse("stage_a_tag_missing", f"{C.STAGE_A_TAG} is not an annotated tag")
    if _git(repo, "merge-base", "--is-ancestor", f"{C.STAGE_A_TAG}^{{commit}}", "HEAD").returncode != 0:
        _refuse("stage_a_tag_moved", f"{C.STAGE_A_TAG} is not an ancestor of HEAD")
    check_amendment_precedes_stage_a(repo)                    # amendment -> Stage-A v3 -> HEAD
    tagged = subprocess.run(["git", "show", f"{C.STAGE_A_TAG}:{C.STAGE_A_MANIFEST}"], cwd=str(repo), capture_output=True)
    if tagged.returncode != 0 or tagged.stdout != data:
        _refuse("stage_a_mismatch", f"the Stage-A manifest differs from the one frozen at {C.STAGE_A_TAG}")
    sha = sha256_bytes(data)
    if sha != rec["stage_a_manifest_sha256"]:
        _refuse("stage_a_mismatch", "the record does not bind the frozen Stage-A manifest")
    return sha


def authorize_real(auth_path, repo_root) -> Dict[str, object]:
    """Returns the authorized Stage-A identities, or raises AcquisitionRefused. No date parameter."""
    repo = Path(os.path.realpath(os.fspath(repo_root)))
    today = _today()
    if auth_path is None:
        _refuse("authorization_missing", "a real acquisition requires a committed acquisition authorization")
    p = Path(os.path.realpath(os.fspath(auth_path)))
    if not p.is_file():
        _refuse("authorization_missing", "authorization file does not exist")
    if p != repo / C.AUTHORIZATION_PATH or os.path.islink(os.fspath(auth_path)):
        _refuse("authorization_location", f"the authorization must be {C.AUTHORIZATION_PATH}")
    _committed(repo, C.AUTHORIZATION_PATH)
    data = p.read_bytes()
    rec = parse_record(data)
    check_record_fields(rec, today)
    check_methodology(repo)
    check_recovery_amendment(repo)
    for rel in acquisition_files(repo) + [t for t in TEST_FILES] + [C.CONFIGURATION_PATH, C.CLUSTER_LIST,
                                                                    C.PLANNED_INTERVALS]:
        _committed(repo, rel)
    untracked = _git(repo, "ls-files", "--others", "--exclude-standard", "--", *SCOPE_PATHS)
    if untracked.returncode != 0:                                       # empty output means nothing only on success
        _refuse("untracked_code", "untracked files in the acquisition scope could not be listed")
    if untracked.stdout.strip():
        _refuse("untracked_code", "untracked files exist in the acquisition scope")
    status = _git(repo, "status", "--porcelain", "--untracked-files=no")
    if status.returncode != 0:                                          # empty output means clean only on success
        _refuse("working_tree_unverified", "git status did not complete successfully")
    if status.stdout.strip():
        _refuse("working_tree_dirty")
    config = (repo / C.CONFIGURATION_PATH).read_bytes()
    if config != json_bytes(C.configuration()) or sha256_bytes(config) != rec["configuration_sha256"]:
        _refuse("configuration_mismatch")
    universe = frozen_universe(repo)
    check_spec_files(repo, universe)
    ident = universe.identities()
    for k in ("calendar_sha256", "cluster_list_sha256", "planned_interval_table_sha256"):
        if ident[k] != rec[k]:
            _refuse("universe_identity_mismatch", k)
    prov = provenance_record(repo)
    if prov["acquisition_code"]["aggregate_sha256"] != rec["acquisition_code_sha256"]:
        _refuse("code_provenance_mismatch", "acquisition code differs from the authorized version")
    if prov["acquisition_tests"]["aggregate_sha256"] != rec["acquisition_test_sha256"]:
        _refuse("code_provenance_mismatch", "acquisition tests differ from the authorized version")
    problems = runtime_problems()
    if problems:
        _refuse("unsupported_runtime", "; ".join(problems))
    if rec["third_party_versions"] != third_party_versions():
        _refuse("dependency_mismatch", "third-party versions differ from the authorized ones")
    stage_a_sha = check_stage_a(repo, rec)
    for rel in OUTPUT_PATHS.values():
        if os.path.lexists(repo / rel):
            _refuse("output_exists", f"{rel} already exists")
    head = _git(repo, "rev-parse", "--verify", "HEAD")
    if head.returncode != 0 or not _HEX40.match(head.stdout.strip()):
        _refuse("head_unresolved", "the authorization commit (HEAD) does not resolve")
    stage_a = stage_a_identities(ident, sha256_bytes(config), prov["acquisition_code"]["aggregate_sha256"],
                                 prov["acquisition_tests"]["aggregate_sha256"], prov["third_party_versions"])
    stage_a["authorization"] = {"path": C.AUTHORIZATION_PATH, "sha256": sha256_bytes(data),
                                "commit": head.stdout.strip(),
                                "approved_by": rec["approved_by"],
                                "approval_date": _date(rec["approval_date"], "approval_date").isoformat(),
                                "expires_on": _date(rec["expires_on"], "expires_on").isoformat(),
                                "documentation_snapshots": rec["documentation_snapshots"],
                                "stage_a_tag": C.STAGE_A_TAG, "stage_a_manifest_sha256": stage_a_sha}
    return {"stage_a": stage_a, "universe": universe, "grant": _issue_grant(stage_a)}


def stage_a_identities(universe_identities: Dict[str, str], configuration_sha256: str, code_sha256: str,
                       test_sha256: str, versions: Dict[str, str]) -> Dict[str, object]:
    return {"acquisition_id": C.ACQUISITION_ID, "methodology_commit": C.METHODOLOGY_COMMIT,
            "calendar_sha256": universe_identities["calendar_sha256"],
            "cluster_list_sha256": universe_identities["cluster_list_sha256"],
            "planned_interval_table_sha256": universe_identities["planned_interval_table_sha256"],
            "configuration_sha256": configuration_sha256, "acquisition_code_sha256": code_sha256,
            "acquisition_test_sha256": test_sha256, "third_party_versions": dict(versions), "authorization": None}


def expected_record_template() -> dict:
    """The field values a future record must carry, with every Stage-A identity and approval field left
    empty (documentation and tests only; NOT an authorization; never written by this package)."""
    return {AUTH_KEY: {
        "authorized": False, "acquisition_scope": C.ACQUISITION_SCOPE, "acquisition_id": C.ACQUISITION_ID,
        "methodology": expected_methodology(), "calendar_sha256": C.CALENDAR_SHA256, "cluster_list_sha256": None,
        "planned_interval_table_sha256": None, "configuration_sha256": None, "acquisition_code_sha256": None,
        "acquisition_test_sha256": None, "third_party_versions": None, "endpoint": C.ENDPOINT,
        "feed": C.FIXED_QUERY["feed"], "symbols": list(C.SYMBOLS), "limits": dict(C.LIMITS),
        "credential_env_vars": list(C.CREDENTIAL_ENV_VARS), "output_paths": dict(OUTPUT_PATHS),
        "documentation_snapshots": [dict(d) for d in C.BOUND_DOCUMENTATION_EVIDENCE],
        "stage_a_manifest_sha256": None, "approved_by": None, "approval_date": None, "expires_on": None,
        "statement": None}}
