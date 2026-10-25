"""Stage-A identity manifest (Appendix P4.8, milestone 2): deterministic, recomputed from the actual files.

`stage_a_manifest(repo)` binds, in one canonical JSON document (serialize.json_bytes):
  * the frozen scientific methodology (commit, both annotated tags with their tag objects, document SHA-256);
  * the acquisition recovery amendment 01 (path, SHA-256, annotated tag with its tag object, commit), bound
    separately from the unchanged methodology;
  * the preassigned acquisition_id and scope, and the contract version;
  * the release-cluster universe: calendar SHA-256, cluster list and planned-interval table (path, SHA-256,
    row counts) and the expected counts;
  * the acquisition configuration, code and test identities (file lists, per-file SHA-256, aggregates);
  * the runtime: CPython version, linked OpenSSL, platform system/machine, every bound distribution with its
    exact version and the SHA-256 of its installed RECORD, and the pinned requirements file;
  * the D10, milestone-2 and Stage-A v3 documentation evidence;
  * the exact provenance and output schemas (column lists and their canonical CSV-header SHA-256), the
    normalized schema, the Parquet writer settings, the verification checks and record schemas;
  * the implementation-decisions record.
It contains NO data-derived value: no raw response, market-data or Stage-B hash (the Stage-B dataset
fingerprint does not exist before the authorized acquisition). It is not circular: the manifest is not an
input of any identity it records, and nothing it records contains its own hash. Nothing time- or
state-dependent is included (no generation time, no existence flags), so the authorization gate can
regenerate it and require byte equality with the committed file and with the file at the Stage-A tag.
"""
from __future__ import annotations

import platform
import ssl
from importlib import metadata
from pathlib import Path
from typing import Dict

from . import contract as C
from .identity import DESCRIPTOR_SCHEMA_VERSION
from .provenance import TEST_FILES, provenance_record
from .serialize import csv_line, json_bytes, sha256_bytes

STAGE_A_MANIFEST_VERSION = 3


def _file(repo: Path, rel: str) -> Dict[str, object]:
    return {"path": rel, "sha256": sha256_bytes((repo / rel).read_bytes())}


def _csv_schema(header) -> Dict[str, object]:
    return {"columns": list(header), "header_sha256": sha256_bytes(csv_line(header))}


def _record_digest(dist: str):
    try:
        text = metadata.distribution(dist).read_text("RECORD")
    except metadata.PackageNotFoundError:
        return None
    return None if text is None else sha256_bytes(text.encode("utf-8"))


def _git_out(repo: Path, *args: str) -> str:
    from .gitcheck import git
    return git(repo, *args).stdout.strip()


def stage_a_manifest(repo_root) -> Dict[str, object]:
    from .authorization import AUTH_FIELDS
    from .inventory import STAGE_B_KEY, STAGE_B_SCHEMA
    from .snapshot import MANIFEST_SCHEMA_VERSION
    from .verify import CHECKS
    repo = Path(repo_root).resolve()
    prov = provenance_record(repo)
    spec_rows = {C.CLUSTER_LIST: 250, C.PLANNED_INTERVALS: 500}
    return {
        "stage_a_manifest_version": STAGE_A_MANIFEST_VERSION,
        "stage_a_version": C.STAGE_A_VERSION,
        "stage_a_tag": C.STAGE_A_TAG,
        "supersedes": dict(C.STAGE_A_SUPERSEDES),
        "acquisition_id": C.ACQUISITION_ID,
        "acquisition_scope": C.ACQUISITION_SCOPE,
        "contract_version": C.CONTRACT_VERSION,
        "methodology": {
            "commit": C.METHODOLOGY_COMMIT,
            "tags": {t: {"tag_object": _git_out(repo, "rev-parse", f"refs/tags/{t}"),
                         "commit": _git_out(repo, "rev-parse", f"{t}^{{commit}}")} for t in C.METHODOLOGY_TAGS},
            "documents": dict(C.METHODOLOGY_DOCUMENTS),
        },
        "recovery_amendment": dict(C.RECOVERY_AMENDMENT,
                                   tag_object=_git_out(repo, "rev-parse", f"refs/tags/{C.RECOVERY_AMENDMENT['tag']}"),
                                   tag_commit=_git_out(repo, "rev-parse", f"{C.RECOVERY_AMENDMENT['tag']}^{{commit}}")),
        "universe": {
            "calendar": {"path": C.CALENDAR_PATH, "sha256": C.CALENDAR_SHA256},
            "cluster_list": dict(_file(repo, C.CLUSTER_LIST), rows=spec_rows[C.CLUSTER_LIST]),
            "planned_intervals": dict(_file(repo, C.PLANNED_INTERVALS), rows=spec_rows[C.PLANNED_INTERVALS]),
            "expected": {k: (list(v) if isinstance(v, tuple) else v) for k, v in C.EXPECTED_UNIVERSE.items()},
            "symbols": list(C.SYMBOLS), "offsets": [C.OFFSET_FIRST, C.OFFSET_LAST],
        },
        "configuration": _file(repo, C.CONFIGURATION_PATH),
        "acquisition_code": prov["acquisition_code"],
        "acquisition_tests": dict(prov["acquisition_tests"], declared_files=list(TEST_FILES)),
        "runtime": {
            "python": platform.python_version(),
            "implementation": platform.python_implementation(),
            "openssl": ssl.OPENSSL_VERSION,
            "openssl_version_info": list(ssl.OPENSSL_VERSION_INFO),
            "platform": {"system": platform.system(), "machine": platform.machine()},
            "supported": dict(C.SUPPORTED_RUNTIME),
            "distributions": {d: {"version": prov["third_party_versions"][f"dist:{d}"], "record_sha256": _record_digest(d)}
                              for d in C.DEPENDENCY_DISTRIBUTIONS},
            "requirements": _file(repo, C.RUNTIME_REQUIREMENTS),
        },
        "documentation": {"d10": [dict(d) for d in C.DOCUMENTATION_EVIDENCE],
                          "milestone_2": [dict(d) for d in C.MILESTONE2_DOCUMENTATION_EVIDENCE],
                          "stage_a_v3": [dict(d) for d in C.STAGE_A_V3_DOCUMENTATION_EVIDENCE],
                          "comparison": "no semantic change: visible text identical except relative age labels; "
                                        "raw differences are documentation-platform metadata only",
                          "comparison_stage_a_v3": "against milestone 2: visible text identical except one relative "
                                                   "age label; every relied-on P4.10 term count identical; raw "
                                                   "differences are documentation-platform metadata only"},
        "schemas": {
            "attempt_log": _csv_schema(C.ATTEMPT_LOG_HEADER),
            "attempt_supervision": _csv_schema(C.SUPERVISION_HEADER),
            "response_evidence": dict(_csv_schema(C.RESPONSE_EVIDENCE_HEADER), headers=list(C.EVIDENCE_HEADERS),
                                      completeness=[C.RESPONSE_COMPLETE, C.RESPONSE_HEADERS_ONLY]),
            "worker_ipc": {"result": "M4V2-WORKER-1", "readiness": "M4V2-READY-1", "start": "M4V2-START-1",
                           "headers": "M4V2-HEADERS-1", "headers_ack_line": "M4V2-HEADERS-ACK-1",
                           "failure_phases": ["before_headers", "after_headers"]},
            "interval_record": _csv_schema(C.INTERVAL_RECORD_HEADER),
            "inventory_projection": _csv_schema(C.PROJECTION_HEADER),
            "cluster_list": _csv_schema(C.CLUSTER_LIST_HEADER),
            "planned_intervals": _csv_schema(C.PLANNED_INTERVALS_HEADER),
            "normalized_columns": [list(c) for c in C.NORMALIZED_COLUMNS],
            "parquet_writer": dict(C.PARQUET_WRITER),
            "raw_body_file": C.RAW_BODY_FILE,
            "snapshot_manifest_schema_version": MANIFEST_SCHEMA_VERSION,
            "descriptor_schema_version": DESCRIPTOR_SCHEMA_VERSION,
            "verification_checks": list(CHECKS),
            "authorization_fields": sorted(AUTH_FIELDS),
            "stage_b_record": {"root_key": STAGE_B_KEY, "fields": sorted(STAGE_B_SCHEMA)},
        },
        "serialization": {
            "hash": "SHA-256 over exact bytes, lower-case hex",
            "csv": "UTF-8, LF, comma, one header row, no quoting; no comma/quote/CR/LF in fields; true/false; "
                   "empty field = undefined; floats refused",
            "json": "sort_keys, indent 2, ensure_ascii False, NaN refused, LF, trailing newline",
            "code_aggregate": "SHA-256 of the compact JSON list [[path, sha256], ...] sorted by path",
            "final_dataset_fingerprint": "sha256: + SHA-256(canonical snapshot manifest bytes); Stage B only",
        },
        "implementation_decisions": _file(repo, C.IMPLEMENTATION_DECISIONS),
        "stage_b": {"final_dataset_fingerprint": None,
                    "status": "not available: created only by an authorized acquisition (P4.8 milestone 3)"},
    }


def stage_a_manifest_bytes(repo_root) -> bytes:
    return json_bytes(stage_a_manifest(repo_root))
