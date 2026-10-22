"""Stage-A code and test provenance (Appendix P4.8; P4.9 item 13).

ACQUISITION CODE = the static import closure (AST) of `src/research/m4v2_acquisition/**/*.py` and the CLI
`scripts/run_m4v2_acquisition.py`, restricted to repository-local `src.*` modules, plus every package
`__init__.py` on the way. ACQUISITION TESTS = `tests/test_m4v2_acquisition.py` and its two fixture modules
(synthetic fakes; synthetic worker targets).
Aggregate = SHA-256 of the compact JSON list [[path, sha256], ...] sorted by path -- the repository's
established algorithm (as for the frozen trade pilot). The package imports no other research package,
so no earlier fingerprint is affected. Third-party code is bound by exact distribution version only
(the interpreter, the linked TLS library and the complete transitive closure, see VERSION_KEYS).
Disclosed limits: dynamic imports, runtime-built import strings and native extensions are not covered.
"""
from __future__ import annotations

import ast
import hashlib
import json
import platform
from pathlib import Path
from typing import Dict, List, Sequence, Set

from . import contract as C

ENTRY_GLOBS = ("src/research/m4v2_acquisition/**/*.py",)
ENTRY_FILES = ("scripts/run_m4v2_acquisition.py",)
TEST_FILES = ("tests/test_m4v2_acquisition.py", "tests/_m4v2_acquisition_fakes.py", "tests/_m4v2_worker_targets.py")
# Runtime identity: the interpreter version, the linked TLS library and every bound distribution
# (contract.DEPENDENCY_DISTRIBUTIONS: the complete third-party import closure, transitive ones included).
VERSION_KEYS = tuple(sorted(("openssl", "python") + tuple(f"dist:{d}" for d in C.DEPENDENCY_DISTRIBUTIONS)))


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


def acquisition_files(repo_root) -> List[str]:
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
    files = [{"path": r, "sha256": hashlib.sha256((repo / r).read_bytes()).hexdigest()} for r in sorted(rels)]
    return {"aggregate_sha256": aggregate_sha256(files), "file_count": len(files), "files": files}


def third_party_versions() -> Dict[str, str]:
    """Exact versions from the installed distribution metadata (not module attributes)."""
    import ssl
    from importlib import metadata
    out = {"openssl": ssl.OPENSSL_VERSION, "python": platform.python_version()}
    for d in C.DEPENDENCY_DISTRIBUTIONS:
        try:
            out[f"dist:{d}"] = metadata.version(d)
        except metadata.PackageNotFoundError:
            out[f"dist:{d}"] = "not installed"
    return out


def runtime_problems() -> List[str]:
    """Why this interpreter is not the supported acquisition runtime (empty list = supported):
    CPython 3.12 linked against OpenSSL >= 1.1.1 (never LibreSSL), with every bound distribution installed."""
    import ssl
    want = C.SUPPORTED_RUNTIME
    problems = []
    version = ".".join(platform.python_version_tuple())
    if platform.python_implementation() != "CPython" or ".".join(version.split(".")[:2]) != want["python_major_minor"]:
        problems.append(f"python {version} is not CPython {want['python_major_minor']}")
    if not ssl.OPENSSL_VERSION.startswith(str(want["ssl_library"]) + " ") or "LibreSSL" in ssl.OPENSSL_VERSION:
        problems.append(f"TLS library {ssl.OPENSSL_VERSION!r} is not {want['ssl_library']}")
    elif tuple(ssl.OPENSSL_VERSION_INFO[:3]) < tuple(want["min_openssl_version_info"]):
        problems.append(f"{ssl.OPENSSL_VERSION} is older than OpenSSL 1.1.1")
    missing = [k for k, v in third_party_versions().items() if v == "not installed"]
    if missing:
        problems.append("missing distributions: " + ", ".join(missing))
    return problems


def provenance_record(repo_root) -> Dict:
    repo = Path(repo_root).resolve()
    return {"acquisition_code": _hash(repo, acquisition_files(repo)),
            "acquisition_tests": _hash(repo, [t for t in TEST_FILES if (repo / t).is_file()]),
            "third_party_versions": third_party_versions()}
