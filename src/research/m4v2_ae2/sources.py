"""Admission of the bound D14 result and the authorized §AE2 inputs (clarification C3, C10).

Two guarded phases (M4-v1 audit-hook guard; refusals are DataAccessPolicyError -> STOP-INTEGRITY):

1. IDENTITY phase -- opaque byte hashing only, never a semantic read (C3, C10.1):
   * the frozen clarification: annotated tag -> pinned commit (an ancestor of HEAD), blob SHA-256 pinned, working copy
     identical;
   * the D14 result binding record (real: from the git objects of the pinned commit) with its pinned SHA-256; its verdict
     must be GO-ELIGIBLE and its manifest, E*-v2, trusted-snapshot and Stage-B identities must equal the pinned values;
   * all 18 D14 output files: exactly the bound file set, each byte SHA-256 equal to the binding; the manifest hash;
     E*-v2 recomputed from the eight designated files;
   * the committed Stage-B record's byte SHA-256; the event table's byte SHA-256 against the D14-bound value (C10.2).
2. SEMANTIC phase -- only bar_status_{A_prime,B,C}.csv, the design-C panel_eligibility.csv and the event table projected
   to exactly the seven columns of C3.3. family_status.csv and every other file are not readable here.
The canonical event-table content hash a6f83a05... is NOT computed: it belongs to the later real-data runner (C10.3).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Tuple

from src.research.m4v2_inventory import outputs as D14O
from src.research.predictive_value.inventory.access import EVENT_SCHEMA, ProjectedParquetReader, data_access_guard
from src.research.predictive_value.inventory.errors import InventoryStop
from src.research.predictive_value.inventory.paths import canonical_input
from src.research.predictive_value.inventory.serialize import HEADERS as V1_HEADERS

from . import frozen as F

REPO_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Expected:
    """The identities the bound D14 result must carry (real: the pinned frozen values; synthetic: the fixture's)."""
    binding_sha256: str
    manifest_sha256: str
    estar_fingerprint: str
    trusted_fingerprint: str
    stage_b_sha256: str


@dataclass(frozen=True)
class Profile:
    name: str
    root: Path
    binding_bytes: Callable[[], bytes]
    expected: Expected


@dataclass
class Admitted:
    clarification: Dict[str, str]
    binding: Dict
    binding_sha256: str
    d14_dir: Path
    d14_files: Dict[str, str]                 # name -> verified byte SHA-256 (18)
    event_table_sha256: str
    stage_b_sha256: str


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _git(*args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["git", *args], cwd=str(REPO_ROOT), capture_output=True)
    except OSError:
        raise InventoryStop("git_unavailable", args[0]) from None


def verify_clarification() -> Dict[str, str]:
    c = F.CLARIFICATION
    kind = _git("cat-file", "-t", f"refs/tags/{c['tag']}")
    target = _git("rev-parse", "--verify", "--quiet", f"refs/tags/{c['tag']}^{{commit}}")
    if kind.returncode != 0 or kind.stdout.strip() != b"tag":
        raise InventoryStop("clarification_identity", f"{c['tag']} is not an annotated tag")
    if target.returncode != 0 or target.stdout.strip().decode() != c["commit"]:
        raise InventoryStop("clarification_identity", f"{c['tag']} does not point at {c['commit']}")
    if _git("merge-base", "--is-ancestor", c["commit"], "HEAD").returncode != 0:
        raise InventoryStop("clarification_identity", "the clarification commit is not an ancestor of HEAD")
    blob = _git("show", f"{c['commit']}:{c['path']}")
    if blob.returncode != 0 or hashlib.sha256(blob.stdout).hexdigest() != c["sha256"]:
        raise InventoryStop("clarification_identity", "the committed clarification differs from its pinned SHA-256")
    work = REPO_ROOT / c["path"]
    if not work.is_file() or work.is_symlink() or work.read_bytes() != blob.stdout:
        raise InventoryStop("clarification_identity", "the working clarification differs from the committed one")
    return dict(c)


def real_binding_bytes() -> bytes:
    b = F.D14_BINDING
    if _git("merge-base", "--is-ancestor", b["commit"], "HEAD").returncode != 0:
        raise InventoryStop("d14_binding_identity", "the D14 binding commit is not an ancestor of HEAD")
    blob = _git("show", f"{b['commit']}:{b['path']}")
    if blob.returncode != 0:
        raise InventoryStop("d14_binding_identity", "the D14 binding record is not readable at its commit")
    work = REPO_ROOT / b["path"]
    if not work.is_file() or work.read_bytes() != blob.stdout:
        raise InventoryStop("d14_binding_identity", "the working D14 binding differs from the committed record")
    return blob.stdout


def _binding(profile: Profile) -> Dict:
    data = profile.binding_bytes()
    if hashlib.sha256(data).hexdigest() != profile.expected.binding_sha256:
        raise InventoryStop("d14_binding_identity", "the D14 binding record differs from its expected SHA-256")
    try:
        rec = json.loads(data.decode("utf-8"))
        out, prov, res = rec["outputs"], rec["data_provenance"], rec["feasibility_result"]
        ts = prov["trusted_snapshot"]
        checks = {"verdict": res["verdict"] == F.REQUIRED_D14_VERDICT,
                  "manifest": out["manifest"]["sha256"] == profile.expected.manifest_sha256,
                  "estar": out["estar_v2"]["fingerprint"] == profile.expected.estar_fingerprint,
                  "trusted": ts["final_dataset_fingerprint"] == profile.expected.trusted_fingerprint,
                  "stage_b": ts["stage_b_record_sha256"] == profile.expected.stage_b_sha256,
                  "output_dir": rec["execution"]["output_dir"] == F.D14_OUTPUT_DIR}
    except (UnicodeDecodeError, ValueError, KeyError, TypeError):
        raise InventoryStop("d14_binding_identity", "the D14 binding record is malformed") from None
    bad = sorted(k for k, v in checks.items() if not v)
    if bad:
        raise InventoryStop("d14_binding_identity", f"binding identities differ: {bad}")
    return rec


def admit(profile: Profile) -> Admitted:
    """Phase 1 (identity). Opaque hashing only."""
    clar = verify_clarification()
    rec = _binding(profile)
    root = Path(profile.root)
    d14_dir = canonical_input(root, F.D14_OUTPUT_DIR)
    csv = {Path(p).name: s for p, s in rec["outputs"]["csv"].items()}
    expected = dict(csv, **{"manifest.json": rec["outputs"]["manifest"]["sha256"]})
    if len(expected) != F.D14_OUTPUT_COUNT or not all(p.startswith(F.D14_OUTPUT_DIR + "/") for p in rec["outputs"]["csv"]):
        raise InventoryStop("d14_output_identity", "the binding does not list the 18 D14 outputs")
    inputs = {i["path"]: i["byte_sha256"] for i in rec["data_provenance"]["inputs"]["files"]}
    if F.EVENT_TABLE not in inputs:
        raise InventoryStop("d14_binding_identity", "the binding does not bind the event table")
    event_path = canonical_input(root, F.EVENT_TABLE)
    stage_b = canonical_input(root, F.STAGE_B_RECORD_PATH)
    allowed = [d14_dir / n for n in expected] + [event_path, stage_b]
    with data_access_guard(allowed, [root / "data", REPO_ROOT / "data"]):
        if not d14_dir.is_dir() or sorted(p.name for p in d14_dir.iterdir()) != sorted(expected):
            raise InventoryStop("d14_output_identity", "the D14 output directory is not exactly the bound file set")
        actual = {n: _sha(d14_dir / n) for n in sorted(expected)}
        if actual != expected:
            raise InventoryStop("d14_output_identity", "a D14 output differs from its bound SHA-256")
        files = list(rec["outputs"]["estar_v2"]["files"])
        fp = hashlib.sha256("".join(f"{n}\t{actual[n]}\n" for n in sorted(files)).encode()).hexdigest()
        if sorted(files) != sorted(D14O.ESTAR_FILES) or fp != profile.expected.estar_fingerprint:
            raise InventoryStop("d14_output_identity", "E*-v2 does not recompute from the D14 outputs")
        sb = _sha(stage_b) if stage_b.is_file() else None
        if sb != profile.expected.stage_b_sha256:
            raise InventoryStop("stage_b_identity", "the Stage-B record differs from the bound value")
        ev = _sha(event_path) if event_path.is_file() else None
        if ev != inputs[F.EVENT_TABLE]:
            raise InventoryStop("event_table_identity", "the event table differs from its D14-bound byte SHA-256")
    return Admitted(clar, rec, profile.expected.binding_sha256, d14_dir, actual, ev, sb)


def _parse(data: bytes, header: Tuple[str, ...], name: str) -> List[Dict[str, str]]:
    text = data.decode("utf-8")
    if not text.endswith("\n") or "\r" in text:
        raise InventoryStop("d14_output_malformed", name)
    lines = text[:-1].split("\n")
    if tuple(lines[0].split(",")) != tuple(header):
        raise InventoryStop("d14_output_malformed", f"{name}: header differs from the frozen schema")
    rows = []
    for line in lines[1:]:
        parts = line.split(",")
        if len(parts) != len(header):
            raise InventoryStop("d14_output_malformed", f"{name}: row width")
        rows.append(dict(zip(header, parts)))
    return rows


def read_semantic(profile: Profile, adm: Admitted):
    """Phase 2. Only the four authorized D14 files and the seven-column event projection."""
    root = Path(profile.root)
    event_path = canonical_input(root, F.EVENT_TABLE)
    allowed = [adm.d14_dir / n for n in F.D14_SEMANTIC_INPUTS] + [event_path]
    headers = {n: D14O.HEADERS[n] for n in ("bar_status_A_prime.csv", "bar_status_B.csv", "bar_status_C.csv")}
    headers["panel_eligibility.csv"] = V1_HEADERS["panel_eligibility.csv"]
    out: Dict[str, List[Dict[str, str]]] = {}
    with data_access_guard(allowed, [root / "data", REPO_ROOT / "data"]):
        for n in F.D14_SEMANTIC_INPUTS:
            with open(adm.d14_dir / n, "rb") as fh:
                data = fh.read()
            if hashlib.sha256(data).hexdigest() != adm.d14_files[n]:
                raise InventoryStop("d14_output_identity", f"{n} changed after admission")
            out[n] = _parse(data, headers[n], n)
        reader = ProjectedParquetReader(event_path, "event_table", F.EVENT_PROJECTION, (), EVENT_SCHEMA)
        table = reader.read(list(F.EVENT_PROJECTION))
        if _sha(event_path) != adm.event_table_sha256:
            raise InventoryStop("event_table_identity", "the event table changed after admission")
    bars = {"A_prime": out["bar_status_A_prime.csv"], "B": out["bar_status_B.csv"], "C": out["bar_status_C.csv"]}
    return out["panel_eligibility.csv"], bars, table


def identity_record(adm: Admitted) -> Dict[str, object]:
    return {"clarification": adm.clarification,
            "d14_binding": {"sha256": adm.binding_sha256,
                            "manifest_sha256": adm.binding["outputs"]["manifest"]["sha256"],
                            "estar_v2": adm.binding["outputs"]["estar_v2"]["fingerprint"],
                            "trusted_dataset_fingerprint":
                                adm.binding["data_provenance"]["trusted_snapshot"]["final_dataset_fingerprint"]},
            "d14_outputs_verified": dict(sorted(adm.d14_files.items())),
            "semantic_inputs": [f"{F.D14_OUTPUT_DIR}/{n}" for n in F.D14_SEMANTIC_INPUTS] + [F.EVENT_TABLE],
            "event_table": {"path": F.EVENT_TABLE, "byte_sha256": adm.event_table_sha256,
                            "projection": list(F.EVENT_PROJECTION),
                            "content_sha256": "not computed at §AE2 (clarification C10.3)"},
            "stage_b_record": {"path": F.STAGE_B_RECORD_PATH, "sha256": adm.stage_b_sha256}}
