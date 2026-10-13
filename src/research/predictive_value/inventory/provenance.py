"""Deterministic code provenance for the inventory (behavior-affecting dependency closure).

The behavior files are the static import closure of the inventory package and its CLI, restricted
to repository-local modules: every `src.*` module reached through absolute or relative imports,
plus every package `__init__.py` executed on the way. Today this includes, besides the inventory
package itself, `src/data/market_exceptions.py` (registry parsing, symbol applicability and
interval semantics, i.e. exception precedence inputs) and the `src`, `src.data` package
initializers. The closure is computed from the source (AST), not configured by hand, so a newly
imported local module cannot be silently left out.

Third-party libraries are not hashed; their versions (plus the Python version) are recorded and are
bound into an execution authorization. Test files are hashed separately (verification scope).

SUPPORTED DISCOVERY MODEL (and nothing beyond it is claimed):
  * static `import a.b`, `from a.b import c` (c may be a submodule) and relative `from .x import y`
    statements anywhere in a module's source, including inside functions and conditionals;
  * targets that resolve to `src/**.py` or `src/**/__init__.py` files of the repository;
  * every package `__init__.py` on the path of each discovered module -- and each such initializer
    is itself scanned for further imports (a module is "visited" only after its imports are queued).
NOT covered (disclosed limitations): dynamic imports (`importlib`, `__import__`, `exec`), imports
built from runtime strings, `sys.path` manipulation, native extensions, non-Python data files read
at runtime (other than the declared inputs and configuration), and third-party library code.
"""
from __future__ import annotations

import ast
import hashlib
import json
import platform
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set

from . import frozen as F

ENTRY_GLOBS = ("src/research/predictive_value/**/*.py",)
ENTRY_FILES = ("scripts/run_m4_inventory.py",)
TEST_FILES = ("tests/test_m4_inventory.py", "tests/_m4_inventory_fixtures.py")
THIRD_PARTY = ("numpy", "pyarrow", "yaml")
VERSION_KEYS = ("numpy", "pyarrow", "python", "yaml")      # exact key set of third_party_versions
DEPENDENCY_SCOPE = ("static AST import closure of src/research/predictive_value/** and "
                    "scripts/run_m4_inventory.py over repository-local src.* modules, including "
                    "executed package __init__ files; third-party libraries by version only")


def _module_name(repo: Path, path: Path) -> Optional[str]:
    rel = path.relative_to(repo).with_suffix("")
    parts = list(rel.parts)
    if not parts or parts[0] != "src":
        return None
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _module_file(repo: Path, dotted: str) -> Optional[Path]:
    if not dotted.startswith("src"):
        return None
    base = repo.joinpath(*dotted.split("."))
    for cand in (base.with_suffix(".py"), base / "__init__.py"):
        if cand.is_file():
            return cand
    return None


def _package_inits(repo: Path, dotted: str) -> List[Path]:
    out = []
    parts = dotted.split(".")
    for i in range(1, len(parts) + 1):
        init = repo.joinpath(*parts[:i], "__init__.py")
        if init.is_file():
            out.append(init)
    return out


def _imports(repo: Path, path: Path) -> Set[Path]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    me = _module_name(repo, path)
    is_pkg = path.name == "__init__.py"
    found: Set[Path] = set()
    for node in ast.walk(tree):
        targets: List[str] = []
        if isinstance(node, ast.Import):
            targets = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                if me is None:
                    continue
                pkg = me.split(".") if is_pkg else me.split(".")[:-1]
                pkg = pkg[: len(pkg) - (node.level - 1)]
                base = ".".join(pkg + ([node.module] if node.module else []))
            else:
                base = node.module or ""
            targets = [base] + [f"{base}.{a.name}" for a in node.names]
        for t in targets:
            f = _module_file(repo, t)
            if f is not None:
                found.add(f)
                found.update(_package_inits(repo, t))
    return found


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
        seen.add(p)                                   # visited: its imports are queued just below
        mod = _module_name(repo, p)
        queued = set(_imports(repo, p))
        if mod:
            queued.update(_package_inits(repo, mod))  # parent initializers are SCANNED, not just listed
        todo.extend(sorted(queued - seen))
    return sorted(p.relative_to(repo).as_posix() for p in seen)


def aggregate_sha256(files: Sequence[Dict]) -> str:
    """The one aggregate formula over ordered [{path, sha256}] records (execution and verification)."""
    return hashlib.sha256(json.dumps([[f["path"], f["sha256"]] for f in files], separators=(",", ":")).encode()).hexdigest()


def _hash_files(repo: Path, rels: Sequence[str]) -> Dict:
    files = [{"path": r, "sha256": hashlib.sha256((repo / r).read_bytes()).hexdigest()} for r in rels]
    return {"files": files, "file_count": len(files), "aggregate_sha256": aggregate_sha256(files)}


def third_party_versions() -> Dict[str, str]:
    import numpy
    import pyarrow
    import yaml
    return {"numpy": numpy.__version__, "pyarrow": pyarrow.__version__, "python": platform.python_version(),
            "yaml": yaml.__version__}


def provenance_record(repo_root, config_label: str, config_sha256: str) -> Dict:
    repo = Path(repo_root).resolve()
    behavior = _hash_files(repo, behavior_files(repo))
    tests = _hash_files(repo, [t for t in TEST_FILES if (repo / t).is_file()])
    return {
        "behavior_code": behavior,
        "configuration": {"path": config_label, "sha256": config_sha256},
        "dependency_scope": DEPENDENCY_SCOPE,
        "frozen_references": {"amendment_path": F.AMENDMENT_PATH, "problem_definition": F.PROBLEM_DEFINITION,
                              "protocol": F.PROTOCOL},
        "test_files": tests,
        "third_party_versions": third_party_versions(),
    }
