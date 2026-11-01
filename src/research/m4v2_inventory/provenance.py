"""Deterministic code provenance of the M4-v2 inventory (§AH audit trail: code and test fingerprints).

Behaviour files: the static AST import closure of `src/research/m4v2_inventory/**` and `scripts/run_m4v2_inventory.py`
over repository-local `src.*` modules, including every executed package `__init__.py` -- computed with the
unchanged M4-v1 closure helpers (same supported discovery model and the same disclosed limitations: no dynamic
imports, native extensions or third-party code). The closure therefore includes the reused M4-v1 inventory
modules, `src/data/market_exceptions.py` and the acquisition modules used by the production admission.
Aggregates use the one M4-v1 formula. Third-party versions are the acquisition's distribution-metadata versions
(the same supported Python 3.12 runtime).
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Dict, List, Sequence, Set

from src.research.m4v2_acquisition.provenance import third_party_versions
from src.research.predictive_value.inventory import provenance as V1P

ENTRY_GLOBS = ("src/research/m4v2_inventory/**/*.py",)
ENTRY_FILES = ("scripts/run_m4v2_inventory.py",)
TEST_FILES = ("tests/test_m4v2_inventory.py", "tests/_m4v2_inventory_fixtures.py")
DEPENDENCY_SCOPE = ("static AST import closure of src/research/m4v2_inventory/** and scripts/run_m4v2_inventory.py "
                    "over repository-local src.* modules, including executed package __init__ files; third-party "
                    "libraries by distribution version only")


def behavior_files(repo_root) -> List[str]:
    repo = Path(repo_root).resolve()
    start: Set[Path] = set()
    for g in ENTRY_GLOBS:
        start.update(p for p in repo.glob(g) if p.is_file() and "__pycache__" not in p.parts)
    start.update(repo / f for f in ENTRY_FILES if (repo / f).is_file())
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
