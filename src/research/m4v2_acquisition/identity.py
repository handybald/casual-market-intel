"""Stage-B identity records derived from the canonical manifest bytes (Appendix P4.8 steps 6-7).

Shared by the Stage-B writer/verifier (snapshot.py) and the metadata-only inventory admission
(inventory.py). Pure functions of the manifest bytes and of path constants: nothing here reads a file.
Non-circularity: the fingerprint is SHA-256 of the manifest bytes, and only these two records carry it.
"""
from __future__ import annotations

from typing import Mapping, Sequence

from . import contract as C
from .serialize import json_bytes, sha256_bytes
from .store import Layout

DESCRIPTOR_SCHEMA_VERSION = 1


def fingerprint_of(manifest_bytes: bytes) -> str:
    return "sha256:" + sha256_bytes(manifest_bytes)


def binding_bytes(layout: Layout, manifest: bytes) -> bytes:
    return json_bytes({"acquisition_id": C.ACQUISITION_ID, "final_dataset_fingerprint": fingerprint_of(manifest),
                       "manifest_path": layout.rel(layout.manifest), "manifest_sha256": sha256_bytes(manifest),
                       "verdict": C.VERIFIED})


def descriptor_bytes(layout: Layout, manifest: bytes, normalized: Sequence[Mapping]) -> bytes:
    return json_bytes({
        "dataset_name": C.ACQUISITION_ID, "descriptor_schema_version": DESCRIPTOR_SCHEMA_VERSION,
        "acquisition_id": C.ACQUISITION_ID, "final_dataset_fingerprint": fingerprint_of(manifest),
        "manifest": {"path": layout.rel(layout.manifest), "sha256": sha256_bytes(manifest)},
        "binding_record": layout.rel(layout.binding), "verdict": C.VERIFIED,
        "source": {"provider": "alpaca", "feed": "sip", "adjustment": "raw", "timeframe": "1Min",
                   "bar_timestamp": "interval_start", "endpoint": C.ENDPOINT},
        "normalized": [dict(n) for n in normalized],
        "methodology": {"commit": C.METHODOLOGY_COMMIT, "tags": list(C.METHODOLOGY_TAGS)},
    })
