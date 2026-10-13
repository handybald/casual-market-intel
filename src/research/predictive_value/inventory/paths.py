"""Canonical, symlink-free input path resolution.

Every input (event table, bar files, registry, research config, inventory config) is addressed by
its frozen relative path below an authorized root. A path is accepted only if:
  * it is relative, with no '..', '.', or empty components;
  * no component below the (realpath-resolved) root is a symbolic link;
  * its realpath equals root/rel exactly and stays inside the root.
So a synthetic fixture cannot be redirected to real historical inputs through a symlink, and a real
run reads exactly the canonical repository files.

This is input validation, not a sandbox: code running in the same process could still perform
arbitrary native I/O. The audit-hook guard in `access.py` is defense in depth only.
"""
from __future__ import annotations

import os
from pathlib import Path

from .errors import InventoryStop


def realpath(p) -> Path:
    return Path(os.path.realpath(os.fspath(p)))


def is_under(path: Path, root: Path) -> bool:
    p, r = os.fspath(path), os.fspath(root)
    return p == r or p.startswith(r.rstrip(os.sep) + os.sep)


def canonical_input(root: Path, rel: str, error=InventoryStop) -> Path:
    """Resolve `rel` below the realpath'd `root`, refusing traversal and any symlink component."""
    root_real = realpath(root)
    rel = str(rel)
    parts = rel.split("/")
    if os.path.isabs(rel) or "\\" in rel or any(p in ("", ".", "..") for p in parts):
        raise error("path_authorization", f"input path '{rel}' is not a canonical relative path")
    current = root_real
    for part in parts:
        current = current / part
        if os.path.islink(current):
            raise error("path_authorization", f"input path '{rel}' contains a symbolic link")
    resolved = realpath(current)
    if resolved != current or not is_under(resolved, root_real):
        raise error("path_authorization", f"input path '{rel}' resolves outside its authorized location")
    return resolved
