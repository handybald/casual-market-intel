"""Minimal git checks for committed governance records (read-only `git` invocations)."""
from __future__ import annotations

import subprocess
from pathlib import Path

from .errors import AcquisitionRefused


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True)


def committed(repo: Path, rel: str, code: str = "uncommitted_source") -> None:
    """Refuse unless `rel` is tracked and identical to HEAD."""
    if git(repo, "ls-files", "--error-unmatch", "--", rel).returncode != 0:
        raise AcquisitionRefused(code, f"{rel} is not tracked")
    if git(repo, "diff", "--quiet", "HEAD", "--", rel).returncode != 0:
        raise AcquisitionRefused(code, f"{rel} has uncommitted changes")
