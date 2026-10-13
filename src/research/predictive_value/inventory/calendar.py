"""Release-cluster construction and the shared chronological boundaries (§4.3, §17.2 C, F, J).

Everything here is a function of event *metadata* only: identifiers, scheduled instants, status
strings and the boolean surprise-usability predicate. Instants are handled as integer nanoseconds
since the epoch (UTC); NY dates use zoneinfo explicitly, never the process-local timezone.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo

import pyarrow as pa
import pyarrow.compute as pc

from .config import InventoryConfig, parse_utc_instant
from .errors import InventoryStop

NS_PER_MIN = 60_000_000_000
UTC = dt.timezone.utc


def ns_to_datetime(ns: int) -> dt.datetime:
    return dt.datetime(1970, 1, 1, tzinfo=UTC) + dt.timedelta(microseconds=ns // 1000)


def format_instant(ns: int) -> str:
    if ns % 1_000_000_000:
        raise InventoryStop("unserializable_instant", "instant with sub-second component")
    return ns_to_datetime(ns).strftime("%Y-%m-%dT%H:%M:%SZ")


def ny_date(ns: int, zone: ZoneInfo) -> dt.date:
    return ns_to_datetime(ns).astimezone(zone).date()


@dataclass(frozen=True)
class Event:
    event_id: str
    family: str
    family_group: Optional[str]
    release_date_et: Optional[str]
    release_id: Optional[str]
    instant_ns: Optional[int]
    minute_aligned: Optional[bool]
    event_status: Optional[str]
    event_status_reason: Optional[str]
    surprise_std_status: Optional[str]
    surprise_value_usable: bool


@dataclass(frozen=True)
class Cluster:
    cluster_id: str
    instant_ns: int
    group: str
    ny_date: dt.date
    families: Tuple[str, ...]          # in family order
    is_eval_step: bool


@dataclass
class CalendarResult:
    clusters: List[Cluster]                       # 𝒦, sorted by instant
    events_by_cluster: Dict[str, Dict[str, Event]]  # cluster_id -> family -> event
    unplaceable: List[Tuple[str, str, str]]       # (event_id, family, reason)
    after_research_end: List[str]                 # placeable in-scope event ids beyond research end
    both_group_clusters: List[str]                # unsupported structure (NO GO)
    out_of_scope_event_count: int


def _timestamps_ns(column: pa.ChunkedArray) -> List[Optional[int]]:
    """Exact integer nanoseconds of an Arrow UTC timestamp column (nulls preserved)."""
    ns = pc.cast(column, pa.timestamp("ns", tz="UTC"))
    return pc.cast(ns, pa.int64()).to_pylist()


def reduce_events(table: pa.Table, usable_mask: Sequence[bool], cfg: InventoryConfig,
                  valid_nan: Sequence[bool] = None) -> Tuple[List[Event], int]:
    """Rows are event x symbol (M2 grain; key (event_id, symbol)). Integrity (STOP-INTEGRITY):

    * a row's symbol must be one of the frozen symbols;
    * at most one row per (event_id, symbol): an exact duplicate row -> duplicate_event_symbol_row,
      differing duplicate rows -> contradictory_event_symbol_rows (contract amendment 01 §C);
    * every event-level field (event_family, family_group, release_id, release_timestamp_utc,
      release_date_et, release_timestamp_minute_aligned, event_status, event_status_reason,
      surprise_std_status, surprise usability) must agree across the event's symbol rows ->
      otherwise inconsistent_event_fields. Contradictions are never normalized;
    * an in-scope row whose surprise_std is an Arrow-VALID IEEE NaN -> surprise_std_valid_nan
      (non-canonical encoding; proposed fail-closed rule, contract amendment 01 §C).
    Returns the in-scope events (sorted by event_id) and the out-of-scope event count."""
    valid_nan = [False] * len(usable_mask) if valid_nan is None else list(valid_nan)
    if table.num_rows != len(usable_mask) or len(valid_nan) != len(usable_mask):
        raise InventoryStop("unexpected_schema", "surprise_std mask length differs from event rows")
    cols = {c: table.column(c).to_pylist() for c in table.column_names if c != "release_timestamp_utc"}
    stamps = _timestamps_ns(table.column("release_timestamp_utc"))
    rows: Dict[Tuple[str, str], List[Tuple]] = {}
    for i in range(table.num_rows):
        eid, fam, sym = cols["event_id"][i], cols["event_family"][i], cols["symbol"][i]
        if eid is None or fam is None or sym is None:
            raise InventoryStop("unexpected_schema", "null event_id, event_family or symbol")
        if sym not in cfg.symbols:
            raise InventoryStop("unexpected_event_symbol", f"event_id {eid}: symbol outside the frozen symbol list")
        if valid_nan[i] and str(fam) in cfg.group_of:
            raise InventoryStop("surprise_std_valid_nan",
                                f"event_id {eid}: surprise_std holds an Arrow-valid NaN (non-canonical encoding)")
        record = (str(fam), cols["family_group"][i], cols["release_date_et"][i], cols["release_id"][i], stamps[i],
                  cols["release_timestamp_minute_aligned"][i], cols["event_status"][i],
                  cols["event_status_reason"][i], cols["surprise_std_status"][i], bool(usable_mask[i]))
        rows.setdefault((str(eid), str(sym)), []).append(record)
    by_id: Dict[str, Tuple] = {}
    out_of_scope = set()
    for (eid, sym) in sorted(rows):
        recs = rows[(eid, sym)]
        if len(recs) > 1:
            code = "duplicate_event_symbol_row" if all(r == recs[0] for r in recs) else "contradictory_event_symbol_rows"
            raise InventoryStop(code, f"event_id {eid}, symbol {sym}: {len(recs)} rows")
        rec = recs[0]
        if eid in by_id and by_id[eid] != rec:
            raise InventoryStop("inconsistent_event_fields", f"event_id {eid}: event-level fields differ across symbol rows")
        by_id[eid] = rec
    events: List[Event] = []
    for eid in sorted(by_id):
        (fam, group, rdate, rid, ns, aligned, status, reason, sstatus, usable) = by_id[eid]
        if fam not in cfg.group_of:
            out_of_scope.add(eid)
            continue
        events.append(Event(event_id=eid, family=fam, family_group=group, release_date_et=rdate, release_id=rid,
                            instant_ns=ns, minute_aligned=aligned, event_status=status, event_status_reason=reason,
                            surprise_std_status=sstatus, surprise_value_usable=usable))
    return events, len(out_of_scope)


def datetime_to_ns(value: dt.datetime) -> int:
    delta = value.astimezone(UTC) - dt.datetime(1970, 1, 1, tzinfo=UTC)
    return (delta.days * 86_400 + delta.seconds) * 1_000_000_000 + delta.microseconds * 1000


def _release_id_instant(release_id: Optional[str]) -> Optional[int]:
    """UTC normalization of an M2 release_id (ISO-8601 with offset or 'Z'); None if unparsable."""
    if release_id is None:
        return None
    try:
        return datetime_to_ns(parse_utc_instant(release_id))
    except (ValueError, TypeError):
        return None


def build_calendar(events: Sequence[Event], cfg: InventoryConfig, out_of_scope_event_count: int = 0) -> CalendarResult:
    zone = ZoneInfo(cfg.ny_timezone)
    eval_start_ns = datetime_to_ns(cfg.evaluation_start)
    unplaceable: List[Tuple[str, str, str]] = []
    placed: Dict[int, Dict[str, Event]] = {}
    after_end: List[str] = []
    for ev in events:
        if ev.instant_ns is None:
            unplaceable.append((ev.event_id, ev.family, "release_timestamp_null"))
            continue
        if ev.minute_aligned is not True:
            reason = "release_timestamp_not_minute_aligned" if ev.minute_aligned is False else "minute_aligned_flag_null"
            unplaceable.append((ev.event_id, ev.family, reason))
            continue
        if ev.instant_ns % NS_PER_MIN:
            raise InventoryStop("inconsistent_event_fields",
                                f"event_id {ev.event_id}: minute-aligned flag is true but the instant has seconds")
        if _release_id_instant(ev.release_id) != ev.instant_ns:
            raise InventoryStop("release_id_cluster_mismatch",
                                f"event_id {ev.event_id}: release_id does not normalize to the cluster instant")
        if ny_date(ev.instant_ns, zone) > cfg.research_end:
            after_end.append(ev.event_id)
            continue
        slot = placed.setdefault(ev.instant_ns, {})
        if ev.family in slot:
            raise InventoryStop("duplicate_family_instant",
                                f"family {ev.family} has two events at one instant ({slot[ev.family].event_id}, {ev.event_id})")
        slot[ev.family] = ev
    family_rank = {f: i for i, f in enumerate(cfg.families)}
    clusters: List[Cluster] = []
    events_by_cluster: Dict[str, Dict[str, Event]] = {}
    both: List[str] = []
    for ns in sorted(placed):
        fams = tuple(sorted(placed[ns], key=family_rank.__getitem__))
        groups = {cfg.group_of[f] for f in fams}
        cid = format_instant(ns)
        if len(groups) != 1:
            both.append(cid)
            continue
        clusters.append(Cluster(cluster_id=cid, instant_ns=ns, group=groups.pop(), ny_date=ny_date(ns, zone),
                                families=fams, is_eval_step=ns >= eval_start_ns))
        events_by_cluster[cid] = placed[ns]
    unplaceable.sort(key=lambda r: (family_rank[r[1]], r[0]))
    return CalendarResult(clusters=clusters, events_by_cluster=events_by_cluster, unplaceable=unplaceable,
                          after_research_end=sorted(after_end), both_group_clusters=both,
                          out_of_scope_event_count=out_of_scope_event_count)


# ---------------------------------------------------------------------------------------------
# Shared boundaries (§4.3): computed from the scheduled calendar alone, before any panel set.
# ---------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Block:
    step_cluster_id: str
    group: str
    block: int                 # 1-based
    start_ns: int              # half-open [start, end)
    end_ns: int


def block_sizes(n_validation: int, k: int) -> List[int]:
    """K contiguous blocks; sizes differ by at most 1; earlier blocks take the extra (§4.3 (3))."""
    q, r = divmod(n_validation, k)
    return [q + 1 if i < r else q for i in range(k)]


def compute_boundaries(clusters: Sequence[Cluster], cfg: InventoryConfig) -> List[Block]:
    """For every outer (evaluation) step c and every group G: the last floor(n_G(c)/2) scheduled
    group-G clusters before c, split into K blocks. Block instants are scheduled-cluster instants
    (or the outer cutoff when a block reaches past the last scheduled cluster); an empty block has
    start == end. Bar and family eligibility are never consulted."""
    k = cfg.thresholds.n_folds
    by_group = {g: [c.instant_ns for c in clusters if c.group == g] for g in cfg.groups}
    out: List[Block] = []
    for step in clusters:
        if not step.is_eval_step:
            continue
        for g in cfg.groups:
            sched = [ns for ns in by_group[g] if ns < step.instant_ns]
            n = len(sched)
            v = n // 2
            start_idx = n - v

            def at(i: int) -> int:
                return sched[i] if i < n else step.instant_ns
            idx = start_idx
            for b, size in enumerate(block_sizes(v, k), start=1):
                out.append(Block(step.cluster_id, g, b, at(idx), at(idx + size)))
                idx += size
    return out
