"""Deterministic code provenance of the S1 predictive core: the static AST import closure of
src/research/m4v2_predictive/** over repository-local src.* modules (unchanged M4-v1 closure helpers and aggregate
formula), the two synthetic test files, and the distribution-metadata runtime versions. Candidate identities only."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Dict, List, Sequence, Set

from src.research.m4v2_acquisition.provenance import third_party_versions
from src.research.predictive_value.inventory import provenance as V1P

ENTRY_GLOBS = ("src/research/m4v2_predictive/**/*.py",)
TEST_FILES = ("tests/test_m4v2_predictive_core.py", "tests/_m4v2_predictive_fixtures.py")
DEPENDENCY_SCOPE = ("static AST import closure of src/research/m4v2_predictive/** over repository-local src.* modules, "
                    "including executed package __init__ files; third-party libraries by distribution version only")


def behavior_files(repo_root) -> List[str]:
    repo = Path(repo_root).resolve()
    start: Set[Path] = set()
    for g in ENTRY_GLOBS:
        start.update(p for p in repo.glob(g) if p.is_file() and "__pycache__" not in p.parts)
    seen: Set[Path] = set()
    todo = sorted(start)
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        mod = V1P._module_name(repo, p)
        queued = set(V1P._imports(repo, p))
        if mod:
            queued.update(V1P._package_inits(repo, mod))
        todo.extend(sorted(queued - seen))
    return sorted(p.relative_to(repo).as_posix() for p in seen)


def _hash(repo: Path, rels: Sequence[str]) -> Dict:
    files = [{"path": r, "sha256": hashlib.sha256((repo / r).read_bytes()).hexdigest()} for r in sorted(rels)]
    return {"files": files, "file_count": len(files), "aggregate_sha256": V1P.aggregate_sha256(files)}


def provenance_record(repo_root) -> Dict:
    repo = Path(repo_root).resolve()
    return {"behavior_code": _hash(repo, behavior_files(repo)),
            "test_files": _hash(repo, [t for t in TEST_FILES if (repo / t).is_file()]),
            "dependency_scope": DEPENDENCY_SCOPE, "third_party_versions": third_party_versions()}
