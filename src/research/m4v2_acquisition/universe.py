"""Release-cluster universe and planned logical collection intervals (Appendix P4.1).

The frozen run-01 calendar is read (byte identity verified), validated row by row, deduplicated by
`cluster_id` (CPI and Core CPI releases sharing an instant are ONE cluster), restricted to NYSE
sessions (pandas_market_calendars 4.6.1; methodology §D) and expanded to exactly one logical interval
per (cluster, symbol). A logical interval is a planned identity, not an HTTP request.

Logical interval: bar starts in [tau - 35 min, tau + 35 min) (offsets -35 .. 34, at most 70 bars).
HTTP encoding: start = tau - 35 min, end = tau + 34 min, both inclusive, `YYYY-MM-DDTHH:MM:SSZ`.
Path-safe cluster key (P4.9 item 7): `YYYYMMDDTHHMMSSZ`, an injective and reversible re-spelling of the
fixed-format `cluster_id`.
"""
from __future__ import annotations

import calendar as _cal
import datetime as dt
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set, Tuple

from zoneinfo import ZoneInfo

from . import contract as C
from .errors import AcquisitionRefused
from .serialize import csv_bytes, parse_csv, sha256_bytes

_CLUSTER_ID = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})Z$")
_CLUSTER_KEY = re.compile(r"^([0-9]{4})([0-9]{2})([0-9]{2})T([0-9]{2})([0-9]{2})([0-9]{2})Z$")
_DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_NY = ZoneInfo(C.NY_TIMEZONE)


def _refuse(code: str, detail: str = "") -> None:
    raise AcquisitionRefused(code, detail)


def utc_text(epoch_s: int) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch_s))


def parse_cluster_id(text: str) -> int:
    """Epoch seconds of a fixed-format, minute-aligned UTC `cluster_id`."""
    m = _CLUSTER_ID.match(text) if type(text) is str else None
    if not m:
        _refuse("calendar_schema", f"cluster_id {text!r} is not YYYY-MM-DDTHH:MM:SSZ")
    y, mo, d, h, mi, s = (int(g) for g in m.groups())
    try:
        dt.datetime(y, mo, d, h, mi, s)
    except ValueError:
        _refuse("calendar_schema", f"cluster_id {text!r} is not a valid instant")
    if s != 0:
        _refuse("calendar_schema", f"cluster_id {text!r} is not minute-aligned")
    return _cal.timegm((y, mo, d, h, mi, s, 0, 0, 0))


def cluster_key(cluster_id: str) -> str:
    parse_cluster_id(cluster_id)
    return cluster_id.replace("-", "").replace(":", "")


def cluster_id_from_key(key: str) -> str:
    m = _CLUSTER_KEY.match(key)
    if not m:
        _refuse("cluster_key", f"{key!r} is not a cluster key")
    y, mo, d, h, mi, s = m.groups()
    cid = f"{y}-{mo}-{d}T{h}:{mi}:{s}Z"
    parse_cluster_id(cid)
    return cid


def ny_date(epoch_s: int) -> dt.date:
    return dt.datetime.fromtimestamp(epoch_s, tz=dt.timezone.utc).astimezone(_NY).date()


@dataclass(frozen=True)
class Cluster:
    cluster_id: str
    instant_s: int
    ny_date: str
    group: str
    families_present: str


@dataclass(frozen=True)
class PlannedInterval:
    interval_id: str
    cluster_id: str
    symbol: str
    tau_s: int

    @property
    def cluster_key(self) -> str:
        return cluster_key(self.cluster_id)

    @property
    def logical_start_s(self) -> int:
        return self.tau_s + 60 * C.OFFSET_FIRST

    @property
    def logical_end_exclusive_s(self) -> int:
        return self.tau_s + 60 * (C.OFFSET_LAST + 1)

    @property
    def request_start(self) -> str:
        return utc_text(self.tau_s + 60 * C.REQUEST_START_OFFSET_MIN)

    @property
    def request_end(self) -> str:
        return utc_text(self.tau_s + 60 * C.REQUEST_END_OFFSET_MIN)

    def planned_bar_starts_ns(self) -> Tuple[int, ...]:
        """The 70 admissible bar timestamps (left minute edges), in ascending order."""
        return tuple((self.tau_s + 60 * k) * 1_000_000_000 for k in range(C.OFFSET_FIRST, C.OFFSET_LAST + 1))


@dataclass(frozen=True)
class Universe:
    calendar_sha256: str
    clusters: Tuple[Cluster, ...]               # every distinct calendar cluster
    session_clusters: Tuple[Cluster, ...]       # NYSE sessions only
    non_session_clusters: Tuple[Cluster, ...]
    intervals: Tuple[PlannedInterval, ...]

    def cluster_list_bytes(self) -> bytes:
        return csv_bytes(C.CLUSTER_LIST_HEADER, ((c.cluster_id, c.ny_date, c.group, c.families_present)
                                                 for c in self.session_clusters))

    def planned_intervals_bytes(self) -> bytes:
        return csv_bytes(C.PLANNED_INTERVALS_HEADER, (
            (iv.interval_id, iv.cluster_id, iv.symbol, iv.cluster_key, utc_text(iv.logical_start_s),
             utc_text(iv.logical_end_exclusive_s), iv.request_start, iv.request_end) for iv in self.intervals))

    def identities(self) -> Dict[str, str]:
        return {"calendar_sha256": self.calendar_sha256,
                "cluster_list_sha256": sha256_bytes(self.cluster_list_bytes()),
                "planned_interval_table_sha256": sha256_bytes(self.planned_intervals_bytes())}


# --- calendar ------------------------------------------------------------------------------------------------
def parse_calendar(data: bytes) -> List[Cluster]:
    """Strict parse plus CPI/Core CPI deduplication by `cluster_id`.

    Rows sharing a `cluster_id` are merged into one cluster only if their instant, NY date and group
    agree; their family lists are united. Anything inconsistent is refused."""
    try:
        rows = parse_csv(data, C.CALENDAR_HEADER)
    except Exception:
        _refuse("calendar_schema", "the calendar is not the expected CSV")
    merged: Dict[str, Cluster] = {}
    families: Dict[str, Set[str]] = {}
    for cid, instant, group, nyd, fams, _eval in rows:
        if instant != cid:
            _refuse("calendar_schema", f"{cid}: instant_utc differs from cluster_id")
        s = parse_cluster_id(cid)
        if not _DATE.match(nyd) or ny_date(s).isoformat() != nyd:
            _refuse("calendar_schema", f"{cid}: ny_date is not the New York date of the instant")
        if group not in ("CPI", "NFP") or not fams:
            _refuse("calendar_schema", f"{cid}: unexpected group or empty family list")
        fam_set = set(fams.split(";"))
        if "" in fam_set:
            _refuse("calendar_schema", f"{cid}: malformed family list")
        prev = merged.get(cid)
        if prev is not None and (prev.instant_s, prev.ny_date, prev.group) != (s, nyd, group):
            _refuse("calendar_duplicate_conflict", f"{cid}: duplicate rows disagree")
        families.setdefault(cid, set()).update(fam_set)
        merged[cid] = Cluster(cid, s, nyd, group, "")
    out = [Cluster(c.cluster_id, c.instant_s, c.ny_date, c.group, ";".join(sorted(families[c.cluster_id])))
           for c in merged.values()]
    out.sort(key=lambda c: c.instant_s)
    return out


def load_calendar(repo_root, expected_sha256: str = C.CALENDAR_SHA256) -> Tuple[bytes, str]:
    path = Path(repo_root) / C.CALENDAR_PATH
    if not path.is_file() or path.is_symlink():
        _refuse("calendar_missing", f"{C.CALENDAR_PATH} is not a regular file")
    data = path.read_bytes()
    digest = sha256_bytes(data)
    if digest != expected_sha256:
        _refuse("calendar_identity_mismatch", "the calendar differs from the frozen run-01 calendar")
    return data, digest


def nyse_session_dates(first: dt.date, last: dt.date) -> Set[dt.date]:
    import pandas_market_calendars as mcal
    if str(mcal.__version__) != C.NYSE_CALENDAR_VERSION:
        _refuse("nyse_calendar_version", f"pandas_market_calendars {mcal.__version__} != {C.NYSE_CALENDAR_VERSION}")
    sched = mcal.get_calendar(C.NYSE_CALENDAR_NAME).schedule(start_date=first.isoformat(), end_date=last.isoformat())
    return {idx.date() for idx in sched.index}


def build_universe(calendar_bytes: bytes, is_session: Optional[Callable[[dt.date], bool]] = None) -> Universe:
    clusters = parse_calendar(calendar_bytes)
    if not clusters:
        _refuse("calendar_empty")
    if is_session is None:
        dates = [dt.date.fromisoformat(c.ny_date) for c in clusters]
        sessions = nyse_session_dates(min(dates), max(dates))
        is_session = sessions.__contains__
    session, closed = [], []
    for c in clusters:
        (session if is_session(dt.date.fromisoformat(c.ny_date)) else closed).append(c)
    intervals = tuple(PlannedInterval(f"{c.cluster_id}|{s}", c.cluster_id, s, c.instant_s)
                      for c in session for s in C.SYMBOLS)
    if len({iv.interval_id for iv in intervals}) != len(intervals):
        _refuse("interval_duplicate")
    end_limit = dt.date.fromisoformat(C.RESEARCH_END)
    for iv in intervals:
        if ny_date(iv.tau_s + 60 * C.REQUEST_END_OFFSET_MIN) > end_limit:
            _refuse("interval_after_research_end", iv.interval_id)
    return Universe(sha256_bytes(calendar_bytes), tuple(clusters), tuple(session), tuple(closed), intervals)


def assert_frozen_counts(u: Universe) -> None:
    """Stage-A assertion of the calendar-derived counts (P4.1). A mismatch stops the freeze."""
    e = C.EXPECTED_UNIVERSE
    got = {
        "calendar_clusters": len(u.clusters),
        "cpi_clusters": sum(c.group == "CPI" for c in u.clusters),
        "nfp_clusters": sum(c.group == "NFP" for c in u.clusters),
        "non_session_dates": tuple(c.ny_date for c in u.non_session_clusters),
        "session_clusters": len(u.session_clusters),
        "intervals": len(u.intervals),
        "first_cluster_id": u.session_clusters[0].cluster_id if u.session_clusters else None,
        "last_cluster_id": u.session_clusters[-1].cluster_id if u.session_clusters else None,
    }
    bad = sorted(k for k in e if got[k] != e[k])
    if bad:
        _refuse("universe_count_mismatch", ", ".join(bad))
    if not all("CPI_MOM" in c.families_present and "CORE_CPI_MOM" in c.families_present
               for c in u.clusters if c.group == "CPI"):
        _refuse("universe_count_mismatch", "a CPI cluster is not shared by CPI and Core CPI")


def frozen_universe(repo_root) -> Universe:
    data, _ = load_calendar(repo_root)
    u = build_universe(data)
    assert_frozen_counts(u)
    return u


# --- Stage-A specification files -------------------------------------------------------------------------------
def spec_file_bytes(u: Universe) -> Dict[str, bytes]:
    return {C.CLUSTER_LIST: u.cluster_list_bytes(), C.PLANNED_INTERVALS: u.planned_intervals_bytes()}


def write_spec_files(repo_root, u: Universe) -> Dict[str, str]:
    """Write the calendar-derived Stage-A specification files once (never overwritten)."""
    out = {}
    for rel, data in spec_file_bytes(u).items():
        p = Path(repo_root) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "xb") as fh:
            fh.write(data)
        out[rel] = sha256_bytes(data)
    return out


def check_spec_files(repo_root, u: Universe) -> None:
    for rel, data in spec_file_bytes(u).items():
        p = Path(repo_root) / rel
        if not p.is_file() or p.read_bytes() != data:
            _refuse("spec_mismatch", f"{rel} differs from the planned universe")
