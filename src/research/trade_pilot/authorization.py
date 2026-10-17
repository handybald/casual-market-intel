"""Separate execution authorization for the REAL trade-eligibility pilot.

Neither the M4-I2-B inventory authorization nor the M4-I2-C3 timestamp-audit authorization can satisfy
it: the root key, the field set and the scope differ, so both are refused with `authorization_schema`.
No pilot authorization exists; creating one (with authorized: true) requires a separate project-owner
approval. A real run is refused (nothing requested, nothing published) unless the record:
  * lives inside the repository, symlink-free, tracked and unmodified, with EXACTLY the fields below;
  * says authorized: true and the pilot scope;
  * binds the five frozen specification identities (sample, request intervals, minute identifiers,
    condition rules, protocol) -- which must also equal the committed files;
  * binds the pilot code and test aggregates (recomputed from the committed, unmodified tree, with no
    untracked file in the pilot scope) and the third-party versions (current environment);
  * binds the endpoint, `feed: sip`, the symbols [QQQ, SPY], the exact request limits and the names
    (never the values) of the credential environment variables;
  * binds the output directory -- the run must write exactly there; it must be a canonical path below
    data/reports/, outside the original inventory and timestamp-audit outputs, and must not exist yet;
  * binds the frozen inventory and timestamp-audit references exactly;
  * has an approver, an approval date, an expiry no more than MAX_VALIDITY_DAYS later, and a statement.
    Every field is type-checked on the parsed YAML value BEFORE any conversion.
VALIDITY CLOCK: today's New York date from the system clock via the private `_today()`; no public entry
point accepts a date. This guards against stale records, not against clock manipulation. Because the
output directory may not pre-exist and outputs are never overwritten, a record permits at most one
published run unless that output is deliberately deleted -- procedural, not a security boundary.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import os
import re
import subprocess
from pathlib import Path
from typing import Tuple

from zoneinfo import ZoneInfo

import yaml

from . import contract as C
from .errors import PilotRefused
from .provenance import ENTRY_FILES, TEST_FILES, VERSION_KEYS, pilot_files, provenance_record, third_party_versions

AUTH_KEY = "m4_trade_pilot_authorization"
AUTH_FIELDS = frozenset({
    "authorized", "pilot_scope", "sample_manifest_sha256", "request_intervals_sha256", "minute_identifiers_sha256",
    "condition_rules_sha256", "pilot_protocol_sha256", "pilot_code_sha256", "pilot_test_sha256",
    "third_party_versions", "endpoint", "feed", "symbols", "request_limits", "credential_env_vars", "output_dir",
    "diagnostic_references", "approved_by", "approval_date", "expires_on", "statement"})
SPEC_FIELD = {"sample_manifest_sha256": C.SAMPLE_MANIFEST, "request_intervals_sha256": C.REQUEST_INTERVALS,
              "minute_identifiers_sha256": C.MINUTE_IDENTIFIERS, "condition_rules_sha256": C.CONDITION_RULES,
              "pilot_protocol_sha256": C.PILOT_PROTOCOL}
UNTRACKED_SCOPE = ("src/research/trade_pilot", C.SPEC_DIR, *ENTRY_FILES, *TEST_FILES)
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _refuse(code: str, detail: str = "") -> None:
    raise PilotRefused(code, detail)


def _today() -> dt.date:
    """The validity clock: today's date in New York, from the system clock (private test seam)."""
    return dt.datetime.now(ZoneInfo(C.NY_TIMEZONE)).date()


def realpath(p) -> Path:
    return Path(os.path.realpath(os.fspath(p)))


def is_under(path, root) -> bool:
    p, r = os.fspath(path), os.fspath(root)
    return p == r or p.startswith(r.rstrip(os.sep) + os.sep)


def canonical_rel(root: Path, rel: str) -> Path:
    parts = rel.split("/")
    if os.path.isabs(rel) or "\\" in rel or any(p in ("", ".", "..") for p in parts):
        _refuse("path_authorization", f"'{rel}' is not a canonical relative path")
    cur = root
    for part in parts:
        cur = cur / part
        if os.path.islink(cur):
            _refuse("path_authorization", f"'{rel}' contains a symbolic link")
    return cur


def _text(value, what: str) -> str:
    if type(value) is not str or not value.strip():
        _refuse("authorization_schema", f"{what} must be a non-empty string")
    return value


def _hex64(value, what: str) -> str:
    if type(value) is not str or not _HEX64.match(value):
        _refuse("authorization_schema", f"{what} must be a SHA-256 hex digest")
    return value


def _date(value, what: str) -> dt.date:
    if type(value) is dt.date:
        return value
    if type(value) is not str:
        _refuse("authorization_schema", f"{what} must be YYYY-MM-DD")
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        _refuse("authorization_schema", f"{what} must be YYYY-MM-DD")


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


def _int_map(value, expected: dict, code: str) -> None:
    if type(value) is not dict or set(value) != set(expected) or \
            any(type(value[k]) is not int or value[k] != v for k, v in expected.items()):
        _refuse(code, "must equal the frozen values exactly")


def _check_record_fields(rec: dict, out_rel: str, today: dt.date) -> None:
    """Semantic checks that need no repository access. Private: `today` comes from `_today()` only."""
    if rec["authorized"] is not True:
        _refuse("authorization_not_granted")
    if type(rec["pilot_scope"]) is not str or rec["pilot_scope"] != C.PILOT_SCOPE:
        _refuse("authorization_scope")
    for fld, rel in SPEC_FIELD.items():
        if _hex64(rec[fld], fld) != C.SPEC_SHA256[rel]:
            _refuse("spec_identity_mismatch", f"{fld} differs from the frozen specification")
    _hex64(rec["pilot_code_sha256"], "pilot_code_sha256")
    _hex64(rec["pilot_test_sha256"], "pilot_test_sha256")
    if type(rec["endpoint"]) is not str or rec["endpoint"] != C.ENDPOINT:
        _refuse("endpoint_scope", f"endpoint must be exactly '{C.ENDPOINT}'")
    if type(rec["feed"]) is not str or rec["feed"] != C.FEED:
        _refuse("feed_scope", "feed must be exactly 'sip' (no fallback feed exists)")
    if type(rec["symbols"]) is not list or rec["symbols"] != list(C.SYMBOLS):
        _refuse("symbol_scope", f"symbols must be exactly {list(C.SYMBOLS)}")
    _int_map(rec["request_limits"], C.REQUEST_LIMITS, "request_limits_mismatch")
    if type(rec["credential_env_vars"]) is not list or rec["credential_env_vars"] != list(C.CREDENTIAL_ENV_VARS):
        _refuse("credential_scope", f"credential_env_vars must be exactly {list(C.CREDENTIAL_ENV_VARS)}")
    refs = rec["diagnostic_references"]
    if type(refs) is not dict or refs != {"inventory": C.FROZEN_INVENTORY_REFERENCE,
                                          "timestamp_audit": C.TIMESTAMP_AUDIT_REFERENCE}:
        _refuse("reference_mismatch", "diagnostic_references must bind the frozen inventory and timestamp audit exactly")
    out = rec["output_dir"]
    if type(out) is not str:
        _refuse("output_dir_invalid", "output_dir must be a string")
    if out != out_rel:
        _refuse("output_dir_mismatch", "the run's output directory is not the authorized one")
    parts = out.split("/")
    if any(p in ("", ".", "..") for p in parts) or not out.startswith(C.OUTPUT_PARENT + "/") or \
            any(out == d or out.startswith(d + "/") or d.startswith(out + "/") for d in C.PROTECTED_OUTPUT_DIRS):
        _refuse("output_dir_invalid", f"output_dir must be canonical below {C.OUTPUT_PARENT}/ and outside earlier outputs")
    approved, expires = _date(rec["approval_date"], "approval_date"), _date(rec["expires_on"], "expires_on")
    if expires < approved:
        _refuse("authorization_schema", "expires_on precedes approval_date")
    if (expires - approved).days > C.MAX_VALIDITY_DAYS:
        _refuse("authorization_schema", f"validity may not exceed {C.MAX_VALIDITY_DAYS} days")
    if today > expires:
        _refuse("authorization_expired", f"authorization expired on {expires.isoformat()}")
    if today < approved:
        _refuse("authorization_not_yet_valid")
    _text(rec["approved_by"], "approved_by")
    _text(rec["statement"], "statement")
    v = rec["third_party_versions"]
    if type(v) is not dict or tuple(sorted(v)) != VERSION_KEYS or not all(type(x) is str and x.strip() for x in v.values()):
        _refuse("dependency_mismatch", "third_party_versions must map exactly " + ", ".join(VERSION_KEYS))


def authorize_real(auth_path, out_dir, repo_root) -> dict:
    """Returns the authorization identity, or raises PilotRefused. No date parameter."""
    repo = realpath(repo_root)
    today = _today()
    if auth_path is None:
        _refuse("authorization_missing", "a real pilot run requires a committed pilot authorization record")
    p = realpath(auth_path)
    if not p.is_file():
        _refuse("authorization_missing", "authorization file does not exist")
    if not is_under(p, repo):
        _refuse("authorization_location", "the authorization file must live inside the repository")
    rel = p.relative_to(repo).as_posix()
    canonical_rel(repo, rel)
    _committed(repo, rel)
    data = p.read_bytes()
    rec = parse_record(data)
    out_abs = realpath(Path(out_dir).parent) / Path(out_dir).name
    if not is_under(out_abs, repo):
        _refuse("output_dir_invalid", "the output directory must be inside the repository data/reports/")
    _check_record_fields(rec, out_abs.relative_to(repo).as_posix(), today)
    for f in pilot_files(repo) + list(TEST_FILES) + list(C.SPEC_FILES):
        _committed(repo, f)
    if _git(repo, "ls-files", "--others", "--exclude-standard", "--", *UNTRACKED_SCOPE).stdout.strip():
        _refuse("untracked_code", "untracked files exist in the pilot scope")
    if _git(repo, "status", "--porcelain", "--untracked-files=no").stdout.strip():
        _refuse("working_tree_dirty")
    for rel_spec in C.SPEC_FILES:
        if hashlib.sha256((repo / rel_spec).read_bytes()).hexdigest() != C.SPEC_SHA256[rel_spec]:
            _refuse("spec_identity_mismatch", rel_spec)
    prov = provenance_record(repo)
    if prov["pilot_code"]["aggregate_sha256"] != rec["pilot_code_sha256"]:
        _refuse("code_provenance_mismatch", "pilot code differs from the authorized version")
    if prov["test_files"]["aggregate_sha256"] != rec["pilot_test_sha256"]:
        _refuse("code_provenance_mismatch", "pilot tests differ from the authorized version")
    if rec["third_party_versions"] != third_party_versions():
        _refuse("dependency_mismatch", "third-party versions differ from the authorized ones")
    return {"authorization_path": rel, "authorization_sha256": hashlib.sha256(data).hexdigest(),
            "authorization_commit": _git(repo, "rev-parse", "HEAD").stdout.strip(),
            "approved_by": rec["approved_by"], "approval_date": _date(rec["approval_date"], "approval_date").isoformat(),
            "expires_on": _date(rec["expires_on"], "expires_on").isoformat(), "output_dir": rec["output_dir"],
            "validity_clock": f"system date, {C.NY_TIMEZONE}", "validated_on": today.isoformat()}


def expected_record_template() -> Tuple[str, dict]:
    """The exact field values a future record must carry, except approval identity and validity (for
    documentation and tests; it is NOT an authorization and is never written by this package)."""
    return AUTH_KEY, {
        "authorized": False, "pilot_scope": C.PILOT_SCOPE,
        **{fld: C.SPEC_SHA256[rel] for fld, rel in SPEC_FIELD.items()},
        "pilot_code_sha256": None, "pilot_test_sha256": None, "third_party_versions": None,
        "endpoint": C.ENDPOINT, "feed": C.FEED, "symbols": list(C.SYMBOLS), "request_limits": dict(C.REQUEST_LIMITS),
        "credential_env_vars": list(C.CREDENTIAL_ENV_VARS), "output_dir": "data/reports/m4_trade_pilot/v1/run-01",
        "diagnostic_references": {"inventory": dict(C.FROZEN_INVENTORY_REFERENCE),
                                  "timestamp_audit": dict(C.TIMESTAMP_AUDIT_REFERENCE)},
        "approved_by": None, "approval_date": None, "expires_on": None, "statement": None}
