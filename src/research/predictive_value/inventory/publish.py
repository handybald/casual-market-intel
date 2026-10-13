"""Transactional output publication.

All artifacts are written into a fresh private staging directory next to the target, re-read and
verified byte for byte, and only then published with a single directory rename. The rename is
atomic on POSIX when the target does not exist. The target is never overwritten, so a previous
run's output always survives a later run. On any failure the staging directory is removed and
nothing is published: there is never a partial output set and never a success manifest without its
artifacts. Write order puts the manifest last.
"""
from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path
from typing import Dict, Sequence

from .errors import OutputPublicationError
from .serialize import MANIFEST, sha256_bytes


def _write_file(path: Path, data: bytes) -> None:
    with open(path, "xb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())


def _rename(src: Path, dst: Path) -> None:
    os.rename(src, dst)


def publish(out_dir, files: Dict[str, bytes], required: Sequence[str]) -> None:
    out_dir = Path(out_dir)
    if set(files) != set(required):
        raise OutputPublicationError("output_set_incomplete", "artifact set differs from the required set")
    if os.path.lexists(out_dir):
        raise OutputPublicationError("output_exists", "the output directory already exists; outputs are never overwritten")
    parent = out_dir.parent
    try:
        parent.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=f".{out_dir.name}.partial-", dir=str(parent)))
    except OSError:
        raise OutputPublicationError("output_write_failed", "cannot create a staging directory") from None
    try:
        names = sorted(n for n in files if n != MANIFEST) + ([MANIFEST] if MANIFEST in files else [])
        for name in names:
            _write_file(staging / name, files[name])
        if sorted(os.listdir(staging)) != sorted(files):
            raise OutputPublicationError("output_verification_failed", "staged artifact set differs")
        for name, data in files.items():
            if sha256_bytes((staging / name).read_bytes()) != sha256_bytes(data):
                raise OutputPublicationError("output_verification_failed", f"{name} differs after writing")
        _rename(staging, out_dir)
    except OutputPublicationError:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    except Exception as exc:                                          # noqa: BLE001 -- fail closed
        shutil.rmtree(staging, ignore_errors=True)
        raise OutputPublicationError("output_write_failed", type(exc).__name__) from None
