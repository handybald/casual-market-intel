"""Execution authorization, enforced -- and RE-ENFORCED -- at the execution boundary.

`runner._execute` runs only with an `ExecutionGrant` from this module, and calls
`revalidate_grant` first. Revalidation never trusts the grant or the passed configuration object:

* synthetic grants: the configuration file is re-read from <root>/config/m4_inventory_v1.yaml
  (symlink-free), its byte SHA-256 recomputed, the frozen constants re-validated, and the freshly
  built configuration must EQUAL the passed configuration object (a `dataclasses.replace(cfg,
  window_first=-1, ...)` copy that kept the old `source_sha256` is rejected);
* real grants: the complete authorization binding is recomputed from the repository (below) and
  must equal the binding recorded at issuance; the configuration is rebuilt and compared the same
  way; the authorized repository must be the code root that is actually executing.

Real-mode binding (`_real_binding`; every check fails closed with ExecutionRefused):
  authorization file      inside the repository, symlink-free, tracked, unmodified; exact schema;
                          authorized: true; its byte SHA-256 is part of the binding
  execution scope         EXECUTION_SCOPE;  data root '.' (the repository itself)
  frozen references       protocol / problem-definition tags resolve to the frozen commits; HEAD
                          contains the protocol commit; the frozen methodology and problem-definition
                          DOCUMENTS at HEAD and in the working tree equal their tagged blobs
  amendment               tracked, unmodified, git blob as authorized, and a POSITIVE machine-readable
                          approval record in the committed blob (approval_status: APPROVED,
                          approved_by, approval_date); absence of "draft" wording is NOT approval
  configuration           canonical path, tracked, unmodified, SHA-256 as authorized, frozen-valid
  behavior code / tests   tracked + unmodified; aggregates as authorized; no untracked code in scope
  dependency scope        the provenance discovery-model declaration, as authorized
  dependencies            third-party versions as authorized;  working tree clean
  input identity          optional map of input file-byte SHA-256 (verified during execution)
A grant is an in-process capability, not a security boundary: code in the same process could forge
one. It prevents accidental, stale or out-of-scope execution, nothing more.

ONE approval system, two purposes, one shared semantic validator (`validate_authorization`, run
against the repository state at a git revision):
  A. real execution (`authorize_real` / `revalidate_grant`): record valid at HEAD, plus the CURRENT
     state -- committed, clean, frozen documents in the working tree, current library versions;
  B. historical E* provenance (`historical_authorization`, used by
     `estar.trusted_context_from_authorization`): the loading context names the trust anchor (commit
     id, optionally record blob) independently of the manifest; the record is read from git objects
     and must be valid AT THAT COMMIT; its library versions are the historical environment and are
     not compared with the current one.
A committed record is never valid merely because it is committed: identity (where the record is)
and validity (what it says, checked against the frozen references and the repository) are distinct.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import re
import secrets
import subprocess
import tarfile
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

import yaml

from . import frozen as F
from .config import InventoryConfig, load_config
from .errors import ExecutionRefused
from .paths import canonical_input, is_under, realpath
from .provenance import (DEPENDENCY_SCOPE, ENTRY_FILES, TEST_FILES, VERSION_KEYS, behavior_files, provenance_record,
                         third_party_versions)

CODE_ROOT = Path(__file__).resolve().parents[4]
REPO_ROOT = CODE_ROOT
AUTH_KEY = "m4_inventory_execution_authorization"
EXECUTION_SCOPE = "m4-i1-outcome-free-inventory-real-v1"
AUTH_FIELDS = frozenset({"authorized", "execution_scope", "protocol", "problem_definition", "amendment",
                         "configuration", "behavior_code_sha256", "test_files_sha256", "third_party_versions",
                         "dependency_scope", "data_root", "expected_input_byte_sha256", "approved_by", "approval_date", "statement"})
UNTRACKED_SCOPE = ("src/research/predictive_value", "scripts/run_m4_inventory.py", "config/m4_inventory_v1.yaml",
                   "tests/test_m4_inventory.py", "tests/_m4_inventory_fixtures.py")
APPROVAL_BLOCK = re.compile(r"<!-- m4-approval-record\n(.*?)\n-->", re.S)


@dataclass(frozen=True)
class ExecutionGrant:
    mode: str
    root: str
    config_sha256: str
    binding: str                         # canonical JSON of the authorized identities ("" for synthetic)
    authorization_path: Optional[str]
    refs: str                            # canonical JSON
    expected_input_byte_sha256: Optional[Tuple[Tuple[str, str], ...]]
    token: int


_ISSUED: Dict[int, ExecutionGrant] = {}


def _issue(mode: str, root: Path, cfg: InventoryConfig, binding: dict, auth_path: Optional[Path], refs: dict,
           expected) -> ExecutionGrant:
    token = secrets.randbits(128)
    grant = ExecutionGrant(mode, str(root), cfg.source_sha256, F.canonical(binding) if binding else "",
                           str(auth_path) if auth_path else None, F.canonical(refs),
                           tuple(sorted(expected.items())) if expected is not None else None, token)
    _ISSUED[token] = grant
    return grant


def _refuse(code: str, detail: str = "") -> None:
    raise ExecutionRefused(code, detail)


# --- synthetic (test-only) path ------------------------------------------------------------------
def _load_synthetic_config(root: Path) -> InventoryConfig:
    cfg_path = canonical_input(root, F.CANONICAL_CONFIG_PATH, error=ExecutionRefused)
    return load_config(cfg_path, "synthetic")


def synthetic_grant(fixture_root) -> Tuple[ExecutionGrant, InventoryConfig]:
    root, repo = realpath(fixture_root), realpath(CODE_ROOT)
    if not root.is_dir():
        _refuse("synthetic_root_invalid", "fixture root is not a directory")
    if is_under(root, repo) or is_under(repo, root):
        _refuse("synthetic_root_invalid", "fixture root overlaps the repository (real data)")
    cfg = _load_synthetic_config(root)
    return _issue("synthetic", root, cfg, {}, None, {}, None), cfg


# --- real path ------------------------------------------------------------------------------------
def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True)


def check_committed(repo: Path, rels) -> None:
    for rel in sorted(set(rels)):
        if _git(repo, "ls-files", "--error-unmatch", "--", rel).returncode != 0:
            _refuse("untracked_code" if rel.endswith(".py") else "uncommitted_source", f"{rel} is not tracked")
        if _git(repo, "diff", "--quiet", "HEAD", "--", rel).returncode != 0:
            _refuse("uncommitted_source", f"{rel} has uncommitted changes")


def check_no_untracked_code(repo: Path) -> None:
    if _git(repo, "ls-files", "--others", "--exclude-standard", "--", *UNTRACKED_SCOPE).stdout.strip():
        _refuse("untracked_code", "untracked files exist in the inventory code scope")


def _blob(repo: Path, rev: str, rel: str) -> str:
    p = _git(repo, "rev-parse", f"{rev}:{rel}")
    return p.stdout.strip() if p.returncode == 0 else ""


def check_frozen_documents(repo: Path, refs: dict, rev: str = "HEAD", worktree: bool = True) -> Dict[str, str]:
    """The frozen documents at `rev` (and, for execution, in the working tree) equal their tagged blobs."""
    out = {}
    for key, rel in (("protocol", F.PROTOCOL_DOC), ("problem_definition", F.PROBLEM_DEFINITION_DOC)):
        tag = refs[key]["tag"]
        tagged, at_rev = _blob(repo, tag, rel), _blob(repo, rev, rel)
        if not tagged or tagged != at_rev:
            _refuse("frozen_document_mismatch", f"{rel} at {rev} differs from {tag}")
        if worktree and _git(repo, "diff", "--quiet", tag, "--", rel).returncode != 0:
            _refuse("frozen_document_mismatch", f"{rel} in the working tree differs from {tag}")
        out[key] = tagged
    return out


def parse_approval_record(text: str) -> Dict[str, str]:
    blocks = APPROVAL_BLOCK.findall(text)
    if len(blocks) != 1:
        _refuse("amendment_not_approved", "exactly one machine-readable approval record is required")
    record = {}
    for line in blocks[0].splitlines():
        if ":" not in line:
            _refuse("amendment_not_approved", "malformed approval record")
        k, v = line.split(":", 1)
        record[k.strip()] = v.strip()
    if set(record) != {"approval_status", "approved_by", "approval_date"}:
        _refuse("amendment_not_approved", "approval record fields differ from the required set")
    return record


def check_amendment_approved(repo: Path, authorized_blob: str, rev: str = "HEAD") -> str:
    """The amendment at `rev` is the authorized blob, and that blob carries a POSITIVE approval record."""
    blob = _blob(repo, rev, F.AMENDMENT_PATH)
    if not blob or blob != authorized_blob:
        _refuse("amendment_mismatch", "amendment blob differs from the authorized version")
    committed = _git(repo, "cat-file", "blob", blob)
    if committed.returncode != 0:
        _refuse("amendment_mismatch", "cannot read the committed amendment")
    rec = parse_approval_record(committed.stdout)
    if rec["approval_status"] != "APPROVED":
        _refuse("amendment_not_approved", f"approval_status is {rec['approval_status']!r}")
    if not rec["approved_by"] or rec["approved_by"].lower() == "none":
        _refuse("amendment_not_approved", "approved_by is missing")
    try:
        dt.date.fromisoformat(rec["approval_date"])
    except ValueError:
        _refuse("amendment_not_approved", "approval_date is not YYYY-MM-DD")
    return blob


def parse_authorization_bytes(data: bytes) -> dict:
    """Exact schema of an authorization record (syntax only -- NOT validity; see validate_authorization)."""
    try:
        raw = yaml.safe_load(data.decode("utf-8")) or {}
    except (yaml.YAMLError, UnicodeDecodeError):
        _refuse("authorization_malformed")
    auth = raw.get(AUTH_KEY) if isinstance(raw, dict) else None
    if not isinstance(auth, dict) or set(auth) != AUTH_FIELDS:
        _refuse("authorization_schema", f"expected exactly {sorted(AUTH_FIELDS)} under '{AUTH_KEY}'")
    return auth


def read_authorization_record(auth_path, repo_root=None) -> Tuple[dict, str, bytes]:
    """Committed, unmodified, symlink-free authorization file inside the repository, exact schema.
    Returns (record, repository-relative path, file bytes). Syntax and location only: a committed
    record is NOT thereby valid -- `validate_authorization` decides that."""
    repo = realpath(repo_root or CODE_ROOT)
    if auth_path is None:
        _refuse("authorization_missing", "real-data execution requires an authorization file")
    auth_path = realpath(auth_path)
    if not auth_path.is_file():
        _refuse("authorization_missing", "authorization file does not exist")
    if not is_under(auth_path, repo):
        _refuse("authorization_location", "the authorization file must live inside the repository")
    rel_auth = auth_path.relative_to(repo).as_posix()
    canonical_input(repo, rel_auth, error=ExecutionRefused)
    check_committed(repo, [rel_auth])
    auth_bytes = auth_path.read_bytes()
    return parse_authorization_bytes(auth_bytes), rel_auth, auth_bytes


def _export_tree(repo: Path, rev: str, dest: Path) -> None:
    """Materialize the provenance-relevant files of commit `rev` (tracked content only)."""
    paths = ["src", *ENTRY_FILES, *TEST_FILES, F.CANONICAL_CONFIG_PATH]
    p = subprocess.run(["git", "archive", "--format=tar", rev, "--", *paths], cwd=str(repo), capture_output=True)
    if p.returncode != 0:
        _refuse("code_provenance_mismatch", f"authorized code or configuration is absent at {rev}")
    with tarfile.open(fileobj=io.BytesIO(p.stdout)) as tf:
        members = tf.getmembers()
        for m in members:
            parts = Path(m.name).parts
            if m.name.startswith("/") or ".." in parts or not (m.isfile() or m.isdir()):
                _refuse("code_provenance_mismatch", "unexpected entry in the authorized tree")
        tf.extractall(dest, members=members)


def _hex64(value) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def validate_authorization(auth: dict, repo: Path, refs: dict, rev: str) -> Tuple[dict, InventoryConfig]:
    """SHARED semantic validation of an authorization record against the repository state at git
    revision `rev` (HEAD for real execution; the trusted historical commit for loading an E*).
    Positive validation only -- a tracked file, a self-declared `authorized` flag, missing draft
    wording or a manifest are never evidence. Checks, all fail closed:
      record        authorized is True; scope; data root '.'; approver, ISO date and statement present
      frozen refs   protocol / problem-definition identities equal the frozen code constants `refs`;
                    each tag exists and resolves to its frozen commit; `rev` contains both commits;
                    the frozen documents at `rev` equal their tagged blobs
      amendment     path canonical, status APPROVED, blob at `rev` = the authorized blob, and that
                    blob carries a positive approval record
      configuration path canonical; the file at `rev` has the authorized SHA-256 and passes
                    real-profile frozen validation
      code / tests  behavior-code and test-file aggregates recomputed from the tree at `rev` equal
                    the recorded ones; dependency scope equals the supported discovery model
      versions      exact keys, non-empty strings (NOT compared with the current environment here)
      inputs        null, or SHA-256 digests covering exactly the inventory input files
    Returns (identities, configuration)."""
    if auth["authorized"] is not True:
        _refuse("authorization_not_granted")
    if auth["execution_scope"] != EXECUTION_SCOPE:
        _refuse("authorization_scope")
    for key in ("protocol", "problem_definition"):
        want = refs[key]
        if auth[key] != want:
            _refuse("frozen_reference_mismatch", key)
        if _git(repo, "rev-parse", "--verify", "-q", f"refs/tags/{want['tag']}^{{commit}}").stdout.strip() != want["commit"]:
            _refuse("frozen_reference_mismatch", f"{key} tag does not resolve to the frozen commit")
        if _git(repo, "merge-base", "--is-ancestor", want["commit"], rev).returncode != 0:
            _refuse("frozen_reference_mismatch", f"{rev} does not contain the {key} commit")
    docs = check_frozen_documents(repo, refs, rev, worktree=False)
    amend = auth["amendment"]
    if not isinstance(amend, dict) or set(amend) != {"path", "status", "git_blob"} or \
            amend["path"] != F.AMENDMENT_PATH or amend["status"] != "APPROVED":
        _refuse("amendment_not_approved", "the authorization does not reference an APPROVED amendment")
    amendment_blob = check_amendment_approved(repo, str(amend["git_blob"]), rev)
    conf = auth["configuration"]
    if not isinstance(conf, dict) or set(conf) != {"path", "sha256"} or conf["path"] != F.CANONICAL_CONFIG_PATH:
        _refuse("configuration_mismatch", "authorized configuration path is not canonical")
    with tempfile.TemporaryDirectory(prefix="m4-auth-") as tmp:
        tree = Path(tmp)
        _export_tree(repo, rev, tree)
        cfg = load_config(tree / F.CANONICAL_CONFIG_PATH, "real")
        if cfg.source_sha256 != conf["sha256"]:
            _refuse("configuration_mismatch", "configuration SHA-256 differs from the authorized one")
        prov = provenance_record(tree, cfg.source_label, cfg.source_sha256)
    if prov["behavior_code"]["aggregate_sha256"] != auth["behavior_code_sha256"]:
        _refuse("code_provenance_mismatch", "behavior-affecting code differs from the authorized version")
    if prov["test_files"]["aggregate_sha256"] != auth["test_files_sha256"] or \
            [f["path"] for f in prov["test_files"]["files"]] != list(TEST_FILES):
        _refuse("code_provenance_mismatch", "test files differ from the authorized version")
    if auth["dependency_scope"] != DEPENDENCY_SCOPE or prov["dependency_scope"] != DEPENDENCY_SCOPE:
        _refuse("code_provenance_mismatch", "dependency-scope declaration differs from the authorized one")
    versions = auth["third_party_versions"]
    if not isinstance(versions, dict) or tuple(sorted(versions)) != VERSION_KEYS or \
            not all(isinstance(v, str) and v for v in versions.values()):
        _refuse("dependency_mismatch", "third_party_versions must map exactly " + ", ".join(VERSION_KEYS))
    if auth["data_root"] != ".":
        _refuse("data_root_mismatch", "real execution reads the repository's canonical inputs only")
    expected = auth["expected_input_byte_sha256"]
    if expected is not None and (not isinstance(expected, dict) or set(expected) != set(cfg.input_paths())
                                 or not all(_hex64(v) for v in expected.values())):
        _refuse("input_identity_schema", "expected_input_byte_sha256 must cover exactly the input files")
    try:
        dt.date.fromisoformat(str(auth["approval_date"]))
    except ValueError:
        _refuse("authorization_schema", "approval_date must be YYYY-MM-DD")
    if not str(auth["approved_by"]).strip() or not str(auth["statement"]).strip():
        _refuse("authorization_schema", "approved_by and statement are required")
    identities = {"amendment_blob": amendment_blob, "behavior_code_sha256": prov["behavior_code"]["aggregate_sha256"],
                  "configuration_sha256": cfg.source_sha256, "dependency_scope": DEPENDENCY_SCOPE,
                  "expected_input_byte_sha256": expected, "frozen_document_blobs": docs, "refs": refs,
                  "scope": EXECUTION_SCOPE, "test_files_sha256": prov["test_files"]["aggregate_sha256"],
                  "third_party_versions": dict(versions)}
    return identities, cfg


def _real_binding(auth_path, repo: Path, refs: dict) -> Tuple[dict, InventoryConfig]:
    """Purpose A -- real execution: the CURRENT execution state must be committed, clean and in the
    authorized environment, and the record must be valid at HEAD (shared `validate_authorization`)."""
    auth, rel_auth, auth_bytes = read_authorization_record(auth_path, repo)
    check_committed(repo, [F.CANONICAL_CONFIG_PATH, F.AMENDMENT_PATH] + behavior_files(repo) + list(TEST_FILES))
    check_no_untracked_code(repo)
    check_frozen_documents(repo, refs, "HEAD", worktree=True)
    if _git(repo, "status", "--porcelain", "--untracked-files=no").stdout.strip():
        _refuse("working_tree_dirty")
    identities, cfg = validate_authorization(auth, repo, refs, "HEAD")
    if auth["third_party_versions"] != third_party_versions():
        _refuse("dependency_mismatch", "third-party versions differ from the authorized ones")
    binding = dict(identities, authorization_path=rel_auth, data_root=str(repo),
                   authorization_sha256=hashlib.sha256(auth_bytes).hexdigest())
    return binding, cfg


def _is_commit_id(text) -> bool:
    return isinstance(text, str) and re.fullmatch(r"[0-9a-f]{40}", text) is not None


def historical_authorization(authorization_commit, authorization_path: str, repo_root=None,
                             expected_record_blob: Optional[str] = None, refs=None) -> dict:
    """Purpose B -- historical E* provenance. The loading context names the trust anchor (a full
    commit id, optionally the record's blob id) independently of any manifest. The record is read
    from that commit's git objects -- never from the working tree -- and must be SEMANTICALLY valid
    at that commit (shared `validate_authorization`). Its third-party versions are the historical
    execution environment and are not compared with the current one. Returns the validated record's
    identities."""
    repo = realpath(repo_root or CODE_ROOT)
    refs = refs or {"protocol": F.PROTOCOL, "problem_definition": F.PROBLEM_DEFINITION}
    if not _is_commit_id(authorization_commit):
        _refuse("authorization_anchor", "the trust anchor must be a full 40-hex commit id")
    if _git(repo, "rev-parse", "--verify", "-q", f"{authorization_commit}^{{commit}}").stdout.strip() != \
            authorization_commit:
        _refuse("authorization_anchor", "the anchor commit does not exist in the repository")
    rel = str(authorization_path or "")
    if not rel or rel.startswith("/") or "\\" in rel or any(part in ("", ".", "..") for part in rel.split("/")):
        _refuse("authorization_anchor", "authorization path must be a canonical repository-relative path")
    blob = _blob(repo, authorization_commit, rel)
    if not blob:
        _refuse("authorization_missing", "no authorization record at the anchor commit")
    if expected_record_blob is not None and blob != expected_record_blob:
        _refuse("authorization_anchor", "the record's blob differs from the expected record identity")
    data = subprocess.run(["git", "cat-file", "blob", blob], cwd=str(repo), capture_output=True)
    if data.returncode != 0:
        _refuse("authorization_missing", "cannot read the anchored authorization record")
    auth = parse_authorization_bytes(data.stdout)
    identities, _cfg = validate_authorization(auth, repo, refs, authorization_commit)
    return dict(identities, authorization_commit=authorization_commit, authorization_blob=blob,
                authorization_path=rel)


def authorize_real(authorization_path, repo_root=None, refs=None) -> Tuple[ExecutionGrant, InventoryConfig]:
    repo = realpath(repo_root or CODE_ROOT)
    refs = refs or {"protocol": F.PROTOCOL, "problem_definition": F.PROBLEM_DEFINITION}
    binding, cfg = _real_binding(authorization_path, repo, refs)
    return _issue("real", repo, cfg, binding, realpath(authorization_path), refs,
                  binding["expected_input_byte_sha256"]), cfg


# --- the execution boundary -----------------------------------------------------------------------
def revalidate_grant(grant, cfg: InventoryConfig) -> InventoryConfig:
    """Fail closed unless the grant was issued here AND everything it authorized still holds.
    Returns the freshly rebuilt configuration (equal to `cfg`)."""
    if not isinstance(grant, ExecutionGrant) or _ISSUED.get(grant.token) is not grant:
        _refuse("unauthorized_execution", "no valid execution grant")
    if not isinstance(cfg, InventoryConfig) or grant.mode != cfg.profile:
        _refuse("unauthorized_execution", "grant does not match the configuration profile")
    if grant.mode == "synthetic":
        fresh = _load_synthetic_config(Path(grant.root))
        if fresh.source_sha256 != grant.config_sha256:
            _refuse("stale_grant", "the configuration file changed after the grant was issued")
    elif grant.mode == "real":
        refs = json.loads(grant.refs)
        binding, fresh = _real_binding(grant.authorization_path, Path(grant.root), refs)
        if F.canonical(binding) != grant.binding:
            _refuse("stale_grant", "the authorized identities changed after the grant was issued")
        if realpath(grant.root) != realpath(CODE_ROOT):
            _refuse("code_root_mismatch", "the authorized repository is not the executing code root")
    else:
        _refuse("unauthorized_execution", "unknown grant mode")
    if fresh != cfg:
        _refuse("configuration_object_mismatch", "the configuration object differs from its canonical file")
    return fresh


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
