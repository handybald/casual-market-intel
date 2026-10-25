"""Offline tests for the M4-v2 Alternative C acquisition pipeline (M4-v2-D12-A).

Every test runs on synthetic responses through injected fake transports. A module-level guard makes any
socket connection or DNS lookup fail, no credential is read, and no real market data is used.
"""
from __future__ import annotations

import datetime as dt
import errno
import hashlib
import http.client
import json
import os
import socket
import ssl
import subprocess
import sys
import warnings
from pathlib import Path

import pytest

warnings.simplefilter("ignore")

from src.research.m4v2_acquisition import contract as C  # noqa: E402
from src.research.m4v2_acquisition import acquire as A  # noqa: E402
from src.research.m4v2_acquisition import authorization as AUTH  # noqa: E402
from src.research.m4v2_acquisition import normalize as N  # noqa: E402
from src.research.m4v2_acquisition import parse as P  # noqa: E402
from src.research.m4v2_acquisition import runner as RUN  # noqa: E402
from src.research.m4v2_acquisition import snapshot as S  # noqa: E402
from src.research.m4v2_acquisition import transport as T  # noqa: E402
from src.research.m4v2_acquisition import universe as U  # noqa: E402
from src.research.m4v2_acquisition import verify as V  # noqa: E402
from src.research.m4v2_acquisition.credentials import Credentials  # noqa: E402
from src.research.m4v2_acquisition.errors import (AcquisitionRefused, InvalidJson, SchemaViolation,  # noqa: E402
                                                  SnapshotNotVerified, TransportFailure)
from src.research.m4v2_acquisition.provenance import acquisition_files, aggregate_sha256  # noqa: E402
from src.research.m4v2_acquisition.ratelimit import RateLimiter, backoff_s, retry_r_s  # noqa: E402
from src.research.m4v2_acquisition.serialize import json_bytes, parse_csv, sha256_bytes  # noqa: E402
from src.research.m4v2_acquisition.store import Layout  # noqa: E402

from tests._m4v2_acquisition_fakes import (FakeAlpaca, FakeClock, bar, body, calendar_bytes, ok,  # noqa: E402
                                           release_id, status, synthetic_stage_a,
                                           synthetic_universe, tfail)

REPO = Path(__file__).resolve().parents[1]
HAVE_CALENDAR = (REPO / C.CALENDAR_PATH).is_file()


# --- offline guard ---------------------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    def blocked(*a, **k):
        raise AssertionError("network access attempted in an offline test")
    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    for var in C.CREDENTIAL_ENV_VARS:
        monkeypatch.delenv(var, raising=False)


@pytest.fixture(scope="module")
def universe():
    return synthetic_universe()


def run(tmp_path, u, clock=None, **fake_kw):
    clk = clock or FakeClock()
    fake = FakeAlpaca(u, clk, **fake_kw)
    res = RUN.run_synthetic_acquisition(tmp_path, u, fake, synthetic_stage_a(u), clk.clock, clk.wall, clk.sleep)
    return res, fake, clk


def attempts(root):
    return parse_csv(Layout(Path(root)).attempt_log.read_bytes(), C.ATTEMPT_LOG_HEADER)


def records(root):
    return parse_csv(Layout(Path(root)).interval_record.read_bytes(), C.INTERVAL_RECORD_HEADER)


def rec_of(root, iid):
    return dict(zip(C.INTERVAL_RECORD_HEADER, next(r for r in records(root) if r[0] == iid)))


def rows_of(root, iid):
    return [dict(zip(C.ATTEMPT_LOG_HEADER, r)) for r in attempts(root) if r[0] == iid]


def manifest(root):
    return json.loads(Layout(Path(root)).manifest.read_bytes())


def supervision(root):
    return [dict(zip(C.SUPERVISION_HEADER, r)) for r in parse_csv(Layout(Path(root)).supervision.read_bytes(),
                                                                    C.SUPERVISION_HEADER)]


@pytest.fixture(scope="module")
def iv0(universe):
    return universe.intervals[0]


# =========================================================================================================
# A. Calendar and intervals
# =========================================================================================================
@pytest.mark.skipif(not HAVE_CALENDAR, reason="frozen run-01 calendar not present locally")
def test_frozen_calendar_universe_counts_and_spec_files():
    u = U.frozen_universe(REPO)
    assert len(u.clusters) == 255 and len(u.session_clusters) == 250 and len(u.intervals) == 500
    assert sum(c.group == "CPI" for c in u.clusters) == 127 and sum(c.group == "NFP" for c in u.clusters) == 128
    assert tuple(c.ny_date for c in u.non_session_clusters) == C.EXPECTED_UNIVERSE["non_session_dates"]
    assert u.session_clusters[0].cluster_id == "2016-01-08T13:30:00Z"
    assert u.session_clusters[-1].cluster_id == "2026-09-11T12:30:00Z"
    assert len({iv.interval_id for iv in u.intervals}) == 500
    assert {iv.symbol for iv in u.intervals} == {"SPY", "QQQ"}
    U.check_spec_files(REPO, u)                              # committed spec files equal the derivation
    assert u.identities()["calendar_sha256"] == C.CALENDAR_SHA256


@pytest.mark.skipif(not HAVE_CALENDAR, reason="frozen run-01 calendar not present locally")
def test_frozen_calendar_identity_is_verified(tmp_path):
    target = tmp_path / C.CALENDAR_PATH
    target.parent.mkdir(parents=True)
    target.write_bytes((REPO / C.CALENDAR_PATH).read_bytes() + b"\n")
    with pytest.raises(AcquisitionRefused) as e:
        U.frozen_universe(tmp_path)
    assert e.value.code == "calendar_identity_mismatch"


def test_missing_calendar_refused(tmp_path):
    with pytest.raises(AcquisitionRefused) as e:
        U.frozen_universe(tmp_path)
    assert e.value.code == "calendar_missing"


def test_synthetic_universe_counts(universe):
    assert len(universe.session_clusters) == 250 and len(universe.intervals) == 500
    assert [iv.symbol for iv in universe.intervals[:2]] == ["QQQ", "SPY"]


def test_count_assertion_rejects_other_universes():
    with pytest.raises(AcquisitionRefused) as e:
        U.assert_frozen_counts(synthetic_universe(10))
    assert e.value.code == "universe_count_mismatch"


def test_cpi_core_cpi_deduplicated_into_one_cluster():
    cid = release_id(dt.date(2019, 3, 12))
    u = U.build_universe(calendar_bytes([(cid, "CPI", "CPI_MOM"), (cid, "CPI", "CORE_CPI_MOM")]), lambda d: True)
    assert len(u.clusters) == 1 and u.clusters[0].families_present == "CORE_CPI_MOM;CPI_MOM"
    assert [iv.interval_id for iv in u.intervals] == [f"{cid}|QQQ", f"{cid}|SPY"]


def test_conflicting_duplicate_rows_refused():
    cid = release_id(dt.date(2019, 3, 12))
    with pytest.raises(AcquisitionRefused) as e:
        U.build_universe(calendar_bytes([(cid, "CPI", "CPI_MOM"), (cid, "NFP", "NFP")]), lambda d: True)
    assert e.value.code == "calendar_duplicate_conflict"


def test_good_friday_excluded_by_nyse_calendar():
    days = [dt.date(2017, 4, 13), dt.date(2017, 4, 14), dt.date(2020, 4, 10)]     # Thu; Good Fridays
    u = U.build_universe(calendar_bytes([(release_id(d), "NFP", "NFP") for d in days]))
    assert [c.ny_date for c in u.non_session_clusters] == ["2017-04-14", "2020-04-10"]
    assert [c.ny_date for c in u.session_clusters] == ["2017-04-13"] and len(u.intervals) == 2


def test_calendar_row_validation():
    cid = release_id(dt.date(2019, 3, 12))
    bad = calendar_bytes([(cid, "CPI", "CPI_MOM")]).replace(b"2019-03-12,CPI", b"2019-03-13,CPI")
    with pytest.raises(AcquisitionRefused):
        U.build_universe(bad, lambda d: True)
    with pytest.raises(AcquisitionRefused):
        U.parse_cluster_id("2019-03-12T12:30:30Z")


@pytest.mark.parametrize("tau,start,end", [
    ("2017-05-05T12:30:00Z", "2017-05-05T11:55:00Z", "2017-05-05T13:04:00Z"),   # daylight time
    ("2016-01-08T13:30:00Z", "2016-01-08T12:55:00Z", "2016-01-08T14:04:00Z"),   # standard time
])
def test_dst_encoding(tau, start, end):
    iv = U.PlannedInterval(f"{tau}|SPY", tau, "SPY", U.parse_cluster_id(tau))
    assert (iv.request_start, iv.request_end) == (start, end)
    ny = [dt.datetime.fromtimestamp(s, tz=dt.timezone.utc).astimezone(U._NY).strftime("%H:%M")
          for s in (iv.tau_s - 35 * 60, iv.tau_s + 34 * 60)]
    assert ny == ["07:55", "09:04"]


def test_exact_inclusive_boundaries(iv0):
    ts = iv0.planned_bar_starts_ns()
    assert len(ts) == 70 and ts == tuple(sorted(ts))
    assert ts[0] == U.parse_cluster_id(iv0.request_start) * 10 ** 9            # start inclusive = tau-35
    assert ts[-1] == U.parse_cluster_id(iv0.request_end) * 10 ** 9             # end inclusive = tau+34
    assert (iv0.tau_s + 35 * 60) * 10 ** 9 not in ts and (iv0.tau_s - 36 * 60) * 10 ** 9 not in ts
    assert iv0.logical_end_exclusive_s == iv0.tau_s + 35 * 60
    q = A.canonical_query(iv0, None)
    assert q == (f"symbols=QQQ&timeframe=1Min&start={iv0.request_start.replace(':', '%3A')}"
                 f"&end={iv0.request_end.replace(':', '%3A')}&limit=1000&adjustment=raw&feed=sip&sort=asc&currency=USD")
    assert "asof" not in q and "page_token" not in q
    assert A.canonical_query(iv0, "a+b/c=").endswith("&page_token=a%2Bb%2Fc%3D")


def test_interval_ids_and_cluster_keys(universe):
    for iv in universe.intervals[:20]:
        assert iv.interval_id == f"{iv.cluster_id}|{iv.symbol}"
        assert U.cluster_id_from_key(iv.cluster_key) == iv.cluster_id and "/" not in iv.cluster_key
        assert ":" not in iv.cluster_key
    assert universe.planned_intervals_bytes() == synthetic_universe().planned_intervals_bytes()


def test_logical_interval_is_not_one_http_request(tmp_path, universe, iv0):
    res, fake, _ = run(tmp_path, universe, pages={iv0.interval_id: [30, 30, 10]})
    assert res.verdict == C.VERIFIED
    assert sum(c["interval"] == iv0 for c in fake.calls) == 3
    assert rec_of(tmp_path, iv0.interval_id)["n_pages"] == "3"


# =========================================================================================================
# B. Pagination
# =========================================================================================================
def test_single_page_complete(tmp_path, universe, iv0):
    res, fake, _ = run(tmp_path, universe)
    r = rec_of(tmp_path, iv0.interval_id)
    assert (r["final_status"], r["n_pages"], r["n_attempts"], r["n_bars"], r["terminal_page_index"]) == \
        ("COMPLETE", "1", "1", "70", "1")
    row = rows_of(tmp_path, iv0.interval_id)[0]
    assert row["next_token_present"] == "false" and row["next_token_sha256"] == ""
    assert len(fake.calls) == 500 and res.verdict == C.VERIFIED


def test_multiple_pages_chain_tokens(tmp_path, universe, iv0):
    run(tmp_path, universe, pages={iv0.interval_id: [25, 25, 20]})
    rows = rows_of(tmp_path, iv0.interval_id)
    assert [r["page_index"] for r in rows] == ["1", "2", "3"]
    assert "page_token" not in rows[0]["request_params"]
    for prev, nxt in zip(rows, rows[1:]):
        token = nxt["request_params"].split("&page_token=")[1]
        assert hashlib.sha256(token.encode()).hexdigest() == prev["next_token_sha256"]
    assert rows[-1]["next_token_present"] == "false"
    assert rec_of(tmp_path, iv0.interval_id)["n_bars"] == "70"


def test_page_cap_without_null_terminal_token_fails(tmp_path, universe, iv0):
    def never_ends(call):
        token = f"tok-{iv0.cluster_key}-{iv0.symbol}-{call['page']}"
        return ok(body(iv0.symbol, [], token))
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, p, 1): never_ends for p in (1, 2, 3)})
    r = rec_of(tmp_path, iv0.interval_id)
    assert r["final_status"] == "FAILED" and r["failure_reason"] == "page_cap_exceeded"
    assert sum(c["interval"] == iv0 for c in fake.calls) == 3                  # never a 4th page
    assert res.verdict == C.NOT_VERIFIED and not res.checks["all_intervals_complete"]


def test_repeated_page_token_aborts(tmp_path, universe, iv0):
    same = lambda call: ok(body(iv0.symbol, [], f"tok-{iv0.cluster_key}-{iv0.symbol}-1"))  # noqa: E731
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): same, (iv0.interval_id, 2, 1): same})
    m = manifest(tmp_path)
    assert m["run"]["abort"] == {"code": "repeated_page_token", "interval_id": iv0.interval_id}
    assert res.verdict == C.NOT_VERIFIED and len(fake.calls) == 2
    assert all(r[9] == "FAILED" and r[10] == "aborted" for r in records(tmp_path))


def test_missing_terminal_page_fails_interval(tmp_path, universe, iv0):
    script = {(iv0.interval_id, 2, a): status(503) for a in (1, 2, 3)}
    res, _, _ = run(tmp_path, universe, pages={iv0.interval_id: [35, 35]}, script=script)
    r = rec_of(tmp_path, iv0.interval_id)
    assert (r["final_status"], r["failure_reason"], r["n_bars"], r["terminal_page_index"]) == ("FAILED", "http_503", "", "")
    assert res.verdict == C.NOT_VERIFIED
    assert all(x[9] == "COMPLETE" for x in records(tmp_path)[1:])            # the run continued


def test_more_bars_than_page_limit_aborts(tmp_path, universe, iv0):
    many = [bar(iv0.tau_s, 0)] * 1001
    res, _, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): ok(body(iv0.symbol, many, None))})
    assert manifest(tmp_path)["run"]["abort"]["code"] == "response_schema"


# =========================================================================================================
# C. Missing observations (acquisition completeness never depends on eligibility)
# =========================================================================================================
@pytest.mark.parametrize("name,offsets", [
    ("all_70", list(range(-35, 35))),
    ("sparse", [-35, -20, -1, 12, 34]),
    ("zero", []),
    ("missing_intermediate", [k for k in range(-35, 35) if k not in (-10, -9, -8, 3, 20)]),
    ("missing_strict_endpoints", [k for k in range(-35, 35) if k not in (-1, 0, 4, 5, 9, 14, 19, 29, 34)]),
])
def test_missing_minutes_do_not_fail_a_complete_interval(tmp_path, universe, iv0, name, offsets):
    res, _, _ = run(tmp_path, universe, offsets={iv0.interval_id: offsets})
    r = rec_of(tmp_path, iv0.interval_id)
    assert r["final_status"] == "COMPLETE" and r["n_bars"] == str(len(offsets))
    assert res.verdict == C.VERIFIED
    cols = N.read_back(Layout(tmp_path).normalized(iv0.symbol).read_bytes())
    got = [t.value // 10 ** 9 for t, i in zip(cols["timestamp_utc"], cols["interval_id"]) if i == iv0.interval_id]
    assert got == [iv0.tau_s + 60 * k for k in offsets]                       # nothing filled


def test_zero_bars_as_empty_object(tmp_path, universe, iv0):
    res, _, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): ok(body(iv0.symbol, [], None, "empty_object"))})
    assert rec_of(tmp_path, iv0.interval_id)["n_bars"] == "0" and res.verdict == C.VERIFIED


def test_null_bars_aborts(tmp_path, universe, iv0):
    data = json.dumps({"bars": None, "next_page_token": None}).encode()
    run(tmp_path, universe, script={(iv0.interval_id, 1, 1): ok(data)})
    assert manifest(tmp_path)["run"]["abort"]["code"] == "response_schema"


def test_engine_has_no_eligibility_logic():
    src = "".join((REPO / f).read_text() for f in acquisition_files(REPO))
    for word in ("K_end", "insufficient_endpoint", "eligib" + "le(", "ridge", "estar"):
        assert word not in src
    assert all(f.startswith(("src/research/m4v2_acquisition/", "scripts/run_m4v2_acquisition.py"))
               or f in ("src/__init__.py", "src/research/__init__.py") for f in acquisition_files(REPO))


# =========================================================================================================
# D. Transport and HTTP status classification
# =========================================================================================================
@pytest.mark.parametrize("code", [408, 429, 500, 502, 503, 504])
def test_retryable_http_then_success(tmp_path, universe, iv0, code):
    res, _, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): status(code)})
    rows = rows_of(tmp_path, iv0.interval_id)
    assert [r["attempt_outcome"] for r in rows] == ["retryable_failure", "accepted"]
    assert rows[0]["retry_reason"] == f"http_{code}" and rows[0]["http_status"] == str(code)
    assert res.verdict == C.VERIFIED                                            # resolved failures are allowed


def test_retryable_http_exhausted_fails_interval(tmp_path, universe, iv0):
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, a): status(500) for a in (1, 2, 3)})
    assert rec_of(tmp_path, iv0.interval_id)["failure_reason"] == "http_500"
    assert sum(c["interval"] == iv0 for c in fake.calls) == 3                  # exactly 2 additional retries
    assert res.verdict == C.NOT_VERIFIED and not res.checks["no_unresolved_failures"]


@pytest.mark.parametrize("code", [400, 401, 403, 404, 422, 301, 501, 505])
def test_non_retryable_http_aborts(tmp_path, universe, iv0, code):
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): status(code)})
    assert manifest(tmp_path)["run"]["abort"]["code"] == f"http_{code}"
    assert len(fake.calls) == 1 and res.verdict == C.NOT_VERIFIED
    assert res.binding_path is None and not Layout(tmp_path).descriptor.exists()


@pytest.mark.parametrize("cls", ["dns_transient", "connection_refused", "connection_reset", "connection_timeout",
                                 "attempt_timeout", "truncated_body"])
def test_retryable_transport_classes(tmp_path, universe, iv0, cls):
    res, _, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): tfail(cls)})
    rows = rows_of(tmp_path, iv0.interval_id)
    assert (rows[0]["attempt_outcome"], rows[0]["retry_reason"], rows[0]["http_status"]) == ("retryable_failure", cls, "")
    assert res.verdict == C.VERIFIED and manifest(tmp_path)["run"]["operations"]["budget_reservations"] == 501


@pytest.mark.parametrize("cls", ["dns_permanent", "dns_unclassified", "tls_certificate_verification_failed",
                                 "tls_error_unclassified", "transport_unclassified"])
def test_abort_transport_classes(tmp_path, universe, iv0, cls):
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): tfail(cls)})
    assert manifest(tmp_path)["run"]["abort"]["code"] == cls and len(fake.calls) == 1
    assert res.verdict == C.NOT_VERIFIED


@pytest.mark.parametrize("exc", [RuntimeError("x"), OSError("y"), TransportFailure("made_up_class", C.RETRY)])
def test_unrecognized_transport_exceptions_fail_closed(tmp_path, universe, iv0, exc):
    run(tmp_path, universe, script={(iv0.interval_id, 1, 1): exc})
    assert manifest(tmp_path)["run"]["abort"]["code"] == "transport_unclassified"


def test_failed_connection_attempts_count_toward_budget(tmp_path, universe, iv0):
    run(tmp_path, universe, script={(iv0.interval_id, 1, 1): tfail("connection_refused"),
                                    (iv0.interval_id, 1, 2): tfail("dns_transient")})
    assert manifest(tmp_path)["run"]["operations"]["budget_reservations"] == 502 == len(attempts(tmp_path))


def test_invalid_json_retryable_then_success(tmp_path, universe, iv0):
    res, _, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): ok(b'{"bars": {'),
                                                (iv0.interval_id, 1, 2): ok(b'{"bars":{},"next_page_token":NaN}')})
    rows = rows_of(tmp_path, iv0.interval_id)
    assert [r["retry_reason"] for r in rows] == ["invalid_json", "invalid_json", ""]
    assert res.verdict == C.VERIFIED


def test_invalid_json_exhausted(tmp_path, universe, iv0):
    run(tmp_path, universe, script={(iv0.interval_id, 1, a): ok(b"\xff\xfe") for a in (1, 2, 3)})
    assert rec_of(tmp_path, iv0.interval_id)["failure_reason"] == "invalid_json"


# --- exact client exception mapping (real requests/urllib3 classes; no network) -----------------------------
def _rq():
    import requests.exceptions as rexc
    import urllib3.exceptions as uexc
    return rexc, uexc


def _caused(exc, cause):
    exc.__cause__ = cause
    return exc


def _mapping_cases():
    rexc, uexc = _rq()
    url = "/v2/stocks/bars"
    gai = lambda code: socket.gaierror(code, "synthetic")  # noqa: E731
    dns = lambda code: rexc.ConnectionError(uexc.MaxRetryError(None, url, _caused(  # noqa: E731
        uexc.NameResolutionError("data.alpaca.markets", None, gai(code)), gai(code))))
    newconn = lambda cause: rexc.ConnectionError(uexc.MaxRetryError(None, url, _caused(  # noqa: E731
        uexc.NewConnectionError(None, "Failed to establish a new connection"), cause)))
    cert = ssl.SSLCertVerificationError(1, "certificate verify failed")
    return [
        (dns(socket.EAI_AGAIN), "dns_transient"),
        (dns(socket.EAI_NONAME), "dns_permanent"),
        (dns(socket.EAI_FAIL), "dns_permanent"),
        (dns(socket.EAI_MEMORY), "dns_unclassified"),
        (rexc.ConnectionError(uexc.MaxRetryError(None, url, uexc.NameResolutionError("h", None, "x"))), "dns_unclassified"),
        (newconn(ConnectionRefusedError(errno.ECONNREFUSED, "refused")), "connection_refused"),
        (rexc.ConnectionError(uexc.ProtocolError("Connection aborted.", ConnectionResetError(errno.ECONNRESET, "reset"))),
         "connection_reset"),
        (uexc.ProtocolError("Connection broken", ConnectionResetError(errno.ECONNRESET, "reset")), "connection_reset"),
        (rexc.ConnectTimeout(uexc.MaxRetryError(None, url, uexc.ConnectTimeoutError(None, "timed out"))),
         "connection_timeout"),
        (rexc.ReadTimeout("read timed out"), "attempt_timeout"),
        (uexc.ReadTimeoutError(None, url, "Read timed out."), "attempt_timeout"),
        (rexc.ChunkedEncodingError(uexc.ProtocolError("Connection broken", uexc.IncompleteRead(10, 5))), "truncated_body"),
        (uexc.ProtocolError("Connection broken", http.client.IncompleteRead(b"ab", 5)), "truncated_body"),
        (rexc.SSLError(uexc.MaxRetryError(None, url, uexc.SSLError(cert))), "tls_certificate_verification_failed"),
        (rexc.SSLError(uexc.MaxRetryError(None, url, uexc.SSLError(ssl.SSLError(1, "handshake failure")))),
         "tls_error_unclassified"),
        (newconn(OSError(errno.EHOSTUNREACH, "no route")), "transport_unclassified"),     # not a timeout
        (rexc.ConnectionError(uexc.MaxRetryError(None, url, uexc.NewConnectionError(None, "x"))), "transport_unclassified"),
        (rexc.ProxyError("proxy"), "transport_unclassified"),
        (rexc.TooManyRedirects("redirects"), "transport_unclassified"),
        (rexc.ContentDecodingError("decode"), "transport_unclassified"),
        (ValueError("unknown"), "transport_unclassified"),
    ]


@pytest.mark.parametrize("idx", range(21))
def test_exact_client_exception_mapping(idx):
    exc, want = _mapping_cases()[idx]
    tf = T.classify_transport_exception(exc)
    assert (tf.transport_class, tf.action) == (want, C.TRANSPORT_CLASSES[want])


def test_mapping_covers_every_transport_class():
    assert {w for _, w in _mapping_cases()} == set(C.TRANSPORT_CLASSES)
    assert all(C.TRANSPORT_CLASSES[k] == C.ABORT for k in ("dns_permanent", "tls_certificate_verification_failed",
                                                           "transport_unclassified"))


class _FakeRaw:
    def __init__(self, chunks, clock=None, delay=0.0):
        self.chunks, self.clock, self.delay = list(chunks), clock, delay
        self.connection = None

    def read(self, amt, decode_content=True):
        assert decode_content is False
        if self.clock is not None:
            self.clock.advance(self.delay)
        if not self.chunks:
            return b""
        c = self.chunks.pop(0)
        if isinstance(c, BaseException):
            raise c
        return c


class _FakeResp:
    def __init__(self, code, chunks, headers=None, clock=None, delay=0.0):
        self.status_code, self.headers = code, dict(headers or {})
        self.raw = _FakeRaw(chunks, clock, delay)
        self.closed = False

    def close(self):
        self.closed = True


class _FakeSession:
    def __init__(self, outcome):
        self.outcome, self.trust_env, self.kwargs = outcome, True, None

    def get(self, url, **kwargs):
        self.kwargs = kwargs
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        return self.outcome


def _rt(outcome, clock=None):
    sess = _FakeSession(outcome)
    t = T.RequestsTransport(session_factory=lambda: sess, clock=(clock.clock if clock else lambda: 0.0))
    return t, sess


def test_requests_transport_settings_and_exact_body():
    import urllib3
    resp = _FakeResp(200, [b'{"bars":', b'{},"next_page_token":null}'],
                     {"Content-Length": "34", "X-RateLimit-Remaining": "5", "Set-Cookie": "drop"})
    t, sess = _rt(resp)
    out = t.get("https://data.alpaca.markets/v2/stocks/bars?x", {"H": "v"}, 30.0, C.LIMITS["max_response_bytes"])
    assert out.body == b'{"bars":{},"next_page_token":null}' and out.status == 200
    assert out.headers == {"content-length": "34", "x-ratelimit-remaining": "5"} and resp.closed
    assert sess.trust_env is False and sess.kwargs["allow_redirects"] is False and sess.kwargs["verify"] is True
    assert sess.kwargs["stream"] is True and sess.kwargs["headers"]["Accept-Encoding"] == "identity"
    tmo = sess.kwargs["timeout"]
    assert isinstance(tmo, urllib3.Timeout) and tmo.total == 30.0


def test_requests_transport_size_cap_and_truncation():
    t, _ = _rt(_FakeResp(200, [b"x" * 70000] * 40))
    assert t.get("u", {}, 30.0, C.LIMITS["max_response_bytes"]).too_large
    t, _ = _rt(_FakeResp(200, [b"abc"], {"Content-Length": "10"}))
    with pytest.raises(TransportFailure) as e:
        t.get("u", {}, 30.0, 100)
    assert e.value.transport_class == "truncated_body"
    rexc, uexc = _rq()
    t, _ = _rt(_FakeResp(200, [b"ab", uexc.ProtocolError("Connection broken", uexc.IncompleteRead(2, 9))]))
    with pytest.raises(TransportFailure) as e:
        t.get("u", {}, 30.0, 100)
    assert e.value.transport_class == "truncated_body"


def test_requests_transport_total_deadline():
    clk = FakeClock()
    t, _ = _rt(_FakeResp(200, [b"a"] * 10, clock=clk, delay=4.0), clk)
    with pytest.raises(TransportFailure) as e:
        t.get("u", {}, 30.0, 100)
    assert e.value.transport_class == "attempt_timeout"


@pytest.mark.parametrize("idx", [0, 1, 5, 13])
def test_requests_transport_maps_session_exceptions(idx):
    exc, want = _mapping_cases()[idx]
    t, _ = _rt(exc)
    with pytest.raises(TransportFailure) as e:
        t.get("u", {}, 30.0, 100)
    assert e.value.transport_class == want


def test_non_identity_content_encoding_aborts(tmp_path, universe, iv0):
    run(tmp_path, universe, script={(iv0.interval_id, 1, 1): ok(b"\x1f\x8b", content_encoding="gzip")})
    assert manifest(tmp_path)["run"]["abort"]["code"] == "unexpected_content_encoding"


# =========================================================================================================
# E. Limits
# =========================================================================================================
def test_rate_limiter_spacing():
    clk = FakeClock()
    lim = RateLimiter(clk.clock, clk.sleep)
    starts = [lim.acquire() for _ in range(5)]
    assert all(b - a >= 1.0 for a, b in zip(starts, starts[1:]))
    assert lim.compliance()["min_start_spacing_ms"] == 1000


def test_rolling_window_cap_enforced_explicitly():
    clk = FakeClock()
    lim = RateLimiter(clk.clock, clk.sleep, spacing_s=0.1)       # spacing relaxed to exercise the window
    starts = [lim.acquire() for _ in range(130)]
    for i in range(len(starts)):
        assert sum(1 for s in starts if s <= starts[i] < s + 60) <= 60
    assert starts[60] >= starts[0] + 60 and lim.compliance()["max_starts_in_rolling_window"] == 60


def test_engine_spacing_and_window_over_a_full_run(tmp_path, universe):
    res, fake, _ = run(tmp_path, universe)
    monos = [c["mono"] for c in fake.calls]
    assert all(b - a >= 1.0 - 1e-9 for a, b in zip(monos, monos[1:]))
    rc = manifest(tmp_path)["run"]["rate_compliance"]
    assert rc == {"attempt_starts": 500, "min_start_spacing_us": 1_000_000, "max_starts_in_rolling_window": 60,
                  "max_attempt_duration_us": 50_000, "max_worker_cleanup_us": 0, "overlapping_attempts": 0}


def test_backoff_formula():
    assert backoff_s(1, 0) == 2 and backoff_s(2, 0) == 8 and backoff_s(1, 30) == 30
    assert retry_r_s(429, {"x-ratelimit-reset": "1060"}, 1000.0) == 61
    assert retry_r_s(503, {"retry-after": "7"}, 0.0) == 7 and retry_r_s(503, {"retry-after": "Wed"}, 0.0) == 0


def test_retry_waits_backoff_after_failure(tmp_path, universe, iv0):
    res, fake, clk = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): status(503),
                                                     (iv0.interval_id, 1, 2): status(503)})
    m = [c["mono"] for c in fake.calls if c["interval"] == iv0]
    assert m[1] - (m[0] + 0.05) >= 2.0 - 1e-9 and m[2] - (m[1] + 0.05) >= 8.0 - 1e-9


def test_429_reset_header_backoff(tmp_path, universe, iv0):
    from tests._m4v2_acquisition_fakes import WALL_START          # wall clock at monotonic 1000.0
    reset = int(WALL_START) + 20
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): status(429, x_ratelimit_reset=str(reset))})
    second = [c for c in fake.calls if c["interval"] == iv0][1]
    assert second["mono"] - 1000.0 >= (reset - WALL_START) + 1 - 1e-6       # waited until reset + 1 s
    assert res.verdict == C.VERIFIED


def test_remaining_zero_waits_for_reset(tmp_path, universe, iv0):
    from tests._m4v2_acquisition_fakes import WALL_START
    reset = int(WALL_START) + 30
    iv1 = universe.intervals[1]
    res, fake, _ = run(tmp_path, universe, script={
        (iv0.interval_id, 1, 1): lambda call: ok(FakeAlpaca(universe, FakeClock()).page_bodies(iv0)[0],
                                                 x_ratelimit_remaining="0", x_ratelimit_reset=str(reset))})
    nxt = next(c for c in fake.calls if c["interval"] == iv1)
    assert nxt["mono"] - 1000.0 >= reset + 1 - WALL_START - 1e-6
    assert res.verdict == C.VERIFIED


def test_reset_wait_above_60s_is_never_consumed_by_a_skip(tmp_path, universe, iv0):
    """D12-B defect: a skipped attempt consumed the reset, so the next attempt started early. Now the reset
    (Remaining = 0, Reset about 600 s ahead) stays active: no later HTTP attempt starts before it."""
    from tests._m4v2_acquisition_fakes import WALL_START
    iv1 = universe.intervals[1]
    res, fake, _ = run(tmp_path, universe, script={
        (iv0.interval_id, 1, 1): lambda call: ok(FakeAlpaca(universe, FakeClock()).page_bodies(iv0)[0],
                                                 x_ratelimit_remaining="0", x_ratelimit_reset=str(int(WALL_START) + 600))})
    rows = rows_of(tmp_path, iv1.interval_id)
    assert [r["attempt_outcome"] for r in rows] == ["rate_wait_exceeded"] * 3      # never "accepted" early
    assert len(fake.calls) == 1                                                  # nothing else was started
    assert res.verdict == C.NOT_VERIFIED


def test_429_backoff_above_60s_exhausts_page(tmp_path, universe, iv0):
    from tests._m4v2_acquisition_fakes import WALL_START
    far = str(int(WALL_START) + 3600)
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): status(429, x_ratelimit_reset=far)})
    rows = rows_of(tmp_path, iv0.interval_id)
    # R stays derived from the received 429 (a skip is not a response), and its reset stays active
    assert [r["attempt_outcome"] for r in rows] == ["retryable_failure", "rate_wait_exceeded", "rate_wait_exceeded"]
    assert len(fake.calls) == 1 and res.verdict == C.NOT_VERIFIED
    sup = supervision(tmp_path)
    assert [s["skip_reason"] for s in sup[1:3]] == ["retry_backoff_wait"] * 2
    assert {s["skip_reason"] for s in sup[3:]} == {"provider_reset_wait"}
    m = manifest(tmp_path)["run"]["operations"]
    assert m == {"budget_reservations": 1500, "http_attempts_started": 1, "reservations_without_network_attempt": 1499,
                 "skip_reasons": {"provider_reset_wait": 1497, "retry_backoff_wait": 2}, "intervals_not_attempted": 0}


def test_global_budget_exhaustion(tmp_path, universe):
    pages = {iv.interval_id: [35, 35] for iv in universe.intervals}
    res, fake, _ = run(tmp_path, universe, pages=pages,
                       default=lambda call: status(503) if call["attempt"] == 1 else None)
    recs = records(tmp_path)
    assert len(fake.calls) == 1500 == len(attempts(tmp_path)) == manifest(tmp_path)["run"]["operations"]["budget_reservations"]
    assert [r[9] for r in recs[:375]] == ["COMPLETE"] * 375
    assert all(r[9] == "FAILED" and r[10] == "budget_exhausted" for r in recs[375:])
    assert manifest(tmp_path)["run"]["budget_exhausted"] is True and res.verdict == C.NOT_VERIFIED


def test_response_size_cap_aborts(tmp_path, universe, iv0):
    big = T.HttpResponse(200, b"", {}, too_large=True)
    res, _, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): big})
    assert manifest(tmp_path)["run"]["abort"]["code"] == "response_too_large"
    over = T.HttpResponse(200, b" " * (C.LIMITS["max_response_bytes"] + 1), {})
    res2, _, _ = run(tmp_path / "b", universe, script={(iv0.interval_id, 1, 1): over})
    assert manifest(tmp_path / "b")["run"]["abort"]["code"] == "response_too_large"
    assert rows_of(tmp_path / "b", iv0.interval_id)[0]["response_bytes"] == ""   # not stored


def test_total_timeout_classifies_slow_attempts(tmp_path, universe, iv0):
    clk = FakeClock()

    def slow(call):
        clk.advance(31.0)
        return None                                                            # then the normal page body
    res, fake, _ = run(tmp_path, universe, clock=clk, script={(iv0.interval_id, 1, 1): slow})
    rows = rows_of(tmp_path, iv0.interval_id)
    assert (rows[0]["retry_reason"], rows[0]["attempt_outcome"]) == ("attempt_timeout", "retryable_failure")
    assert int(rows[0]["elapsed_ms"]) > 30000 and fake.calls[0]["timeout_s"] == 30.0
    assert res.verdict == C.VERIFIED


def test_concurrency_is_one(tmp_path, universe):
    res, fake, _ = run(tmp_path, universe, latency_s=0.5)
    ends = [c["mono"] + 0.5 for c in fake.calls]
    assert all(fake.calls[i + 1]["mono"] >= ends[i] for i in range(len(fake.calls) - 1))


# =========================================================================================================
# F. Provenance
# =========================================================================================================
def test_response_hashes_and_exact_bodies(tmp_path, universe, iv0):
    err = b'{"message":"synthetic error body"}'
    run(tmp_path, universe, script={(iv0.interval_id, 1, 1): status(502, err)})
    lay = Layout(tmp_path)
    for r in rows_of(tmp_path, iv0.interval_id):
        p = lay.raw_dir / lay.raw_body_rel(iv0.symbol, iv0.cluster_key, int(r["page_index"]), int(r["attempt_index"]))
        assert sha256_bytes(p.read_bytes()) == r["response_sha256"] and str(p.stat().st_size) == r["response_bytes"]
    first = lay.raw_dir / lay.raw_body_rel(iv0.symbol, iv0.cluster_key, 1, 1)
    assert first.read_bytes() == err                                          # error bodies kept exactly


def test_raw_to_normalized_mapping(tmp_path, universe, iv0):
    res, _, _ = run(tmp_path, universe, pages={iv0.interval_id: [40, 30]})
    cols = N.read_back(Layout(tmp_path).normalized(iv0.symbol).read_bytes())
    mine = [i for i, x in enumerate(cols["interval_id"]) if x == iv0.interval_id]
    shas = {r["page_index"]: r["response_sha256"] for r in rows_of(tmp_path, iv0.interval_id)}
    assert [cols["raw_page_sha256"][i] for i in mine] == [shas["1"]] * 40 + [shas["2"]] * 30
    assert set(cols["acquisition_id"]) == {C.ACQUISITION_ID} and set(cols["feed"]) == {"sip"}
    assert set(cols["source"]) == {"alpaca"} and set(cols["timeframe"]) == {"1Min"} and set(cols["adjustment"]) == {"raw"}
    assert sorted(cols["timestamp_utc"]) == cols["timestamp_utc"]
    b = bar(iv0.tau_s + 60 * -35, -35)
    i = mine[0]
    assert (cols["open"][i], cols["high"][i], cols["low"][i], cols["close"][i], cols["volume"][i], cols["vwap"][i],
            cols["transactions"][i]) == (b["o"], b["h"], b["l"], b["c"], b["v"], b["vw"], b["n"])
    assert sum(n["rows"] for n in manifest(tmp_path)["artifacts"]["normalized"]) == 500 * 70


def test_normalized_schema_is_frozen(tmp_path, universe):
    run(tmp_path, universe)
    import pyarrow.parquet as pq
    f = pq.ParquetFile(str(Layout(tmp_path).normalized("SPY")))
    assert [(x.name, str(x.type)) for x in f.schema_arrow] == [tuple(c) for c in C.NORMALIZED_COLUMNS]
    assert f.metadata.num_row_groups == 1 and f.schema_arrow.metadata is None and f.metadata.metadata is None
    assert f.metadata.row_group(0).column(0).compression == "UNCOMPRESSED"
    assert f.metadata.row_group(0).column(0).statistics is None


@pytest.mark.parametrize("bars_fn,code", [
    (lambda iv: [bar(iv.tau_s, 0), bar(iv.tau_s, 0)], "duplicate_timestamp"),
    (lambda iv: [bar(iv.tau_s + 60, 1), bar(iv.tau_s, 0)], "response_order"),
    (lambda iv: [bar(iv.tau_s + 35 * 60, 35)], "out_of_interval_timestamp"),
    (lambda iv: [bar(iv.tau_s - 36 * 60, -36)], "out_of_interval_timestamp"),
    (lambda iv: [dict(bar(iv.tau_s, 0), t=U.utc_text(iv.tau_s + 30))], "out_of_interval_timestamp"),
])
def test_bar_contract_violations_abort(tmp_path, universe, iv0, bars_fn, code):
    run(tmp_path, universe, script={(iv0.interval_id, 1, 1): ok(body(iv0.symbol, bars_fn(iv0), None))})
    assert manifest(tmp_path)["run"]["abort"]["code"] == code


def test_duplicate_timestamp_across_pages_aborts(tmp_path, universe, iv0):
    t1 = f"tok-{iv0.cluster_key}-{iv0.symbol}-1"
    script = {(iv0.interval_id, 1, 1): ok(body(iv0.symbol, [bar(iv0.tau_s, 0)], t1)),
              (iv0.interval_id, 2, 1): ok(body(iv0.symbol, [bar(iv0.tau_s, 0)], None))}
    run(tmp_path, universe, script=script)
    assert manifest(tmp_path)["run"]["abort"]["code"] == "duplicate_timestamp"


def test_unexpected_symbol_aborts(tmp_path, universe, iv0):
    data = json.dumps({"bars": {"IWM": []}, "next_page_token": None}).encode()
    run(tmp_path, universe, script={(iv0.interval_id, 1, 1): ok(data)})
    assert manifest(tmp_path)["run"]["abort"]["code"] == "unexpected_symbol"


@pytest.mark.parametrize("payload", [
    {"bars": {}, "next_page_token": None, "extra": 1},
    {"bars": {}},
    {"bars": [], "next_page_token": None},
    {"bars": {}, "next_page_token": ""},
    {"bars": {}, "next_page_token": None, "currency": 5},
    {"bars": {"SYM": "x"}, "next_page_token": None},
])
def test_page_schema_violations(payload):
    data = json.dumps(payload).replace('"SYM"', '"QQQ"').encode()
    with pytest.raises(SchemaViolation):
        P.parse_body(data, "QQQ")


@pytest.mark.parametrize("field,value", [("v", 1.5), ("v", True), ("n", "3"), ("o", None), ("o", True),
                                         ("vw", "1.0"), ("v", 2 ** 63), ("t", "2016-01-08 12:55:00Z"),
                                         ("t", "2016-02-30T12:55:00Z")])
def test_bar_field_types(field, value):
    good = dict(bar(1452257700, 0))
    assert P.parse_bar(P.decode_json(json.dumps(good).encode())).volume == 1000
    b = dict(good)
    b[field] = value
    with pytest.raises(SchemaViolation):
        P.parse_bar(P.decode_json(json.dumps(b).encode()))


def test_bar_numeric_parsing_is_exact():
    raw = b'{"bars":{"QQQ":[{"t":"2016-01-08T12:55:00Z","o":100,"h":1.1e2,"l":99.99,"c":100.005,"v":12,"n":3,"vw":100.0}]},"next_page_token":null}'
    (b,), tok = P.parse_body(raw, "QQQ")
    assert (b.open, b.high, b.low, b.close, b.vwap, b.volume, b.transactions) == (100.0, 110.0, 99.99, 100.005, 100.0, 12, 3)
    assert b.t_ns == 1452257700 * 10 ** 9 and tok is None
    with pytest.raises(SchemaViolation):
        P.parse_body(raw.replace(b'"v":12', b'"v":12.0'), "QQQ")             # int64 field with a fraction
    with pytest.raises(SchemaViolation):
        P.parse_body(raw.replace(b'"o":100', b'"o":1e400'), "QQQ")           # non-finite
    with pytest.raises(SchemaViolation):
        P.parse_body(raw.replace(b'"vw":100.0', b'"vw":100.0,"vw":1'), "QQQ")   # duplicate key
    with pytest.raises(InvalidJson):
        P.parse_body(raw.replace(b'"o":100', b'"o":Infinity'), "QQQ")


def test_incorrect_artifact_hash_detected(tmp_path, universe, iv0):
    res, _, _ = run(tmp_path, universe)
    assert res.verdict == C.VERIFIED
    p = Layout(tmp_path).raw_dir / Layout(tmp_path).raw_body_rel(iv0.symbol, iv0.cluster_key, 1, 1)
    os.chmod(p, 0o644)
    p.write_bytes(p.read_bytes().replace(b'"v":1000', b'"v":1001'))
    with pytest.raises(SnapshotNotVerified) as e:
        S.verify_snapshot(tmp_path, universe, synthetic_stage_a(universe))
    assert "raw_identities" in e.value.detail


def test_missing_attempt_records_detected(tmp_path, universe, iv0):
    run(tmp_path, universe)
    lay = Layout(tmp_path)
    lines = lay.attempt_log.read_bytes().split(b"\n")
    lay.attempt_log.write_bytes(b"\n".join(lines[:1] + lines[2:]))
    with pytest.raises(SnapshotNotVerified):
        S.verify_snapshot(tmp_path, universe, synthetic_stage_a(universe))
    ev = V.evaluate(lay, universe, synthetic_stage_a(universe), synthetic_stage_a(universe),
                    manifest(tmp_path)["run"], "synthetic", finalized=True)
    assert not ev.checks["attempt_log_consistent"] and not ev.checks["raw_identities"]
    assert not ev.checks["supervision_consistent"]


def test_unlogged_raw_body_detected(tmp_path, universe):
    run(tmp_path, universe)
    (Layout(tmp_path).raw_dir / "SPY" / "stray.json").write_bytes(b"{}")
    with pytest.raises(SnapshotNotVerified):
        S.verify_snapshot(tmp_path, universe, synthetic_stage_a(universe))


def test_credentials_never_logged(tmp_path, universe, monkeypatch):
    secret = "SYNTHETIC-SECRET-VALUE-0123"
    clk = FakeClock()
    fake = FakeAlpaca(universe, clk)
    res = RUN.run_acquisition(tmp_path, universe, fake, {"APCA-API-SECRET-KEY": secret}, synthetic_stage_a(universe),
                              "synthetic", clk.clock, clk.wall, clk.sleep)
    assert res.verdict == C.VERIFIED
    assert fake.calls[0]["headers"] == {"APCA-API-SECRET-KEY": secret}         # passed to the transport only
    for dirpath, _, files in os.walk(tmp_path):
        for f in files:
            assert secret.encode() not in Path(dirpath, f).read_bytes()
    c = Credentials("KEY", secret)
    assert secret not in repr(c) and secret not in str(c)


# =========================================================================================================
# G. Snapshot verification
# =========================================================================================================
def test_500_of_500_complete_is_verified(tmp_path, universe):
    res, _, _ = run(tmp_path, universe)
    assert res.verdict == C.VERIFIED and all(res.checks.values()) and set(res.checks) == set(S.CHECKS)
    m = manifest(tmp_path)
    assert m["intervals"]["complete"] == 500 and m["verification"]["verdict"] == "VERIFIED"
    v = S.verify_snapshot(tmp_path, universe, synthetic_stage_a(universe))
    assert v.final_dataset_fingerprint == res.final_dataset_fingerprint
    bind = json.loads(Layout(tmp_path).binding.read_bytes())
    assert bind["acquisition_id"] == C.ACQUISITION_ID and bind["final_dataset_fingerprint"] == res.final_dataset_fingerprint
    desc = json.loads(Layout(tmp_path).descriptor.read_bytes())
    assert desc["final_dataset_fingerprint"] == res.final_dataset_fingerprint and desc["verdict"] == "VERIFIED"


def test_499_of_500_is_not_verified_and_refused(tmp_path, universe, iv0):
    res, _, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, a): status(503) for a in (1, 2, 3)})
    assert res.verdict == C.NOT_VERIFIED and res.failures["all_intervals_complete"] == "499/500 COMPLETE"
    lay = Layout(tmp_path)
    assert lay.manifest.is_file() and not lay.binding.exists() and not lay.descriptor.exists()
    assert lay.normalized("SPY").is_file() and lay.attempt_log.is_file()      # partial artifacts kept
    cols = N.read_back(lay.normalized(iv0.symbol).read_bytes())
    assert iv0.interval_id not in set(cols["interval_id"])                    # FAILED never normalized
    with pytest.raises(SnapshotNotVerified) as e:
        S.verify_snapshot(tmp_path, universe, synthetic_stage_a(universe))
    assert e.value.code == "not_verified"


def test_contradictory_metadata_refused(tmp_path, universe, iv0):
    run(tmp_path, universe)
    lay = Layout(tmp_path)
    data = lay.interval_record.read_bytes()
    assert data.split(b"\n")[1].startswith(iv0.interval_id.encode())
    lay.interval_record.write_bytes(data.replace(b",1,1,70,1,COMPLETE,", b",1,1,69,1,COMPLETE,", 1))
    with pytest.raises(SnapshotNotVerified) as e:
        S.verify_snapshot(tmp_path, universe, synthetic_stage_a(universe))
    assert "raw_to_normalized" in e.value.detail


def test_claimed_complete_without_terminal_page_refused(tmp_path, universe, iv0):
    run(tmp_path, universe)
    lay = Layout(tmp_path)
    data = lay.attempt_log.read_bytes().split(b"\n")
    fields = data[1].split(b",")
    fields[C.ATTEMPT_LOG_HEADER.index("next_token_present")] = b"true"
    fields[C.ATTEMPT_LOG_HEADER.index("next_token_sha256")] = b"a" * 64
    data[1] = b",".join(fields)
    lay.attempt_log.write_bytes(b"\n".join(data))
    with pytest.raises(SnapshotNotVerified) as e:
        S.verify_snapshot(tmp_path, universe, synthetic_stage_a(universe))
    assert "pagination_chains_terminated" in e.value.detail


def test_interrupted_acquisition_not_verified(tmp_path, universe):
    target = universe.intervals[100]
    res, fake, _ = run(tmp_path, universe, script={(target.interval_id, 1, 1): KeyboardInterrupt()})
    recs = records(tmp_path)
    assert res.verdict == C.NOT_VERIFIED and manifest(tmp_path)["run"]["abort"]["code"] == "interrupted"
    assert [r[9] for r in recs[:100]] == ["COMPLETE"] * 100 and all(r[10] == "aborted" for r in recs[100:])
    assert len(fake.calls) == 101 == len(attempts(tmp_path)) == manifest(tmp_path)["run"]["operations"]["budget_reservations"]
    assert attempts(tmp_path)[-1][C.ATTEMPT_LOG_HEADER.index("retry_reason")] == "interrupted"


def test_invalid_provenance_refused(tmp_path, universe):
    run(tmp_path, universe)
    lay = Layout(tmp_path)
    with pytest.raises(SnapshotNotVerified) as e:
        S.verify_snapshot(tmp_path, universe, dict(synthetic_stage_a(universe), acquisition_code_sha256="9" * 64))
    assert "stage_a_identities" in e.value.detail
    p = lay.normalized("QQQ")
    p.write_bytes(p.read_bytes()[:-1] + b"X")
    with pytest.raises(SnapshotNotVerified) as e:
        S.verify_snapshot(tmp_path, universe, synthetic_stage_a(universe))
    assert "raw_to_normalized" in e.value.detail


def test_manifest_and_binding_tampering_refused(tmp_path, universe):
    run(tmp_path, universe)
    lay = Layout(tmp_path)
    original = lay.manifest.read_bytes()
    lay.manifest.write_bytes(original.replace(b'"complete": 500', b'"complete": 501'))
    with pytest.raises(SnapshotNotVerified):
        S.verify_snapshot(tmp_path, universe, synthetic_stage_a(universe))
    lay.manifest.write_bytes(original)
    lay.binding.write_bytes(lay.binding.read_bytes().replace(b"sha256:", b"sha256:0", 1))
    with pytest.raises(SnapshotNotVerified) as e:
        S.verify_snapshot(tmp_path, universe, synthetic_stage_a(universe))
    assert e.value.code == "binding_mismatch"


def test_no_automatic_completion_and_no_overwrite(tmp_path, universe, iv0):
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, a): status(503) for a in (1, 2, 3)})
    assert sum(c["interval"] == iv0 for c in fake.calls) == 3                 # never re-requested
    with pytest.raises(AcquisitionRefused) as e:
        run(tmp_path, universe)
    assert e.value.code == "output_exists"


def test_duplicate_or_unplanned_interval_collection_aborts(tmp_path, universe, iv0):
    from src.research.m4v2_acquisition.store import AttemptJournal
    lay, clk = Layout(tmp_path), FakeClock()
    acq = A.Acquisition([iv0], FakeAlpaca(universe, clk), lay, {}, clk.clock, clk.wall, clk.sleep)
    acq._journal = AttemptJournal(lay.attempt_log)
    acq._supervision = AttemptJournal(lay.supervision, C.SUPERVISION_HEADER)
    acq._evidence = AttemptJournal(lay.response_evidence, C.RESPONSE_EVIDENCE_HEADER)
    acq._cur = A.IntervalResult(iv0, C.FAILED)
    acq._fetch(iv0)
    acq._classified.add(iv0.interval_id)
    with pytest.raises(A._Abort) as e:
        acq._fetch(iv0)
    assert e.value.code == "duplicate_interval_collection"
    other = universe.intervals[3]
    with pytest.raises(A._Abort) as e:
        acq._fetch(other)
    assert e.value.code == "unplanned_interval"
    with pytest.raises(Exception):
        A.Acquisition([iv0, iv0], FakeAlpaca(universe, FakeClock()), Layout(tmp_path / "x"), {})


# =========================================================================================================
# H. Reproducibility and non-circular identities
# =========================================================================================================
def _files(root):
    out = {}
    for dirpath, _, files in os.walk(root):
        for f in files:
            p = Path(dirpath, f)
            out[p.relative_to(root).as_posix()] = p.read_bytes()
    return out


def test_byte_identical_repeated_runs(tmp_path, universe, iv0):
    kw = dict(pages={iv0.interval_id: [10, 60]}, script={(iv0.interval_id, 1, 1): status(503)})
    a, _, _ = run(tmp_path / "a", universe, **kw)
    b, _, _ = run(tmp_path / "b", universe, **kw)
    fa, fb = _files(tmp_path / "a"), _files(tmp_path / "b")
    assert fa == fb and a.final_dataset_fingerprint == b.final_dataset_fingerprint


def test_normalized_outputs_independent_of_clock(tmp_path, universe):
    a, _, _ = run(tmp_path / "a", universe)
    b, _, _ = run(tmp_path / "b", universe, clock=FakeClock(mono=5.0, wall=1_900_000_000.0))
    for s in C.SYMBOLS:
        assert Layout(tmp_path / "a").normalized(s).read_bytes() == Layout(tmp_path / "b").normalized(s).read_bytes()
    assert a.final_dataset_fingerprint != b.final_dataset_fingerprint          # the manifest records run times


def test_non_circular_fingerprint(tmp_path, universe):
    res, _, _ = run(tmp_path, universe)
    lay = Layout(tmp_path)
    mbytes = lay.manifest.read_bytes()
    assert res.final_dataset_fingerprint == "sha256:" + hashlib.sha256(mbytes).hexdigest()
    hexfp = res.final_dataset_fingerprint.split(":")[1].encode()
    for rel, data in _files(tmp_path).items():
        if rel not in (lay.rel(lay.binding), lay.rel(lay.descriptor)):
            assert hexfp not in data, rel                                       # only binding and descriptor
    assert hexfp in lay.binding.read_bytes() and hexfp in lay.descriptor.read_bytes()
    assert b"fingerprint" not in mbytes
    assert json_bytes(json.loads(mbytes)) == mbytes                             # canonical JSON


def test_acquisition_id_is_preassigned_constant():
    assert C.ACQUISITION_ID == "alpaca-sip-m4v2-acq-v2"                 # recovery amendment 01 (R3, R5)
    assert C.RAW_DIR == "data/raw/alpaca-sip-m4v2-acq-v2" and C.INTERIM_DIR == "data/interim/alpaca-sip-m4v2-acq-v2"
    assert C.DESCRIPTOR_PATH == "metadata/datasets/alpaca-sip-m4v2-acq-v2.json"
    assert C.PROVENANCE_VALUES["acquisition_id"] == C.ACQUISITION_ID


# =========================================================================================================
# Frozen contract values, configuration and authorization safety
# =========================================================================================================
def test_frozen_contract_values():
    assert C.FIXED_QUERY == {"timeframe": "1Min", "limit": "1000", "adjustment": "raw", "feed": "sip", "sort": "asc",
                             "currency": "USD"}
    L = C.LIMITS
    assert (L["concurrency"], L["max_attempts_per_minute"], L["min_start_spacing_ms"], L["rolling_window_s"],
            L["attempt_timeout_s"], L["max_additional_retries_per_page"], L["max_pages_per_interval"],
            L["max_response_bytes"], L["global_attempt_budget"]) == (1, 60, 1000, 60, 30, 2, 3, 2097152, 1500)
    assert C.RETRYABLE_HTTP == (408, 429, 500, 502, 503, 504) and (C.OFFSET_FIRST, C.OFFSET_LAST) == (-35, 34)
    assert C.ENDPOINT == "GET https://data.alpaca.markets/v2/stocks/bars"


def test_configuration_file_equals_contract():
    assert (REPO / C.CONFIGURATION_PATH).read_bytes() == json_bytes(C.configuration())


def test_no_authorization_record_exists():
    assert not (REPO / C.AUTHORIZATION_PATH).exists()


def _forbid_real_side_effects(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("credentials or network transport touched before authorization")
    monkeypatch.setattr(Credentials, "from_environment", classmethod(lambda cls, env: boom()))
    monkeypatch.setattr(T.RequestsTransport, "__init__", boom)


def test_real_run_refused_without_authorization(monkeypatch):
    _forbid_real_side_effects(monkeypatch)
    with pytest.raises(AcquisitionRefused) as e:
        RUN.run_real_acquisition(None, REPO)
    assert e.value.code == "authorization_missing"
    with pytest.raises(AcquisitionRefused) as e:
        RUN.run_real_acquisition(REPO / C.AUTHORIZATION_PATH, REPO)
    assert e.value.code == "authorization_missing"


def test_real_run_refuses_record_outside_canonical_location(tmp_path, monkeypatch):
    _forbid_real_side_effects(monkeypatch)
    rec = tmp_path / "auth.yaml"
    import yaml
    t = AUTH.expected_record_template()
    t[AUTH.AUTH_KEY]["authorized"] = True
    rec.write_text(yaml.safe_dump(t))
    with pytest.raises(AcquisitionRefused) as e:
        RUN.run_real_acquisition(rec, REPO)
    assert e.value.code == "authorization_location"


def _complete_record():
    rec = AUTH.expected_record_template()[AUTH.AUTH_KEY]
    rec.update(authorized=True, cluster_list_sha256="a" * 64, planned_interval_table_sha256="b" * 64,
               configuration_sha256="c" * 64, acquisition_code_sha256="d" * 64, acquisition_test_sha256="e" * 64,
               third_party_versions={k: "1" for k in AUTH.VERSION_KEYS},
               documentation_snapshots=[dict(d) for d in C.BOUND_DOCUMENTATION_EVIDENCE],
               stage_a_manifest_sha256="f" * 64, approved_by="owner", approval_date="2026-11-01", expires_on="2026-11-10", statement="synthetic test")
    return rec


def test_record_field_checks_fail_closed():
    today = dt.date(2026, 11, 2)
    AUTH.check_record_fields(_complete_record(), today)                       # a structurally valid record
    cases = [
        ({"authorized": False}, "authorization_not_granted"),
        ({"authorized": "true"}, "authorization_not_granted"),
        ({"acquisition_id": "other"}, "acquisition_id_mismatch"),
        ({"feed": "iex"}, "feed_mismatch"),
        ({"symbols": ["SPY", "QQQ"]}, "symbol_scope"),
        ({"limits": dict(C.LIMITS, global_attempt_budget=1501)}, "limits_mismatch"),
        ({"output_paths": {"raw_dir": "data/raw/x"}}, "output_paths_mismatch"),
        ({"methodology": {"commit": "0" * 40}}, "methodology_mismatch"),
        ({"calendar_sha256": "f" * 64}, "calendar_identity_mismatch"),
        ({"acquisition_code_sha256": None}, "authorization_schema"),
        ({"documentation_snapshots": []}, "documentation_evidence"),
        ({"documentation_snapshots": [dict(d) for d in C.DOCUMENTATION_EVIDENCE]}, "documentation_evidence"),
        ({"documentation_snapshots": [dict(d) for d in C.MILESTONE2_DOCUMENTATION_EVIDENCE]}, "documentation_evidence"),
        ({"acquisition_id": "alpaca-sip-m4v2-acq-v1"}, "acquisition_id_mismatch"),
        ({"output_paths": {"raw_dir": "data/raw/alpaca-sip-m4v2-acq-v1",
                           "interim_dir": "data/interim/alpaca-sip-m4v2-acq-v1",
                           "descriptor": "metadata/datasets/alpaca-sip-m4v2-acq-v1.json"}}, "output_paths_mismatch"),
        ({"stage_a_manifest_sha256": "F" * 64}, "authorization_schema"),
        ({"expires_on": "2026-11-30"}, "authorization_schema"),
        ({"expires_on": "2026-11-01"}, "authorization_expired"),
    ]
    for change, code in cases:
        rec = dict(_complete_record(), **change)
        with pytest.raises(AcquisitionRefused) as e:
            AUTH.check_record_fields(rec, today)
        assert e.value.code == code, change


def test_parse_record_requires_exact_fields():
    import yaml
    good = {AUTH.AUTH_KEY: _complete_record()}
    assert AUTH.parse_record(yaml.safe_dump(good).encode())["authorized"] is True
    bad = {AUTH.AUTH_KEY: dict(_complete_record(), extra=1)}
    with pytest.raises(AcquisitionRefused):
        AUTH.parse_record(yaml.safe_dump(bad).encode())
    with pytest.raises(AcquisitionRefused):
        AUTH.parse_record(b"m4_trade_pilot_authorization: {authorized: true}")


def test_synthetic_runner_refuses_repository_output_and_real_transport(universe, monkeypatch):
    clk = FakeClock()
    with pytest.raises(AcquisitionRefused) as e:
        RUN.run_synthetic_acquisition(REPO / "data" / "raw" / "x", universe, FakeAlpaca(universe, clk),
                                      synthetic_stage_a(universe), clk.clock, clk.wall, clk.sleep)
    assert e.value.code == "synthetic_output_in_repository"
    assert not (REPO / "data" / "raw" / "x").exists()


def test_methodology_tags_bound():
    for tag in C.METHODOLOGY_TAGS:
        out = subprocess.run(["git", "rev-parse", f"{tag}^{{commit}}"], cwd=REPO, capture_output=True, text=True)
        assert out.stdout.strip() == C.METHODOLOGY_COMMIT
    AUTH.check_methodology(REPO)


def test_cli_has_no_default_action_and_real_is_refused():
    py = sys.executable
    out = subprocess.run([py, "-W", "ignore", "scripts/run_m4v2_acquisition.py"], cwd=REPO, capture_output=True,
                         text=True, env={k: v for k, v in os.environ.items() if k not in C.CREDENTIAL_ENV_VARS})
    assert out.returncode == 2
    out = subprocess.run([py, "-W", "ignore", "scripts/run_m4v2_acquisition.py", "real", "--authorization",
                          C.AUTHORIZATION_PATH], cwd=REPO, capture_output=True, text=True,
                         env={k: v for k, v in os.environ.items() if k not in C.CREDENTIAL_ENV_VARS})
    assert out.returncode == 3 and "authorization_missing" in out.stderr


def test_provenance_aggregate_algorithm():
    files = [{"path": "a", "sha256": "1"}, {"path": "b", "sha256": "2"}]
    assert aggregate_sha256(files) == hashlib.sha256(b'[["a","1"],["b","2"]]').hexdigest()


# =========================================================================================================
# R1-A. Hard 30 s deadline: supervised worker processes (synthetic targets; no network anywhere)
# =========================================================================================================
from src.research.m4v2_acquisition import inventory as INV  # noqa: E402
from src.research.m4v2_acquisition import strict_yaml as Y  # noqa: E402
from src.research.m4v2_acquisition import worker as W  # noqa: E402
from src.research.m4v2_acquisition.errors import WorkerFault  # noqa: E402

BARS_URL = "https://data.alpaca.markets/v2/stocks/bars?synthetic=1"
MAXB = C.LIMITS["max_response_bytes"]


def _sup(name, **kw):
    return W.SupervisedTransport(f"{W.TEST_TARGET_MODULE}:{name}", **kw)


def _events(d):
    p = Path(d) / "calls.log"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def _gone(pid, within=3.0):
    import time
    until = time.monotonic() + within
    while time.monotonic() < until:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.02)
    return False


def _go(t, url, headers, timeout_s, max_bytes):
    """The engine's protocol: launch and ready the worker OUTSIDE the attempt, then run the attempt."""
    t.prepare()
    return t.get(url, headers, timeout_s, max_bytes)


def _timed_get(t, d, timeout_s, expect=TransportFailure):
    import time
    t.prepare()
    t0 = time.monotonic()
    with pytest.raises(expect) as e:
        t.get(BARS_URL, {"X-Synthetic-Dir": str(d)}, timeout_s, MAXB)
    return e.value, time.monotonic() - t0


def _undetermined(t, d, timeout_s):
    """A parent deadline without complete header evidence: never a proven pre-header timeout (R2)."""
    err, elapsed = _timed_get(t, d, timeout_s, expect=WorkerFault)
    assert err.code == "header_evidence_undetermined" and err.partial is None
    assert t.last_evidence.deadline_exceeded and t.last_evidence.header_frame == "none"
    return err, elapsed


@pytest.mark.parametrize("target,marker", [("blocking_dns", "dns_blocked"), ("slow_headers", "request_received"),
                                           ("stalled_body", "headers_sent"), ("endless_small_chunks", "chunks_sent")])
def test_deadline_terminates_blocked_worker(tmp_path, target, marker):
    t = _sup(target)
    err, elapsed = _undetermined(t, tmp_path, 1.5)
    assert 1.5 <= elapsed < 1.5 + C.WORKER["term_grace_s"] + 0.5
    assert any(e["event"] == marker for e in _events(tmp_path))     # the worker really reached the blocking point
    ev = t.last_evidence
    assert ev.deadline_exceeded and ev.termination == "sigterm" and ev.returncode == -15
    assert ev.reaped_mono - ev.spawned_mono < 1.5 + C.WORKER["term_grace_s"] + 0.5


def test_full_30_second_deadline_on_blocked_resolver(tmp_path):
    """The frozen value itself: DNS that never returns is cut off at 30 s, not later."""
    t = _sup("blocking_dns")
    err, elapsed = _undetermined(t, tmp_path, float(C.LIMITS["attempt_timeout_s"]))
    assert 30.0 <= elapsed < 31.0 and t.last_evidence.termination == "sigterm"


def test_non_cooperative_worker_is_killed(tmp_path):
    t = _sup("ignore_sigterm")
    err, elapsed = _undetermined(t, tmp_path, 1.0)
    pid = _events(tmp_path)[0]["pid"]
    assert t.last_evidence.termination == "sigkill"
    assert t.last_evidence.returncode == -9 and _gone(pid, 0.5)
    assert elapsed < 1.0 + C.WORKER["term_grace_s"] + 0.5


def test_worker_termination_failure_aborts_and_blocks_further_attempts(tmp_path):
    t = _sup("ignore_sigterm", signal_group=lambda pgid, sig: None, term_grace_s=0.1, reap_timeout_s=0.3)
    try:
        with pytest.raises(WorkerFault) as e:
            _go(t, BARS_URL, {"X-Synthetic-Dir": str(tmp_path)}, 0.8, MAXB)
        assert e.value.code == "worker_termination_unconfirmed" and t.last_evidence is None
        with pytest.raises(WorkerFault) as e:                       # no new worker while it may be alive
            t.prepare()
        assert e.value.code == "worker_overlap"
        with pytest.raises(WorkerFault) as e:                       # and no attempt without a ready worker
            t.get(BARS_URL, {}, 0.8, MAXB)
        assert e.value.code == "worker_not_ready"
    finally:
        os.killpg(t._alive.pid, 9)
        t._alive.wait(5)


def test_no_background_request_leakage(tmp_path):
    t = _sup("grandchild")
    _undetermined(t, tmp_path, 1.5)
    ev = [e for e in _events(tmp_path) if e["event"] == "grandchild"][0]
    assert _gone(ev["pid"]) and _gone(ev["child_pid"])               # the whole process group is gone


def test_complete_frame_from_a_lingering_worker_is_never_accepted(tmp_path):
    _undetermined(_sup("exit_late"), tmp_path, 1.0)


@pytest.mark.parametrize("target,code", [("oversize_ipc", "ipc_result_oversize"), ("garbage_frame", "worker_protocol_error"),
                                         ("crash", "worker_crashed")])
def test_worker_ipc_faults_abort(target, code):
    t = _sup(target)
    with pytest.raises(WorkerFault) as e:
        _go(t, BARS_URL, {}, 5.0, MAXB)
    assert e.value.code == code and t._alive is None


def test_worker_failure_frames_map_to_transport_classes():
    with pytest.raises(TransportFailure) as e:
        _go(_sup("connection_reset"), BARS_URL, {}, 5.0, MAXB)
    assert (e.value.transport_class, e.value.action) == ("connection_reset", C.RETRY)
    with pytest.raises(TransportFailure) as e:
        _go(_sup("unknown_error"), BARS_URL, {}, 5.0, MAXB)
    assert (e.value.transport_class, e.value.action) == ("transport_unclassified", C.ABORT)


def test_request_frame_bound_refuses_and_terminates_the_ready_worker():
    t = _sup("echo_headers")
    t.prepare()
    pid = t._ready.proc.pid
    with pytest.raises(WorkerFault) as e:
        t.get(BARS_URL, {"X-Big": "x" * 70000}, 5.0, MAXB)
    assert e.value.code == "ipc_request_oversize" and t._alive is None and _gone(pid)


def test_worker_gets_headers_only_through_the_pipe(monkeypatch):
    for var in C.CREDENTIAL_ENV_VARS:
        monkeypatch.setenv(var, "SYNTHETIC-NOT-A-CREDENTIAL")
    r = _go(_sup("echo_headers"), BARS_URL, {"APCA-API-KEY-ID": "synthetic"}, 7.0, MAXB)
    got = json.loads(r.body)
    assert got == {"env_credentials": [], "header_names": ["APCA-API-KEY-ID"], "timeout_s": 7.0}
    assert r.headers == {"x-ratelimit-remaining": "199"}            # names lower-cased, unknown ones dropped


def test_decode_result_is_strict():
    good = W.response_frame(T.HttpResponse(200, b"{}", {"x-ratelimit-reset": "1"}))
    assert W.decode_result(good, 10).body == b"{}"
    bad = [good[:-1], good + b"x", b"XX" + good[2:], W.encode_result({"kind": "response", "status": True, "headers": {},
                                                                        "too_large": False, "body_bytes": 0}),
           W.encode_result({"kind": "response", "status": 200, "headers": {"set-cookie": "a"}, "too_large": False,
                            "body_bytes": 0}),
           W.encode_result({"kind": "response", "status": 200, "headers": {}, "too_large": False, "body_bytes": 11},
                           b"x" * 11),
           W.encode_result({"kind": "failure", "transport_class": "dns_transient", "extra": 1})]
    for frame in bad:
        with pytest.raises(WorkerFault) as e:
            W.decode_result(frame, 10)
        assert e.value.code == "worker_protocol_error"
    assert W.decode_result(W.failure_frame("made_up"), 10).transport_class == "transport_unclassified"


def test_target_allow_list_and_real_target_requires_grant():
    for bad in ("os:system", "tests._m4v2_worker_targets:_guard", "src.research.m4v2_acquisition.worker:worker_main"):
        with pytest.raises(WorkerFault):
            W.SupervisedTransport(bad)
    with pytest.raises(AcquisitionRefused) as e:
        W.SupervisedTransport(W.REAL_TARGET)
    assert e.value.code == "real_worker_without_authorization"
    with pytest.raises(AcquisitionRefused):
        W.SupervisedTransport(W.REAL_TARGET, grant=object())
    with pytest.raises(AcquisitionRefused):
        AUTH.RealExecutionGrant(object(), "0" * 64)


def test_real_target_only_contacts_the_bars_endpoint():
    with pytest.raises(TransportFailure) as e:
        W.real_http_get({"url": "https://example.invalid/v2/stocks/bars?x", "headers": {}, "timeout_s": 1.0,
                         "max_bytes": 10})
    assert e.value.transport_class == "transport_unclassified"


def _write_scenario(d, plan):
    (Path(d) / "scenario.json").write_text(json.dumps(plan))


def test_engine_with_supervised_workers_never_overlaps(tmp_path, universe, monkeypatch):
    """Sequential workers: a timed-out worker is confirmed dead before the retry's worker starts."""
    import time
    monkeypatch.setitem(C.LIMITS, "attempt_timeout_s", 2)
    ivs = list(universe.intervals[:2])
    d = tmp_path / "w"
    d.mkdir()
    _write_scenario(d, {A.request_url(A.canonical_query(ivs[0], None)): ["headers_stall:1", "ok"]})
    t = _sup("scripted")
    lay = Layout(tmp_path / "out")
    out = A.Acquisition(ivs, t, lay, {"X-Synthetic-Dir": str(d)}, time.monotonic, time.time, time.sleep).run()
    assert [r.status for r in out.results] == [C.COMPLETE, C.COMPLETE]
    rows = [dict(zip(C.ATTEMPT_LOG_HEADER, r)) for r in attempts(tmp_path / "out")]
    assert [(r["retry_reason"], r["attempt_outcome"]) for r in rows] == [
        ("attempt_timeout", "retryable_failure"), ("", "accepted"), ("", "accepted")]
    sup = supervision(tmp_path / "out")
    assert [(s["worker_mode"], s["worker_termination"], s["deadline_exceeded"]) for s in sup] == [
        ("process", "sigterm", "true"), ("process", "exited", "false"), ("process", "exited", "false")]
    hist = t.history
    assert len(hist) == 3 and all(a.reaped_mono <= b.spawned_mono for a, b in zip(hist, hist[1:]))
    starts = [e["wall"] for e in _events(d) if e["event"] == "start"]      # worker-side (wall) clock
    assert len(starts) == 3 and all(starts[i + 1] > hist[i].reaped_wall for i in range(2))
    assert int(sup[1]["mono_at_us"]) - int(sup[0]["mono_end_us"]) >= 2_000_000


def test_engine_aborts_when_worker_termination_is_unconfirmed(tmp_path, universe, monkeypatch):
    import time
    monkeypatch.setitem(C.LIMITS, "attempt_timeout_s", 1)
    t = _sup("ignore_sigterm", signal_group=lambda pgid, sig: None, term_grace_s=0.1, reap_timeout_s=0.3)
    try:
        out = A.Acquisition(list(universe.intervals[:3]), t, Layout(tmp_path), {}, time.monotonic, time.time,
                            time.sleep).run()
        assert out.abort == {"code": "worker_termination_unconfirmed", "interval_id": universe.intervals[0].interval_id}
        assert len(out.attempt_log_rows) == 1 and [r.failure_reason for r in out.results] == ["aborted"] * 3
    finally:
        os.killpg(t._alive.pid, 9)
        t._alive.wait(5)


def test_engine_passes_the_frozen_30_s_deadline(tmp_path, universe):
    res, fake, _ = run(tmp_path, universe)
    assert {c["timeout_s"] for c in fake.calls} == {30.0} and C.LIMITS["attempt_timeout_s"] == 30


# =========================================================================================================
# R1-B. Runtime and dependency identity
# =========================================================================================================
def test_supported_runtime_detection(monkeypatch):
    from src.research.m4v2_acquisition import provenance as PV
    import platform
    if ssl.OPENSSL_VERSION.startswith("OpenSSL") and platform.python_version().startswith("3.12."):
        assert PV.runtime_problems() == []
    monkeypatch.setattr(ssl, "OPENSSL_VERSION", "LibreSSL 2.8.3")
    monkeypatch.setattr(platform, "python_version_tuple", lambda: ("3", "9", "6"))
    probs = PV.runtime_problems()
    assert any("LibreSSL" in p for p in probs) and any("3.9" in p for p in probs)


def test_dependency_identity_is_the_complete_closure():
    from importlib import metadata
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name
    roots = ["requests", "urllib3", "certifi", "pyarrow", "numpy", "pandas", "pandas_market_calendars", "PyYAML"]
    seen, todo = set(), list(roots)
    while todo:
        name = canonicalize_name(todo.pop())
        if name in seen:
            continue
        seen.add(name)
        for req in metadata.requires(name) or []:
            r = Requirement(req)
            if r.marker is None or r.marker.evaluate({"extra": ""}):
                todo.append(r.name)
    assert seen == {canonicalize_name(d) for d in C.DEPENDENCY_DISTRIBUTIONS}
    from src.research.m4v2_acquisition.provenance import VERSION_KEYS, third_party_versions
    v = third_party_versions()
    assert tuple(sorted(v)) == VERSION_KEYS and "not installed" not in v.values()
    assert v["dist:requests"] == "2.32.5" and v["dist:urllib3"] == "2.6.3" and v["dist:pandas_market_calendars"] == "4.6.1"


# =========================================================================================================
# R1-C. Rate control: provider reset deadlines, skipped operations, accounting
# =========================================================================================================
def _reset_far(universe, iv0, seconds=600):
    from tests._m4v2_acquisition_fakes import WALL_START
    return {(iv0.interval_id, 1, 1): lambda call: ok(FakeAlpaca(universe, FakeClock()).page_bodies(iv0)[0],
                                                     x_ratelimit_remaining="0",
                                                     x_ratelimit_reset=str(int(WALL_START) + seconds))}


def test_reset_600s_ahead_no_http_start_before_the_deadline(tmp_path, universe, iv0):
    res, fake, clk = run(tmp_path, universe, script=_reset_far(universe, iv0))
    deadline_mono = 1000.0 + 600 + 1
    assert all(c["mono"] < 1000.05 or c["mono"] >= deadline_mono for c in fake.calls)   # never inside the window
    assert len(fake.calls) == 1
    rows, sup = attempts(tmp_path), supervision(tmp_path)
    assert len(rows) == 1 + 3 * 499 == 1498
    assert {s["dispatch"] for s in sup[1:]} == {"not_started"} and {s["skip_reason"] for s in sup[1:]} == {"provider_reset_wait"}
    assert len({s["reset_not_before_us"] for s in sup[1:]}) == 1 and sup[0]["reset_set_us"] == sup[1]["reset_not_before_us"]
    assert all(int(s["required_wait_ms"]) > 60_000 for s in sup[1:])
    m = manifest(tmp_path)
    assert m["run"]["operations"] == {"budget_reservations": 1498, "http_attempts_started": 1,
                                      "reservations_without_network_attempt": 1497,
                                      "skip_reasons": {"provider_reset_wait": 1497, "retry_backoff_wait": 0},
                                      "intervals_not_attempted": 0}
    assert m["intervals"]["failure_reasons"] == {"rate_wait_exceeded": 499} and res.verdict == C.NOT_VERIFIED
    assert all(m["verification"]["checks"][k] for k in ("rate_compliance", "supervision_consistent", "attempt_log_consistent"))


def test_non_started_reservations_carry_no_attempt_fields(tmp_path, universe, iv0):
    run(tmp_path, universe, script=_reset_far(universe, iv0))
    for r in attempts(tmp_path)[1:]:
        d = dict(zip(C.ATTEMPT_LOG_HEADER, r))
        assert (d["request_started_utc"], d["elapsed_ms"], d["http_status"], d["response_sha256"]) == ("", "", "", "")
        assert (d["retry_reason"], d["attempt_outcome"]) == ("rate_wait_exceeded", "rate_wait_exceeded")


def test_skip_keeps_the_reset_and_the_retry_waits_for_it(tmp_path, universe, iv0):
    """A backoff skip (Retry-After 100 s) while a 30 s provider reset is active: the skip does not clear it,
    and the next started attempt (the next interval) begins only after reset + 1 s."""
    from tests._m4v2_acquisition_fakes import WALL_START
    iv1 = universe.intervals[1]
    res, fake, _ = run(tmp_path, universe, script={
        (iv0.interval_id, 1, 1): status(503, retry_after="100", x_ratelimit_remaining="0",
                                        x_ratelimit_reset=str(int(WALL_START) + 30))})
    sup = supervision(tmp_path)
    assert [s["skip_reason"] for s in sup[:3]] == ["", "retry_backoff_wait", "retry_backoff_wait"]
    assert sup[1]["reset_not_before_us"] == sup[2]["reset_not_before_us"] == sup[0]["reset_set_us"] != ""
    nxt = next(c for c in fake.calls if c["interval"] == iv1)
    assert nxt["mono"] >= 1000.0 + 31 - 1e-6 and int(sup[3]["mono_at_us"]) >= int(sup[0]["reset_set_us"])
    assert rec_of(tmp_path, iv0.interval_id)["failure_reason"] == "rate_wait_exceeded"


def test_reset_deadline_only_moves_later():
    clk = FakeClock()
    lim = RateLimiter(clk.clock, clk.sleep)
    assert lim.note_response(200, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(int(clk.wall_s) + 40)},
                             clk.wall_s) is not None
    first = lim.active_reset()
    assert lim.note_response(200, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(int(clk.wall_s) + 5)},
                             clk.wall_s) is None and lim.active_reset() == first
    assert lim.note_response(429, {"x-ratelimit-reset": str(int(clk.wall_s) + 50)}, clk.wall_s) is not None
    start = lim.acquire()
    assert start >= clk.mono - 1e-9 and start >= first and lim.active_reset() is None   # expired by the start


def test_counters_reconcile_with_the_logs(tmp_path, universe, iv0):
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): status(503)})
    ops = manifest(tmp_path)["run"]["operations"]
    sup = supervision(tmp_path)
    assert ops["http_attempts_started"] == len(fake.calls) == sum(s["dispatch"] == "started" for s in sup) == 501
    assert ops["budget_reservations"] == len(attempts(tmp_path)) == 501 and res.verdict == C.VERIFIED


# =========================================================================================================
# R1-D. Stage-B verification reconstructs the evidence (tampering detected)
# =========================================================================================================
def _verified(tmp_path, universe, **kw):
    res, _, _ = run(tmp_path, universe, **kw)
    assert res.verdict == C.VERIFIED
    S.verify_snapshot(tmp_path, universe, synthetic_stage_a(universe))
    return Layout(tmp_path)


def _edit_row(path, header, pred, **changes):
    lines = path.read_bytes().split(b"\n")
    for i, ln in enumerate(lines[1:], 1):
        f = ln.decode().split(",")
        if ln and pred(dict(zip(header, f))):
            for k, v in changes.items():
                f[header.index(k)] = v
            lines[i] = ",".join(f).encode()
            path.write_bytes(b"\n".join(lines))
            return
    raise AssertionError("no row matched")


def _refused(tmp_path, universe, *names):
    with pytest.raises(SnapshotNotVerified) as e:
        S.verify_snapshot(tmp_path, universe, synthetic_stage_a(universe))
    assert e.value.code in ("reverification_failed", "manifest_mismatch")
    for n in names:
        assert n in e.value.detail, (n, e.value.detail)
    return e.value


def test_raw_and_log_token_mismatch(tmp_path, universe, iv0):
    lay = _verified(tmp_path, universe, pages={iv0.interval_id: [40, 30]})
    _edit_row(lay.attempt_log, C.ATTEMPT_LOG_HEADER, lambda r: r["interval_id"] == iv0.interval_id and r["page_index"] == "1",
              next_token_sha256="b" * 64)
    _refused(tmp_path, universe, "pagination_chains_terminated")


def test_continuation_must_carry_the_parsed_raw_token(tmp_path, universe, iv0):
    lay = _verified(tmp_path, universe, pages={iv0.interval_id: [40, 30]})
    good = A.canonical_query(iv0, f"tok-{iv0.cluster_key}-{iv0.symbol}-1")
    _edit_row(lay.attempt_log, C.ATTEMPT_LOG_HEADER, lambda r: r["request_params"] == good,
              request_params=A.canonical_query(iv0, "forged-token"))
    _refused(tmp_path, universe, "pagination_chains_terminated")


def test_forged_terminal_flag(tmp_path, universe, iv0):
    lay = _verified(tmp_path, universe, pages={iv0.interval_id: [40, 30]})
    _edit_row(lay.attempt_log, C.ATTEMPT_LOG_HEADER, lambda r: r["interval_id"] == iv0.interval_id and r["page_index"] == "1",
              next_token_present="false", next_token_sha256="")
    _refused(tmp_path, universe, "pagination_chains_terminated")


def test_incorrect_page_order(tmp_path, universe, iv0):
    lay = _verified(tmp_path, universe, pages={iv0.interval_id: [40, 30]})
    lines = lay.attempt_log.read_bytes().split(b"\n")
    lines[1], lines[2] = lines[2], lines[1]
    lay.attempt_log.write_bytes(b"\n".join(lines))
    _refused(tmp_path, universe, "attempt_log_consistent")


def test_invalid_accepted_status(tmp_path, universe, iv0):
    lay = _verified(tmp_path, universe)
    _edit_row(lay.attempt_log, C.ATTEMPT_LOG_HEADER, lambda r: r["interval_id"] == iv0.interval_id, http_status="203")
    _refused(tmp_path, universe, "attempt_log_consistent")


@pytest.mark.parametrize("field,value,check", [
    ("requested_start_utc", "2016-01-06T12:56:00Z", "attempt_log_consistent"),
    ("request_started_utc", "2027-01-15T09:00:00.000000Z", "run_record_consistent"),
    ("request_started_utc", "2016-01-06T14:10:00.000000Z", "attempt_log_consistent"),
])
def test_incorrect_request_timestamps(tmp_path, universe, iv0, field, value, check):
    lay = _verified(tmp_path, universe)
    _edit_row(lay.attempt_log, C.ATTEMPT_LOG_HEADER, lambda r: r["interval_id"] == iv0.interval_id, **{field: value})
    _refused(tmp_path, universe, check)


def test_inconsistent_attempt_duration(tmp_path, universe, iv0):
    lay = _verified(tmp_path, universe)
    _edit_row(lay.attempt_log, C.ATTEMPT_LOG_HEADER, lambda r: r["interval_id"] == iv0.interval_id, elapsed_ms="900")
    _refused(tmp_path, universe, "supervision_consistent")


def test_started_attempt_relabelled_as_not_started(tmp_path, universe, iv0):
    lay = _verified(tmp_path, universe)
    _edit_row(lay.supervision, C.SUPERVISION_HEADER, lambda r: r["interval_id"] == iv0.interval_id,
              dispatch="not_started")
    _refused(tmp_path, universe, "supervision_consistent")


def test_cleared_reset_deadline_in_the_evidence(tmp_path, universe, iv0):
    run(tmp_path, universe, script=_reset_far(universe, iv0))
    lay = Layout(tmp_path)
    m = manifest(tmp_path)
    assert m["verification"]["checks"]["rate_compliance"]
    _edit_row(lay.supervision, C.SUPERVISION_HEADER, lambda r: r["dispatch"] == "not_started", reset_not_before_us="")
    ev = V.evaluate(lay, universe, synthetic_stage_a(universe), synthetic_stage_a(universe), m["run"], "synthetic", True)
    assert not ev.checks["rate_compliance"] or not ev.checks["supervision_consistent"]


def test_retry_before_minimum_backoff_detected(tmp_path, universe, iv0):
    lay = _verified(tmp_path, universe, script={(iv0.interval_id, 1, 1): status(503)})
    sup = supervision(tmp_path)
    end0 = int(sup[0]["mono_end_us"])
    start1, end1 = end0 + 500_000, end0 + 550_000                    # 0.5 s after the failure (< 2 s)
    _edit_row(lay.supervision, C.SUPERVISION_HEADER, lambda r: r["attempt_index"] == "2" and r["interval_id"] == iv0.interval_id,
              mono_at_us=str(start1), mono_end_us=str(end1))
    _refused(tmp_path, universe, "rate_compliance")


@pytest.mark.parametrize("where", ["interim_extra", "interim_missing_projection", "raw_extra_dir", "raw_extra_file"])
def test_artifact_inventory_is_exact(tmp_path, universe, where):
    lay = _verified(tmp_path, universe)
    if where == "interim_extra":
        (lay.interim_dir / "QQQ-copy.parquet").write_bytes(lay.normalized("QQQ").read_bytes())
        _refused(tmp_path, universe, "interim_inventory")
    elif where == "interim_missing_projection":
        lay.projection.unlink()
        _refused(tmp_path, universe, "inventory_projection", "interim_inventory")
    elif where == "raw_extra_dir":
        (lay.raw_dir / "SPY" / "empty").mkdir()
        _refused(tmp_path, universe, "raw_identities")
    else:
        (lay.raw_dir / "notes.txt").write_bytes(b"x")
        _refused(tmp_path, universe, "raw_identities")


@pytest.mark.parametrize("path,old,new", [
    (("run", "operations", "http_attempts_started"), 500, 499),
    (("run", "rate_compliance", "max_starts_in_rolling_window"), 60, 59),
    (("intervals", "failed"), 0, 1),
])
def test_forged_manifest_summary_fields_refused(tmp_path, universe, path, old, new):
    lay = _verified(tmp_path, universe)
    m = manifest(tmp_path)
    node = m
    for k in path[:-1]:
        node = node[k]
    assert node[path[-1]] == old
    node[path[-1]] = new
    lay.manifest.write_bytes(json_bytes(m))
    with pytest.raises(SnapshotNotVerified) as e:
        S.verify_snapshot(tmp_path, universe, synthetic_stage_a(universe))
    assert e.value.code == "manifest_mismatch"


def test_forged_verdict_on_a_failed_snapshot(tmp_path, universe, iv0):
    run(tmp_path, universe, script={(iv0.interval_id, 1, a): status(503) for a in (1, 2, 3)})
    lay = Layout(tmp_path)
    m = manifest(tmp_path)
    m["verification"] = {"verdict": "VERIFIED", "checks": {k: True for k in V.CHECKS}, "failures": {}}
    lay.manifest.write_bytes(json_bytes(m))
    _refused(tmp_path, universe, "all_intervals_complete")


# =========================================================================================================
# R1-E. Inventory boundary: metadata-only admission behind an externally trusted fingerprint
# =========================================================================================================
def _real_stage_a(u):
    sa = synthetic_stage_a(u)
    sa["authorization"] = {"path": C.AUTHORIZATION_PATH, "sha256": "3" * 64, "commit": "4" * 40,
                           "approved_by": "synthetic owner", "approval_date": "2027-01-10", "expires_on": "2027-01-20",
                           "documentation_snapshots": [dict(d) for d in C.BOUND_DOCUMENTATION_EVIDENCE],
                           "stage_a_tag": C.STAGE_A_TAG, "stage_a_manifest_sha256": "5" * 64}
    sa["third_party_versions"] = {"dist:synthetic": "1"}
    return sa


def _real_snapshot(root, u, **fake_kw):
    """A REAL-mode snapshot built offline from synthetic pages (test fixture; the trust root is the record)."""
    clk = FakeClock()
    sa = _real_stage_a(u)
    from tests._m4v2_acquisition_fakes import ProcessEvidenceFake
    res = RUN.run_acquisition(Path(root), u, ProcessEvidenceFake(u, clk, **fake_kw), {}, sa, "real", clk.clock, clk.wall,
                              clk.sleep)
    assert res.verdict == C.VERIFIED
    return S.verify_snapshot(root, u, sa)


def _bind(verification, **override):
    import yaml
    t = INV.stage_b_record_template(verification)
    rec = t[INV.STAGE_B_KEY]
    assert rec["bound"] is False
    rec.update(bound=True, verified_by="synthetic owner", verification_date="2027-01-16", statement="test fixture")
    rec.update(override)
    return INV.parse_stage_b_record(yaml.safe_dump(t).encode())


def test_valid_metadata_only_admission_without_raw_bodies_or_prices(tmp_path, universe, monkeypatch):
    import builtins
    import io
    import shutil
    iv0 = universe.intervals[0]
    ver = _real_snapshot(tmp_path, universe, offsets={iv0.interval_id: [-35, 0, 34]})
    trusted = _bind(ver)
    lay = Layout(tmp_path)
    for s in C.SYMBOLS:                                   # remove every price-bearing artifact first
        shutil.rmtree(lay.raw_dir / s)
        lay.normalized(s).unlink()
    opened = []
    real_open = io.open

    def spy_open(file, *a, **k):
        opened.append(os.fspath(file))
        return real_open(file, *a, **k)
    monkeypatch.setattr(builtins, "open", spy_open)
    monkeypatch.setattr(io, "open", spy_open)
    adm = INV.admit_for_inventory(tmp_path, trusted, universe)
    monkeypatch.undo()
    assert adm.final_dataset_fingerprint == ver.final_dataset_fingerprint and len(adm.intervals) == 500
    assert adm.intervals[0].timestamps_ns == tuple((iv0.tau_s + 60 * k) * 10**9 for k in (-35, 0, 34))
    assert all(len(i.timestamps_ns) == 70 for i in adm.intervals[1:])
    assert opened and all(p.endswith((C.MANIFEST, C.BINDING_RECORD, C.INTERVAL_RECORD, C.INVENTORY_PROJECTION,
                                      C.DESCRIPTOR_PATH.rsplit("/", 1)[1])) for p in opened)
    assert not any(p.endswith(".parquet") or "/QQQ/" in p or "/SPY/" in p for p in opened)


def test_inventory_module_cannot_reach_price_parsing():
    from src.research.m4v2_acquisition.provenance import _imports
    todo, seen = [REPO / "src/research/m4v2_acquisition/inventory.py"], set()
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        todo.extend(_imports(REPO, p))
    names = {p.name for p in seen}
    assert not names & {"parse.py", "normalize.py", "verify.py", "acquire.py", "transport.py", "worker.py", "snapshot.py"}
    out = subprocess.run([sys.executable, "-c", "import sys; import src.research.m4v2_acquisition.inventory; "
                          "print(sorted(m for m in ('pyarrow', 'pandas', 'requests') if m in sys.modules))"],
                         cwd=REPO, capture_output=True, text=True)
    assert out.stdout.strip() == "[]"


def test_admission_requires_a_trusted_fingerprint(tmp_path, universe):
    _real_snapshot(tmp_path, universe)
    with pytest.raises(SnapshotNotVerified) as e:
        INV.admit_for_inventory(tmp_path, None, universe)
    assert e.value.code == "trusted_fingerprint_missing"
    with pytest.raises(AcquisitionRefused) as e:
        INV.load_trusted_stage_b(REPO)
    assert e.value.code == "stage_b_record_missing"
    assert not (REPO / C.STAGE_B_RECORD_PATH).exists()


def test_forged_expected_fingerprint_refused(tmp_path, universe):
    ver = _real_snapshot(tmp_path, universe)
    trusted = _bind(ver, final_dataset_fingerprint="sha256:" + "0" * 64)
    with pytest.raises(SnapshotNotVerified) as e:
        INV.admit_for_inventory(tmp_path, trusted, universe)
    assert e.value.code == "fingerprint_untrusted"


def test_internally_rehashed_snapshot_is_externally_untrusted(tmp_path, universe, iv0):
    """B is a complete, internally consistent re-hash of different content: Stage-B verification accepts its
    self-consistency, but it is not the snapshot the owner bound, so admission refuses it."""
    ver_a = _real_snapshot(tmp_path / "a", universe)
    ver_b = _real_snapshot(tmp_path / "b", universe, offsets={iv0.interval_id: [0, 1, 2]})
    assert ver_a.final_dataset_fingerprint != ver_b.final_dataset_fingerprint
    with pytest.raises(SnapshotNotVerified) as e:
        INV.admit_for_inventory(tmp_path / "b", _bind(ver_a), universe)
    assert e.value.code == "fingerprint_untrusted"
    assert INV.admit_for_inventory(tmp_path / "b", _bind(ver_b), universe).final_dataset_fingerprint == ver_b.final_dataset_fingerprint


def test_synthetic_snapshot_is_never_production_data(tmp_path, universe):
    res, _, _ = run(tmp_path, universe)
    ver = S.verify_snapshot(tmp_path, universe, synthetic_stage_a(universe))
    assert ver.mode == "synthetic"
    with pytest.raises(AcquisitionRefused) as e:
        _bind(ver)
    assert e.value.code == "stage_b_not_production"
    forged = INV.TrustedStageB(C.ACQUISITION_ID, "real", ver.final_dataset_fingerprint, ver.manifest_sha256,
                               ver.inventory_projection_sha256, ver.interval_record_sha256, ver.stage_a, "x", "2027-01-16",
                               "0" * 64)
    with pytest.raises(SnapshotNotVerified) as e:
        INV.admit_for_inventory(tmp_path, forged, universe)
    assert e.value.code == "synthetic_snapshot"


def test_wrong_universe_rejected(tmp_path, universe):
    from tests._m4v2_acquisition_fakes import synthetic_calendar
    trusted = _bind(_real_snapshot(tmp_path, universe))
    other = U.build_universe(synthetic_calendar(250, dt.date(2016, 1, 13)), is_session=lambda d: True)
    with pytest.raises(SnapshotNotVerified) as e:
        INV.admit_for_inventory(tmp_path, trusted, other)
    assert e.value.code == "universe_mismatch"


def test_admission_detects_projection_and_record_tampering(tmp_path, universe):
    ver = _real_snapshot(tmp_path, universe)
    trusted = _bind(ver)
    lay = Layout(tmp_path)
    original = lay.projection.read_bytes()
    lines = original.split(b"\n")
    lay.projection.write_bytes(b"\n".join(lines[:1] + lines[2:]))
    with pytest.raises(SnapshotNotVerified) as e:
        INV.admit_for_inventory(tmp_path, trusted, universe)
    assert e.value.code == "artifact_identity_mismatch"
    lay.projection.write_bytes(original)
    lay.binding.write_bytes(lay.binding.read_bytes() + b" ")
    with pytest.raises(SnapshotNotVerified) as e:
        INV.admit_for_inventory(tmp_path, trusted, universe)
    assert e.value.code == "binding_mismatch"


def test_stage_b_record_is_strict(tmp_path, universe):
    import yaml
    ver = _real_snapshot(tmp_path, universe)
    t = INV.stage_b_record_template(ver)
    with pytest.raises(AcquisitionRefused) as e:                     # the template itself is not a binding
        INV.parse_stage_b_record(yaml.safe_dump(t).encode())
    assert e.value.code == "stage_b_record_schema"
    t[INV.STAGE_B_KEY].update(bound=True, verified_by="o", verification_date="2027-01-16", statement="s")
    good = yaml.safe_dump(t).encode()
    INV.parse_stage_b_record(good)
    for bad, code in [(good.replace(b"bound: true", b"bound: yes"), "stage_b_record_schema"),
                      (good + b"extra_root: 1\n", "stage_b_record_schema"),
                      (good.replace(b"bound: true", b"bound: false"), "stage_b_not_bound"),
                      (good.replace(b"  bound: true\n", b"  bound: true\n  bound: true\n"), "stage_b_record_malformed")]:
        with pytest.raises(AcquisitionRefused) as e:
            INV.parse_stage_b_record(bad)
        assert e.value.code == code, bad[:40]


# =========================================================================================================
# R1-F. Authorization parsing is exact and fails closed
# =========================================================================================================
def _record_yaml(**changes):
    import yaml
    rec = _complete_record()
    rec.update(changes)
    return yaml.safe_dump({AUTH.AUTH_KEY: rec}).encode()


def test_strict_yaml_rejections():
    for data in (b"a: 1\na: 2\n", b"a:\n  b: 1\n  b: 2\n", b"a: &x 1\nb: *x\n", b"a: !!bool yes\n", b"<<: {a: 1}\n",
                 b"a: 1\n---\nb: 2\n", b"\xff", b"[1: 2]: 3\n", b"true: 1\n"):
        with pytest.raises(Y.YamlRejected):
            Y.load(data)
    assert Y.load(b"a: yes\nb: True\nc: 1.0\nd: 0x10\ne: 2026-11-01\nf: ~\ng: true\nh: null\ni: 7\n") == {
        "a": "yes", "b": "True", "c": "1.0", "d": "0x10", "e": "2026-11-01", "f": "~", "g": True, "h": None, "i": 7}


def test_authorization_duplicate_keys_refused():
    good = _record_yaml()
    AUTH.parse_record(good)
    dup_root = good + AUTH.AUTH_KEY.encode() + b": {}\n"
    dup_nested = good.replace(b"  authorized: true\n", b"  authorized: true\n  authorized: true\n")
    for data in (dup_root, dup_nested):
        with pytest.raises(AcquisitionRefused) as e:
            AUTH.parse_record(data)
        assert e.value.code == "authorization_malformed"


def test_authorization_extra_root_or_nested_fields_refused():
    good = _record_yaml()
    cases = [good + b"another_root_key: 1\n",
             _record_yaml(methodology=dict(AUTH.expected_methodology(), extra="x")),
             _record_yaml(limits=dict(C.LIMITS, extra_limit=1)),
             _record_yaml(documentation_snapshots=[dict(d, note="x") for d in C.BOUND_DOCUMENTATION_EVIDENCE])]
    for data in cases:
        with pytest.raises(AcquisitionRefused) as e:
            AUTH.parse_record(data)
        assert e.value.code == "authorization_schema"


@pytest.mark.parametrize("changes", [
    {"authorized": "yes"}, {"authorized": "true"}, {"authorized": 1}, {"authorized": None},
    {"limits": dict(C.LIMITS, attempt_timeout_s="30")}, {"limits": dict(C.LIMITS, attempt_timeout_s=True)},
    {"symbols": "QQQ,SPY"}, {"approval_date": "2026/11/01"}, {"expires_on": 20261110},
    {"third_party_versions": {"python": "3.12.15"}}, {"documentation_snapshots": "none"},
    {"acquisition_code_sha256": "D" * 64}, {"configuration_sha256": None}, {"approved_by": ""},
])
def test_authorization_wrong_types_and_missing_identities_refused(changes):
    with pytest.raises(AcquisitionRefused) as e:
        AUTH.parse_record(_record_yaml(**changes))
    assert e.value.code == "authorization_schema"


def test_authorization_literal_true_variants():
    good = _record_yaml()
    for spelling in (b"yes", b"True", b"TRUE", b"on", b"'true'", b"1"):
        with pytest.raises(AcquisitionRefused):
            AUTH.parse_record(good.replace(b"  authorized: true\n", b"  authorized: " + spelling + b"\n"))


def test_missing_identity_field_refused():
    import yaml
    rec = _complete_record()
    del rec["acquisition_test_sha256"]
    with pytest.raises(AcquisitionRefused) as e:
        AUTH.parse_record(yaml.safe_dump({AUTH.AUTH_KEY: rec}).encode())
    assert e.value.code == "authorization_schema"


def _forbid_everything_real(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("credentials, worker, transport, DNS or socket touched before authorization")
    monkeypatch.setattr(Credentials, "from_environment", classmethod(lambda cls, env: boom()))
    monkeypatch.setattr(W.SupervisedTransport, "__init__", boom)
    monkeypatch.setattr(T.RequestsTransport, "__init__", boom)


@pytest.mark.parametrize("data,code", [
    (b"m4v2_acquisition_authorization:\n  authorized: true\n  authorized: true\n", "authorization_malformed"),
    (b"other_root: 1\n", "authorization_schema"),
    (b"- not a mapping\n", "authorization_schema"),
])
def test_malformed_record_refused_before_credentials_or_network(tmp_path, monkeypatch, data, code):
    _forbid_everything_real(monkeypatch)
    monkeypatch.setattr(AUTH, "_committed", lambda repo, rel: None)          # tmp repo: skip the git check only
    rec = tmp_path / C.AUTHORIZATION_PATH
    rec.parent.mkdir(parents=True)
    rec.write_bytes(data)
    with pytest.raises(AcquisitionRefused) as e:
        RUN.run_real_acquisition(rec, tmp_path)
    assert e.value.code == code
    assert not (tmp_path / "data").exists() and not (tmp_path / "metadata").exists()


def _gate_fixture(tmp_path, monkeypatch, universe):
    """A tmp 'repository' in which every gate check passes except what the test changes (git checks are
    stubbed; nothing is committed anywhere)."""
    import yaml
    from src.research.m4v2_acquisition import provenance as PV
    ident = universe.identities()
    versions = PV.third_party_versions()
    rec = _complete_record()
    rec.update(cluster_list_sha256=ident["cluster_list_sha256"], planned_interval_table_sha256=ident["planned_interval_table_sha256"],
               configuration_sha256=sha256_bytes(json_bytes(C.configuration())), third_party_versions=versions,
               approval_date=AUTH._today().isoformat(), expires_on=AUTH._today().isoformat())
    (tmp_path / "config").mkdir()
    (tmp_path / C.AUTHORIZATION_PATH).write_bytes(yaml.safe_dump({AUTH.AUTH_KEY: rec}).encode())
    (tmp_path / C.CONFIGURATION_PATH).write_bytes(json_bytes(C.configuration()))
    monkeypatch.setattr(AUTH, "_committed", lambda repo, rel: None)
    monkeypatch.setattr(AUTH, "check_methodology", lambda repo: None)
    monkeypatch.setattr(AUTH, "check_recovery_amendment", lambda repo: None)
    monkeypatch.setattr(AUTH, "_git", lambda repo, *a: subprocess.CompletedProcess(            # a resolvable HEAD
        a, 0, "7" * 40 + "\n" if a[:1] == ("rev-parse",) else "", ""))
    class _Universe:                                       # the synthetic intervals, bound to the frozen calendar id
        intervals = universe.intervals

        def identities(self):
            return dict(ident, calendar_sha256=C.CALENDAR_SHA256)
    monkeypatch.setattr(AUTH, "frozen_universe", lambda repo: _Universe())
    monkeypatch.setattr(AUTH, "check_spec_files", lambda repo, u: None)
    monkeypatch.setattr(AUTH, "acquisition_files", lambda repo: [])
    monkeypatch.setattr(AUTH, "check_stage_a", lambda repo, r: r["stage_a_manifest_sha256"])
    monkeypatch.setattr(AUTH, "provenance_record", lambda repo: {
        "acquisition_code": {"aggregate_sha256": rec["acquisition_code_sha256"]},
        "acquisition_tests": {"aggregate_sha256": rec["acquisition_test_sha256"]}, "third_party_versions": versions})
    return tmp_path / C.AUTHORIZATION_PATH


def test_unsupported_runtime_refused_before_credentials_or_network(tmp_path, monkeypatch, universe):
    path = _gate_fixture(tmp_path, monkeypatch, universe)
    _forbid_everything_real(monkeypatch)
    monkeypatch.setattr(AUTH, "runtime_problems", lambda: ["TLS library 'LibreSSL 2.8.3' is not OpenSSL"])
    with pytest.raises(AcquisitionRefused) as e:
        RUN.run_real_acquisition(path, tmp_path)
    assert e.value.code == "unsupported_runtime" and not (tmp_path / "data").exists()


def test_passed_gate_issues_the_grant_and_only_then_reads_credentials(tmp_path, monkeypatch, universe):
    path = _gate_fixture(tmp_path, monkeypatch, universe)
    monkeypatch.setattr(AUTH, "runtime_problems", lambda: [])
    order = []
    auth = AUTH.authorize_real(path, tmp_path)
    assert AUTH.grant_is_valid(auth["grant"]) and auth["stage_a"]["authorization"]["path"] == C.AUTHORIZATION_PATH
    t = W.SupervisedTransport(W.REAL_TARGET, grant=auth["grant"])      # constructing starts nothing
    assert t.is_real and t._alive is None and t.history == []

    def creds(cls, env):
        order.append("credentials")
        raise AcquisitionRefused("credentials_missing")
    monkeypatch.setattr(Credentials, "from_environment", classmethod(creds))
    monkeypatch.setattr(RUN, "authorize_real", lambda p, r: order.append("gate") or auth)
    monkeypatch.setattr(W.SupervisedTransport, "__init__", lambda *a, **k: order.append("transport"))
    with pytest.raises(AcquisitionRefused):
        RUN.run_real_acquisition(path, tmp_path)
    assert order == ["gate", "credentials"]                               # refused before any transport


def test_real_mode_snapshot_requires_supervised_worker_evidence(tmp_path, universe):
    clk = FakeClock()
    res = RUN.run_acquisition(tmp_path, universe, FakeAlpaca(universe, clk), {}, _real_stage_a(universe), "real",
                              clk.clock, clk.wall, clk.sleep)
    assert res.verdict == C.NOT_VERIFIED and "supervised worker" in res.failures["supervision_consistent"]


def test_interrupt_during_an_attempt_still_terminates_the_worker(tmp_path, monkeypatch):
    real_select, calls = W.select.select, []

    def interrupting(*a, **k):
        calls.append(1)
        if len(calls) > 3:
            raise KeyboardInterrupt()
        return real_select(*a, **k)
    monkeypatch.setattr(W.select, "select", interrupting)
    t = _sup("ignore_sigterm")
    t.prepare()
    with pytest.raises(KeyboardInterrupt):
        t.get(BARS_URL, {"X-Synthetic-Dir": str(tmp_path)}, 10.0, MAXB)
    monkeypatch.undo()
    assert t._alive is None and t.last_evidence.termination in ("sigterm", "sigkill")
    for e in _events(tmp_path):
        assert _gone(e["pid"])


# =========================================================================================================
# R3-1. Worker launch is outside the attempt; the 30 s deadline cannot be delayed by process creation
# =========================================================================================================
class _SpyPopen:
    """Wraps subprocess.Popen: optional launch delay; records every launched pid."""
    def __init__(self, delay_s=0.0):
        self.real, self.delay, self.pids = W.subprocess.Popen, delay_s, []

    def __call__(self, *a, **k):
        import time
        time.sleep(self.delay)
        proc = self.real(*a, **k)
        self.pids.append(proc.pid)
        return proc


def test_delayed_process_launch_cannot_delay_the_deadline(tmp_path, monkeypatch):
    """Codex reproduction: launch delay 0.30 s, deadline 0.05 s. The launch now precedes the attempt, and the
    first termination signal follows the start command by the deadline, not by the launch delay."""
    spy = _SpyPopen(0.30)
    monkeypatch.setattr(W.subprocess, "Popen", spy)
    t = _sup("blocking_dns")
    import time
    t0 = time.monotonic()
    t.prepare()
    assert time.monotonic() - t0 >= 0.30                         # the delay is spent before the attempt
    with pytest.raises(WorkerFault) as e:
        t.get(BARS_URL, {}, 0.05, MAXB)
    ev = t.last_evidence
    assert e.value.code == "header_evidence_undetermined" and ev.deadline_exceeded
    assert 0.05 <= ev.first_signal_mono - ev.go_mono < 0.15 and ev.launch_s >= 0.30
    assert ev.decided_mono - ev.go_mono < 0.15 and _gone(spy.pids[0])


def test_blocked_launch_handshake_aborts_and_leaves_no_worker(monkeypatch):
    spy = _SpyPopen()
    monkeypatch.setattr(W.subprocess, "Popen", spy)
    t = _sup("blocked_ready", launch_timeout_s=0.5)
    import time
    t0 = time.monotonic()
    with pytest.raises(WorkerFault) as e:
        t.prepare()
    assert e.value.code == "worker_launch_timeout" and 0.5 <= time.monotonic() - t0 < 1.5
    assert t._alive is None and t._ready is None and t.history == [] and _gone(spy.pids[0])


def test_forged_readiness_refused(monkeypatch):
    spy = _SpyPopen()
    monkeypatch.setattr(W.subprocess, "Popen", spy)
    t = _sup("forged_ready")
    with pytest.raises(WorkerFault) as e:
        t.prepare()
    assert e.value.code == "worker_launch_failed" and t._alive is None and _gone(spy.pids[0])


def test_delayed_readiness_is_not_part_of_the_attempt(tmp_path, universe):
    import time
    t = _sup("delayed_ready")
    lay = Layout(tmp_path)
    out = A.Acquisition([universe.intervals[0]], t, lay, {}, time.monotonic, time.time, time.sleep).run()
    sup = supervision(tmp_path)
    assert int(sup[0]["launch_ms"]) >= 1000 and int(attempts(tmp_path)[0][C.ATTEMPT_LOG_HEADER.index("elapsed_ms")]) < 500
    assert out.abort["code"] == "response_schema"             # the synthetic echo body is not a bars page


def test_get_never_launches_a_worker(monkeypatch):
    spy = _SpyPopen()
    monkeypatch.setattr(W.subprocess, "Popen", spy)
    with pytest.raises(WorkerFault) as e:
        _sup("echo_headers").get(BARS_URL, {}, 5.0, MAXB)
    assert e.value.code == "worker_not_ready" and spy.pids == []


def test_launch_failure_aborts_the_engine_before_any_attempt(tmp_path, universe):
    import time
    t = _sup("blocked_ready", launch_timeout_s=0.5)
    out = A.Acquisition(list(universe.intervals[:2]), t, Layout(tmp_path), {}, time.monotonic, time.time,
                        time.sleep).run()
    assert out.abort == {"code": "worker_launch_timeout", "interval_id": universe.intervals[0].interval_id}
    assert out.attempts_used == 0 and attempts(tmp_path) == [] and out.operations["http_attempts_started"] == 0


def test_no_network_activity_before_the_start_command(tmp_path):
    import time
    d = tmp_path
    _write_scenario(d, {})
    t = _sup("scripted")
    t.prepare()
    time.sleep(0.5)
    assert _events(d) == []                                      # ready and inert: the target has not run
    t.get(A.request_url(A.canonical_query(synthetic_universe().intervals[0], None)), {"X-Synthetic-Dir": str(d)},
          5.0, MAXB)
    assert [e["event"] for e in _events(d)] == ["start", "end"]


def test_orphaned_worker_terminates_itself_at_its_deadline(tmp_path):
    """Even if the parent vanished after the start command, the worker's kernel alarm ends it."""
    import signal as _signal
    t = _sup("blocking_dns")
    t.prepare()
    r = t._ready
    os.write(r.proc.stdin.fileno(), W.request_frame(W.encode_request(t.target, r.nonce, BARS_URL,
                                                                     {"X-Synthetic-Dir": str(tmp_path)}, 1.0, MAXB)))
    r.proc.stdin.close()                                         # no supervision from here on
    assert r.proc.wait(5) == -_signal.SIGALRM
    assert any(e["event"] == "dns_blocked" for e in _events(tmp_path))
    r.proc.stdout.close()


def test_start_command_strictly_validated():
    good = W.encode_request(W.REAL_TARGET, "a" * 32, BARS_URL, {"H": "v"}, 30.0, MAXB)
    assert W.decode_request(good, W.REAL_TARGET, "a" * 32)["timeout_s"] == 30.0
    bad = [good.replace(b'"nonce":"' + b"a" * 32, b'"nonce":"' + b"b" * 32),
           good[:-1] + b',"target":"x"}', good[:-1] + b',"extra":1}', good.replace(b"30.0", b"31.0"),
           good.replace(b"30.0", b"30"), good.replace(b"30.0", b"NaN"), good.replace(b'{"H":"v"}', b'{"H":1}'),
           good.replace(b'{"H":"v"}', b'{"H":"v","H":"w"}'), b"not json"]
    for data in bad:
        with pytest.raises(WorkerFault):
            W.decode_request(data, W.REAL_TARGET, "a" * 32)
    with pytest.raises(WorkerFault):
        W.decode_request(good, "tests._m4v2_worker_targets:crash", "a" * 32)


def test_wrong_start_command_ends_the_worker_without_activity(tmp_path):
    t = _sup("scripted")
    t.prepare()
    r = t._ready
    os.write(r.proc.stdin.fileno(), W.request_frame(W.encode_request(t.target, "f" * 32, BARS_URL,
                                                                     {"X-Synthetic-Dir": str(tmp_path)}, 5.0, MAXB)))
    r.proc.stdin.close()
    assert r.proc.wait(5) == 70 and _events(tmp_path) == []
    r.proc.stdout.close()


def test_normal_completion_separates_cleanup_from_execution():
    t = _sup("echo_headers")
    r = _go(t, BARS_URL, {}, 5.0, MAXB)
    ev = t.last_evidence
    assert r.status == 200 and ev.termination == "exited" and ev.returncode == 0 and not ev.deadline_exceeded
    assert ev.go_mono <= ev.decided_mono <= ev.reaped_mono and ev.cleanup_s == pytest.approx(ev.reaped_mono - ev.decided_mono)
    assert ev.launch_s > 0 and t._alive is None and t._ready is None


def test_timeout_cleanup_is_reported_separately_and_never_a_success(tmp_path, universe, monkeypatch):
    import time
    monkeypatch.setitem(C.LIMITS, "attempt_timeout_s", 1)
    t = _sup("ignore_sigterm")
    A.Acquisition([universe.intervals[0]], t, Layout(tmp_path), {}, time.monotonic, time.time, time.sleep).run()
    sup, row = supervision(tmp_path)[0], attempts(tmp_path)[0]
    assert row[C.ATTEMPT_LOG_HEADER.index("retry_reason")] == "header_evidence_undetermined"
    assert row[C.ATTEMPT_LOG_HEADER.index("attempt_outcome")] == "aborted"             # never a success or retry
    assert sup["worker_termination"] == "sigkill" and sup["deadline_exceeded"] == "true"
    execution = int(sup["mono_end_us"]) - int(sup["mono_at_us"])
    cleanup = int(sup["mono_released_us"]) - int(sup["mono_end_us"])
    assert 1_000_000 <= execution < 1_200_000 and cleanup >= 400_000       # SIGKILL grace is cleanup, not HTTP time


def test_close_terminates_an_unused_ready_worker(monkeypatch):
    spy = _SpyPopen()
    monkeypatch.setattr(W.subprocess, "Popen", spy)
    t = _sup("echo_headers")
    t.prepare()
    t.close()
    assert t._alive is None and t._ready is None and _gone(spy.pids[0])


# =========================================================================================================
# R3-2. Retry/reset policy recomputed from persisted response-header evidence
# =========================================================================================================
def evidence(root):
    return [dict(zip(C.RESPONSE_EVIDENCE_HEADER, r)) for r in parse_csv(Layout(Path(root)).response_evidence.read_bytes(),
                                                                         C.RESPONSE_EVIDENCE_HEADER)]


def test_retry_after_40_with_a_2s_wait_is_not_verified(tmp_path, universe, iv0, monkeypatch):
    monkeypatch.setattr(A, "retry_r_s", lambda *a, **k: 0.0)       # fault injection: the engine ignores R
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): status(503, retry_after="40")})
    m = [c["mono"] for c in fake.calls if c["interval"] == iv0]
    assert 2.0 <= m[1] - (m[0] + 0.05) < 3.0                       # it really waited only ~2 s
    assert res.verdict == C.NOT_VERIFIED and "required backoff" in res.failures["rate_compliance"]
    assert evidence(tmp_path)[0]["retry_after"] == "40"


def test_retry_after_40_with_a_valid_wait_is_verified(tmp_path, universe, iv0):
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): status(503, retry_after="40")})
    m = [c["mono"] for c in fake.calls if c["interval"] == iv0]
    assert m[1] - (m[0] + 0.05) >= 40.0 - 1e-6 and res.verdict == C.VERIFIED
    S.verify_snapshot(tmp_path, universe, synthetic_stage_a(universe))


def test_429_reset_600s_ahead_recomputed_from_headers(tmp_path, universe, iv0):
    from tests._m4v2_acquisition_fakes import WALL_START
    reset = int(WALL_START) + 600
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): status(429, x_ratelimit_reset=str(reset))})
    e = evidence(tmp_path)
    assert len(e) == 1 and (e[0]["http_status"], e[0]["x_ratelimit_reset"]) == ("429", str(reset))
    assert len(fake.calls) == 1 and res.verdict == C.NOT_VERIFIED
    checks = manifest(tmp_path)["verification"]["checks"]
    assert checks["rate_compliance"] and checks["response_evidence"]


def test_forged_reset_set_value_refused(tmp_path, universe, iv0):
    from tests._m4v2_acquisition_fakes import WALL_START
    lay = _verified(tmp_path, universe, script={(iv0.interval_id, 1, 1): status(
        503, x_ratelimit_remaining="0", x_ratelimit_reset=str(int(WALL_START) + 30))})
    sup = supervision(tmp_path)
    forged = str(int(sup[0]["reset_set_us"]) - 20_000_000)          # 20 s earlier than the header says
    _edit_row(lay.supervision, C.SUPERVISION_HEADER, lambda r: r["reset_set_us"] != "", reset_set_us=forged)
    _refused(tmp_path, universe, "rate_compliance")


def test_missing_header_evidence_refused(tmp_path, universe, iv0):
    lay = _verified(tmp_path, universe, script={(iv0.interval_id, 1, 1): status(503, retry_after="3")})
    lines = lay.response_evidence.read_bytes().split(b"\n")
    lay.response_evidence.write_bytes(b"\n".join(lines[:1] + lines[2:]))
    _refused(tmp_path, universe, "response_evidence")


def test_tampered_header_evidence_refused(tmp_path, universe, iv0):
    lay = _verified(tmp_path, universe, script={(iv0.interval_id, 1, 1): status(503, retry_after="40")})
    original = lay.response_evidence.read_bytes()
    _edit_row(lay.response_evidence, C.RESPONSE_EVIDENCE_HEADER, lambda r: r["retry_after"] == "40", retry_after="4")
    _refused(tmp_path, universe, "response_evidence")              # the row digest no longer matches
    lay.response_evidence.write_bytes(original)
    rows = evidence(tmp_path)
    row = rows[0]
    row["retry_after"] = "4"
    fields = [row[k] for k in C.RESPONSE_EVIDENCE_HEADER[:-1]]
    row["evidence_sha256"] = sha256_bytes(",".join(fields).encode() + b"\n")
    lines = original.split(b"\n")
    lines[1] = ",".join(row[k] for k in C.RESPONSE_EVIDENCE_HEADER).encode()
    lay.response_evidence.write_bytes(b"\n".join(lines))            # internally re-hashed row
    with pytest.raises(SnapshotNotVerified) as e:
        S.verify_snapshot(tmp_path, universe, synthetic_stage_a(universe))
    assert e.value.code == "manifest_mismatch"                       # the file digest is bound in the manifest


def test_reset_stays_active_across_skips_and_is_verified_from_headers(tmp_path, universe, iv0):
    from tests._m4v2_acquisition_fakes import WALL_START
    run(tmp_path, universe, script={(iv0.interval_id, 1, 1): status(
        503, retry_after="100", x_ratelimit_remaining="0", x_ratelimit_reset=str(int(WALL_START) + 30))})
    checks = manifest(tmp_path)["verification"]["checks"]
    assert checks["rate_compliance"] and checks["response_evidence"] and checks["supervision_consistent"]
    sup = supervision(tmp_path)
    assert [s["skip_reason"] for s in sup[1:3]] == ["retry_backoff_wait"] * 2 and sup[3]["dispatch"] == "started"
    assert int(sup[3]["mono_at_us"]) >= int(sup[0]["reset_set_us"])


def test_credential_like_response_headers_never_persisted(tmp_path, universe, iv0):
    body0 = FakeAlpaca(universe, FakeClock()).page_bodies(iv0)[0]
    res, _, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): ok(
        body0, set_cookie="SECRET-COOKIE-1", authorization="SECRET-AUTH-2", apca_api_secret_key="SECRET-KEY-3",
        x_ratelimit_reset="SECRET-RESET-4", retry_after="SECRET-RETRY-5")})
    assert res.verdict == C.VERIFIED
    e = evidence(tmp_path)[0]
    assert (e["x_ratelimit_reset"], e["retry_after"], e["x_ratelimit_remaining"]) == ("invalid", "invalid", "")
    for rel, data in _files(tmp_path).items():
        assert b"SECRET" not in data, rel


def test_header_evidence_canonicalization():
    from src.research.m4v2_acquisition.ratelimit import header_evidence
    assert header_evidence({"Retry-After": " 040 ", "X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "Wed, 21 Oct",
                            "Cookie": "x"}) == ("40", "", "0", "invalid")


# =========================================================================================================
# R3-3. Strict worker IPC decoding (duplicate keys, unknown fields, types, non-finite numbers)
# =========================================================================================================
def _frame(meta: bytes, body: bytes = b"") -> bytes:
    return W.MAGIC + b"%010d\n" % len(meta) + meta + body


@pytest.mark.parametrize("meta", [
    b'{"body_bytes":0,"headers":{},"kind":"response","status":503,"status":200,"too_large":false}',
    b'{"body_bytes":0,"headers":{"retry-after":"1","retry-after":"40"},"kind":"response","status":503,"too_large":false}',
    b'{"body_bytes":0,"body_bytes":0,"headers":{},"kind":"response","status":200,"too_large":false}',
    b'{"kind":"failure","kind":"response","transport_class":"connection_reset"}',
    b'{"kind":"failure","transport_class":"connection_reset","transport_class":"dns_permanent"}',
    b'{"body_bytes":0,"headers":{},"kind":"response","status":200,"too_large":false,"next_page_token":"t"}',
    b'{"body_bytes":0,"headers":{},"kind":"response","status":200.0,"too_large":false}',
    b'{"body_bytes":1e999,"headers":{},"kind":"response","status":200,"too_large":false}',
    b'{"body_bytes":NaN,"headers":{},"kind":"response","status":200,"too_large":false}',
    b'{"body_bytes":0,"headers":{},"kind":"response","status":200,"too_large":0}',
    b'{"body_bytes":0,"headers":[],"kind":"response","status":200,"too_large":false}',
    b'{"body_bytes":0,"headers":{},"kind":"response","status":200,"too_large":false',
    b'[]',
])
def test_strict_ipc_rejects(meta):
    with pytest.raises(WorkerFault) as e:
        W.decode_result(_frame(meta), MAXB)
    assert e.value.code == "worker_protocol_error"


def test_strict_ipc_accepts_the_exact_schema():
    r = W.decode_result(_frame(b'{"body_bytes":2,"headers":{"retry-after":"40"},"kind":"response","status":503,'
                               b'"too_large":false}', b"{}"), MAXB)
    assert (r.status, r.body, dict(r.headers)) == (503, b"{}", {"retry-after": "40"})
    f = W.decode_result(_frame(b'{"kind":"failure","phase":"before_headers","transport_class":"connection_reset"}'),
                        MAXB)
    assert f.transport_class == "connection_reset"
    for meta, accepted in ((b'{"kind":"failure","transport_class":"connection_reset"}', False),
                           (b'{"kind":"failure","phase":"after_headers","transport_class":"attempt_timeout"}', False),
                           (b'{"kind":"failure","phase":"before_headers","transport_class":"attempt_timeout"}', True),
                           (b'{"kind":"failure","phase":"sometime","transport_class":"attempt_timeout"}', False)):
        with pytest.raises(WorkerFault):                             # the phase must match the header state
            W.decode_result(_frame(meta), MAXB, header_accepted=accepted)


def test_duplicate_status_from_a_worker_aborts_the_acquisition(tmp_path, universe):
    import time
    out = A.Acquisition(list(universe.intervals[:2]), _sup("duplicate_status_frame"), Layout(tmp_path), {},
                        time.monotonic, time.time, time.sleep).run()
    assert out.abort == {"code": "worker_protocol_error", "interval_id": universe.intervals[0].interval_id}
    row = dict(zip(C.ATTEMPT_LOG_HEADER, attempts(tmp_path)[0]))
    assert (row["retry_reason"], row["attempt_outcome"], row["http_status"]) == ("worker_protocol_error", "aborted", "")


def test_strict_json_loads():
    from src.research.m4v2_acquisition.serialize import StrictJsonError, strict_json_loads
    assert strict_json_loads(b'{"a":{"b":[1,2.5]}}') == {"a": {"b": [1, 2.5]}}
    for bad in (b'{"a":1,"a":1}', b'{"a":{"b":1,"b":2}}', b'[{"x":1,"x":2}]', b'{"a":NaN}', b'{"a":-Infinity}',
                b'{"a":1e400}'):
        with pytest.raises(StrictJsonError):
            strict_json_loads(bad)


# =========================================================================================================
# R4. One-shot readiness channel: exact message, then EOF; anything else is rejected before any start
# =========================================================================================================
def _readiness_case(monkeypatch, target, **kw):
    """Launch `target` with a fixed nonce; return (transport, outcome, events, worker pid, start commands sent)."""
    import uuid
    from tests._m4v2_worker_targets import events_path
    nonce = uuid.uuid4().hex
    monkeypatch.setattr(W.secrets, "token_hex", lambda n: nonce)
    spy = _SpyPopen()
    monkeypatch.setattr(W.subprocess, "Popen", spy)
    sent = []
    real_encode = W.encode_request
    monkeypatch.setattr(W, "encode_request", lambda *a, **k: sent.append(1) or real_encode(*a, **k))
    t = _sup(target, **kw)
    try:
        t.prepare()
        outcome = "accepted"
    except WorkerFault as e:
        outcome = e.code
    path = events_path(nonce)

    def events():
        return path.read_text().splitlines() if path.exists() else []
    return t, outcome, events, spy.pids[0], sent, path


def _group_gone(pgid, within=3.0):
    import time
    until = time.monotonic() + within
    while time.monotonic() < until:
        try:
            os.killpg(pgid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.02)
    return False


def test_codex_counterexample_valid_prefix_plus_extra_byte(monkeypatch):
    """ready_line(nonce) + b"X": prepare_accepted False, synthetic_target_events [], worker_reaped True."""
    import time
    t, outcome, events, pid, sent, path = _readiness_case(monkeypatch, "ready_extra_same_write")
    try:
        prepare_accepted = outcome == "accepted"
        time.sleep(0.3)                                          # give a (wrongly) started target time to run
        assert prepare_accepted is False and outcome == "worker_launch_failed"
        assert events() == [] and sent == []                    # no start command, no target execution
        assert t._alive is None and t._ready is None and _gone(pid) and _group_gone(pid)   # worker reaped
    finally:
        path.unlink(missing_ok=True)


@pytest.mark.parametrize("target,code", [
    ("ready_extra_separate_write", "worker_launch_failed"),
    ("ready_extra_delayed", "worker_launch_failed"),
    ("ready_truncated", "worker_launch_failed"),
    ("ready_wrong_nonce", "worker_launch_failed"),
    ("ready_empty", "worker_launch_failed"),
    ("ready_prefix_without_eof", "worker_launch_timeout"),
    ("ready_descendant_holds_channel", "worker_launch_timeout"),
    ("blocked_ready", "worker_launch_timeout"),
])
def test_invalid_readiness_rejected_without_start_or_leftovers(monkeypatch, target, code):
    import time
    t, outcome, events, pid, sent, path = _readiness_case(monkeypatch, target, launch_timeout_s=0.8)
    try:
        assert outcome == code and sent == [] and t._alive is None and t._ready is None
        time.sleep(0.2)
        assert not [e for e in events() if e == "target_started"]
        assert _gone(pid) and _group_gone(pid)                   # worker and any descendant are gone
        for e in events():
            if e.startswith("descendant "):
                assert _gone(int(e.split()[1]))
    finally:
        path.unlink(missing_ok=True)


@pytest.mark.parametrize("target", ["ready_exact", "ready_exact_in_pieces"])
def test_valid_readiness_followed_by_eof_is_accepted(monkeypatch, target):
    t, outcome, events, pid, sent, path = _readiness_case(monkeypatch, target)
    try:
        assert outcome == "accepted" and t._ready is not None and events() == []    # inert until started
        r = t.get(BARS_URL, {}, 5.0, MAXB)
        assert r.status == 200 and events() == ["target_started"] and len(sent) == 1
        assert t._alive is None and _gone(pid)
    finally:
        path.unlink(missing_ok=True)


def test_readiness_channel_is_separate_from_the_result_channel(monkeypatch):
    """Stdout bytes are never read as readiness; the default (real-path) readiness is the dedicated pipe."""
    t = _sup("echo_headers")
    t.prepare()
    assert t._ready is not None
    r = t.get(BARS_URL, {}, 5.0, MAXB)
    assert r.status == 200
    src = (REPO / "src/research/m4v2_acquisition/worker.py").read_text()
    assert "pass_fds=(ready_w,)" in src and "sys.stdout.fileno(), ready_line" not in src



# =========================================================================================================
# D12-C. Stage-A freeze: manifest identity, P4.4 R for timed-out responses, documentation binding
# =========================================================================================================
from src.research.m4v2_acquisition import stage_a as SA  # noqa: E402
from src.research.m4v2_acquisition.provenance import runtime_problems  # noqa: E402

SUPPORTED_RUNTIME = runtime_problems() == []


def _tag_exists(tag):
    return subprocess.run(["git", "cat-file", "-t", f"refs/tags/{tag}"], cwd=REPO, capture_output=True,
                          text=True).stdout.strip() == "tag"


def test_stage_a_manifest_is_deterministic_and_regenerates():
    a, b = SA.stage_a_manifest_bytes(REPO), SA.stage_a_manifest_bytes(REPO)
    assert a == b and json_bytes(json.loads(a)) == a
    committed = REPO / C.STAGE_A_MANIFEST
    assert committed.is_file()
    stored, fresh = json.loads(committed.read_bytes()), json.loads(a)
    if SUPPORTED_RUNTIME:
        assert committed.read_bytes() == a                      # byte-identical regeneration
    else:                                                       # another interpreter: only the runtime differs
        assert {k: v for k, v in stored.items() if k != "runtime"} == {k: v for k, v in fresh.items() if k != "runtime"}


def test_stage_a_manifest_content_and_non_circularity():
    m = json.loads((REPO / C.STAGE_A_MANIFEST).read_bytes())
    assert m["acquisition_id"] == "alpaca-sip-m4v2-acq-v2" and m["stage_a_tag"] == C.STAGE_A_TAG
    assert m["stage_a_manifest_version"] == 3 and m["stage_a_version"] == 3 and m["supersedes"] == C.STAGE_A_SUPERSEDES
    am = m["recovery_amendment"]
    assert {k: am[k] for k in C.RECOVERY_AMENDMENT} == C.RECOVERY_AMENDMENT and am["tag_commit"] == am["commit"]
    assert len(am["tag_object"]) == 40 and am["tag_object"] != am["commit"]           # an annotated tag object
    assert m["universe"]["cluster_list"]["rows"] == 250 and m["universe"]["planned_intervals"]["rows"] == 500
    assert m["universe"]["calendar"]["sha256"] == C.CALENDAR_SHA256
    assert m["stage_b"]["final_dataset_fingerprint"] is None
    assert m["methodology"]["documents"] == C.METHODOLOGY_DOCUMENTS
    assert all(v["commit"] == C.METHODOLOGY_COMMIT for v in m["methodology"]["tags"].values())
    assert m["documentation"]["milestone_2"] == [dict(d) for d in C.MILESTONE2_DOCUMENTATION_EVIDENCE]
    assert m["documentation"]["stage_a_v3"] == [dict(d) for d in C.BOUND_DOCUMENTATION_EVIDENCE]
    assert set(m["runtime"]["distributions"]) == set(C.DEPENDENCY_DISTRIBUTIONS)
    assert m["runtime"]["supported"]["python_major_minor"] == "3.12" and m["runtime"]["openssl"].startswith("OpenSSL ")
    digest = sha256_bytes((REPO / C.STAGE_A_MANIFEST).read_bytes())
    for f in m["acquisition_code"]["files"] + m["acquisition_tests"]["files"]:
        assert digest not in (REPO / f["path"]).read_text()     # no file it binds contains its own digest
    for rel in (C.CONFIGURATION_PATH, C.IMPLEMENTATION_DECISIONS, C.RUNTIME_REQUIREMENTS):
        assert digest not in (REPO / rel).read_text()
    text = (REPO / C.STAGE_A_MANIFEST).read_text()
    assert "raw_bodies" not in text and "data/raw/" not in text  # no data-derived identity at Stage A


def test_check_stage_a_binds_manifest_tag_and_record(monkeypatch):
    data = (REPO / C.STAGE_A_MANIFEST).read_bytes()
    sha = sha256_bytes(data)
    if not SUPPORTED_RUNTIME:
        with pytest.raises(AcquisitionRefused) as e:
            AUTH.check_stage_a(REPO, {"stage_a_manifest_sha256": sha})
        assert e.value.code == "stage_a_mismatch"
    elif _tag_exists(C.STAGE_A_TAG):
        assert AUTH.check_stage_a(REPO, {"stage_a_manifest_sha256": sha}) == sha
        with pytest.raises(AcquisitionRefused) as e:
            AUTH.check_stage_a(REPO, {"stage_a_manifest_sha256": "0" * 64})
        assert e.value.code == "stage_a_mismatch"
    else:
        with pytest.raises(AcquisitionRefused) as e:
            AUTH.check_stage_a(REPO, {"stage_a_manifest_sha256": sha})
        assert e.value.code == "stage_a_tag_missing"
    monkeypatch.setattr(SA, "stage_a_manifest_bytes", lambda repo: data + b" ")
    with pytest.raises(AcquisitionRefused) as e:
        AUTH.check_stage_a(REPO, {"stage_a_manifest_sha256": sha})
    assert e.value.code == "stage_a_mismatch"


def test_check_stage_a_requires_the_manifest(tmp_path):
    with pytest.raises(AcquisitionRefused) as e:
        AUTH.check_stage_a(tmp_path, {"stage_a_manifest_sha256": "0" * 64})
    assert e.value.code == "stage_a_missing"


def test_cli_stage_a_check():
    out = subprocess.run([sys.executable, "-W", "ignore", "scripts/run_m4v2_acquisition.py", "stage-a", "--check"],
                         cwd=REPO, capture_output=True, text=True)
    assert out.returncode == (0 if SUPPORTED_RUNTIME else 4), out.stderr


def test_timed_out_response_takes_R_from_its_headers(tmp_path, universe, iv0):
    """P4.4: R is derived from the failed response; an attempt over 30 s that received a 503 with
    Retry-After: 40 is an attempt_timeout whose retry waits at least 40 s."""
    clk = FakeClock()

    def late_503(call):
        clk.advance(31.0)
        return status(503, retry_after="40")
    res, fake, _ = run(tmp_path, universe, clock=clk, script={(iv0.interval_id, 1, 1): late_503})
    rows = rows_of(tmp_path, iv0.interval_id)
    assert (rows[0]["retry_reason"], rows[0]["http_status"]) == ("attempt_timeout", "503")
    m = [c["mono"] for c in fake.calls if c["interval"] == iv0]
    assert m[1] - (m[0] + 31.05) >= 40.0 - 1e-6 and res.verdict == C.VERIFIED


def test_timed_out_response_retry_too_early_is_not_verified(tmp_path, universe, iv0, monkeypatch):
    clk = FakeClock()

    def late_503(call):
        clk.advance(31.0)
        return status(503, retry_after="40")
    monkeypatch.setattr(A, "retry_r_s", lambda *a, **k: 0.0)
    res, _, _ = run(tmp_path, universe, clock=clk, script={(iv0.interval_id, 1, 1): late_503})
    assert res.verdict == C.NOT_VERIFIED and "required backoff" in res.failures["rate_compliance"]


# =========================================================================================================
# D12-C-R1. Response headers received before a body failure are preserved, persisted and enforced
# =========================================================================================================
from tests._m4v2_acquisition_fakes import ProcessEvidenceFake, tfail_after_headers  # noqa: E402


def _late(cls="attempt_timeout", code=503, **h):
    return tfail_after_headers(cls, code, **(h or {"retry_after": "40"}))


def test_r1_503_retry_after_40_body_timeout_with_2s_retry_is_not_verified(tmp_path, universe, iv0, monkeypatch):
    """Scenario 1 (Codex counterexample): headers 503 + Retry-After: 40, the body times out, the engine is made
    to retry after 2 s: the verifier recomputes R = 40 from the persisted header evidence and refuses."""
    monkeypatch.setattr(A, "retry_r_s", lambda *a, **k: 0.0)         # fault injection: the engine ignores R
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): _late()})
    m = [c["mono"] for c in fake.calls if c["interval"] == iv0]
    assert 2.0 <= m[1] - (m[0] + 0.05) < 3.0
    row = rows_of(tmp_path, iv0.interval_id)[0]
    assert (row["retry_reason"], row["http_status"], row["response_sha256"]) == ("attempt_timeout", "503", "")
    e = evidence(tmp_path)[0]
    assert (e["response_completeness"], e["retry_after"], e["response_sha256"]) == ("headers_only", "40", "")
    assert res.verdict == C.NOT_VERIFIED and "required backoff" in res.failures["rate_compliance"]


def test_r1_same_response_with_compliant_wait_is_verified(tmp_path, universe, iv0):
    """Scenario 2: the engine itself now takes R = 40 from the received headers."""
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): _late()})
    m = [c["mono"] for c in fake.calls if c["interval"] == iv0]
    assert m[1] - (m[0] + 0.05) >= 40.0 - 1e-6 and res.verdict == C.VERIFIED
    S.verify_snapshot(tmp_path, universe, synthetic_stage_a(universe))
    assert [r["attempt_outcome"] for r in rows_of(tmp_path, iv0.interval_id)] == ["retryable_failure", "accepted"]


@pytest.mark.parametrize("cls", ["truncated_body", "connection_reset"])
def test_r1_other_failures_after_headers_keep_R(tmp_path, universe, iv0, cls):
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): _late(cls)})
    m = [c["mono"] for c in fake.calls if c["interval"] == iv0]
    assert m[1] - (m[0] + 0.05) >= 40.0 - 1e-6 and res.verdict == C.VERIFIED
    assert rows_of(tmp_path, iv0.interval_id)[0]["retry_reason"] == cls


def test_r1_failure_before_headers_is_distinguished(tmp_path, universe, iv0):
    """Scenario 7: no response header was received: R = 0 is correct, no evidence row exists."""
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): tfail("connection_refused")})
    m = [c["mono"] for c in fake.calls if c["interval"] == iv0]
    assert 2.0 <= m[1] - (m[0] + 0.05) < 3.0 and res.verdict == C.VERIFIED
    assert rows_of(tmp_path, iv0.interval_id)[0]["http_status"] == "" and evidence(tmp_path) == [
        e for e in evidence(tmp_path) if e["interval_id"] != iv0.interval_id or e["attempt_index"] != "1"]


def test_r1_429_reset_with_body_timeout_keeps_the_provider_deadline(tmp_path, universe, iv0):
    """Scenario 8: a 429 with Remaining 0 and Reset ~600 s ahead, then the body times out."""
    from tests._m4v2_acquisition_fakes import WALL_START
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): _late(
        "attempt_timeout", 429, x_ratelimit_remaining="0", x_ratelimit_reset=str(int(WALL_START) + 600))})
    assert len(fake.calls) == 1 and res.verdict == C.NOT_VERIFIED
    e = evidence(tmp_path)
    assert len(e) == 1 and (e[0]["http_status"], e[0]["response_completeness"]) == ("429", "headers_only")
    sup = supervision(tmp_path)
    assert sup[0]["reset_set_us"] != "" and {s["dispatch"] for s in sup[1:]} == {"not_started"}
    checks = manifest(tmp_path)["verification"]["checks"]
    assert checks["rate_compliance"] and checks["response_evidence"] and checks["attempt_log_consistent"]


def _headers_only_snapshot(tmp_path, universe, iv0):
    return _verified(tmp_path, universe, script={(iv0.interval_id, 1, 1): _late()})


def _redigest(row):
    row["evidence_sha256"] = sha256_bytes((",".join(row[k] for k in C.RESPONSE_EVIDENCE_HEADER[:-1]) + "\n").encode())
    return row


def _rewrite_evidence(lay, change):
    lines = lay.response_evidence.read_bytes().split(b"\n")
    row = dict(zip(C.RESPONSE_EVIDENCE_HEADER, lines[1].decode().split(",")))
    change(row)
    lines[1] = ",".join(_redigest(row)[k] for k in C.RESPONSE_EVIDENCE_HEADER).encode()
    lay.response_evidence.write_bytes(b"\n".join(lines))


def test_r1_tampered_header_evidence_refused(tmp_path, universe, iv0):
    """Scenario 9: header evidence tampered with after acquisition."""
    lay = _headers_only_snapshot(tmp_path, universe, iv0)
    original = lay.response_evidence.read_bytes()
    _edit_row(lay.response_evidence, C.RESPONSE_EVIDENCE_HEADER, lambda r: r["retry_after"] == "40", retry_after="1")
    _refused(tmp_path, universe, "response_evidence")                 # row digest
    lay.response_evidence.write_bytes(original)
    _rewrite_evidence(lay, lambda r: r.update(retry_after="1"))     # re-digested: R=1 would permit the 40 s wait...
    with pytest.raises(SnapshotNotVerified) as e:
        S.verify_snapshot(tmp_path, universe, synthetic_stage_a(universe))
    assert e.value.code == "manifest_mismatch"                        # ...but the file digest is bound


@pytest.mark.parametrize("change,check", [
    (lambda r: r.update(response_completeness="complete"), "response_evidence"),          # forged completion
    (lambda r: r.update(headers_received_mono_us=str(int(r["received_mono_us"]) + 5)), "response_evidence"),
    (lambda r: r.update(headers_received_mono_us=""), "response_evidence"),              # anchor removed
    (lambda r: r.update(attempt_index="2"), "response_evidence"),                         # wrong association
    (lambda r: r.update(received_wall_us=str(int(r["received_wall_us"]) + 3_600_000_000)), "response_evidence"),
    (lambda r: r.update(http_status="200"), "response_evidence"),
])
def test_r1_contradictory_or_fabricated_evidence_refused(tmp_path, universe, iv0, change, check):
    lay = _headers_only_snapshot(tmp_path, universe, iv0)
    _rewrite_evidence(lay, change)
    _refused(tmp_path, universe, check)


def test_r1_missing_header_evidence_refused(tmp_path, universe, iv0):
    lay = _headers_only_snapshot(tmp_path, universe, iv0)
    lines = lay.response_evidence.read_bytes().split(b"\n")
    lay.response_evidence.write_bytes(b"\n".join(lines[:1] + lines[2:]))
    _refused(tmp_path, universe, "response_evidence")


def test_r1_post_header_failure_relabelled_as_pre_header_refused(tmp_path, universe, iv0):
    lay = _headers_only_snapshot(tmp_path, universe, iv0)
    _edit_row(lay.attempt_log, C.ATTEMPT_LOG_HEADER, lambda r: r["http_status"] == "503", http_status="")
    _refused(tmp_path, universe, "response_evidence")


def test_r1_timeout_relabelled_as_success_refused(tmp_path, universe, iv0):
    lay = _headers_only_snapshot(tmp_path, universe, iv0)
    _edit_row(lay.attempt_log, C.ATTEMPT_LOG_HEADER, lambda r: r["http_status"] == "503",
              retry_reason="", attempt_outcome="accepted", http_status="200")
    _refused(tmp_path, universe, "attempt_log_consistent")


def test_r1_header_evidence_must_match_the_supervision_journal(tmp_path, universe, iv0):
    clk = FakeClock()
    fake = ProcessEvidenceFake(universe, clk, script={(iv0.interval_id, 1, 1): _late()})
    res = RUN.run_acquisition(tmp_path, universe, fake, {}, synthetic_stage_a(universe), "synthetic", clk.clock, clk.wall,
                              clk.sleep)
    assert res.verdict == C.VERIFIED
    sup = supervision(tmp_path)
    assert (sup[0]["header_frame"], sup[0]["ack_write"], sup[0]["worker_mode"]) == ("accepted", "complete", "process")
    _edit_row(Layout(tmp_path).supervision, C.SUPERVISION_HEADER, lambda r: r["interval_id"] == iv0.interval_id
              and r["attempt_index"] == "1", header_frame="none", ack_write="")
    _refused(tmp_path, universe, "response_evidence")


def test_r1_requests_transport_keeps_headers_on_ordinary_body_timeout():
    """Path 1 in process: requests delivers 503 + Retry-After: 40, then the body read times out."""
    resp = _FakeResp(503, [b'{"mes', socket.timeout("timed out")], {"Retry-After": "40", "Set-Cookie": "SECRET"})
    t, _ = _rt(resp)
    with pytest.raises(TransportFailure) as e:
        t.get("u", {}, 30.0, 100)
    assert e.value.transport_class == "attempt_timeout"
    assert (e.value.partial.status, dict(e.value.partial.headers)) == (503, {"retry-after": "40"}) and resp.closed


def test_r1_requests_transport_never_reads_the_body_without_acknowledgement():
    class Refused(BaseException):
        pass

    def on_headers(status, headers):
        raise Refused()
    resp = _FakeResp(503, [AssertionError("the body was read")], {"Retry-After": "40"})
    sess = _FakeSession(resp)
    t = T.RequestsTransport(session_factory=lambda: sess, clock=lambda: 0.0, on_headers=on_headers)
    with pytest.raises(Refused):
        t.get("u", {}, 30.0, 100)
    assert resp.raw.chunks and resp.closed                         # nothing consumed


@pytest.mark.parametrize("target,deadline", [("real_503_headers_then_stall", 1.5),
                                             ("real_503_headers_then_body_timeout", 5.0),
                                             ("headers_then_stall", 1.5)])
def test_r1_supervised_worker_preserves_headers(tmp_path, target, deadline):
    """Scenario 3 and path 2: real requests/urllib3 inside the worker (local socketpair) and a direct target;
    the parent hard deadline (or the transport's own body timeout) ends the attempt; the evidence survives."""
    t = _sup(target)
    err, _ = _timed_get(t, tmp_path, deadline)
    assert err.transport_class == "attempt_timeout" and err.partial is not None
    assert (err.partial.status, err.partial.headers.get("retry-after")) == (503, "40")
    assert "set-cookie" not in err.partial.headers
    assert (t.last_evidence.header_frame, t.last_evidence.ack_write) == ("accepted", "complete")
    assert t.last_evidence.headers_mono is not None
    assert t._alive is None


def test_r1_worker_crash_after_headers_keeps_evidence():
    """Scenario 4."""
    t = _sup("headers_then_crash")
    with pytest.raises(WorkerFault) as e:
        _go(t, BARS_URL, {}, 5.0, MAXB)
    assert e.value.code == "worker_crashed" and e.value.partial.status == 503
    assert e.value.partial.headers["retry-after"] == "40" and t.last_evidence.header_frame == "accepted"


@pytest.mark.parametrize("target,code", [("headers_frame_duplicate_status", "worker_protocol_error"),
                                         ("headers_frame_wrong_nonce", "worker_protocol_error"),
                                         ("headers_frame_extra_field", "worker_protocol_error"),
                                         ("headers_frame_truncated_then_stall", "header_evidence_undetermined"),
                                         ("headers_then_contradicting_result", "worker_protocol_error")])
def test_r1_malformed_or_truncated_header_evidence_fails_closed(target, code):
    """Scenario 5 (and a result that contradicts accepted header evidence)."""
    t = _sup(target)
    with pytest.raises(WorkerFault) as e:
        _go(t, BARS_URL, {}, 1.5, MAXB)
    assert e.value.code == code and t._alive is None
    if target != "headers_then_contradicting_result":
        assert e.value.partial is None


def _drive_until_headers(t, tmp_path):
    """Start the worker by hand and read its header-evidence frame without acknowledging it."""
    import time
    t.prepare()
    r = t._ready
    os.write(r.proc.stdin.fileno(), W.request_frame(W.encode_request(
        t.target, r.nonce, BARS_URL, {"X-Synthetic-Dir": str(tmp_path)}, 5.0, MAXB)))
    buf, until = b"", time.monotonic() + 5
    while W.HEADERS_MAGIC not in buf and time.monotonic() < until:
        buf += os.read(r.proc.stdout.fileno(), 65536)
    assert buf.startswith(W.HEADERS_MAGIC)
    return r


def test_r1_no_acknowledgement_no_body(tmp_path):
    """Scenario 6: the worker is terminated / abandoned before the acknowledgement: it never reads the body."""
    r = _drive_until_headers(_sup("headers_then_body"), tmp_path)
    r.proc.stdin.close()                                           # no acknowledgement ever
    assert r.proc.wait(5) == 70 and not [e for e in _events(tmp_path) if e["event"] == "body_read"]
    r.proc.stdout.close()


def test_r1_wrong_acknowledgement_no_body(tmp_path):
    r = _drive_until_headers(_sup("headers_then_body"), tmp_path)
    os.write(r.proc.stdin.fileno(), W.ack_line("e" * 32))           # wrong nonce
    r.proc.stdin.close()
    assert r.proc.wait(5) == 70 and not [e for e in _events(tmp_path) if e["event"] == "body_read"]
    r.proc.stdout.close()


def test_r1_acknowledged_headers_then_complete_body(tmp_path):
    t = _sup("headers_then_body")
    resp = _go(t, BARS_URL, {"X-Synthetic-Dir": str(tmp_path)}, 5.0, MAXB)
    assert resp.status == 503 and (t.last_evidence.header_frame, t.last_evidence.ack_write) == ("accepted", "complete")
    assert [e["event"] for e in _events(tmp_path)] == ["body_read"]


def test_r1_supervised_parent_deadline_without_header_evidence_is_undetermined(tmp_path):
    """Through a worker, a blocked resolver reaches the parent deadline: no header evidence, but that does not
    PROVE a pre-header failure (R2): header_evidence_undetermined."""
    _undetermined(_sup("blocking_dns"), tmp_path, 1.0)


def test_r1_429_reset_headers_survive_the_hard_deadline():
    import time
    t = _sup("headers_429_reset_then_stall")
    t.prepare()
    with pytest.raises(TransportFailure) as e:
        t.get(BARS_URL, {}, 1.0, MAXB)
    p = e.value.partial
    assert p.status == 429 and p.headers["x-ratelimit-remaining"] == "0"
    assert int(p.headers["x-ratelimit-reset"]) > time.time() + 500


def test_r1_engine_with_supervised_worker_waits_for_header_R(tmp_path, universe, monkeypatch):
    """End to end: worker receives 503 + Retry-After: 3, the body stalls, the 2 s deadline fires; the
    engine persists headers-only evidence (acknowledged) and waits >= 3 s before the retry."""
    import time
    monkeypatch.setitem(C.LIMITS, "attempt_timeout_s", 2)
    iv = universe.intervals[0]
    d = tmp_path / "w"
    d.mkdir()
    _write_scenario(d, {A.request_url(A.canonical_query(iv, None)): ["headers_stall:3", "ok"]})
    lay = Layout(tmp_path / "out")
    out = A.Acquisition([iv], _sup("scripted"), lay, {"X-Synthetic-Dir": str(d)}, time.monotonic, time.time,
                        time.sleep).run()
    assert out.results[0].status == C.COMPLETE
    rows, sup, ev = attempts(tmp_path / "out"), supervision(tmp_path / "out"), evidence(tmp_path / "out")
    a0 = dict(zip(C.ATTEMPT_LOG_HEADER, rows[0]))
    assert (a0["retry_reason"], a0["http_status"], a0["response_sha256"]) == ("attempt_timeout", "503", "")
    assert (ev[0]["response_completeness"], ev[0]["retry_after"]) == ("headers_only", "3")
    assert (sup[0]["header_frame"], sup[0]["ack_write"]) == ("accepted", "complete")
    assert int(ev[0]["headers_received_mono_us"]) <= int(ev[0]["received_mono_us"])
    assert int(sup[1]["mono_at_us"]) - int(sup[0]["mono_end_us"]) >= 3_000_000


@pytest.mark.parametrize("old", [C.STAGE_A_V1, C.STAGE_A_SUPERSEDES], ids=["stage_a_v1", "stage_a_v2"])
def test_earlier_stage_a_versions_are_immutable_and_superseded(old):
    assert C.STAGE_A_VERSION == 3 and C.STAGE_A_TAG != old["tag"] and C.STAGE_A_MANIFEST != old["manifest"]
    assert C.STAGE_A_SUPERSEDES["tag"] == "m4-v2-acquisition-stage-a-v2"
    assert sha256_bytes((REPO / old["manifest"]).read_bytes()) == old["manifest_sha256"]
    if _tag_exists(old["tag"]):
        out = subprocess.run(["git", "rev-parse", f"{old['tag']}^{{commit}}"], cwd=REPO, capture_output=True, text=True)
        assert out.stdout.strip() == old["commit"]
        blob = subprocess.run(["git", "show", f"{old['tag']}:{old['manifest']}"], cwd=REPO, capture_output=True).stdout
        assert sha256_bytes(blob) == old["manifest_sha256"]


# =========================================================================================================
# D12-C-R2. Ambiguous header state fails closed; abort statuses take precedence; truthful ACK provenance
# =========================================================================================================
def test_r2_headers_received_but_not_reported_is_undetermined(tmp_path):
    """Codex counterexample 1: requests received 503 + Retry-After: 40, the worker paused before writing ANY
    header-evidence byte, the parent deadline fired. Not a proven pre-header failure: abort, no R = 0 retry."""
    t = _sup("real_503_received_then_pause_before_ipc")
    _undetermined(t, tmp_path, 1.5)
    assert [e["status"] for e in _events(tmp_path) if e["event"] == "headers_received_not_reported"] == [503]
    assert t._alive is None


def test_r2_undetermined_event_aborts_the_engine(tmp_path, universe, monkeypatch):
    import time
    monkeypatch.setitem(C.LIMITS, "attempt_timeout_s", 2)
    t = _sup("real_503_received_then_pause_before_ipc")
    out = A.Acquisition(list(universe.intervals[:2]), t, Layout(tmp_path), {"X-Synthetic-Dir": str(tmp_path)},
                        time.monotonic, time.time, time.sleep).run()
    assert out.abort == {"code": "header_evidence_undetermined", "interval_id": universe.intervals[0].interval_id}
    rows = [dict(zip(C.ATTEMPT_LOG_HEADER, r)) for r in attempts(tmp_path)]
    assert [(r["retry_reason"], r["attempt_outcome"], r["http_status"]) for r in rows] == [
        ("header_evidence_undetermined", "aborted", "")]
    assert [r.failure_reason for r in out.results] == ["aborted", "aborted"]


def _overrun_without_headers(clk):
    def action(call):
        clk.advance(31.0)                      # beyond the deadline, and no header evidence
        return tfail("attempt_timeout")
    return action


def test_r2_undetermined_snapshot_is_not_verified(tmp_path, universe, iv0):
    clk = FakeClock()
    res, fake, _ = run(tmp_path, universe, clock=clk, script={(iv0.interval_id, 1, 1): _overrun_without_headers(clk)})
    assert res.verdict == C.NOT_VERIFIED and len(fake.calls) == 1
    assert manifest(tmp_path)["run"]["abort"]["code"] == "header_evidence_undetermined"
    assert manifest(tmp_path)["verification"]["checks"]["supervision_consistent"]


def test_r2_forged_continuation_after_undetermined_event_is_rejected(tmp_path, universe, iv0, monkeypatch):
    """Fault injection: an engine that (wrongly) retries after an over-deadline attempt without header
    evidence. The verifier independently rejects the continuation."""
    clk = FakeClock()
    monkeypatch.setattr(A.Acquisition, "_evidence_undetermined", lambda self, timed_out: False)
    res, fake, _ = run(tmp_path, universe, clock=clk, script={(iv0.interval_id, 1, 1): _overrun_without_headers(clk)})
    assert len(fake.calls) == 501 and res.verdict == C.NOT_VERIFIED
    assert "header_evidence_undetermined" in res.failures["supervision_consistent"]


def test_r2_genuine_reported_pre_header_timeout_is_retryable(tmp_path):
    """Scenario 2: the worker's own (shorter) timeout fires before any header and is REPORTED in a failure
    frame (phase before_headers) before the parent deadline: a validated pre-header failure, retry allowed."""
    t = _sup("real_slow_headers_reported_timeout")
    err, elapsed = _timed_get(t, tmp_path, 5.0)
    assert (err.transport_class, err.action, err.partial) == ("attempt_timeout", C.RETRY, None)
    ev = t.last_evidence
    assert not ev.deadline_exceeded and ev.header_frame == "none" and ev.termination == "exited" and elapsed < 3.0


def test_r2_reported_pre_header_failures_retry_in_the_engine(tmp_path, universe, iv0):
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): tfail("connection_timeout")})
    assert res.verdict == C.VERIFIED and [r["attempt_outcome"] for r in rows_of(tmp_path, iv0.interval_id)] == [
        "retryable_failure", "accepted"]


def test_r2_real_target_reports_before_the_parent_deadline():
    assert C.WORKER["self_deadline_margin_s"] == 1.0 and C.LIMITS["attempt_timeout_s"] == 30
    src = (REPO / "src/research/m4v2_acquisition/worker.py").read_text()
    assert 'inner = spec["timeout_s"] - float(C.WORKER["self_deadline_margin_s"])' in src


@pytest.mark.parametrize("code,cls", [(401, "attempt_timeout"), (403, "attempt_timeout"), (400, "truncated_body"),
                                      (400, "connection_reset"), (404, "attempt_timeout"), (301, "attempt_timeout")])
def test_r2_abort_status_then_body_failure_aborts(tmp_path, universe, iv0, code, cls):
    """Scenarios 3-5: a known abort status remains an abort whatever happens to the body."""
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): tfail_after_headers(cls, code)})
    assert len(fake.calls) == 1 and res.verdict == C.NOT_VERIFIED                 # no retry, no next interval
    row = rows_of(tmp_path, iv0.interval_id)[0]
    assert (row["retry_reason"], row["attempt_outcome"], row["http_status"]) == (f"http_{code}", "aborted", str(code))
    e = evidence(tmp_path)[0]
    assert (e["interval_id"], e["attempt_index"], e["http_status"], e["response_completeness"]) == (
        iv0.interval_id, "1", str(code), "headers_only")
    assert manifest(tmp_path)["run"]["abort"] == {"code": f"http_{code}", "interval_id": iv0.interval_id}


def test_r2_abort_status_takes_precedence_over_a_late_complete_response(tmp_path, universe, iv0):
    clk = FakeClock()

    def late_401(call):
        clk.advance(31.0)
        return status(401)
    res, fake, _ = run(tmp_path, universe, clock=clk, script={(iv0.interval_id, 1, 1): late_401})
    assert len(fake.calls) == 1 and rows_of(tmp_path, iv0.interval_id)[0]["retry_reason"] == "http_401"


@pytest.mark.parametrize("code", [408, 429, 500, 502, 503, 504])
def test_r2_retryable_statuses_after_headers_still_retry(tmp_path, universe, iv0, code):
    res, fake, _ = run(tmp_path, universe, script={(iv0.interval_id, 1, 1): tfail_after_headers(
        "attempt_timeout", code, retry_after="3")})
    assert res.verdict == C.VERIFIED and sum(c["interval"] == iv0 for c in fake.calls) == 2


@pytest.mark.parametrize("target,code", [("headers_401_then_stall", 401), ("headers_403_then_stall", 403)])
def test_r2_abort_status_then_parent_deadline_aborts(tmp_path, universe, monkeypatch, target, code):
    """Scenario 6: 401/403 headers acknowledged, then the parent hard deadline: abort, no retry."""
    import time
    monkeypatch.setitem(C.LIMITS, "attempt_timeout_s", 1)
    t = _sup(target)
    out = A.Acquisition(list(universe.intervals[:2]), t, Layout(tmp_path), {}, time.monotonic, time.time,
                        time.sleep).run()
    assert out.abort == {"code": f"http_{code}", "interval_id": universe.intervals[0].interval_id}
    assert len(attempts(tmp_path)) == 1 and len(t.history) == 1
    sup = supervision(tmp_path)[0]
    assert (sup["header_frame"], sup["ack_write"], sup["deadline_exceeded"]) == ("accepted", "complete", "true")


def test_r2_forged_retry_after_abort_status_is_rejected(tmp_path, universe, iv0):
    """Scenario 7: a record relabelling an abort status as a retryable timeout is refused."""
    lay = _headers_only_snapshot(tmp_path, universe, iv0)
    _edit_row(lay.attempt_log, C.ATTEMPT_LOG_HEADER, lambda r: r["http_status"] == "503", http_status="401")
    _rewrite_evidence(lay, lambda r: r.update(http_status="401"))
    _refused(tmp_path, universe, "attempt_log_consistent")


def _ack_write_fails(monkeypatch, mode="blocking"):
    real_write = W.os.write

    def write(fd, data):
        if bytes(data[:len(W.ACK_MAGIC)]) == W.ACK_MAGIC:
            if mode == "blocking":
                raise BlockingIOError()
            return 1                                                # a short write
        return real_write(fd, data)
    monkeypatch.setattr(W.os, "write", write)


@pytest.mark.parametrize("mode", ["blocking", "short"])
def test_r2_ack_write_failure_is_never_recorded_as_delivered(tmp_path, monkeypatch, mode):
    """Scenarios 8-9: header frame accepted (A) but the ACK write failed (not B): abort, evidence kept, the
    worker never processes the body, and the provenance says exactly that."""
    _ack_write_fails(monkeypatch, mode)
    t = _sup("headers_then_body")
    t.prepare()
    with pytest.raises(WorkerFault) as e:
        t.get(BARS_URL, {"X-Synthetic-Dir": str(tmp_path)}, 5.0, MAXB)
    monkeypatch.undo()
    assert e.value.code == "header_ack_incomplete" and e.value.partial.status == 503
    assert (t.last_evidence.header_frame, t.last_evidence.ack_write) == ("accepted", "incomplete")
    assert not [x for x in _events(tmp_path) if x["event"] == "body_read"] and t._alive is None


def test_r2_ack_write_failure_aborts_the_engine_with_truthful_provenance(tmp_path, universe, monkeypatch):
    import time
    _ack_write_fails(monkeypatch)
    out = A.Acquisition(list(universe.intervals[:2]), _sup("headers_then_body"), Layout(tmp_path), {},
                        time.monotonic, time.time, time.sleep).run()
    monkeypatch.undo()
    assert out.abort["code"] == "header_ack_incomplete"
    sup, row, ev = supervision(tmp_path)[0], dict(zip(C.ATTEMPT_LOG_HEADER, attempts(tmp_path)[0])), evidence(tmp_path)
    assert (sup["header_frame"], sup["ack_write"]) == ("accepted", "incomplete")
    assert (row["retry_reason"], row["attempt_outcome"], row["http_status"]) == ("header_ack_incomplete", "aborted", "503")
    assert len(ev) == 1 and ev[0]["response_completeness"] == "headers_only" and ev[0]["retry_after"] == "40"


class _AckIncompleteFake(ProcessEvidenceFake):
    """In-process stand-in for a supervised worker whose ACK write failed on one attempt."""
    def get(self, url, headers, timeout_s, max_bytes):
        from tests._m4v2_acquisition_fakes import _Evidence
        from src.research.m4v2_acquisition.transport import PartialResponse
        if not self.calls:
            self.calls.append({"interval": None, "mono": self.clock.mono})
            self.last_evidence = _Evidence(True, "incomplete")
            raise WorkerFault("header_ack_incomplete", PartialResponse(503, {"retry-after": "40"}))
        return super().get(url, headers, timeout_s, max_bytes)


def test_r2_verifier_checks_ack_provenance(tmp_path, universe):
    clk = FakeClock()
    res = RUN.run_acquisition(tmp_path, universe, _AckIncompleteFake(universe, clk), {}, synthetic_stage_a(universe),
                              "synthetic", clk.clock, clk.wall, clk.sleep)
    assert res.verdict == C.NOT_VERIFIED and manifest(tmp_path)["run"]["abort"]["code"] == "header_ack_incomplete"
    assert manifest(tmp_path)["verification"]["checks"]["supervision_consistent"]
    lay = Layout(tmp_path)                                           # forge it into a retryable timeout
    _edit_row(lay.attempt_log, C.ATTEMPT_LOG_HEADER, lambda r: r["retry_reason"] == "header_ack_incomplete",
              retry_reason="attempt_timeout", attempt_outcome="retryable_failure")
    ev = V.evaluate(lay, universe, synthetic_stage_a(universe), synthetic_stage_a(universe), manifest(tmp_path)["run"],
                    "synthetic", True)
    assert "incomplete ACK write was not aborted" in ev.failures["supervision_consistent"]


# =========================================================================================================
# D13-RECOVERY-A. Stage-A v3: the replacement acquisition alpaca-sip-m4v2-acq-v2 (recovery amendment 01)
# =========================================================================================================
V1_ID = "alpaca-sip-m4v2-acq-v1"
V1_PATHS = (f"data/raw/{V1_ID}", f"data/interim/{V1_ID}", f"metadata/datasets/{V1_ID}.json")
V1_AUTHORIZATION = "config/m4v2_acquisition_authorization_v1.yaml"
V1_AUTHORIZATION_COMMIT = "01f5dc7edcbf181c6d68555bfbaa3e5f7cd06ef2"
V2_CONFIGURATION = "config/m4v2_acquisition_v1.json"                  # the Stage-A v2 configuration, kept unchanged
V2_CONFIGURATION_SHA256 = "358627b9ca6a1eb5124a43b93ec96ba8fe1b658935e1476e7332a8f295cd61b5"


def test_v3_namespaces_and_control_records_are_new_distinct_and_absent():
    new = (C.RAW_DIR, C.INTERIM_DIR, C.DESCRIPTOR_PATH, C.AUTHORIZATION_PATH, C.STAGE_B_RECORD_PATH, C.CONFIGURATION_PATH,
           C.STAGE_A_MANIFEST)
    old = V1_PATHS + (V1_AUTHORIZATION, "config/m4v2_stage_b_verification_v1.yaml", V2_CONFIGURATION,
                      C.STAGE_A_SUPERSEDES["manifest"], C.STAGE_A_V1["manifest"])
    assert not set(new) & set(old) and all(V1_ID not in p for p in new)
    assert AUTH.OUTPUT_PATHS == {"raw_dir": C.RAW_DIR, "interim_dir": C.INTERIM_DIR, "descriptor": C.DESCRIPTOR_PATH}
    for rel in (C.RAW_DIR, C.INTERIM_DIR, C.DESCRIPTOR_PATH, C.AUTHORIZATION_PATH, C.STAGE_B_RECORD_PATH):
        assert not os.path.lexists(REPO / rel), rel                   # nothing of acq-v2 exists before its run


def test_v3_configuration_changes_identity_and_versioning_only():
    """Amendment R7: v3 differs from the Stage-A v2 configuration only in identity, versioning and binding values."""
    v2_bytes = (REPO / V2_CONFIGURATION).read_bytes()
    assert sha256_bytes(v2_bytes) == V2_CONFIGURATION_SHA256          # the v2 configuration file is untouched
    v2, v3 = json.loads(v2_bytes), C.configuration()
    assert set(v3) - set(v2) == {"recovery_amendment", "documentation_evidence_stage_a_v3"} and set(v2) <= set(v3)
    identity = {"acquisition_id", "storage", "stage_a", "provenance_values"}
    for k in set(v2) - identity:
        assert v3[k] == v2[k], k                                        # limits, request, rules, schemas, runtime...
    paths = ("raw_dir", "interim_dir", "descriptor", "acquisition_id")
    for k in ("storage", "provenance_values"):
        assert {x: y for x, y in v3[k].items() if x not in paths} == {x: y for x, y in v2[k].items() if x not in paths}
    assert v3["stage_a"]["supersedes"]["manifest_sha256"] == "4e2ac248c4aa96d942e4338f2af8c56a8425b0a00cc8370771316ddc702f75c3"
    assert v3["limits"] == v2["limits"] and v3["limits"]["global_attempt_budget"] == 1500
    assert v3["recovery_amendment"] == C.RECOVERY_AMENDMENT
    assert v3["documentation_evidence_milestone_2"] == v2["documentation_evidence_milestone_2"]


def test_v3_collection_plan_identical_to_stage_a_v2():
    m2 = json.loads((REPO / C.STAGE_A_SUPERSEDES["manifest"]).read_bytes())
    u = m2["universe"]
    for k in ("cluster_list", "planned_intervals"):
        assert sha256_bytes((REPO / u[k]["path"]).read_bytes()) == u[k]["sha256"]
    assert (u["cluster_list"]["rows"], u["planned_intervals"]["rows"]) == (250, 500)
    assert u["calendar"]["sha256"] == C.CALENDAR_SHA256 and u["symbols"] == list(C.SYMBOLS)
    assert u["offsets"] == [C.OFFSET_FIRST, C.OFFSET_LAST] == [-35, 34]
    assert (C.CLUSTER_LIST, C.PLANNED_INTERVALS) == (u["cluster_list"]["path"], u["planned_intervals"]["path"])
    if HAVE_CALENDAR:
        fu = U.frozen_universe(REPO)
        ident = fu.identities()
        assert ident["cluster_list_sha256"] == u["cluster_list"]["sha256"]
        assert ident["planned_interval_table_sha256"] == u["planned_intervals"]["sha256"]
        assert len(fu.session_clusters) == 250 and len(fu.intervals) == 500


def _v1_record_bytes():
    out = subprocess.run(["git", "show", f"{V1_AUTHORIZATION_COMMIT}:{V1_AUTHORIZATION}"], cwd=REPO, capture_output=True)
    return out.stdout if out.returncode == 0 else None


def _rewrite_record(path, **changes):
    import yaml
    rec = yaml.safe_load(path.read_bytes())
    rec[AUTH.AUTH_KEY].update(changes)
    path.write_bytes(yaml.safe_dump(rec).encode())


def test_acq_v1_authorization_cannot_authorize_acq_v2(tmp_path, monkeypatch, universe):
    data = _v1_record_bytes()
    if data is None:
        pytest.skip("the consumed acq-v1 authorization commit is not present")
    rec = AUTH.parse_record(data)                                       # well formed under the unchanged schema
    with pytest.raises(AcquisitionRefused) as e:                        # on its own approval date
        AUTH.check_record_fields(rec, dt.date.fromisoformat(rec["approval_date"]))
    assert e.value.code == "acquisition_id_mismatch"
    path = _gate_fixture(tmp_path, monkeypatch, universe)              # every other check passes ...
    monkeypatch.setattr(AUTH, "_today", lambda: dt.date.fromisoformat(rec["approval_date"]))
    monkeypatch.setattr(AUTH, "runtime_problems", lambda: [])
    _forbid_everything_real(monkeypatch)
    path.write_bytes(data)                                              # ... and the v1 record sits at the v2 path
    v3_docs = [dict(d) for d in C.BOUND_DOCUMENTATION_EVIDENCE]
    steps = [({}, "acquisition_id_mismatch"),                           # each v3 identity is bound on its own
             ({"acquisition_id": C.ACQUISITION_ID}, "output_paths_mismatch"),
             ({"output_paths": dict(AUTH.OUTPUT_PATHS)}, "documentation_evidence"),
             ({"documentation_snapshots": v3_docs}, "configuration_mismatch")]
    for change, code in steps:
        _rewrite_record(path, **change)
        with pytest.raises(AcquisitionRefused) as e:
            RUN.run_real_acquisition(path, tmp_path)
        assert e.value.code == code, change
    assert not (tmp_path / "data").exists() and not (tmp_path / "metadata").exists()
    if (REPO / V1_AUTHORIZATION).is_file():                            # at its own path: never the v3 location
        with pytest.raises(AcquisitionRefused) as e:
            RUN.run_real_acquisition(REPO / V1_AUTHORIZATION, REPO)
        assert e.value.code == "authorization_location"


def test_v3_gate_refuses_wrong_configuration_or_documentation(tmp_path, monkeypatch, universe):
    path = _gate_fixture(tmp_path, monkeypatch, universe)
    monkeypatch.setattr(AUTH, "runtime_problems", lambda: [])
    _forbid_everything_real(monkeypatch)
    AUTH.authorize_real(path, tmp_path)                                 # the fixture itself passes
    good = path.read_bytes()
    for change, code in (({"configuration_sha256": V2_CONFIGURATION_SHA256}, "configuration_mismatch"),
                         ({"documentation_snapshots": [dict(d) for d in C.MILESTONE2_DOCUMENTATION_EVIDENCE]},
                          "documentation_evidence")):
        path.write_bytes(good)
        _rewrite_record(path, **change)
        with pytest.raises(AcquisitionRefused) as e:
            AUTH.authorize_real(path, tmp_path)
        assert e.value.code == code


def test_v3_gate_refuses_a_missing_amendment_before_credentials(tmp_path, monkeypatch, universe):
    real_check = AUTH.check_recovery_amendment
    path = _gate_fixture(tmp_path, monkeypatch, universe)
    monkeypatch.setattr(AUTH, "runtime_problems", lambda: [])
    monkeypatch.setattr(AUTH, "check_recovery_amendment", real_check)  # the stubbed git reports no tag
    _forbid_everything_real(monkeypatch)
    with pytest.raises(AcquisitionRefused) as e:
        RUN.run_real_acquisition(path, tmp_path)
    assert e.value.code == "amendment_tag_missing" and not (tmp_path / "data").exists()


def _git_in(repo, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@example.invalid", GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
    return subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args], cwd=repo, env=env,
                          check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def amendment_repo(tmp_path, monkeypatch):
    """A throwaway git repository holding a synthetic amendment, an annotated tag on it and a later commit."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git_in(repo, "init", "-q", "-b", "main")
    doc = repo / C.RECOVERY_AMENDMENT["path"]
    doc.parent.mkdir(parents=True)
    doc.write_bytes(b"synthetic amendment\n")
    _git_in(repo, "add", ".")
    _git_in(repo, "commit", "-q", "-m", "amendment")
    commit = _git_in(repo, "rev-parse", "HEAD")
    _git_in(repo, "tag", "-a", C.RECOVERY_AMENDMENT["tag"], "-m", "synthetic")
    (repo / "later.txt").write_text("later\n")
    _git_in(repo, "add", ".")
    _git_in(repo, "commit", "-q", "-m", "later")
    monkeypatch.setattr(C, "RECOVERY_AMENDMENT", dict(C.RECOVERY_AMENDMENT, commit=commit,
                                                      sha256=sha256_bytes(b"synthetic amendment\n")))
    return repo


def test_recovery_amendment_binding_passes_on_exact_identity(amendment_repo):
    AUTH.check_recovery_amendment(amendment_repo)


def test_recovery_amendment_mismatches_are_refused(amendment_repo, monkeypatch):
    repo, am, tag = amendment_repo, C.RECOVERY_AMENDMENT, C.RECOVERY_AMENDMENT["tag"]
    doc = repo / am["path"]

    def refused(code):
        with pytest.raises(AcquisitionRefused) as e:
            AUTH.check_recovery_amendment(repo)
        assert e.value.code == code

    monkeypatch.setattr(C, "RECOVERY_AMENDMENT", dict(am, sha256="0" * 64))
    refused("amendment_document_mismatch")                              # wrong bound document digest
    monkeypatch.setattr(C, "RECOVERY_AMENDMENT", am)
    doc.write_bytes(b"edited amendment\n")
    refused("amendment_document_mismatch")                              # modified in the working tree
    doc.write_bytes(b"synthetic amendment\n")
    _git_in(repo, "tag", "-f", "-a", tag, "-m", "moved", "HEAD")
    refused("amendment_tag_moved")                                      # annotated tag moved to another commit
    _git_in(repo, "tag", "-d", tag)
    _git_in(repo, "tag", tag, am["commit"])
    refused("amendment_tag_missing")                                    # lightweight tag
    _git_in(repo, "tag", "-d", tag)
    refused("amendment_tag_missing")                                    # no tag
    _git_in(repo, "tag", "-a", tag, "-m", "synthetic", am["commit"])
    AUTH.check_recovery_amendment(repo)
    _git_in(repo, "checkout", "-q", "--orphan", "unrelated")
    _git_in(repo, "commit", "-q", "-m", "unrelated history")
    refused("amendment_not_ancestor")                                   # HEAD does not contain the amendment


@pytest.mark.skipif(not _tag_exists(C.RECOVERY_AMENDMENT["tag"]), reason="recovery amendment tag not present")
def test_recovery_amendment_bound_in_this_repository():
    AUTH.check_recovery_amendment(REPO)
    obj = subprocess.run(["git", "cat-file", "-p", f"refs/tags/{C.RECOVERY_AMENDMENT['tag']}"], cwd=REPO,
                         capture_output=True, text=True).stdout
    assert f"object {C.RECOVERY_AMENDMENT['commit']}" in obj and "type commit" in obj
    assert sha256_bytes((REPO / C.RECOVERY_AMENDMENT["path"]).read_bytes()) == C.RECOVERY_AMENDMENT["sha256"]
    for rel, sha in C.METHODOLOGY_DOCUMENTS.items():                   # the original methodology is untouched
        assert sha256_bytes((REPO / rel).read_bytes()) == sha
    AUTH.check_methodology(REPO)


@pytest.mark.skipif(not SUPPORTED_RUNTIME, reason="byte-identical Stage-A regeneration needs the supported runtime")
def test_check_stage_a_refuses_v2_manifest_digest_and_foreign_tag_content(monkeypatch):
    data = (REPO / C.STAGE_A_MANIFEST).read_bytes()
    v2 = (REPO / C.STAGE_A_SUPERSEDES["manifest"]).read_bytes()
    tagged = {"bytes": data}

    def fake_git(repo, *args):                                          # a v3 tag exists and is an ancestor
        out = {"cat-file": "tag\n", "rev-parse": "7" * 40 + "\n"}.get(args[0], "")
        return subprocess.CompletedProcess(args, 0, out, "")

    class _Sub:                                                         # `git show <tag>:<manifest>`
        @staticmethod
        def run(cmd, **kw):
            return subprocess.CompletedProcess(cmd, 0, tagged["bytes"], b"")
    monkeypatch.setattr(AUTH, "_git", fake_git)
    monkeypatch.setattr(AUTH, "subprocess", _Sub)
    assert AUTH.check_stage_a(REPO, {"stage_a_manifest_sha256": sha256_bytes(data)}) == sha256_bytes(data)
    with pytest.raises(AcquisitionRefused) as e:                        # a record bound to the v2 manifest
        AUTH.check_stage_a(REPO, {"stage_a_manifest_sha256": C.STAGE_A_SUPERSEDES["manifest_sha256"]})
    assert e.value.code == "stage_a_mismatch" and sha256_bytes(v2) == C.STAGE_A_SUPERSEDES["manifest_sha256"]
    tagged["bytes"] = v2                                                # the tag holds a different manifest
    with pytest.raises(AcquisitionRefused) as e:
        AUTH.check_stage_a(REPO, {"stage_a_manifest_sha256": sha256_bytes(data)})
    assert e.value.code == "stage_a_mismatch"


def test_v3_run_writes_only_its_own_namespace_and_leaves_acq_v1_untouched(tmp_path, universe):
    before = {}
    for rel in V1_PATHS[:2]:
        f = tmp_path / rel / "evidence.bin"
        f.parent.mkdir(parents=True)
        f.write_bytes(os.urandom(64))
        before[f] = f.read_bytes()
    desc = tmp_path / V1_PATHS[2]
    desc.parent.mkdir(parents=True)
    desc.write_bytes(b"{}")
    before[desc] = b"{}"
    res, _, _ = run(tmp_path, universe)
    assert res.verdict == C.VERIFIED
    assert all(p.read_bytes() == b for p, b in before.items())
    assert sorted(p.name for p in (tmp_path / "data/raw").iterdir()) == sorted([V1_ID, C.ACQUISITION_ID])
    assert sorted(p.name for p in (tmp_path / "data/interim").iterdir()) == sorted([V1_ID, C.ACQUISITION_ID])
    assert sorted(p.name for p in (tmp_path / "metadata/datasets").iterdir()) == sorted(
        [f"{V1_ID}.json", f"{C.ACQUISITION_ID}.json"])
    assert [p.name for p in (tmp_path / V1_PATHS[0]).iterdir()] == ["evidence.bin"]


def test_stage_b_verifies_only_the_new_snapshot_identity(tmp_path, universe):
    ver = _real_snapshot(tmp_path, universe)
    assert ver.acquisition_id == C.ACQUISITION_ID
    lay = Layout(tmp_path)
    m = json.loads(lay.manifest.read_bytes())
    m["acquisition_id"] = V1_ID                                         # an acq-v1 identity never verifies under v3
    lay.manifest.write_bytes(json_bytes(m))
    with pytest.raises(SnapshotNotVerified) as e:
        S.verify_snapshot(tmp_path, universe, _real_stage_a(universe))
    assert e.value.code == "manifest_schema"
    with pytest.raises(AcquisitionRefused) as e:                        # nor can a Stage-B record bind it
        _bind(ver, acquisition_id=V1_ID)
    assert e.value.code == "stage_b_identity_mismatch"


@pytest.mark.skipif(not (REPO / V1_PATHS[1] / C.MANIFEST).is_file(), reason="acq-v1 audit evidence not present locally")
def test_acq_v1_audit_manifest_can_never_verify_under_v3(tmp_path, universe):
    """The real acq-v1 manifest (metadata only; read, never modified) is refused by the v3 verifier."""
    src = REPO / V1_PATHS[1] / C.MANIFEST
    digest = sha256_bytes(src.read_bytes())
    lay = Layout(tmp_path)
    lay.interim_dir.mkdir(parents=True)
    lay.manifest.write_bytes(src.read_bytes())                         # a copy placed in a tmp v3 namespace
    with pytest.raises(SnapshotNotVerified) as e:
        S.verify_snapshot(tmp_path, universe, _real_stage_a(universe))
    assert e.value.code == "manifest_schema"
    assert json.loads(src.read_bytes())["verification"]["verdict"] == C.NOT_VERIFIED
    assert sha256_bytes(src.read_bytes()) == digest


# =========================================================================================================
# D13-RECOVERY-C. Ancestry invariant: recovery amendment -> Stage-A v3 -> authorization HEAD
# =========================================================================================================
_AMENDMENT_DOC = b"synthetic recovery amendment\n"
_SYNTHETIC_STAGE_A_MANIFEST = b'{"synthetic": "stage-a v3 manifest"}\n'


def _history_gate(tmp_path, monkeypatch, universe, shape):
    """A throwaway git repository with real commits and annotated tags in the given history shape, checked by the
    PRODUCTION gate with real git. Only identities unrelated to git history are stubbed (universe, provenance,
    runtime, methodology tags, Stage-A manifest regeneration).
      linear:   base -> A (amendment) -> S (Stage-A v3) -> H (authorization)
      later:    linear, then a further authorization-only commit
      fork:     base -> A on one branch, base -> S on another, merged, then H   (the Codex counterexample)
      reversed: base -> S -> A -> H                                             (Stage-A does not descend from A)"""
    import yaml
    from src.research.m4v2_acquisition import provenance as PV
    repo = tmp_path / "repo"
    repo.mkdir()
    _git_in(repo, "init", "-q", "-b", "main")
    (repo / "README").write_text("base\n")
    _git_in(repo, "add", ".")
    _git_in(repo, "commit", "-q", "-m", "base")
    ids = {"base": _git_in(repo, "rev-parse", "HEAD")}

    def commit(name, files, tag=None):
        for rel, data in files.items():
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (repo / rel).write_bytes(data)
        _git_in(repo, "add", ".")
        _git_in(repo, "commit", "-q", "-m", name)
        ids[name] = _git_in(repo, "rev-parse", "HEAD")
        if tag:
            _git_in(repo, "tag", "-a", tag, "-m", name)

    amend = lambda: commit("A", {C.RECOVERY_AMENDMENT["path"]: _AMENDMENT_DOC}, C.RECOVERY_AMENDMENT["tag"])
    stage = lambda: commit("S", {C.STAGE_A_MANIFEST: _SYNTHETIC_STAGE_A_MANIFEST}, C.STAGE_A_TAG)
    if shape in ("linear", "later"):
        amend()
        stage()
    elif shape == "fork":
        _git_in(repo, "checkout", "-q", "-b", "amendment-branch")
        amend()
        _git_in(repo, "checkout", "-q", "main")
        stage()
        _git_in(repo, "merge", "-q", "--no-ff", "-m", "merge", "amendment-branch")
        ids["M"] = _git_in(repo, "rev-parse", "HEAD")
    elif shape == "reversed":
        stage()
        amend()
    monkeypatch.setattr(C, "RECOVERY_AMENDMENT", dict(C.RECOVERY_AMENDMENT, commit=ids["A"],
                                                      sha256=sha256_bytes(_AMENDMENT_DOC)))
    ident = universe.identities()
    versions = PV.third_party_versions()
    rec = _complete_record()
    rec.update(cluster_list_sha256=ident["cluster_list_sha256"], planned_interval_table_sha256=ident["planned_interval_table_sha256"],
               configuration_sha256=sha256_bytes(json_bytes(C.configuration())), third_party_versions=versions,
               stage_a_manifest_sha256=sha256_bytes(_SYNTHETIC_STAGE_A_MANIFEST),
               approval_date=AUTH._today().isoformat(), expires_on=AUTH._today().isoformat())
    commit("H", {C.AUTHORIZATION_PATH: yaml.safe_dump({AUTH.AUTH_KEY: rec}).encode(),
                 C.CONFIGURATION_PATH: json_bytes(C.configuration())})
    if shape == "later":
        commit("H2", {"notes/authorization-note.txt": b"later authorization-only commit\n"})

    real_committed = AUTH._committed
    git_checked = {C.AUTHORIZATION_PATH, C.CONFIGURATION_PATH, C.RECOVERY_AMENDMENT["path"]}
    monkeypatch.setattr(AUTH, "_committed", lambda r, rel: real_committed(r, rel) if rel in git_checked else None)
    monkeypatch.setattr(AUTH, "check_methodology", lambda r: None)
    monkeypatch.setattr(SA, "stage_a_manifest_bytes", lambda r: _SYNTHETIC_STAGE_A_MANIFEST)

    class _Universe:
        intervals = universe.intervals

        def identities(self):
            return dict(ident, calendar_sha256=C.CALENDAR_SHA256)
    monkeypatch.setattr(AUTH, "frozen_universe", lambda r: _Universe())
    monkeypatch.setattr(AUTH, "check_spec_files", lambda r, u: None)
    monkeypatch.setattr(AUTH, "acquisition_files", lambda r: [])
    monkeypatch.setattr(AUTH, "provenance_record", lambda r: {
        "acquisition_code": {"aggregate_sha256": rec["acquisition_code_sha256"]},
        "acquisition_tests": {"aggregate_sha256": rec["acquisition_test_sha256"]}, "third_party_versions": versions})
    monkeypatch.setattr(AUTH, "runtime_problems", lambda: [])
    return repo, ids


def _is_ancestor(repo, a, b):
    return subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=repo, capture_output=True).returncode == 0


def _gate_refuses(repo, monkeypatch, code):
    _forbid_everything_real(monkeypatch)                                # no credentials, worker, transport, DNS
    with pytest.raises(AcquisitionRefused) as e:
        RUN.run_real_acquisition(repo / C.AUTHORIZATION_PATH, repo)
    assert e.value.code == code
    for rel in (C.RAW_DIR, C.INTERIM_DIR, C.DESCRIPTOR_PATH):
        assert not os.path.lexists(repo / rel), rel                    # no output created


@pytest.mark.parametrize("shape", ["linear", "later"])
def test_ancestry_linear_history_accepted(tmp_path, monkeypatch, universe, shape):
    repo, ids = _history_gate(tmp_path, monkeypatch, universe, shape)
    assert _is_ancestor(repo, ids["A"], ids["S"]) and _is_ancestor(repo, ids["S"], "HEAD")
    assert AUTH.check_amendment_precedes_stage_a(repo) == ids["S"]
    auth = AUTH.authorize_real(repo / C.AUTHORIZATION_PATH, repo)
    assert AUTH.grant_is_valid(auth["grant"])
    assert auth["stage_a"]["authorization"]["commit"] == _git_in(repo, "rev-parse", "HEAD") != ids["S"]


def test_ancestry_fork_and_merge_counterexample_refused(tmp_path, monkeypatch, universe):
    repo, ids = _history_gate(tmp_path, monkeypatch, universe, "fork")
    # the Codex counterexample: both are ancestors of HEAD, but the amendment is not an ancestor of Stage-A v3
    assert _is_ancestor(repo, ids["A"], "HEAD") and _is_ancestor(repo, ids["S"], "HEAD")
    assert not _is_ancestor(repo, ids["A"], ids["S"]) and _is_ancestor(repo, ids["M"], "HEAD")
    AUTH.check_recovery_amendment(repo)                                 # every other amendment identity is valid
    _gate_refuses(repo, monkeypatch, "amendment_not_in_stage_a")


def test_ancestry_stage_a_not_descending_from_amendment_refused(tmp_path, monkeypatch, universe):
    repo, ids = _history_gate(tmp_path, monkeypatch, universe, "reversed")
    assert _is_ancestor(repo, ids["S"], ids["A"]) and not _is_ancestor(repo, ids["A"], ids["S"])
    _gate_refuses(repo, monkeypatch, "amendment_not_in_stage_a")


@pytest.mark.parametrize("which", ["base", "S", "unknown"])
def test_ancestry_wrong_amendment_commit_refused(tmp_path, monkeypatch, universe, which):
    repo, ids = _history_gate(tmp_path, monkeypatch, universe, "linear")
    wrong = ids.get(which, "9" * 40)
    monkeypatch.setattr(C, "RECOVERY_AMENDMENT", dict(C.RECOVERY_AMENDMENT, commit=wrong))
    _gate_refuses(repo, monkeypatch, "amendment_tag_moved")            # the amendment tag points elsewhere


def test_ancestry_check_alone_refuses_a_non_ancestor_or_unknown_commit(tmp_path, monkeypatch, universe):
    repo, ids = _history_gate(tmp_path, monkeypatch, universe, "fork")
    with pytest.raises(AcquisitionRefused) as e:
        AUTH.check_amendment_precedes_stage_a(repo)
    assert e.value.code == "amendment_not_in_stage_a"
    for bad, code in (("9" * 40, "amendment_ancestry_undetermined"), ("A" * 40, "amendment_not_in_stage_a"),
                      ("--all", "amendment_not_in_stage_a"), (None, "amendment_not_in_stage_a")):
        monkeypatch.setattr(C, "RECOVERY_AMENDMENT", dict(C.RECOVERY_AMENDMENT, commit=bad))
        with pytest.raises(AcquisitionRefused) as e:
            AUTH.check_amendment_precedes_stage_a(repo)
        assert e.value.code == code, bad


@pytest.mark.parametrize("change,code", [
    ("delete", "stage_a_tag_missing"),
    ("lightweight", "stage_a_tag_missing"),
    ("on_base", "amendment_not_in_stage_a"),                             # annotated, ancestor of HEAD, before A
    ("on_amendment", "stage_a_mismatch"),                                # descends from A but holds no manifest
])
def test_ancestry_missing_or_incorrect_stage_a_tag_refused(tmp_path, monkeypatch, universe, change, code):
    repo, ids = _history_gate(tmp_path, monkeypatch, universe, "linear")
    _git_in(repo, "tag", "-d", C.STAGE_A_TAG)
    if change == "lightweight":
        _git_in(repo, "tag", C.STAGE_A_TAG, ids["S"])
    elif change == "on_base":
        _git_in(repo, "tag", "-a", C.STAGE_A_TAG, "-m", "moved", ids["base"])
    elif change == "on_amendment":
        _git_in(repo, "tag", "-a", C.STAGE_A_TAG, "-m", "moved", ids["A"])
    _gate_refuses(repo, monkeypatch, code)


@pytest.mark.parametrize("failure,code", [
    ("merge_base_128", "amendment_ancestry_undetermined"),
    ("merge_base_1", "amendment_not_in_stage_a"),
    ("rev_parse_fails", "stage_a_tag_missing"),
    ("rev_parse_garbage", "stage_a_tag_missing"),
])
def test_ancestry_git_failures_refused(tmp_path, monkeypatch, universe, failure, code):
    repo, ids = _history_gate(tmp_path, monkeypatch, universe, "linear")
    real_git = AUTH._git

    def failing_git(r, *args):
        if args[:3] == ("merge-base", "--is-ancestor", C.RECOVERY_AMENDMENT["commit"]) and args[3] != "HEAD":
            if failure == "merge_base_128":
                return subprocess.CompletedProcess(args, 128, "", "fatal: synthetic failure")
            if failure == "merge_base_1":
                return subprocess.CompletedProcess(args, 1, "", "")
        if args[:3] == ("rev-parse", "--verify", "--quiet"):
            if failure == "rev_parse_fails":
                return subprocess.CompletedProcess(args, 1, "", "")
            if failure == "rev_parse_garbage":
                return subprocess.CompletedProcess(args, 0, "not-a-commit\n", "")
        return real_git(r, *args)
    monkeypatch.setattr(AUTH, "_git", failing_git)
    _gate_refuses(repo, monkeypatch, code)


@pytest.mark.parametrize("exc", [FileNotFoundError("synthetic"), PermissionError("synthetic"), ValueError("synthetic")])
def test_ancestry_git_execution_error_refused(tmp_path, monkeypatch, universe, exc):
    """git cannot run for the amendment -> Stage-A ancestry query: refused, never read as a result."""
    repo, ids = _history_gate(tmp_path, monkeypatch, universe, "linear")
    real_run = subprocess.run
    hits = []

    def fail_ancestry(cmd, **kwargs):
        if cmd == ["git", "merge-base", "--is-ancestor", ids["A"], ids["S"]]:
            hits.append(cmd)
            raise exc
        return real_run(cmd, **kwargs)
    monkeypatch.setattr(AUTH.subprocess, "run", fail_ancestry)
    grants = len(AUTH._ISSUED)
    _gate_refuses(repo, monkeypatch, "git_unavailable")
    assert hits and len(AUTH._ISSUED) == grants


def test_git_helper_never_turns_an_execution_error_into_a_result(tmp_path):
    with pytest.raises(AcquisitionRefused) as e:                        # cwd missing: OSError -> refused, not 127
        AUTH._git(tmp_path / "does-not-exist", "status", "--porcelain", "--untracked-files=no")
    assert e.value.code == "git_unavailable"


# =========================================================================================================
# D13-RECOVERY-D. Working-tree check: an empty `git status` output means clean ONLY after a zero exit status
# =========================================================================================================
_STATUS_CMD = ["git", "status", "--porcelain", "--untracked-files=no"]


def _trap_network(monkeypatch):
    import socket

    def boom(*a, **k):
        raise AssertionError("DNS or socket touched before authorization")
    _forbid_everything_real(monkeypatch)                                # credentials, worker, transport
    monkeypatch.setattr(socket, "getaddrinfo", boom)
    monkeypatch.setattr(socket, "create_connection", boom)
    monkeypatch.setattr(socket.socket, "connect", boom)


def _make_dirty(repo):
    (repo / "README").write_text("modified tracked file\n")             # tracked, outside every stubbed identity


def _refused_without_grant(repo, monkeypatch, code):
    grants = len(AUTH._ISSUED)
    _trap_network(monkeypatch)
    _gate_refuses(repo, monkeypatch, code)
    assert len(AUTH._ISSUED) == grants                                  # no grant issued


def test_codex_git_status_fail_open_counterexample_refused(tmp_path, monkeypatch, universe):
    """Codex's reproduction, through the production path: a dirty tracked tree, and `git status` cannot run."""
    repo, ids = _history_gate(tmp_path, monkeypatch, universe, "linear")
    _make_dirty(repo)
    _refused_without_grant(repo, monkeypatch, "working_tree_dirty")     # CONTROL
    real_run = subprocess.run
    fault_hits = []

    def fail_status(cmd, **kwargs):
        if cmd == ["git", "status", "--porcelain", "--untracked-files=no"]:
            fault_hits.append(cmd)
            raise FileNotFoundError("synthetic Git execution failure")
        return real_run(cmd, **kwargs)
    monkeypatch.setattr(AUTH.subprocess, "run", fail_status)
    _refused_without_grant(repo, monkeypatch, "git_unavailable")        # FAULT: refused, previously a grant
    assert len(fault_hits) == 1


def _status_result(returncode, stdout):
    real_run = subprocess.run

    def fake(cmd, **kwargs):
        if cmd == _STATUS_CMD:
            return subprocess.CompletedProcess(cmd, returncode, stdout, "fatal: synthetic")
        return real_run(cmd, **kwargs)
    return fake


def _status_raises(exc):
    real_run = subprocess.run

    def fake(cmd, **kwargs):
        if cmd == _STATUS_CMD:
            raise exc
        return real_run(cmd, **kwargs)
    return fake


def test_working_tree_clean_and_successful_status_accepted(tmp_path, monkeypatch, universe):
    repo, ids = _history_gate(tmp_path, monkeypatch, universe, "linear")
    _trap_network(monkeypatch)
    auth = AUTH.authorize_real(repo / C.AUTHORIZATION_PATH, repo)
    assert AUTH.grant_is_valid(auth["grant"])


@pytest.mark.parametrize("case,code", [
    ("dirty", "working_tree_dirty"),
    ("raises_file_not_found", "git_unavailable"),
    ("raises_permission_error", "git_unavailable"),
    ("raises_too_many_files", "git_unavailable"),
    ("exit_128_empty", "working_tree_unverified"),
    ("exit_1_empty", "working_tree_unverified"),
    ("exit_128_nonempty", "working_tree_unverified"),
])
def test_working_tree_check_fails_closed(tmp_path, monkeypatch, universe, case, code):
    import errno
    repo, ids = _history_gate(tmp_path, monkeypatch, universe, "linear")
    fakes = {"raises_file_not_found": _status_raises(FileNotFoundError("synthetic")),
             "raises_permission_error": _status_raises(PermissionError("synthetic")),
             "raises_too_many_files": _status_raises(OSError(errno.EMFILE, "synthetic")),
             "exit_128_empty": _status_result(128, ""), "exit_1_empty": _status_result(1, ""),
             "exit_128_nonempty": _status_result(128, " M README\n")}
    if case == "dirty":
        _make_dirty(repo)
    else:
        monkeypatch.setattr(AUTH.subprocess, "run", fakes[case])        # the tree itself is clean
    _refused_without_grant(repo, monkeypatch, code)


@pytest.mark.parametrize("mode", ["raises", "nonzero_empty"])
def test_no_gate_git_call_failure_can_yield_a_grant(tmp_path, monkeypatch, universe, mode):
    """Every git invocation the gate makes on a passing history is failed in turn (git cannot run, or it exits
    nonzero with empty output): each must refuse and none may issue a grant."""
    repo, ids = _history_gate(tmp_path, monkeypatch, universe, "linear")
    _trap_network(monkeypatch)
    real_run = subprocess.run
    calls = []

    def record(cmd, **kwargs):
        if cmd[:1] == ["git"]:
            calls.append(list(cmd))
        return real_run(cmd, **kwargs)
    monkeypatch.setattr(AUTH.subprocess, "run", record)
    assert AUTH.grant_is_valid(AUTH.authorize_real(repo / C.AUTHORIZATION_PATH, repo)["grant"])
    assert _STATUS_CMD in calls and len(calls) >= 10
    for k in range(len(calls)):
        seen = []

        def fail_kth(cmd, **kwargs):
            if cmd[:1] == ["git"]:
                seen.append(cmd)
                if len(seen) == k + 1:
                    if mode == "raises":
                        raise FileNotFoundError("synthetic Git execution failure")
                    empty = b"" if not kwargs.get("text") else ""
                    return subprocess.CompletedProcess(cmd, 128, empty, empty)
            return real_run(cmd, **kwargs)
        monkeypatch.setattr(AUTH.subprocess, "run", fail_kth)
        grants = len(AUTH._ISSUED)
        with pytest.raises((AcquisitionRefused, OSError)) as e:
            RUN.run_real_acquisition(repo / C.AUTHORIZATION_PATH, repo)
        assert len(AUTH._ISSUED) == grants, calls[k]
        if mode == "nonzero_empty" or calls[k][1] not in ("show", "ls-files", "diff"):
            assert isinstance(e.value, AcquisitionRefused), calls[k]    # _git callers always refuse
        for rel in (C.RAW_DIR, C.INTERIM_DIR, C.DESCRIPTOR_PATH):
            assert not os.path.lexists(repo / rel)


def test_ancestry_check_adds_no_circular_stage_a_dependency():
    """The Stage-A manifest never depends on the (future) Stage-A tag or commit: it regenerates offline before the
    tag exists, while the gate stays unavailable until the tag exists and descends from the amendment."""
    data = SA.stage_a_manifest_bytes(REPO)
    assert data == SA.stage_a_manifest_bytes(REPO)
    m = json.loads(data)
    assert m["stage_a_tag"] == C.STAGE_A_TAG and "stage_a_commit" not in data.decode()
    if not _tag_exists(C.STAGE_A_TAG):
        with pytest.raises(AcquisitionRefused) as e:
            AUTH.check_amendment_precedes_stage_a(REPO)
        assert e.value.code == "stage_a_tag_missing"
    else:
        assert AUTH.check_amendment_precedes_stage_a(REPO)
