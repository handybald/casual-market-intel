"""UTC <-> America/New_York conversion, DST transitions and the NYSE session schedule.

Conversion is vectorized and exact: the UTC instants at which the New York UTC offset changes are
enumerated once (hour by hour, from zoneinfo) for the supported range, and every timestamp is mapped
to its offset with a binary search. Timestamps outside the supported range are an integrity STOP
(no extrapolation). The NYSE schedule (holidays, early closes) comes from pandas_market_calendars;
its version is recorded in the manifest.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from functools import lru_cache
from typing import Dict, List, Tuple
from zoneinfo import ZoneInfo

import numpy as np

from .contract import NY_TIMEZONE
from .errors import AuditStop

NS_PER_MIN = 60_000_000_000
NS_PER_DAY = 1440 * NS_PER_MIN
SUPPORTED = (dt.datetime(2014, 1, 1, tzinfo=dt.timezone.utc), dt.datetime(2029, 1, 1, tzinfo=dt.timezone.utc))
EPOCH = dt.date(1970, 1, 1)


def to_ns(t: dt.datetime) -> int:
    return int((t - dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)) // dt.timedelta(microseconds=1)) * 1000


def ns_to_utc_text(ns: int) -> str:
    return (dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(microseconds=int(ns) // 1000)
            ).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc_text(text: str) -> int:
    try:
        t = dt.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError):
        raise AuditStop("malformed_calendar", f"'{text}' is not YYYY-MM-DDTHH:MM:SSZ") from None
    return to_ns(t)


@dataclass(frozen=True)
class OffsetTable:
    starts_ns: np.ndarray        # UTC instant from which offsets_min[i] applies
    offsets_min: np.ndarray      # New York UTC offset in minutes (e.g. -300 EST, -240 EDT)


@lru_cache(maxsize=1)
def offset_table() -> OffsetTable:
    tz = ZoneInfo(NY_TIMEZONE)
    t, end = SUPPORTED
    starts: List[int] = [to_ns(t)]
    offs: List[int] = [int(t.astimezone(tz).utcoffset().total_seconds() // 60)]
    step = dt.timedelta(hours=1)
    while t < end:
        t = t + step
        off = int(t.astimezone(tz).utcoffset().total_seconds() // 60)
        if off != offs[-1]:
            starts.append(to_ns(t))
            offs.append(off)
    return OffsetTable(np.asarray(starts, dtype=np.int64), np.asarray(offs, dtype=np.int64))


def ny_offsets_min(ns: np.ndarray) -> np.ndarray:
    tab = offset_table()
    lo, hi = to_ns(SUPPORTED[0]), to_ns(SUPPORTED[1])
    if ns.size and (ns.min() < lo or ns.max() >= hi):
        raise AuditStop("timestamp_out_of_range", "timestamps outside the supported 2014-2028 conversion range")
    idx = np.searchsorted(tab.starts_ns, ns, side="right") - 1
    return tab.offsets_min[idx]


def ny_local(ns: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """(local day number since 1970-01-01, local minute of day) for UTC nanosecond instants."""
    local = ns + ny_offsets_min(ns) * NS_PER_MIN
    day = np.floor_divide(local, NS_PER_DAY)
    minute = np.floor_divide(local - day * NS_PER_DAY, NS_PER_MIN)
    return day.astype(np.int64), minute.astype(np.int64)


def day_to_date(day: int) -> dt.date:
    return EPOCH + dt.timedelta(days=int(day))


def hhmm(minute_of_day: int) -> str:
    return f"{int(minute_of_day) // 60:02d}:{int(minute_of_day) % 60:02d}"


@lru_cache(maxsize=1)
def dst_transition_dates() -> Tuple[dt.date, ...]:
    """New York local dates on which the UTC offset changes."""
    tab = offset_table()
    out = []
    for s in tab.starts_ns[1:]:
        day, _ = ny_local(np.asarray([s], dtype=np.int64))
        out.append(day_to_date(int(day[0])))
    return tuple(out)


def days_from_dst_transition(d: dt.date) -> int:
    """Signed days from the nearest DST transition date (0 = transition day; >0 after)."""
    best = None
    for t in dst_transition_dates():
        delta = (d - t).days
        if best is None or abs(delta) < abs(best) or (abs(delta) == abs(best) and delta > best):
            best = delta
    return int(best)


@dataclass(frozen=True)
class Session:
    open_ns: int
    close_ns: int
    early_close: bool


@lru_cache(maxsize=4)
def nyse_sessions(first: dt.date, last: dt.date) -> Dict[dt.date, Session]:
    import pandas_market_calendars as mcal
    sched = mcal.get_calendar("NYSE").schedule(start_date=first.isoformat(), end_date=last.isoformat())
    out: Dict[dt.date, Session] = {}
    for idx, row in sched.iterrows():
        o, c = row["market_open"].to_pydatetime(), row["market_close"].to_pydatetime()
        close_local = c.astimezone(ZoneInfo(NY_TIMEZONE))
        out[idx.date()] = Session(to_ns(o), to_ns(c), (close_local.hour, close_local.minute) != (16, 0))
    return out


def calendar_version() -> str:
    import pandas_market_calendars as mcal
    return str(mcal.__version__)
