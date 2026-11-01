"""Allowlisted, metadata-only inputs of the M4-v2 inventory (methodology §B, §C, §D, §M, §AH; v1 §17.1).

Every input file is opened inside the M4-v1 audit-hook guard (`data_access_guard`) with an exact allowlist; any
other open under a protected data root, or of any columnar file, is refused (DataAccessPolicyError ->
STOP-INTEGRITY). In particular the snapshot's raw response bodies and normalized Parquet files are never opened.

Inputs and the content allowed from each:
  * event table: the v1 column projection and the validity bitmap of surprise_std only (v1 reader, unchanged);
  * exception registry: all entries; content SHA-256 must equal the bound value (real: 12ec83cf...);
  * research configuration: split.research_end only (must be 2026-09-30);
  * M4-v1 run-01 references (§A): calendar, unplaceable, family_status, boundaries, bar_status, manifest -- bytes
    with the §A SHA-256 values, read-only;
  * the bound data snapshot (policy C): ONLY through the production admission
    (`m4v2_acquisition.inventory.admit_bound_snapshot`, or `admit_for_inventory` for a synthetic fixture), which
    reads the committed Stage-B record, the manifest, binding record, descriptor, interval record and the
    timestamp-only inventory projection;
  * the historical dataset (old_dataset_id of the cross-version diagnostic, §AH): the `timestamp_utc` and
    `symbol` columns only of each year file (v1 reader, unchanged). Used only for old existence patterns, never for
    eligibility. Its identity is the INDEPENDENT policy-B binding (§B): the 22 file SHA-256 values of the committed
    M4-I2-C3 timestamp-audit authorization (`load_c3_binding`, read from that commit's git objects). The exact
    22-path set must match, every file's byte SHA-256 must equal its bound value and the bound dataset descriptor
    must carry the historical fingerprint -- all BEFORE any timestamp is read; otherwise STOP-INTEGRITY.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple
from zoneinfo import ZoneInfo

import numpy as np
import yaml

from src.data.market_exceptions import MarketExceptionRegistry, RegistryError
from src.research.m4v2_acquisition import contract as AC
from src.research.m4v2_acquisition.errors import AcquisitionRefused, SnapshotNotVerified
from src.research.m4v2_acquisition.store import Layout
from src.research.predictive_value.inventory import calendar as V1CAL
from src.research.predictive_value.inventory.access import (EVENT_ALLOWED_COLUMNS, EVENT_READ_COLUMNS, EVENT_SCHEMA,
                                                            EVENT_VALIDITY_ONLY_COLUMNS, ProjectedParquetReader,
                                                            data_access_guard)
from src.research.predictive_value.inventory.bars import load_bar_minutes
from src.research.predictive_value.inventory.config import InventoryConfig
from src.research.predictive_value.inventory.errors import InventoryStop
from src.research.predictive_value.inventory.paths import canonical_input

from . import frozen as F
from .eligibility import PairInput

NY = ZoneInfo(F.INHERITED_SCIENTIFIC["ny_timezone"])
REPO_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class HistoricalBinding:
    """The independently bound identity of the historical (policy-B) dataset."""
    source_path: str
    source_commit: str
    source_sha256: str
    dataset_id: str
    dataset_fingerprint: str
    descriptor_path: str
    descriptor_sha256: str
    files: Mapping[str, str]                       # the exact bar-file path set -> bound byte SHA-256

    def record(self) -> Dict[str, object]:
        return {"source": {"path": self.source_path, "commit": self.source_commit, "sha256": self.source_sha256},
                "dataset_id": self.dataset_id, "dataset_fingerprint": self.dataset_fingerprint,
                "descriptor": {"path": self.descriptor_path, "sha256": self.descriptor_sha256},
                "files": dict(sorted(self.files.items()))}


def expected_historical_paths(cfg: InventoryConfig) -> Tuple[str, ...]:
    return tuple(sorted(cfg.bar_path(s, y) for s in cfg.symbols for y in cfg.bar_years))


def load_c3_binding(repo_root, cfg: InventoryConfig) -> HistoricalBinding:
    """The 22 bar-file identities from the committed C3 authorization (F.C3_AUTHORIZATION), read from git objects."""
    repo, c3 = Path(repo_root), F.C3_AUTHORIZATION
    try:
        anc = subprocess.run(["git", "merge-base", "--is-ancestor", c3["commit"], "HEAD"], cwd=str(repo),
                             capture_output=True)
        blob = subprocess.run(["git", "show", f"{c3['commit']}:{c3['path']}"], cwd=str(repo), capture_output=True)
    except OSError:
        raise InventoryStop("historical_binding_unavailable", "git could not be executed") from None
    if anc.returncode != 0:
        raise InventoryStop("historical_binding_unavailable", "the C3 authorization commit is not an ancestor of HEAD")
    if blob.returncode != 0:
        raise InventoryStop("historical_binding_unavailable", f"{c3['path']} is not readable at {c3['commit']}")
    if hashlib.sha256(blob.stdout).hexdigest() != c3["sha256"]:
        raise InventoryStop("historical_binding_mismatch", "the C3 authorization record differs from its pinned SHA-256")
    return binding_from_record(blob.stdout, cfg, c3["path"], c3["commit"], c3["sha256"])


def binding_from_record(data: bytes, cfg: InventoryConfig, path: str, commit: str, sha: str) -> HistoricalBinding:
    try:
        raw = yaml.safe_load(data.decode("utf-8"))
        hashes = raw[F.C3_AUTHORIZATION["root_key"]][F.C3_AUTHORIZATION["hashes_key"]]
    except (yaml.YAMLError, UnicodeDecodeError, KeyError, TypeError):
        raise InventoryStop("historical_binding_invalid", "the C3 record has no expected_input_byte_sha256") from None
    if not isinstance(hashes, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in hashes.items()):
        raise InventoryStop("historical_binding_invalid", "malformed expected_input_byte_sha256")
    prefix = F.HISTORICAL_BARS_TEMPLATE.split("{symbol}")[0]
    files = {k: v for k, v in hashes.items() if k.startswith(prefix)}
    if tuple(sorted(files)) != expected_historical_paths(cfg):
        raise InventoryStop("historical_binding_invalid", "the bound bar-file path set is not the frozen 22-file set")
    for name in ("bar_status.csv", "calendar.csv", "manifest.json"):          # agrees with the §A references
        if hashes.get(f"{F.RUN01_DIR}/{name}") != F.RUN01_SHA256[name]:
            raise InventoryStop("historical_binding_invalid", f"the C3 record binds a different run-01 {name}")
    if F.HISTORICAL_DESCRIPTOR not in hashes:
        raise InventoryStop("historical_binding_invalid", "the C3 record does not bind the dataset descriptor")
    return HistoricalBinding(path, commit, sha, F.HISTORICAL_DATASET_ID, F.HISTORICAL_FINGERPRINT,
                             F.HISTORICAL_DESCRIPTOR, hashes[F.HISTORICAL_DESCRIPTOR], files)


@dataclass(frozen=True)
class Profile:
    """What one inventory execution reads. `admit` performs the production admission (no other route to the
    snapshot exists); `is_session` is None for the frozen NYSE calendar (real) or a fixture predicate."""
    name: str                                       # "real" | "synthetic"
    root: Path
    registry_content_sha256: str
    run01_sha256: Mapping[str, str]
    trusted_acquisition_id: str
    trusted_fingerprint: str
    admit: Callable[[], object]
    historical_binding: Callable[[InventoryConfig], HistoricalBinding]
    is_session: Optional[Callable[[dt.date], bool]] = None


@dataclass
class Sources:
    registry: MarketExceptionRegistry
    calendar: object                                 # v1 CalendarResult
    run01: Dict[str, bytes]
    historical_minutes: Dict[str, np.ndarray]
    admission: object                                # m4v2_acquisition.inventory.InventoryAdmission
    stage_b_record_sha256: Optional[str]
    historical: HistoricalBinding
    input_records: List[Dict[str, str]]
    accounting: Dict[str, int]


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot_metadata_paths(root: Path) -> Dict[str, Path]:
    lay = Layout(root)
    paths = {lay.rel(p): p for p in (lay.manifest, lay.binding, lay.descriptor, lay.interval_record, lay.projection)}
    paths[AC.STAGE_B_RECORD_PATH] = root / AC.STAGE_B_RECORD_PATH
    return paths


def input_paths(profile: Profile, cfg: InventoryConfig) -> Dict[str, Path]:
    root = profile.root
    rels = [F.EVENT_TABLE, F.EXCEPTION_REGISTRY, F.RESEARCH_CONFIG]
    rels += [f"{F.RUN01_DIR}/{n}" for n in sorted(F.RUN01_SHA256)]
    rels += list(expected_historical_paths(cfg)) + [F.HISTORICAL_DESCRIPTOR]
    out = {rel: canonical_input(root, rel) for rel in sorted(set(rels))}
    for rel, p in out.items():
        if not p.is_file():
            raise InventoryStop("missing_input_file", f"{rel} does not exist")
    return out


def read_sources(profile: Profile, cfg: InventoryConfig) -> Sources:
    root = Path(profile.root)
    inputs = input_paths(profile, cfg)
    snap = snapshot_metadata_paths(root)
    allowed = list(inputs.values()) + list(snap.values())
    with data_access_guard(allowed, [root / "data", REPO_ROOT / "data"]):
        records = [{"byte_sha256": file_sha256(inputs[rel]), "path": rel} for rel in sorted(inputs)]
        by_path = {r["path"]: r for r in records}
        # research configuration (v1 §17.1 A, inherited; §B)
        try:
            with open(inputs[F.RESEARCH_CONFIG], "r", encoding="utf-8") as fh:
                research = yaml.safe_load(fh)
        except (yaml.YAMLError, UnicodeDecodeError):
            raise InventoryStop("malformed_yaml", F.RESEARCH_CONFIG) from None
        end = str(((research or {}).get("split") or {}).get("research_end")) if isinstance(research, dict) else None
        if end != F.INHERITED_SCIENTIFIC["research_end"]:
            raise InventoryStop("research_end_mismatch", "split.research_end differs from 2026-09-30")
        # registry (§B, §L)
        try:
            registry = MarketExceptionRegistry.load(inputs[F.EXCEPTION_REGISTRY])
        except (RegistryError, yaml.YAMLError, UnicodeDecodeError, ValueError, TypeError) as exc:
            raise InventoryStop("registry_invalid", type(exc).__name__) from None
        content = registry.content_sha256()
        if content != profile.registry_content_sha256:
            raise InventoryStop("registry_hash_mismatch", "registry content SHA-256 differs from the bound value")
        by_path[F.EXCEPTION_REGISTRY]["verified_content_sha256"] = content
        # run-01 references (§A), read-only
        run01 = {}
        for name, expected in sorted(profile.run01_sha256.items()):
            rel = f"{F.RUN01_DIR}/{name}"
            if by_path[rel]["byte_sha256"] != expected:
                raise InventoryStop("run01_reference_mismatch", f"{rel} differs from its frozen SHA-256")
            with open(inputs[rel], "rb") as fh:
                run01[name] = fh.read()
            if hashlib.sha256(run01[name]).hexdigest() != expected:
                raise InventoryStop("run01_reference_mismatch", f"{rel} changed while being read")
        # event table: v1 projection + validity bitmap only (§B allowlist; v1 §17.1 A, amendment 01)
        reader = ProjectedParquetReader(inputs[F.EVENT_TABLE], "event_table", EVENT_ALLOWED_COLUMNS,
                                        EVENT_VALIDITY_ONLY_COLUMNS, EVENT_SCHEMA)
        table = reader.read(EVENT_READ_COLUMNS)
        usable, valid_nan = reader.validity_flags("surprise_std")
        # historical dataset: identity verified against the independent C3 binding BEFORE any timestamp is read;
        # then timestamp_utc + symbol only (cross-version diagnostic, §AH)
        binding = profile.historical_binding(cfg)
        verify_historical(binding, by_path, inputs, cfg)
        hist = {s: load_bar_minutes(inputs, cfg, s) for s in cfg.symbols}
        # the bound snapshot, through the production admission only (§M policy C precondition)
        try:
            admission = profile.admit()
        except (AcquisitionRefused, SnapshotNotVerified) as exc:
            raise InventoryStop("snapshot_admission_refused", exc.code) from None
        snap_records = []
        for rel, p in sorted(snap.items()):
            snap_records.append({"byte_sha256": file_sha256(p), "path": rel})
    events, out_of_scope = V1CAL.reduce_events(table, usable, cfg, valid_nan)
    del table, usable, valid_nan
    cal = V1CAL.build_calendar(events, cfg, out_of_scope)
    if admission.acquisition_id != profile.trusted_acquisition_id or \
            admission.final_dataset_fingerprint != profile.trusted_fingerprint:
        raise InventoryStop("fingerprint_untrusted", "the admitted snapshot is not the bound acquisition")
    stage_b_sha = next((r["byte_sha256"] for r in snap_records if r["path"] == AC.STAGE_B_RECORD_PATH), None)
    placed = sum(len(v) for v in cal.events_by_cluster.values())
    accounting = {"in_scope_events": len(events), "placed_in_calendar": placed, "unplaceable": len(cal.unplaceable),
                  "after_research_end": len(cal.after_research_end),
                  "in_both_group_clusters": len(events) - placed - len(cal.unplaceable) - len(cal.after_research_end),
                  "out_of_scope_events": out_of_scope}
    return Sources(registry, cal, run01, hist, admission, stage_b_sha, binding, records + snap_records, accounting)


def verify_historical(binding: HistoricalBinding, by_path: Mapping[str, Dict], inputs: Mapping[str, Path],
                      cfg: InventoryConfig) -> None:
    """Every bound bar file and the descriptor: byte SHA-256 (computed from the actual bytes) == bound value."""
    if tuple(sorted(binding.files)) != expected_historical_paths(cfg):
        raise InventoryStop("historical_binding_invalid", "the bound bar-file path set is not the frozen 22-file set")
    for rel in expected_historical_paths(cfg):
        if by_path[rel]["byte_sha256"] != binding.files[rel]:
            raise InventoryStop("historical_identity_mismatch", f"{rel} differs from its bound SHA-256")
        by_path[rel]["bound_sha256"] = binding.files[rel]
    desc = by_path[binding.descriptor_path]
    if desc["byte_sha256"] != binding.descriptor_sha256:
        raise InventoryStop("historical_identity_mismatch", f"{binding.descriptor_path} differs from its bound SHA-256")
    try:
        with open(inputs[binding.descriptor_path], "rb") as fh:
            data = fh.read()
        d = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise InventoryStop("historical_identity_mismatch", "the historical descriptor is not JSON") from None
    if hashlib.sha256(data).hexdigest() != binding.descriptor_sha256 or not isinstance(d, dict) \
            or d.get("fingerprint") != binding.dataset_fingerprint or d.get("dataset_name") != binding.dataset_id:
        raise InventoryStop("historical_identity_mismatch", "the historical descriptor does not bind the fingerprint")


# --- per-pair inputs -------------------------------------------------------------------------------------------------
def nyse_is_session(dates: Sequence[dt.date]) -> Callable[[dt.date], bool]:
    from src.research.m4v2_acquisition.universe import nyse_session_dates      # frozen NYSE calendar, version 4.6.1
    try:
        sessions = nyse_session_dates(min(dates), max(dates))
    except AcquisitionRefused as exc:
        raise InventoryStop("nyse_calendar_version", exc.code) from None
    return sessions.__contains__


def sigma_s(ny_date: dt.date) -> int:
    h, m = F.SESSION_START_LOCAL
    return int(dt.datetime.combine(ny_date, dt.time(h, m), tzinfo=NY).timestamp())


def build_pairs(cal, admission, is_session: Callable[[dt.date], bool], cfg: InventoryConfig):
    """PairInput for every (c in K, s). Policy C retrieval (§M): COMPLETE iff the single planned logical
    interval of (c, s) is in the verified, admitted snapshot; a session cluster without exactly one interval,
    or an interval for a non-session cluster, is UNDETERMINABLE -> STOP-INTEGRITY."""
    research_end = dt.date.fromisoformat(F.INHERITED_SCIENTIFIC["research_end"])
    intervals: Dict[Tuple[str, str], object] = {}
    for iv in admission.intervals:
        key = (iv.cluster_id, iv.symbol)
        if key in intervals:
            raise InventoryStop("retrieval_undeterminable", f"duplicate interval {iv.interval_id}")
        intervals[key] = iv
    known = {(c.cluster_id, s) for c in cal.clusters for s in cfg.symbols}
    if set(intervals) - known:
        raise InventoryStop("retrieval_undeterminable", "an admitted interval is outside the calendar")
    pairs: Dict[Tuple[str, str], PairInput] = {}
    for c in cal.clusters:
        tau = c.instant_ns // 1_000_000_000
        session = bool(is_session(c.ny_date))
        s34 = dt.datetime.fromtimestamp(tau + 60 * F.WINDOW[1], tz=dt.timezone.utc).astimezone(NY).date()
        for s in cfg.symbols:
            iv = intervals.get((c.cluster_id, s))
            if session and iv is None:
                raise InventoryStop("retrieval_undeterminable", f"{c.cluster_id}|{s}: no interval for a session cluster")
            if not session and iv is not None:
                raise InventoryStop("retrieval_undeterminable", f"{c.cluster_id}|{s}: interval for a non-session cluster")
            existence = None
            if iv is not None:
                flags = [False] * F.WINDOW_LENGTH
                for t_ns in iv.timestamps_ns:
                    if t_ns % 60_000_000_000:
                        raise InventoryStop("bar_timestamp_not_minute_aligned", iv.interval_id)
                    k = (t_ns // 1_000_000_000 - tau) // 60
                    if not F.WINDOW[0] <= k <= F.WINDOW[1]:
                        raise InventoryStop("bar_outside_window", iv.interval_id)
                    if flags[k - F.WINDOW[0]]:
                        raise InventoryStop("duplicate_bar_timestamp", iv.interval_id)
                    flags[k - F.WINDOW[0]] = True
                existence = tuple(flags)
            pairs[(c.cluster_id, s)] = PairInput(
                cluster_id=c.cluster_id, symbol=s, tau_s=tau, session=session, sigma_s=sigma_s(c.ny_date),
                s34_after_research_end=s34 > research_end,
                retrieval=F.COMPLETE if iv is not None else F.NO_INTERVAL_NON_SESSION, existence=existence)
    return pairs, intervals


def historical_pattern(minutes: np.ndarray, tau_s: int) -> str:
    vals = np.arange(tau_s // 60 + F.WINDOW[0], tau_s // 60 + F.WINDOW[1] + 1, dtype=np.int64)
    idx = np.searchsorted(minutes, vals)
    present = (idx < minutes.size) & (minutes[np.minimum(idx, max(minutes.size - 1, 0))] == vals) if minutes.size else \
        np.zeros(vals.size, dtype=bool)
    return "".join("1" if x else "0" for x in present.tolist())


def non_session_ids(pairs) -> Set[str]:
    return {c for (c, _s), p in pairs.items() if not p.session}
