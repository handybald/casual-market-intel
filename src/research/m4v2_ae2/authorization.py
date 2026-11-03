"""The real-execution gate of the §AE2 diagnostics (§AE2: "only under a separate, explicit project-owner authorization").

No such authorization exists and this package never writes one. `run_real_ae2` refuses -- before any input is opened --
unless the committed record `config/m4v2_ae2_authorization_v1.yaml`:
  * is at exactly that path, symlink-free, tracked and unmodified, with EXACTLY the fields of AUTH_SCHEMA under the
    root key `m4v2_ae2_authorization` (strict YAML);
  * says `authorized: true` and the §AE2 scope;
  * binds the D14 result binding (commit, path, SHA-256), E*-v2, the frozen clarification (tag, commit, SHA-256) and the
    event table's byte SHA-256, all equal to the pinned values;
  * binds the §AE2 code and test aggregates (every behaviour and test file tracked and unmodified; no untracked file in
    the package) and the third-party versions of the running interpreter;
  * names the frozen output directory, which must not exist (one run);
  * has an approver, approval and expiry dates (at most MAX_VALIDITY_DAYS) containing today's New York date, and a
    statement.
The runner calls it twice: before anything is read and again immediately before computing.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import os
import subprocess
from pathlib import Path
from typing import Dict
from zoneinfo import ZoneInfo

from src.research.m4v2_acquisition import contract as AC
from src.research.m4v2_acquisition import strict_yaml as Y
from src.research.m4v2_acquisition.errors import AcquisitionRefused
from src.research.predictive_value.inventory.errors import ExecutionRefused

from . import frozen as F
from .provenance import TEST_FILES, behavior_files, provenance_record

AUTH_KEY = "m4v2_ae2_authorization"
MAX_VALIDITY_DAYS = AC.MAX_VALIDITY_DAYS
EVENT_TABLE_SHA256 = "5bbdb16dc7256763d80c7bef39ae82be83ce7619f4cdee0091410e80364f3e03"   # bound in the D14 manifest
AUTH_SCHEMA = {
    "authorized": bool, "ae2_scope": str,
    "d14_result_binding": {"path": str, "commit": Y.hex40, "sha256": Y.hex64},
    "estar_v2_fingerprint": Y.hex64,
    "clarification": {"path": str, "tag": str, "commit": Y.hex40, "sha256": Y.hex64},
    "event_table": {"path": str, "byte_sha256": Y.hex64},
    "ae2_code_sha256": Y.hex64, "ae2_test_sha256": Y.hex64, "third_party_versions": Y.MapOf(Y.text),
    "output_dir": str, "approved_by": Y.text, "approval_date": Y.iso_date, "expires_on": Y.iso_date, "statement": Y.text,
}
AUTH_FIELDS = frozenset(AUTH_SCHEMA)
PACKAGE_DIR = "src/research/m4v2_ae2"


def _refuse(code: str, detail: str = "") -> None:
    raise ExecutionRefused(code, detail)


def _today() -> dt.date:
    return dt.datetime.now(ZoneInfo("America/New_York")).date()


def _date(v) -> dt.date:
    return v if type(v) is dt.date else dt.date.fromisoformat(v)


def _committed(repo: Path, rel: str, code: str) -> None:
    from src.research.m4v2_acquisition.gitcheck import committed
    try:
        committed(repo, rel, code=code)
    except AcquisitionRefused as exc:
        _refuse(exc.code, exc.detail)
    except OSError:
        _refuse("git_unavailable", rel)


def parse_record(data: bytes) -> dict:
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


def check_record_fields(rec: dict, today: dt.date) -> None:
    if rec["authorized"] is not True:
        _refuse("authorization_not_granted")
    if rec["ae2_scope"] != F.AE2_SCOPE:
        _refuse("ae2_scope_mismatch")
    if rec["d14_result_binding"] != dict(F.D14_BINDING) or rec["estar_v2_fingerprint"] != F.ESTAR_V2_FINGERPRINT:
        _refuse("d14_identity_mismatch")
    if rec["clarification"] != dict(F.CLARIFICATION):
        _refuse("clarification_mismatch")
    if rec["event_table"] != {"path": F.EVENT_TABLE, "byte_sha256": EVENT_TABLE_SHA256}:
        _refuse("event_table_mismatch")
    if rec["output_dir"] != F.REAL_OUTPUT_DIR:
        _refuse("output_dir_mismatch", f"output_dir must be {F.REAL_OUTPUT_DIR}")
    approved, expires = _date(rec["approval_date"]), _date(rec["expires_on"])
    if expires < approved or (expires - approved).days > MAX_VALIDITY_DAYS:
        _refuse("authorization_schema", f"validity must be 0..{MAX_VALIDITY_DAYS} days")
    if today > expires:
        _refuse("authorization_expired")
    if today < approved:
        _refuse("authorization_not_yet_valid")


def authorize_real(auth_path, repo_root, out_dir) -> Dict[str, str]:
    repo = Path(os.path.realpath(os.fspath(repo_root)))
    today = _today()
    if auth_path is None:
        _refuse("authorization_missing", "a real §AE2 run requires a committed §AE2 authorization")
    p = Path(os.path.realpath(os.fspath(auth_path)))
    if not p.is_file():
        _refuse("authorization_missing", "authorization file does not exist")
    if p != repo / F.AUTHORIZATION_PATH or os.path.islink(os.fspath(auth_path)):
        _refuse("authorization_location", f"the authorization must be {F.AUTHORIZATION_PATH}")
    _committed(repo, F.AUTHORIZATION_PATH, "authorization_uncommitted")
    data = p.read_bytes()
    rec = parse_record(data)
    check_record_fields(rec, today)
    for rel in behavior_files(repo) + list(TEST_FILES):
        _committed(repo, rel, "uncommitted_source")
    untracked = subprocess.run(["git", "ls-files", "--others", "--exclude-standard", "--", PACKAGE_DIR, *TEST_FILES],
                               cwd=str(repo), capture_output=True, text=True)
    if untracked.returncode != 0 or untracked.stdout.strip():
        _refuse("untracked_code", "untracked files in the §AE2 scope (or git status unavailable)")
    prov = provenance_record(repo)
    if prov["behavior_code"]["aggregate_sha256"] != rec["ae2_code_sha256"]:
        _refuse("code_provenance_mismatch", "§AE2 code differs from the authorized version")
    if prov["test_files"]["aggregate_sha256"] != rec["ae2_test_sha256"]:
        _refuse("code_provenance_mismatch", "§AE2 tests differ from the authorized version")
    if prov["third_party_versions"] != rec["third_party_versions"]:
        _refuse("dependency_mismatch")
    target = Path(os.path.realpath(os.fspath(out_dir)))
    if target != repo / F.REAL_OUTPUT_DIR:
        _refuse("output_dir_mismatch", f"the output directory must be {F.REAL_OUTPUT_DIR}")
    if os.path.lexists(target):
        _refuse("output_exists", "the §AE2 diagnostics have already run")
    head = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=str(repo), capture_output=True, text=True)
    if head.returncode != 0 or len(head.stdout.strip()) != 40:
        _refuse("head_unresolved")
    return {"path": F.AUTHORIZATION_PATH, "sha256": hashlib.sha256(data).hexdigest(), "commit": head.stdout.strip(),
            "approved_by": rec["approved_by"], "approval_date": _date(rec["approval_date"]).isoformat(),
            "expires_on": _date(rec["expires_on"]).isoformat()}
