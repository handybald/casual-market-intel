"""Timestamp coverage analysis (POST-INVENTORY DIAGNOSTIC). Pure functions over integer UTC
nanosecond timestamps, the frozen run-01 calendar and bar-status tables, the market-exception
registry and the NYSE schedule. Nothing is interpolated, filled, shifted or synthesized; an absent
minute stays absent and is only counted. No cause (provider gap, no-trade minute, ingestion) is
assigned here -- that requires external evidence.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo

import numpy as np

from src.data.market_exceptions import MarketExceptionRegistry

from .contract import (AFTER_HOURS_END, BAR_STATUS_HEADER, CALENDAR_HEADER, FEED, GROUPS, NY_TIMEZONE,
                       PREMARKET_HOUR_BANDS, PREMARKET_START, PROVIDER, REGULAR_OPEN, SYMBOLS, WINDOW_FIRST,
                       WINDOW_LAST, WINDOW_OFFSETS)
from .errors import AuditStop
from .timegrid import (NS_PER_MIN, Session, day_to_date, days_from_dst_transition, hhmm, ns_to_utc_text, ny_local,
                       ny_offsets_min, parse_utc_text, to_ns)

_OFFSETS = np.asarray(WINDOW_OFFSETS, dtype=np.int64)
WIN_LOCAL_FIRST = 7 * 60 + 59          # 07:59 ET: b(-31) of an 08:30 ET release
WIN_LOCAL_LAST = 9 * 60 + 4            # 09:04 ET: b(34) of an 08:30 ET release
PROFILE_FIRST, PROFILE_END = PREMARKET_START, AFTER_HOURS_END   # 04:00 .. 19:59 ET


# --- frozen run-01 artifacts --------------------------------------------------------------------------
@dataclass(frozen=True)
class Cluster:
    cluster_id: str
    instant_ns: int
    group: str
    ny_date: dt.date
    families: Tuple[str, ...]
    is_eval_step: bool


def _rows(data: bytes, header: Sequence[str], label: str) -> List[List[str]]:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise AuditStop("malformed_inventory_artifact", f"{label} is not UTF-8") from None
    rows = list(csv.reader(io.StringIO(text, newline="")))
    if not rows or tuple(rows[0]) != tuple(header):
        raise AuditStop("malformed_inventory_artifact", f"{label} header differs from the frozen schema")
    body = rows[1:]
    if any(len(r) != len(header) for r in body):
        raise AuditStop("malformed_inventory_artifact", f"{label} has a row of the wrong width")
    return body


def parse_calendar(data: bytes) -> List[Cluster]:
    tz = ZoneInfo(NY_TIMEZONE)
    out: List[Cluster] = []
    for cid, instant, group, ny_date, fams, is_eval in _rows(data, CALENDAR_HEADER, "calendar.csv"):
        ns = parse_utc_text(instant)
        if cid != instant:
            raise AuditStop("malformed_calendar", f"cluster_id {cid} differs from instant_utc")
        if group not in GROUPS or is_eval not in ("true", "false"):
            raise AuditStop("malformed_calendar", f"{cid}: invalid group or is_eval_step")
        local = dt.datetime.strptime(instant, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc).astimezone(tz)
        if local.date().isoformat() != ny_date:
            raise AuditStop("malformed_calendar", f"{cid}: ny_date is not the New York date of the instant")
        out.append(Cluster(cid, ns, group, local.date(), tuple(fams.split(";")), is_eval == "true"))
    if [c.instant_ns for c in out] != sorted(c.instant_ns for c in out) or len({c.cluster_id for c in out}) != len(out):
        raise AuditStop("malformed_calendar", "calendar is not strictly ordered by instant with unique clusters")
    return out


def parse_bar_status(data: bytes, clusters: Sequence[Cluster]) -> Dict[Tuple[str, str], str]:
    status = {}
    for cid, sym, st in _rows(data, BAR_STATUS_HEADER, "bar_status.csv"):
        status[(cid, sym)] = st
    want = {(c.cluster_id, s) for c in clusters for s in SYMBOLS}
    if set(status) != want:
        raise AuditStop("malformed_inventory_artifact", "bar_status.csv does not cover exactly calendar x symbols")
    return status


# --- per-symbol timestamp index -------------------------------------------------------------------------
@dataclass(frozen=True)
class SymbolIndex:
    symbol: str
    uniq: np.ndarray            # sorted unique timestamps (ns), aligned and misaligned
    counts: np.ndarray          # multiplicity of each unique timestamp
    aligned: np.ndarray         # sorted unique minute-aligned timestamps (the bars that can match a grid)
    misaligned_all: np.ndarray  # every misaligned timestamp, with multiplicity, sorted

    @classmethod
    def build(cls, symbol: str, arrays: Iterable[np.ndarray]) -> "SymbolIndex":
        parts = [a for a in arrays]
        all_ns = np.concatenate(parts) if parts else np.zeros(0, dtype=np.int64)
        uniq, counts = np.unique(all_ns, return_counts=True)
        ok = (uniq % NS_PER_MIN) == 0
        mis = np.sort(all_ns[(all_ns % NS_PER_MIN) != 0])
        return cls(symbol, uniq, counts, uniq[ok], mis)


def _runs(missing: Sequence[int]) -> List[int]:
    lengths, prev = [], None
    for k in missing:
        if prev is not None and k == prev + 1:
            lengths[-1] += 1
        else:
            lengths.append(1)
        prev = k
    return lengths


def window_rows(clusters: Sequence[Cluster], idx: Dict[str, SymbolIndex], bar_status: Dict[Tuple[str, str], str],
                registry: MarketExceptionRegistry) -> Tuple[List[tuple], Dict[str, int]]:
    rows: List[tuple] = []
    consistency = {"checked": 0, "mismatch": 0, "not_applicable": 0}
    for c in clusters:
        inst = np.asarray([c.instant_ns], dtype=np.int64)
        _rel_day, rel_min = ny_local(inst)
        utc_off = int(ny_offsets_min(inst)[0])
        expected = c.instant_ns + _OFFSETS * NS_PER_MIN
        lo, hi = c.instant_ns + WINDOW_FIRST * NS_PER_MIN, c.instant_ns + (WINDOW_LAST + 1) * NS_PER_MIN
        for s in SYMBOLS:
            ix = idx[s]
            present = _contains(ix.aligned, expected)
            missing = [int(k) for k, p in zip(WINDOW_OFFSETS, present) if not p]
            observed = [int(k) for k, p in zip(WINDOW_OFFSETS, present) if p]
            pos = np.searchsorted(ix.uniq, expected)
            pos = np.clip(pos, 0, max(len(ix.uniq) - 1, 0))
            dup = int(sum(int(ix.counts[p]) - 1 for p, e in zip(pos, expected)
                          if len(ix.uniq) and ix.uniq[p] == e and ix.counts[p] > 1))
            mis = int(np.searchsorted(ix.misaligned_all, hi) - np.searchsorted(ix.misaligned_all, lo))
            runs = _runs(missing)
            hits = registry.query_window(s, _dt(lo), _dt(hi), provider=PROVIDER, feed=FEED)
            inv = bar_status[(c.cluster_id, s)]
            complete = not missing and dup == 0 and mis == 0
            if inv in ("valid", "insufficient_market_window"):
                consistent: Optional[bool] = (inv == "valid") == complete
                consistency["checked"] += 1
                consistency["mismatch"] += 0 if consistent else 1
            else:
                consistent = None
                consistency["not_applicable"] += 1
            rows.append((c.cluster_id, s, c.group, c.ny_date, hhmm(int(rel_min[0])), utc_off,
                         days_from_dst_transition(c.ny_date), len(WINDOW_OFFSETS), len(observed), len(missing),
                         sum(1 for k in missing if k < 0), sum(1 for k in missing if k >= 0), len(runs),
                         max(runs) if runs else 0, observed[0] if observed else None,
                         observed[-1] if observed else None, ";".join(str(k) for k in missing), dup, mis,
                         ";".join(sorted(hits.entry_ids)), inv, consistent))
    return rows, consistency


def _contains(sorted_values: np.ndarray, probes: np.ndarray) -> np.ndarray:
    """Membership of each probe in a sorted array (binary search; no re-sorting)."""
    if sorted_values.size == 0:
        return np.zeros(probes.shape, dtype=bool)
    pos = np.clip(np.searchsorted(sorted_values, probes), 0, sorted_values.size - 1)
    return sorted_values[pos] == probes


def _first_per_day(rel: np.ndarray, minute: np.ndarray, n_days: int) -> np.ndarray:
    """Minute of the first row of each local day (rows in the given order), -1 if none."""
    out = np.full(n_days, -1, dtype=np.int64)
    if rel.size:
        days, first = np.unique(rel, return_index=True)
        out[days] = minute[first]
    return out


def _years(day: np.ndarray) -> np.ndarray:
    """Calendar year of local day numbers (days since 1970-01-01)."""
    return day.astype("datetime64[D]").astype("datetime64[Y]").astype(np.int64) + 1970


def _dt(ns: int) -> dt.datetime:
    return dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(microseconds=int(ns) // 1000)


def offset_rows(window: Sequence[tuple]) -> List[tuple]:
    """Coverage by (symbol, group, year, offset) over every release window -- no selection."""
    acc: Dict[tuple, List[int]] = {}
    local: Dict[tuple, set] = {}
    for r in window:
        cid, s, g, d, rel_local, _off, _dst, _n, _obs, _nm, _pre, _post, _runs_, _lr, _fo, _lo, miss = r[:17]
        missing = {int(k) for k in miss.split(";")} if miss else set()
        rel = int(rel_local[:2]) * 60 + int(rel_local[3:])
        for k in WINDOW_OFFSETS:
            key = (s, g, d.year, k)
            a = acc.setdefault(key, [0, 0])
            a[0] += 1
            a[1] += 0 if k in missing else 1
            local.setdefault(key, set()).add(hhmm((rel + k) % 1440))
    order = {s: i for i, s in enumerate(SYMBOLS)}
    gorder = {g: i for i, g in enumerate(GROUPS)}
    out = []
    for key in sorted(acc, key=lambda k: (order[k[0]], gorder[k[1]], k[2], k[3])):
        s, g, y, k = key
        lt = sorted(local[key])
        out.append((s, g, y, k, lt[0] if len(lt) == 1 else "mixed", acc[key][0], acc[key][1]))
    return out


# --- the declared audit date domain (provenance-based; never derived from observed bars) ---------------------
@dataclass(frozen=True)
class CoverageDomain:
    """DATE-DOMAIN RULE. The audit's expected New York dates are
        [descriptor.benchmark.requested_start, min(descriptor.benchmark.evaluation_end, research_end)]
    where the descriptor is the committed dataset descriptor whose per-year normalized-artifact hashes
    must equal the bound bar-file bytes, and research_end is the frozen value recorded in the run-01
    inventory manifest. Expected sessions = the NYSE schedule over that interval; the descriptor's
    per-year `expected_sessions` must equal the schedule over its declared interval (else STOP). Failed
    or empty fetch months stay in the domain. Records outside the domain are reported separately
    (out_of_domain_dates.csv), never moved to another date and never dropped."""
    start: dt.date
    end: dt.date
    declared_end: dt.date
    research_end: dt.date
    declared_years: Tuple[int, ...]
    sessions: Dict[dt.date, Session]

    def years(self) -> Tuple[int, ...]:
        return tuple(range(self.start.year, self.end.year + 1))


def _iso_date(value, what: str) -> dt.date:
    if not isinstance(value, str):
        raise AuditStop("coverage_domain_undefined", f"{what} is missing or not an ISO date string")
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        raise AuditStop("coverage_domain_undefined", f"{what} is not YYYY-MM-DD") from None


def coverage_domain(descriptor: dict, research_end_value, bar_hashes: Dict[Tuple[str, int], str],
                    bars_template: str, bar_years: Sequence[int], required_fingerprint: Optional[str]
                    ) -> CoverageDomain:
    from .timegrid import nyse_sessions
    if not isinstance(descriptor, dict) or not isinstance(descriptor.get("benchmark"), dict):
        raise AuditStop("coverage_domain_undefined", "dataset descriptor has no benchmark interval")
    start = _iso_date(descriptor["benchmark"].get("requested_start"), "benchmark.requested_start")
    declared_end = _iso_date(descriptor["benchmark"].get("evaluation_end"), "benchmark.evaluation_end")
    research_end = _iso_date(research_end_value, "run-01 research_end")
    if declared_end < start:
        raise AuditStop("coverage_domain_undefined", "declared coverage interval is inverted")
    src = descriptor.get("source") or {}
    if not all(src.get(k) == v for k, v in (("provider", PROVIDER), ("feed", FEED), ("adjustment", "raw"),
                                             ("timeframe", "1min"))):
        raise AuditStop("descriptor_source_mismatch", "descriptor does not describe Alpaca SIP raw 1-minute bars")
    if required_fingerprint is not None and descriptor.get("fingerprint") != required_fingerprint:
        raise AuditStop("descriptor_source_mismatch", "descriptor fingerprint differs from the frozen market dataset")
    end = min(declared_end, research_end)
    if end < start:
        raise AuditStop("coverage_domain_undefined", "research_end precedes the declared coverage start")
    declared_years = tuple(range(start.year, declared_end.year + 1))
    if not set(declared_years) <= set(bar_years):
        raise AuditStop("coverage_domain_undefined", "declared coverage extends beyond the configured bar years")
    declared_sessions = nyse_sessions(start, declared_end)
    symbols = descriptor.get("symbols") or {}
    for s in SYMBOLS:
        years = (symbols.get(s) or {}).get("years")
        if not isinstance(years, dict) or set(years) != {str(y) for y in declared_years}:
            raise AuditStop("coverage_domain_undefined", f"descriptor years for {s} differ from its declared interval")
        for y in declared_years:
            entry = years[str(y)]
            art = ((entry.get("artifacts") or {}).get("normalized") or {})
            if art.get("path") != bars_template.format(symbol=s, year=y) or art.get("file_sha256") != bar_hashes[(s, y)]:
                raise AuditStop("descriptor_artifact_mismatch", f"descriptor {s} {y} does not describe the bound bar file")
            n_sched = sum(1 for d in declared_sessions if d.year == y)
            if entry.get("expected_sessions") != n_sched:
                raise AuditStop("coverage_domain_inconsistent",
                                f"descriptor {s} {y} expected_sessions differs from the NYSE schedule")
    sessions = {d: v for d, v in declared_sessions.items() if d <= end}
    return CoverageDomain(start, end, declared_end, research_end, declared_years, sessions)


# --- per-day, per-file and minute-profile diagnostics ------------------------------------------------------
@dataclass
class DayStats:
    rows: List[tuple]
    per_year: Dict[int, Dict[str, int]]
    profile: List[tuple]
    out_of_domain: List[tuple]


def _day_number(d: dt.date) -> int:
    return (d - dt.date(1970, 1, 1)).days


def _year_stats() -> Dict[str, int]:
    return {"sessions": 0, "sessions_with_bars": 0, "sessions_full_regular": 0, "sessions_with_premarket": 0,
            "sessions_with_0759_bar": 0, "sessions_full_0759_0904": 0, "local_dates_with_bars": 0}


def daily_rows(symbol: str, ix: SymbolIndex, domain: CoverageDomain, release_days: Dict[dt.date, str],
               registry: MarketExceptionRegistry) -> DayStats:
    """One row per declared-domain NYSE session (even with zero bars) and per in-domain non-session date
    holding any record. Every record is attributed to its ACTUAL New York date; records outside the
    domain go to `out_of_domain` with their actual date. Bands are mutually exclusive and sum to n_bars:
    overnight [00:00,04:00), premarket [04:00,09:30), session_regular [official open, official close)
    on NYSE sessions only, clock_regular_outside_session [09:30,16:00) not inside an official session
    (holidays, weekends, early-close afternoons), 1600_2000 [16:00,20:00), late [20:00,24:00)."""
    tz = ZoneInfo(NY_TIMEZONE)
    d0, d1 = _day_number(domain.start), _day_number(domain.end)
    n_days = d1 - d0 + 1
    empty = np.zeros(0, dtype=np.int64)
    a_day, a_min = ny_local(ix.aligned) if ix.aligned.size else (empty, empty)
    m_day = ny_local(ix.misaligned_all)[0] if ix.misaligned_all.size else empty
    multi = ix.counts > 1
    u_day = ny_local(ix.uniq[multi])[0] if multi.any() else empty
    u_extra = (ix.counts[multi] - 1).astype(np.int64) if multi.any() else empty

    def inside(days: np.ndarray) -> np.ndarray:
        return (days >= d0) & (days <= d1)

    # records outside the declared domain: actual dates preserved, never clipped into range
    ood: Dict[int, List[int]] = {}
    for days, weights, col in ((a_day, None, 0), (m_day, None, 1), (u_day, u_extra, 2)):
        out_mask = ~inside(days)
        if not out_mask.any():
            continue
        vals, inv = np.unique(days[out_mask], return_inverse=True)
        sums = np.zeros(vals.size, dtype=np.int64)
        np.add.at(sums, inv, weights[out_mask] if weights is not None else 1)
        for dn, n in zip(vals, sums):
            ood.setdefault(int(dn), [0, 0, 0])[col] += int(n)
    out_of_domain = [(symbol, day_to_date(dn), "before_domain" if dn < d0 else "after_domain", v[0], v[1], v[2])
                     for dn, v in sorted(ood.items())]

    keep = inside(a_day)
    rel, minute = a_day[keep] - d0, a_min[keep]

    def per_day(mask: np.ndarray) -> np.ndarray:
        return np.bincount(rel[mask], minlength=n_days)

    is_session = np.zeros(n_days, dtype=bool)
    open_min = np.full(n_days, -1, dtype=np.int64)
    close_min = np.full(n_days, -1, dtype=np.int64)
    for d, sess in domain.sessions.items():
        i = _day_number(d) - d0
        open_min[i] = int(ny_local(np.asarray([sess.open_ns], dtype=np.int64))[1][0])
        close_min[i] = int(ny_local(np.asarray([sess.close_ns], dtype=np.int64))[1][0])
        is_session[i] = True
    o, cl = open_min[rel], close_min[rel]
    in_session = is_session[rel] & (minute >= o) & (minute < cl)
    off = ~in_session
    n_all = per_day(np.ones(rel.size, dtype=bool))
    n_over = per_day(off & (minute < PREMARKET_START))
    n_pre = per_day(off & (minute >= PREMARKET_START) & (minute < REGULAR_OPEN))
    bands = {name: per_day(off & (minute >= a) & (minute < b)) for name, a, b in PREMARKET_HOUR_BANDS}
    n_sess_reg = per_day(in_session)
    n_clock_out = per_day(off & (minute >= REGULAR_OPEN) & (minute < 16 * 60))
    n_1600 = per_day(off & (minute >= 16 * 60) & (minute < AFTER_HOURS_END))
    n_late = per_day(off & (minute >= AFTER_HOURS_END))
    n_win = per_day((minute >= WIN_LOCAL_FIRST) & (minute <= WIN_LOCAL_LAST))
    open_bar = per_day(in_session & (minute == o)) > 0
    last_bar = per_day(in_session & (minute == cl - 1)) > 0
    at0759 = per_day(minute == WIN_LOCAL_FIRST)
    first_min = _first_per_day(rel, minute, n_days)
    last_min = _first_per_day(rel[::-1], minute[::-1], n_days)
    pm = off & (minute >= PREMARKET_START) & (minute < REGULAR_OPEN)
    first_pm = _first_per_day(rel[pm], minute[pm], n_days)
    mis_day = np.bincount(m_day[inside(m_day)] - d0, minlength=n_days) if m_day.size else np.zeros(n_days, np.int64)
    dup_day = np.zeros(n_days, dtype=np.int64)
    if u_day.size:
        k = inside(u_day)
        np.add.at(dup_day, u_day[k] - d0, u_extra[k])

    rows: List[tuple] = []
    per_year: Dict[int, Dict[str, int]] = {y: _year_stats() for y in domain.years()}
    for i in range(n_days):
        if not (is_session[i] or n_all[i] or mis_day[i] or dup_day[i]):
            continue
        d = domain.start + dt.timedelta(days=i)
        sess = domain.sessions.get(d)
        utc_off = int(dt.datetime.combine(d, dt.time(12), tzinfo=tz).utcoffset().total_seconds() // 60)
        expected_reg = int(close_min[i] - open_min[i]) if is_session[i] else 0
        full_win = bool(n_win[i] == WIN_LOCAL_LAST - WIN_LOCAL_FIRST + 1)
        reg_ids = ";".join(sorted(e.id for e in registry.entries_for_session(symbol, d, provider=PROVIDER, feed=FEED)))
        rows.append((symbol, d, bool(is_session[i]), bool(sess.early_close) if sess else False,
                     d in release_days, release_days.get(d, ""), utc_off, days_from_dst_transition(d),
                     int(n_all[i]), hhmm(first_min[i]) if first_min[i] >= 0 else None,
                     hhmm(last_min[i]) if last_min[i] >= 0 else None, int(n_over[i]), int(n_pre[i]),
                     *[int(bands[name][i]) for name, _a, _b in PREMARKET_HOUR_BANDS],
                     hhmm(first_pm[i]) if first_pm[i] >= 0 else None, int(n_win[i]), full_win,
                     int(n_sess_reg[i]), expected_reg, bool(open_bar[i]) if is_session[i] else None,
                     bool(last_bar[i]) if is_session[i] else None, int(n_clock_out[i]), int(n_1600[i]),
                     int(n_late[i]), int(dup_day[i]), int(mis_day[i]), reg_ids))
        y = per_year[d.year]
        y["local_dates_with_bars"] += 1 if n_all[i] else 0
        if is_session[i]:
            y["sessions"] += 1
            y["sessions_with_bars"] += 1 if n_all[i] else 0
            y["sessions_full_regular"] += 1 if n_sess_reg[i] == expected_reg else 0
            y["sessions_with_premarket"] += 1 if n_pre[i] else 0
            y["sessions_with_0759_bar"] += 1 if at0759[i] else 0
            y["sessions_full_0759_0904"] += 1 if full_win else 0
    # minute-of-day profile over declared-domain NYSE sessions (denominator = scheduled sessions)
    prof_mask = is_session[rel] & (minute >= PROFILE_FIRST) & (minute < PROFILE_END)
    years = _years(rel[prof_mask] + d0)
    keys, kcounts = np.unique(years * 1440 + minute[prof_mask], return_counts=True)
    profile_counts = {(int(k // 1440), int(k % 1440)): int(n) for k, n in zip(keys, kcounts)}
    profile = [(symbol, y, hhmm(m), per_year[y]["sessions"], profile_counts.get((y, m), 0))
               for y in domain.years() for m in range(PROFILE_FIRST, PROFILE_END)]
    return DayStats(rows, per_year, profile, out_of_domain)


def file_rows(files: Sequence[Tuple[str, str, int, str, np.ndarray]], per_year: Dict[str, Dict[int, Dict[str, int]]]
              ) -> List[tuple]:
    """(path, symbol, year, byte_sha256, ns) -> one ingestion-forensics row per bar file. Session counts
    are the declared-domain values for that calendar year (zero for a year outside the domain)."""
    out = []
    for rel, sym, year, sha, ns in files:
        uniq, counts = np.unique(ns, return_counts=True)
        aligned = ns[(ns % NS_PER_MIN) == 0]
        day = ny_local(ns)[0] if ns.size else np.zeros(0, np.int64)
        udays = np.unique(day)
        outside = int(np.count_nonzero(_years(udays) != year))
        outside_rows = int(np.count_nonzero(_years(day) != year))
        y = per_year.get(sym, {}).get(year, {})
        out.append((rel, sym, year, sha, int(ns.size), int(uniq.size), int((counts - 1).sum()),
                    int(ns.size - aligned.size), outside_rows, outside,
                    ns_to_utc_text(int(ns.min())) if ns.size else None,
                    ns_to_utc_text(int(ns.max())) if ns.size else None,
                    int(udays.size),
                    y.get("sessions", 0), y.get("sessions_with_bars", 0), y.get("sessions_full_regular", 0),
                    y.get("sessions_with_premarket", 0), y.get("sessions_with_0759_bar", 0),
                    y.get("sessions_full_0759_0904", 0)))
    return out


__all__ = ["Cluster", "CoverageDomain", "DayStats", "SymbolIndex", "coverage_domain", "daily_rows", "file_rows",
           "offset_rows", "parse_bar_status", "parse_calendar", "to_ns", "window_rows"]
