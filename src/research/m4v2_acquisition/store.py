"""Write-once artifact storage (Appendix P4.7; P4.9 item 6).

Layout below a root directory (the repository root for a real run; a temporary directory for
synthetic runs):
    data/raw/alpaca-sip-m4v2-acq-v1/{symbol}/{cluster_key}/p{page_index}_a{attempt_index}.json  exact bodies
    data/raw/alpaca-sip-m4v2-acq-v1/attempt_log.csv          one row per budget reservation, appended and fsynced
    data/raw/alpaca-sip-m4v2-acq-v1/attempt_supervision.csv  the same rows: dispatch, monotonic timing, worker
    data/raw/alpaca-sip-m4v2-acq-v1/response_evidence.csv    rate-header evidence of every received response
    data/raw/alpaca-sip-m4v2-acq-v1/interval_record.csv      one row per planned interval
    data/interim/alpaca-sip-m4v2-acq-v1/{symbol}.parquet     normalized COMPLETE intervals
    data/interim/alpaca-sip-m4v2-acq-v1/inventory_projection.csv   timestamps + provenance only (no prices)
    data/interim/alpaca-sip-m4v2-acq-v1/snapshot_manifest.json
    data/interim/alpaca-sip-m4v2-acq-v1/fingerprint_binding.json   (VERIFIED only)
    metadata/datasets/alpaca-sip-m4v2-acq-v1.json            dataset descriptor (VERIFIED only)
Every file is created with O_EXCL ("xb") and fsynced; nothing is ever overwritten. A run refuses to
start if the raw or interim namespace or the descriptor already exists. Raw bodies and the attempt log
are written as the acquisition proceeds, so an interrupted run leaves its partial evidence behind.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import List, Sequence

from . import contract as C
from .errors import AcquisitionRefused, OutputError
from .serialize import csv_line


@dataclass(frozen=True)
class Layout:
    root: Path

    @property
    def raw_dir(self) -> Path:
        return self.root / C.RAW_DIR

    @property
    def interim_dir(self) -> Path:
        return self.root / C.INTERIM_DIR

    @property
    def descriptor(self) -> Path:
        return self.root / C.DESCRIPTOR_PATH

    @property
    def attempt_log(self) -> Path:
        return self.raw_dir / C.ATTEMPT_LOG

    @property
    def interval_record(self) -> Path:
        return self.raw_dir / C.INTERVAL_RECORD

    @property
    def supervision(self) -> Path:
        return self.raw_dir / C.ATTEMPT_SUPERVISION

    @property
    def response_evidence(self) -> Path:
        return self.raw_dir / C.RESPONSE_EVIDENCE

    @property
    def projection(self) -> Path:
        return self.interim_dir / C.INVENTORY_PROJECTION

    @property
    def manifest(self) -> Path:
        return self.interim_dir / C.MANIFEST

    @property
    def binding(self) -> Path:
        return self.interim_dir / C.BINDING_RECORD

    def normalized(self, symbol: str) -> Path:
        return self.interim_dir / C.NORMALIZED_FILE.format(symbol=symbol)

    def raw_body_rel(self, symbol: str, cluster_key: str, page_index: int, attempt_index: int) -> str:
        return C.RAW_BODY_FILE.format(symbol=symbol, cluster_key=cluster_key, page_index=page_index,
                                      attempt_index=attempt_index)

    def rel(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()

    def assert_fresh(self) -> None:
        for p in (self.raw_dir, self.interim_dir, self.descriptor):
            if os.path.lexists(p):
                raise AcquisitionRefused("output_exists", f"{self.rel(p)} already exists; outputs are never overwritten")


def write_once(path: Path, data: bytes) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "xb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
    except FileExistsError:
        raise OutputError("output_exists", f"{path.name} already exists") from None
    except OSError:
        raise OutputError("output_write_failed", path.name) from None


class AttemptJournal:
    """attempt_log.csv, written row by row (header first) and fsynced after every row."""

    def __init__(self, path: Path, header: Sequence[str] = C.ATTEMPT_LOG_HEADER):
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._fh = open(path, "xb")
        except FileExistsError:
            raise OutputError("output_exists", path.name) from None
        self._width = len(header)
        self.rows: List[Sequence] = []
        self._write(header)

    def _write(self, values: Sequence) -> None:
        self._fh.write(csv_line(values))
        self._fh.flush()
        os.fsync(self._fh.fileno())

    def append(self, values: Sequence) -> None:
        if len(values) != self._width:
            raise OutputError("output_schema", "attempt row width")
        self._write(values)
        self.rows.append(tuple(values))

    def close(self) -> None:
        if not self._fh.closed:
            self._fh.close()
