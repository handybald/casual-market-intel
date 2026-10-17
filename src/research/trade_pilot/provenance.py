"""Code provenance of the trade-eligibility pilot (independent of every earlier fingerprint).

PILOT CODE = the static import closure (AST) of `src/research/trade_pilot/**` and the CLI
`scripts/run_m4_trade_pilot.py`, restricted to repository-local `src.*` modules, plus every package
`__init__.py` on the way. Neither the frozen inventory nor the frozen timestamp audit imports this package,
and this package imports neither of them, so both earlier fingerprints are unaffected. The frozen
specification files are bound separately by their own SHA-256 identities (contract.SPEC_SHA256).
Third-party code is recorded by version only. Disclosed limits: dynamic imports, runtime-built import
strings and native extensions are not covered.
"""
from __future__ import annotations

import ast
import hashlib
import json
import platform
from pathlib import Path
from typing import Dict, List, Sequence, Set

ENTRY_GLOBS = ("src/research/trade_pilot/**/*.py",)
ENTRY_FILES = ("scripts/run_m4_trade_pilot.py",)
TEST_FILES = ("tests/test_m4_trade_pilot.py",)
VERSION_KEYS = ("python", "requests", "yaml")


def _module_file(repo: Path, dotted: str):
    if not dotted.startswith("src"):
        return None
    base = repo.joinpath(*dotted.split("."))
    for cand in (base.with_suffix(".py"), base / "__init__.py"):
        if cand.is_file():
            return cand
    return None


def _inits(repo: Path, dotted: str) -> List[Path]:
    parts = dotted.split(".")
    return [repo.joinpath(*parts[:i], "__init__.py") for i in range(1, len(parts) + 1)
            if repo.joinpath(*parts[:i], "__init__.py").is_file()]


def _module_name(repo: Path, path: Path):
    parts = list(path.relative_to(repo).with_suffix("").parts)
    if not parts or parts[0] != "src":
        return None
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _imports(repo: Path, path: Path) -> Set[Path]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    me, is_pkg = _module_name(repo, path), path.name == "__init__.py"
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
                found.update(_inits(repo, t))
    return found


def pilot_files(repo_root) -> List[str]:
    repo = Path(repo_root).resolve()
    todo: List[Path] = []
    for g in ENTRY_GLOBS:
        todo += [p for p in repo.glob(g) if p.is_file() and "__pycache__" not in p.parts]
    todo += [repo / f for f in ENTRY_FILES if (repo / f).is_file()]
    seen: Set[Path] = set()
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        queued = _imports(repo, p)
        mod = _module_name(repo, p)
        if mod:
            queued.update(_inits(repo, mod))
        todo.extend(sorted(queued - seen))
    return sorted(p.relative_to(repo).as_posix() for p in seen)


def aggregate_sha256(files: Sequence[Dict]) -> str:
    return hashlib.sha256(json.dumps([[f["path"], f["sha256"]] for f in files],
                                     separators=(",", ":")).encode()).hexdigest()


def _hash(repo: Path, rels: Sequence[str]) -> Dict:
    files = [{"path": r, "sha256": hashlib.sha256((repo / r).read_bytes()).hexdigest()} for r in rels]
    return {"aggregate_sha256": aggregate_sha256(files), "file_count": len(files), "files": files}


def third_party_versions() -> Dict[str, str]:
    import requests
    import yaml
    return {"python": platform.python_version(), "requests": requests.__version__, "yaml": yaml.__version__}


def provenance_record(repo_root) -> Dict:
    repo = Path(repo_root).resolve()
    return {"pilot_code": _hash(repo, pilot_files(repo)),
            "test_files": _hash(repo, [t for t in TEST_FILES if (repo / t).is_file()]),
            "third_party_versions": third_party_versions()}
