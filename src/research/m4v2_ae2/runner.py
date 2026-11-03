"""§AE2 orchestration: admission (identity phase) -> semantic reads -> population (C1-C3) -> diagnostics -> publication.

Entry points:
  run_synthetic_ae2(fixture, out_dir)              disposable synthetic fixtures only (tests)
  run_real_ae2(out_dir, authorization_path)        refused unless a committed §AE2 authorization exists (none does)
Nothing here reads a price, return, target, feature or model output, computes a test, or alters D14 eligibility.
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

from src.research.predictive_value.inventory.errors import (EXECUTION_FAILED, REFUSED, STOP_INTEGRITY,
                                                            DataAccessPolicyError, ExecutionRefused, InventoryStop,
                                                            OutputPublicationError)
from src.research.predictive_value.inventory.publish import publish
from src.research.predictive_value.inventory.serialize import json_bytes, sha256_bytes

from . import diagnostics as DG
from . import frozen as F
from . import population as POP
from . import sources as SRC
from .provenance import provenance_record

log = logging.getLogger("m4v2.ae2")
COMPLETE = "COMPLETE"


@dataclass
class AE2Result:
    status: str
    reasons: List[str]
    out_dir: Path
    published: bool = False
    population_sizes: Dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class SyntheticFixture:
    root: Path
    binding_bytes: bytes
    expected: SRC.Expected


def run_synthetic_ae2(fixture: SyntheticFixture, out_dir) -> AE2Result:
    out_dir, root = Path(out_dir), Path(os.path.realpath(fixture.root))
    for p in (root, Path(os.path.realpath(out_dir.parent))):
        if p == SRC.REPO_ROOT or SRC.REPO_ROOT in p.parents:
            return AE2Result(REFUSED, ["synthetic_inside_repository"], out_dir)
    profile = SRC.Profile("synthetic", root, lambda: fixture.binding_bytes, fixture.expected)
    return _execute(profile, out_dir, revalidate=None, authorization=None)


def run_real_ae2(out_dir, authorization_path, repo_root=None) -> AE2Result:
    from . import authorization as AUTH
    repo = Path(repo_root).resolve() if repo_root is not None else SRC.REPO_ROOT
    out_dir = Path(out_dir)
    try:
        authorization = AUTH.authorize_real(authorization_path, repo, out_dir)
    except ExecutionRefused as exc:
        return AE2Result(REFUSED, [exc.code], out_dir)
    expected = SRC.Expected(F.D14_BINDING["sha256"], F.D14_MANIFEST_SHA256, F.ESTAR_V2_FINGERPRINT,
                            F.TRUSTED_FINGERPRINT, F.STAGE_B_RECORD_SHA256)
    profile = SRC.Profile("real", repo, SRC.real_binding_bytes, expected)
    return _execute(profile, out_dir, revalidate=lambda: AUTH.authorize_real(authorization_path, repo, out_dir),
                    authorization=authorization)


def _base_manifest(profile: SRC.Profile, authorization) -> dict:
    return {"ae2_version": F.AE2_VERSION, "manifest_version": F.MANIFEST_VERSION, "profile": profile.name,
            "provenance_only": ("This manifest records input and output identities only; it is not a §AE2 scientific "
                                "output (clarification C9.1)."),
            "execution_authorization": authorization, "parameters": F.snapshot(),
            "code_fingerprint": provenance_record(SRC.REPO_ROOT)}


def _execute(profile: SRC.Profile, out_dir: Path, revalidate, authorization) -> AE2Result:
    if revalidate is not None:
        try:
            if revalidate() != authorization:
                return AE2Result(REFUSED, ["authorization_changed"], out_dir)
        except ExecutionRefused as exc:
            return AE2Result(REFUSED, [exc.code], out_dir)
    if os.path.lexists(out_dir):
        return AE2Result(EXECUTION_FAILED, ["output_exists"], out_dir)
    stage = "compute"
    try:
        try:
            adm = SRC.admit(profile)
            panel, bars, table = SRC.read_semantic(profile, adm)
            pop = POP.build(panel, bars, table)
            del table
            files = DG.compute(pop)
        except (InventoryStop, DataAccessPolicyError) as exc:
            code = exc.code if isinstance(exc, InventoryStop) else "data_access_policy"
            log.error("§AE2 STOP-INTEGRITY: %s", code)
            stage = "publish"
            manifest = dict(_base_manifest(profile, authorization), identities=None, outputs={},
                            status=STOP_INTEGRITY, reasons=[code])
            publish(out_dir, {F.MANIFEST: json_bytes(manifest)}, [F.MANIFEST])
            return AE2Result(STOP_INTEGRITY, [code], out_dir, published=True)
        stage = "manifest"
        sizes = {f: len(pop.members[f]) for f in F.FAMILIES}
        manifest = dict(_base_manifest(profile, authorization), identities=SRC.identity_record(adm),
                        population={"domain_family_clusters": dict(pop.domain_sizes), "usable_family_clusters": sizes},
                        outputs={n: sha256_bytes(b) for n, b in sorted(files.items())}, status=COMPLETE, reasons=[])
        files[F.MANIFEST] = json_bytes(manifest)
        stage = "publish"
        publish(out_dir, files, F.OUTPUT_FILES)
    except OutputPublicationError as exc:
        return AE2Result(EXECUTION_FAILED, [exc.code], out_dir)
    except Exception as exc:                                       # noqa: BLE001 -- fail closed
        return AE2Result(EXECUTION_FAILED, [f"{stage}_failed:{type(exc).__name__}"], out_dir)
    return AE2Result(COMPLETE, [], out_dir, True, sizes)
