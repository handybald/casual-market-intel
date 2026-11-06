"""Deterministic code provenance of the S2 inference core. Self-contained (standard library only): importing the M4-v1
or acquisition provenance helpers would execute package initializers that import real-data runners and readers.

  * behaviour code: the static AST import closure of src/research/m4v2_inference/** over repository-local src.*
    modules, including every package __init__ along each imported module path (the same closure rule and the same
    aggregate formula as the M4-v1 / D14 / AE2 / S1 provenance: SHA-256 of the compact JSON list [[path, sha256], ...]
    in lexical path order);
  * tests: the two synthetic test files;
  * runtime: CPython and OpenSSL versions and the installed distribution version of numpy (the only third-party
    runtime dependency) and pytest (test runner), from distribution metadata.
Candidate identities only.
"""
from __future__ import annotations

import ast
import hashlib
import json
import platform
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set

ENTRY_GLOBS = ("src/research/m4v2_inference/**/*.py",)
TEST_FILES = ("tests/test_m4v2_inference.py", "tests/_m4v2_inference_oracles.py")
DISTRIBUTIONS = ("numpy", "pytest")
DEPENDENCY_SCOPE = ("static AST import closure of src/research/m4v2_inference/** over repository-local src.* modules, "
                    "including executed package __init__ files; third-party libraries by distribution version only")


def _module_name(repo: Path, path: Path) -> Optional[str]:
    parts = list(path.relative_to(repo).with_suffix("").parts)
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
    parts = dotted.split(".")
    return [repo.joinpath(*parts[:i], "__init__.py") for i in range(1, len(parts) + 1)
            if repo.joinpath(*parts[:i], "__init__.py").is_file()]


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
    return found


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
        mod = _module_name(repo, p)
        queued = set(_imports(repo, p))
        if mod:
            queued.update(_package_inits(repo, mod))
        todo.extend(sorted(queued - seen))
    return sorted(p.relative_to(repo).as_posix() for p in seen)


def aggregate_sha256(files: Sequence[Dict]) -> str:
    return hashlib.sha256(json.dumps([[f["path"], f["sha256"]] for f in files], separators=(",", ":")).encode()).hexdigest()


def _hash(repo: Path, rels: Sequence[str]) -> Dict:
    files = [{"path": r, "sha256": hashlib.sha256((repo / r).read_bytes()).hexdigest()} for r in sorted(rels)]
    return {"files": files, "file_count": len(files), "aggregate_sha256": aggregate_sha256(files)}


def runtime_versions() -> Dict[str, str]:
    import ssl
    from importlib import metadata
    out = {"openssl": ssl.OPENSSL_VERSION, "python": platform.python_version()}
    for d in DISTRIBUTIONS:
        try:
            out[f"dist:{d}"] = metadata.version(d)
        except metadata.PackageNotFoundError:
            out[f"dist:{d}"] = "not installed"
    return out


def provenance_record(repo_root) -> Dict:
    repo = Path(repo_root).resolve()
    return {"behavior_code": _hash(repo, behavior_files(repo)),
            "test_files": _hash(repo, [t for t in TEST_FILES if (repo / t).is_file()]),
            "dependency_scope": DEPENDENCY_SCOPE, "runtime_versions": runtime_versions()}
