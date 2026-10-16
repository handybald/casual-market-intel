"""Separate execution authorization for the REAL timestamp-only coverage audit.

This is NOT the M4-I2-B inventory authorization and cannot be satisfied by it: the root key, the
field set and the scope differ, so `config/m4_inventory_execution_authorization_v1.yaml` is refused
with `authorization_schema`. No authorization record for this audit exists; creating one requires a
separate project-owner approval.

A real run is refused (nothing read, nothing published) unless the record:
  * lives inside the repository, symlink-free, tracked and unmodified, with EXACTLY the fields below;
  * says authorized: true, the audit scope, data_root '.', and permitted_columns exactly
    [timestamp_utc, symbol];
  * binds the frozen run-01 inventory reference exactly (and the three run-01 artifact hashes in the
    input map equal it);
  * binds every one of the 27 input files by byte SHA-256 (verified before any byte is parsed);
  * binds the diagnostic-code and test aggregates (recomputed from the committed, unmodified tree,
    with no untracked file in the diagnostic scope) and the third-party versions (current environment);
  * binds the output directory -- the run must write exactly there; it must be a canonical path
    below data/reports/, outside the original inventory output, and must not exist yet;
  * has an approval date, an expiry date (the run is refused after it), an approver and a statement.
    Every field is type-checked on the parsed YAML value BEFORE any conversion: approved_by and
    statement must be real strings, non-empty after stripping (null, booleans, numbers and containers
    are refused); dates must be ISO strings or YAML dates (not datetimes, booleans or numbers).
VALIDITY CLOCK: the current New York calendar date (America/New_York) from the system clock, via the
private `_today()`. No public entry point accepts a date or clock; tests replace `_today` explicitly.
This guards against stale records, not against manipulation of the system clock.
Because the bound output directory may not pre-exist and outputs are never overwritten, a record
permits at most one published run unless that output is deliberately deleted -- procedural, not a
security boundary. Code running in the same process could bypass every check.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import re
import subprocess
from pathlib import Path
from typing import Dict, Tuple

from zoneinfo import ZoneInfo

import yaml

from .access import canonical_path, is_under, realpath
from .contract import (ALLOWED_BAR_COLUMNS, AUDIT_SCOPE, FROZEN_INVENTORY_REFERENCE, INVENTORY_RUN_DIR, NY_TIMEZONE,
                       input_paths)
from .errors import AuditRefused
from .provenance import (ENTRY_FILES, TEST_FILES, VERSION_KEYS, diagnostic_files, provenance_record,
                         third_party_versions)

AUTH_KEY = "m4_timestamp_audit_authorization"
AUTH_FIELDS = frozenset({"authorized", "audit_scope", "inventory_reference", "permitted_columns",
                         "diagnostic_code_sha256", "diagnostic_test_sha256", "third_party_versions", "data_root",
                         "output_dir", "expected_input_byte_sha256", "approved_by", "approval_date", "expires_on",
                         "statement"})
UNTRACKED_SCOPE = ("src/research/coverage_audit", *ENTRY_FILES, *TEST_FILES)
OUTPUT_PARENT = "data/reports"
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _refuse(code: str, detail: str = "") -> None:
    raise AuditRefused(code, detail)


def _today() -> dt.date:
    """The validity clock: today's date in New York, from the system clock (private test seam)."""
    return dt.datetime.now(ZoneInfo(NY_TIMEZONE)).date()


def _text(value, what: str) -> str:
    """A required free-text field: an actual str, non-empty after stripping -- checked BEFORE any str()."""
    if type(value) is not str or not value.strip():
        _refuse("authorization_schema", f"{what} must be a non-empty string")
    return value


def _hex64(value, what: str) -> str:
    if type(value) is not str or not _HEX64.match(value):
        _refuse("authorization_schema", f"{what} must be a SHA-256 hex digest")
    return value


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True)


def _committed(repo: Path, rel: str) -> None:
    if _git(repo, "ls-files", "--error-unmatch", "--", rel).returncode != 0:
        _refuse("uncommitted_source", f"{rel} is not tracked")
    if _git(repo, "diff", "--quiet", "HEAD", "--", rel).returncode != 0:
        _refuse("uncommitted_source", f"{rel} has uncommitted changes")


def parse_record(data: bytes) -> dict:
    try:
        raw = yaml.safe_load(data.decode("utf-8")) or {}
    except (yaml.YAMLError, UnicodeDecodeError):
        _refuse("authorization_malformed")
    rec = raw.get(AUTH_KEY) if isinstance(raw, dict) else None
    if not isinstance(rec, dict) or set(rec) != AUTH_FIELDS:
        _refuse("authorization_schema", f"expected exactly {sorted(AUTH_FIELDS)} under '{AUTH_KEY}'")
    return rec


def _date(value, what: str) -> dt.date:
    if type(value) is dt.date:                         # a YAML date (never a datetime, bool or number)
        return value
    if type(value) is not str:
        _refuse("authorization_schema", f"{what} must be YYYY-MM-DD")
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        _refuse("authorization_schema", f"{what} must be YYYY-MM-DD")


def _check_record_fields(rec: dict, out_rel: str, today: dt.date) -> None:
    """Semantic checks that need no repository access. Private: `today` comes from `_today()` only."""
    if rec["authorized"] is not True:
        _refuse("authorization_not_granted")
    if type(rec["audit_scope"]) is not str or rec["audit_scope"] != AUDIT_SCOPE:
        _refuse("authorization_scope")
    if rec["inventory_reference"] != FROZEN_INVENTORY_REFERENCE:
        _refuse("inventory_reference_mismatch", "the record does not bind the frozen run-01 inventory exactly")
    cols = rec["permitted_columns"]
    if type(cols) is not list or cols != list(ALLOWED_BAR_COLUMNS):
        _refuse("column_scope", "permitted_columns must be exactly [timestamp_utc, symbol]")
    if type(rec["data_root"]) is not str or rec["data_root"] != ".":
        _refuse("data_root_mismatch")
    _hex64(rec["diagnostic_code_sha256"], "diagnostic_code_sha256")
    _hex64(rec["diagnostic_test_sha256"], "diagnostic_test_sha256")
    exp = rec["expected_input_byte_sha256"]
    if not isinstance(exp, dict) or set(exp) != set(input_paths()) or \
            not all(isinstance(v, str) and _HEX64.match(v) for v in exp.values()):
        _refuse("input_identity_schema", "expected_input_byte_sha256 must bind exactly the 26 audit inputs")
    for name, key in (("manifest.json", "manifest_sha256"), ("calendar.csv", "calendar_sha256"),
                      ("bar_status.csv", "bar_status_sha256")):
        if exp[f"{INVENTORY_RUN_DIR}/{name}"] != FROZEN_INVENTORY_REFERENCE[key]:
            _refuse("inventory_reference_mismatch", f"{name} identity differs from the frozen run-01 artifact")
    out = rec["output_dir"]
    if type(out) is not str:
        _refuse("output_dir_invalid", "output_dir must be a string")
    if out != out_rel:
        _refuse("output_dir_mismatch", "the run's output directory is not the authorized one")
    parts = out.split("/")
    if any(p in ("", ".", "..") for p in parts) or not out.startswith(OUTPUT_PARENT + "/") or \
            out == INVENTORY_RUN_DIR or out.startswith(INVENTORY_RUN_DIR + "/"):
        _refuse("output_dir_invalid", f"output_dir must be a canonical path below {OUTPUT_PARENT}/, outside run-01")
    approved, expires = _date(rec["approval_date"], "approval_date"), _date(rec["expires_on"], "expires_on")
    if expires < approved:
        _refuse("authorization_schema", "expires_on precedes approval_date")
    if today > expires:
        _refuse("authorization_expired", f"authorization expired on {expires.isoformat()}")
    if today < approved:
        _refuse("authorization_not_yet_valid")
    _text(rec["approved_by"], "approved_by")
    _text(rec["statement"], "statement")
    v = rec["third_party_versions"]
    if type(v) is not dict or tuple(sorted(v)) != VERSION_KEYS or \
            not all(type(x) is str and x.strip() for x in v.values()):
        _refuse("dependency_mismatch", "third_party_versions must map exactly " + ", ".join(VERSION_KEYS))


def authorize_real(auth_path, out_dir, repo_root) -> Tuple[Dict[str, str], dict]:
    """Returns (expected input identities, authorization identity). Refuses on any failed check.
    No date parameter: validity is evaluated against `_today()` (system clock, New York date)."""
    repo = realpath(repo_root)
    today = _today()
    if auth_path is None:
        _refuse("authorization_missing", "a real audit requires a committed authorization record")
    p = realpath(auth_path)
    if not p.is_file():
        _refuse("authorization_missing", "authorization file does not exist")
    if not is_under(p, repo):
        _refuse("authorization_location", "the authorization file must live inside the repository")
    rel = p.relative_to(repo).as_posix()
    canonical_path(repo, rel, error=AuditRefused)
    _committed(repo, rel)
    data = p.read_bytes()
    rec = parse_record(data)
    out_abs = realpath(Path(out_dir).parent) / Path(out_dir).name
    if not is_under(out_abs, repo):
        _refuse("output_dir_invalid", "the output directory must be inside the repository data/reports/")
    _check_record_fields(rec, out_abs.relative_to(repo).as_posix(), today)
    for f in diagnostic_files(repo) + [t for t in TEST_FILES]:
        _committed(repo, f)
    if _git(repo, "ls-files", "--others", "--exclude-standard", "--", *UNTRACKED_SCOPE).stdout.strip():
        _refuse("untracked_code", "untracked files exist in the diagnostic code scope")
    if _git(repo, "status", "--porcelain", "--untracked-files=no").stdout.strip():
        _refuse("working_tree_dirty")
    prov = provenance_record(repo)
    if prov["diagnostic_code"]["aggregate_sha256"] != rec["diagnostic_code_sha256"]:
        _refuse("code_provenance_mismatch", "diagnostic code differs from the authorized version")
    if prov["test_files"]["aggregate_sha256"] != rec["diagnostic_test_sha256"]:
        _refuse("code_provenance_mismatch", "diagnostic tests differ from the authorized version")
    if rec["third_party_versions"] != third_party_versions():
        _refuse("dependency_mismatch", "third-party versions differ from the authorized ones")
    ident = {"authorization_path": rel, "authorization_sha256": hashlib.sha256(data).hexdigest(),
             "authorization_commit": _git(repo, "rev-parse", "HEAD").stdout.strip(),
             "approved_by": rec["approved_by"], "approval_date": _date(rec["approval_date"], "approval_date").isoformat(),
             "expires_on": _date(rec["expires_on"], "expires_on").isoformat(), "output_dir": rec["output_dir"],
             "validity_clock": f"system date, {NY_TIMEZONE}", "validated_on": today.isoformat()}
    return dict(rec["expected_input_byte_sha256"]), ident
