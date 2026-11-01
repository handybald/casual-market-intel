"""The real-execution gate of the M4-v2 inventory (methodology Appendix C / P4.0: "running the inventory require[s]
[its] own later authorization"; problem definition §6: "the inventory runs exactly once, and a NO GO is accepted").

No such authorization exists and this package never writes one. `run_real_inventory` refuses -- before any input
file is read -- unless the committed record `config/m4v2_inventory_authorization_v1.yaml`:
  * is at exactly that path, symlink-free, tracked and unmodified, with EXACTLY the fields of AUTH_SCHEMA under
    the root key `m4v2_inventory_authorization` (strict YAML: no duplicate keys, no aliases, exact types);
  * says `authorized: true` and the inventory scope;
  * binds the trusted snapshot: the acquisition_id and final dataset fingerprint (equal to the frozen values and to
    the committed, unmodified Stage-B record) and the Stage-B record's SHA-256;
  * binds the frozen methodology and the recovery amendment (re-verified in the repository: annotated tags, commits,
    document SHA-256 at the commit and in the working tree);
  * binds the inventory code and test aggregates (every behaviour and test file tracked and unmodified, no untracked
    file in the package) and the third-party versions of the running interpreter;
  * names the frozen output directory, which must not exist (outputs are never overwritten: one run);
  * has an approver, an approval date, an expiry at most MAX_VALIDITY_DAYS later and a statement; today's New York
    date lies within [approval_date, expires_on].
The runner calls the gate twice: before reading anything and again immediately before computing (any change in
between refuses). Refusals raise ExecutionRefused (status REFUSED); nothing is published.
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

AUTH_KEY = "m4v2_inventory_authorization"
MAX_VALIDITY_DAYS = AC.MAX_VALIDITY_DAYS
AUTH_SCHEMA = {
    "authorized": bool, "inventory_scope": str, "acquisition_id": str, "final_dataset_fingerprint": Y.fingerprint,
    "stage_b_record_sha256": Y.hex64,
    "methodology": {"commit": Y.hex40, "tags": Y.ListOf(str), "documents": Y.MapOf(Y.hex64)},
    "recovery_amendment": {"path": str, "sha256": Y.hex64, "tag": str, "commit": Y.hex40},
    "inventory_code_sha256": Y.hex64, "inventory_test_sha256": Y.hex64, "third_party_versions": Y.MapOf(Y.text),
    "output_dir": str, "approved_by": Y.text, "approval_date": Y.iso_date, "expires_on": Y.iso_date, "statement": Y.text,
}
AUTH_FIELDS = frozenset(AUTH_SCHEMA)
PACKAGE_DIR = "src/research/m4v2_inventory"


def _refuse(code: str, detail: str = "") -> None:
    raise ExecutionRefused(code, detail)


def _today() -> dt.date:
    return dt.datetime.now(ZoneInfo(F.INHERITED_SCIENTIFIC["ny_timezone"])).date()


def expected_methodology() -> Dict:
    return {"commit": F.PROTOCOL["commit"], "tags": [F.PROBLEM_DEFINITION["tag"], F.PROTOCOL["tag"]],
            "documents": dict(F.METHODOLOGY_DOCUMENTS)}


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


def _date(v) -> dt.date:
    return v if type(v) is dt.date else dt.date.fromisoformat(v)


def check_record_fields(rec: dict, today: dt.date) -> None:
    """Checks that need no repository access."""
    if rec["authorized"] is not True:
        _refuse("authorization_not_granted")
    if rec["inventory_scope"] != F.INVENTORY_SCOPE:
        _refuse("inventory_scope_mismatch")
    if rec["acquisition_id"] != F.TRUSTED_ACQUISITION_ID or rec["final_dataset_fingerprint"] != F.TRUSTED_FINGERPRINT:
        _refuse("trusted_snapshot_mismatch", "acquisition_id or final_dataset_fingerprint")
    if rec["methodology"] != expected_methodology():
        _refuse("methodology_mismatch")
    if rec["recovery_amendment"] != dict(F.RECOVERY_AMENDMENT):
        _refuse("amendment_mismatch")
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
    """Refuses (ExecutionRefused) unless every condition of the module docstring holds. Reads no input data."""
    repo = Path(os.path.realpath(os.fspath(repo_root)))
    today = _today()
    if auth_path is None:
        _refuse("authorization_missing", "a real inventory requires a committed inventory authorization")
    p = Path(os.path.realpath(os.fspath(auth_path)))
    if not p.is_file():
        _refuse("authorization_missing", "authorization file does not exist")
    if p != repo / F.AUTHORIZATION_PATH or os.path.islink(os.fspath(auth_path)):
        _refuse("authorization_location", f"the authorization must be {F.AUTHORIZATION_PATH}")
    _committed(repo, F.AUTHORIZATION_PATH, "authorization_uncommitted")
    data = p.read_bytes()
    rec = parse_record(data)
    check_record_fields(rec, today)
    from src.research.m4v2_acquisition import authorization as AA
    from src.research.m4v2_acquisition import inventory as INV
    try:
        AA.check_methodology(repo)
        AA.check_recovery_amendment(repo)
        trusted = INV.load_trusted_stage_b(repo)
    except AcquisitionRefused as exc:
        _refuse(exc.code, exc.detail)
    if trusted.acquisition_id != F.TRUSTED_ACQUISITION_ID or trusted.final_dataset_fingerprint != F.TRUSTED_FINGERPRINT \
            or trusted.record_sha256 != rec["stage_b_record_sha256"]:
        _refuse("trusted_snapshot_mismatch", "the committed Stage-B record differs from the authorized one")
    for rel in behavior_files(repo) + list(TEST_FILES):
        _committed(repo, rel, "uncommitted_source")
    untracked = subprocess.run(["git", "ls-files", "--others", "--exclude-standard", "--", PACKAGE_DIR, *TEST_FILES],
                               cwd=str(repo), capture_output=True, text=True)
    if untracked.returncode != 0 or untracked.stdout.strip():
        _refuse("untracked_code", "untracked files in the inventory scope (or git status unavailable)")
    prov = provenance_record(repo)
    if prov["behavior_code"]["aggregate_sha256"] != rec["inventory_code_sha256"]:
        _refuse("code_provenance_mismatch", "inventory code differs from the authorized version")
    if prov["test_files"]["aggregate_sha256"] != rec["inventory_test_sha256"]:
        _refuse("code_provenance_mismatch", "inventory tests differ from the authorized version")
    if prov["third_party_versions"] != rec["third_party_versions"]:
        _refuse("dependency_mismatch", "third-party versions differ from the authorized ones")
    target = Path(os.path.realpath(os.fspath(out_dir)))
    if target != repo / F.REAL_OUTPUT_DIR:
        _refuse("output_dir_mismatch", f"the output directory must be {F.REAL_OUTPUT_DIR}")
    if os.path.lexists(target):
        _refuse("output_exists", "the inventory has already run (outputs are never overwritten)")
    head = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=str(repo), capture_output=True, text=True)
    if head.returncode != 0 or len(head.stdout.strip()) != 40:
        _refuse("head_unresolved")
    return {"path": F.AUTHORIZATION_PATH, "sha256": hashlib.sha256(data).hexdigest(), "commit": head.stdout.strip(),
            "approved_by": rec["approved_by"], "approval_date": _date(rec["approval_date"]).isoformat(),
            "expires_on": _date(rec["expires_on"]).isoformat()}
