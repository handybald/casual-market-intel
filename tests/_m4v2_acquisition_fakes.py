"""Synthetic fixtures for the M4-v2 acquisition tests. No network, no credentials, no market data:
every bar value is a synthetic number generated here."""
from __future__ import annotations

import datetime as dt
import json
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Tuple
from urllib.parse import parse_qsl, urlsplit

from zoneinfo import ZoneInfo

from src.research.m4v2_acquisition import contract as C
from src.research.m4v2_acquisition.errors import TransportFailure
from src.research.m4v2_acquisition.transport import HttpResponse
from src.research.m4v2_acquisition.universe import Universe, build_universe, parse_cluster_id, utc_text

NY = ZoneInfo("America/New_York")
WALL_START = 1_800_000_000.0          # 2027-01-15; a fixed synthetic wall clock


class FakeClock:
    def __init__(self, mono: float = 1000.0, wall: float = WALL_START):
        self.mono, self.wall_s = mono, wall
        self.sleeps: List[float] = []

    def clock(self) -> float:
        return self.mono

    def wall(self) -> float:
        return self.wall_s

    def sleep(self, d: float) -> None:
        assert d >= 0
        self.sleeps.append(d)
        self.advance(d)

    def advance(self, d: float) -> None:
        self.mono += d
        self.wall_s += d


def calendar_bytes(rows: Sequence[Tuple[str, str, str]]) -> bytes:
    """rows: (cluster_id, group, families) -> run-01 calendar format."""
    out = [",".join(C.CALENDAR_HEADER)]
    for cid, group, fams in rows:
        s = parse_cluster_id(cid)
        nyd = dt.datetime.fromtimestamp(s, tz=dt.timezone.utc).astimezone(NY).date().isoformat()
        out.append(f"{cid},{cid},{group},{nyd},{fams},false")
    return ("\n".join(out) + "\n").encode()


def release_id(day: dt.date) -> str:
    local = dt.datetime(day.year, day.month, day.day, 8, 30, tzinfo=NY)
    return local.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def synthetic_calendar(n: int = 250, first: dt.date = dt.date(2016, 1, 6)) -> bytes:
    rows, d = [], first
    for i in range(n):
        rows.append((release_id(d), "CPI" if i % 2 else "NFP", "CPI_MOM;CORE_CPI_MOM" if i % 2 else "NFP"))
        d += dt.timedelta(days=7)
    return calendar_bytes(rows)


def synthetic_universe(n: int = 250) -> Universe:
    return build_universe(synthetic_calendar(n), is_session=lambda d: True)


def synthetic_stage_a(u: Universe) -> Dict[str, object]:
    ident = u.identities()
    return {"acquisition_id": C.ACQUISITION_ID, "methodology_commit": C.METHODOLOGY_COMMIT, **ident,
            "configuration_sha256": "0" * 64, "acquisition_code_sha256": "1" * 64, "acquisition_test_sha256": "2" * 64,
            "third_party_versions": {"synthetic": "1"}, "authorization": None}


def bar(t_s: int, k: int) -> dict:
    """A synthetic bar (values are arbitrary numbers, not market data)."""
    base = 100.0 + 0.25 * (k % 7)
    return {"t": utc_text(t_s), "o": base, "h": base + 0.5, "l": base - 0.5, "c": base + 0.125,
            "v": 1000 + k, "n": 10 + (k % 5), "vw": base + 0.0625}


def body(symbol: str, bars: List[dict], token: Optional[str], shape: str = "normal") -> bytes:
    if shape == "normal":
        payload = {"bars": {symbol: bars} if bars or shape == "normal" else {}, "next_page_token": token}
    elif shape == "empty_object":
        payload = {"bars": {}, "next_page_token": token}
    else:
        raise ValueError(shape)
    return json.dumps(payload, separators=(",", ":")).encode()


Action = object   # HttpResponse | Exception | Callable[[dict], object]


class FakeAlpaca:
    """Serves synthetic pages for planned intervals. Per interval it can be told which offsets exist
    (`offsets`), how bars are split into pages (`pages`) and which attempts behave differently
    (`script[(interval_id, page_index, attempt_index)]`)."""

    def __init__(self, universe: Universe, clock: FakeClock, latency_s: float = 0.05,
                 offsets: Optional[Mapping[str, Sequence[int]]] = None,
                 pages: Optional[Mapping[str, Sequence[int]]] = None,
                 script: Optional[Mapping[Tuple[str, int, int], Action]] = None,
                 default: Optional[Callable[[dict], Action]] = None):
        self.u, self.clock, self.latency = universe, clock, latency_s
        self.offsets = dict(offsets or {})
        self.pages = dict(pages or {})
        self.script = dict(script or {})
        self.default = default
        self.calls: List[dict] = []
        self._by_window = {(iv.symbol, iv.request_start, iv.request_end): iv for iv in universe.intervals}
        self._attempts: Dict[Tuple[str, int], int] = {}

    def page_bodies(self, iv) -> List[bytes]:
        offs = list(self.offsets.get(iv.interval_id, range(C.OFFSET_FIRST, C.OFFSET_LAST + 1)))
        bars = [bar(iv.tau_s + 60 * k, k) for k in offs]
        split = list(self.pages.get(iv.interval_id, [len(bars)]))
        out, i = [], 0
        for j, n in enumerate(split):
            chunk = bars[i:i + n]
            i += n
            token = f"tok-{iv.cluster_key}-{iv.symbol}-{j + 1}" if j + 1 < len(split) else None
            out.append(body(iv.symbol, chunk, token))
        return out

    def get(self, url, headers, timeout_s, max_bytes):
        q = dict(parse_qsl(urlsplit(url).query, keep_blank_values=True))
        iv = self._by_window[(q["symbols"], q["start"], q["end"])]
        page = 1 if "page_token" not in q else int(q["page_token"].rsplit("-", 1)[1]) + 1
        n = self._attempts.get((iv.interval_id, page), 0) + 1
        self._attempts[(iv.interval_id, page)] = n
        call = {"url": url, "query": q, "headers": dict(headers), "timeout_s": timeout_s, "max_bytes": max_bytes,
                "interval": iv, "page": page, "attempt": n, "mono": self.clock.mono}
        self.calls.append(call)
        self.clock.advance(self.latency)
        action = self.script.get((iv.interval_id, page, n))
        if action is None and self.default is not None:
            action = self.default(call)
        if callable(action) and not isinstance(action, (HttpResponse, BaseException)):
            action = action(call)
        if isinstance(action, BaseException):
            raise action
        if isinstance(action, HttpResponse):
            return action
        bodies = self.page_bodies(iv)
        return HttpResponse(200, bodies[page - 1], {"x-ratelimit-limit": "200", "x-ratelimit-remaining": "199"})


def ok(data: bytes, **headers) -> HttpResponse:
    return HttpResponse(200, data, {k.replace("_", "-"): v for k, v in headers.items()})


def status(code: int, data: bytes = b'{"message":"synthetic"}', **headers) -> HttpResponse:
    return HttpResponse(code, data, {k.replace("_", "-"): v for k, v in headers.items()})


def tfail(cls: str) -> TransportFailure:
    return TransportFailure(cls, C.TRANSPORT_CLASSES[cls])


class _Evidence:
    mode, termination, returncode = C.WORKER_MODE_PROCESS, "exited", 0
    launch_s, cleanup_s, deadline_exceeded = 0.0, 0.0, False
    headers_mono, go_mono = None, None

    def __init__(self, accepted: bool, ack_write: str = "complete"):
        self.header_frame = "accepted" if accepted else "none"
        self.ack_write = ack_write if accepted else None


class ProcessEvidenceFake(FakeAlpaca):
    """FakeAlpaca reporting the evidence of a cleanly exited supervised worker (headers acknowledged whenever a
    response, or a headers-only failure, was received). Used ONLY to build offline 'real'-mode snapshot
    fixtures for the inventory-boundary tests; their trust root is the bound record."""
    last_evidence = None

    def get(self, url, headers, timeout_s, max_bytes):
        self.last_evidence = _Evidence(False)
        try:
            resp = super().get(url, headers, timeout_s, max_bytes)
        except TransportFailure as e:
            self.last_evidence = _Evidence(e.partial is not None)
            raise
        self.last_evidence = _Evidence(True)
        return resp


def tfail_after_headers(cls: str, code: int, **headers) -> TransportFailure:
    """A transport failure AFTER the status line and headers were received (body incomplete)."""
    from src.research.m4v2_acquisition.transport import PartialResponse
    return TransportFailure(cls, C.TRANSPORT_CLASSES[cls],
                            PartialResponse(code, {k.replace("_", "-"): v for k, v in headers.items()}))
