"""M4-I2-D3 trade-eligibility pilot -- synthetic tests only (POST-INVENTORY DIAGNOSTIC).

No test sends a network request or reads a credential: every API response is a synthetic page served by
an in-memory fake transport, and the real transport is replaced by a tripwire wherever real mode is
exercised (only its refusal paths are tested). Outputs are written to pytest's tmp_path, outside the
repository. Synthetic trades carry sentinel price/size values that must never reach an output or a log.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import itertools
import json
import logging
from pathlib import Path

import pytest

from src.research.trade_pilot import contract as C
from src.research.trade_pilot import authorization as AUTH
from src.research.trade_pilot import runner as R
from src.research.trade_pilot.classify import IntervalResult, classify, control_gate, evaluate_criteria
from src.research.trade_pilot.client import (Credentials, HttpResponse, ProjectedTrade, TradesClient, TransportError,
                                             parse_page, parse_rfc3339_ns)
from src.research.trade_pilot.errors import AccessDenied, IntervalIncomplete, PilotRefused, PilotStop
from src.research.trade_pilot.provenance import pilot_files
from src.research.trade_pilot.rules import CONDITION_TABLE, MINUTE_RULES, combine, evaluate_trade, rules_document
from src.research.trade_pilot.serialize import encode_codes, json_bytes
from src.research.trade_pilot.spec import NS_PER_MIN, load_spec, spec_bytes

REPO = Path(__file__).resolve().parents[1]
SPEC = load_spec(REPO)
IV = {iv.interval_id: iv for iv in SPEC.intervals}
PRICE_SENTINEL = 4242.4242
SIZE_SENTINEL = 987654
SECRET_SENTINEL = "SENTINEL-SECRET-0xC0FFEE"
SEC = 1_000_000_000
REG = {"SPY": " ", "QQQ": "@"}            # regular-sale code on the symbol's tape


# --- synthetic API -------------------------------------------------------------------------------------------
def rfc(ns: int) -> str:
    secs, frac = divmod(ns, SEC)
    return dt.datetime.fromtimestamp(secs, tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S") + f".{frac:09d}Z"


_IDS = itertools.count(10_000)          # unique trade ids for ad hoc synthetic trades


def trade(ns, c=None, symbol="SPY", z=None, i=None, x="P", u=None, extra=None, drop=()):
    t = {"t": rfc(ns), "i": next(_IDS) if i is None else i, "x": x, "p": PRICE_SENTINEL, "s": SIZE_SENTINEL,
         "c": [REG[symbol]] if c is None else list(c), "z": z or C.EXPECTED_TAPE[symbol]}
    if u is not None:
        t["u"] = u
    t.update(extra or {})
    for k in drop:
        t.pop(k)
    return t


def page(symbol, trades, token=None, status=200, **extra):
    """The documented page shape; an empty result is {"trades": {symbol: []}} (never {} or null)."""
    body = {"trades": {symbol: list(trades)}, "next_page_token": token, "currency": "USD"}
    body.update(extra)
    return HttpResponse(status, json.dumps(body).encode())


class FakeTransport:
    """Serves `handler(params, call_no)`; records every call (url, params, header NAMES only)."""

    def __init__(self, handler):
        self.handler, self.calls = handler, []

    def get(self, url, params, headers, max_bytes, timeout):
        self.calls.append((url, dict(params), sorted(headers)))
        r = self.handler(dict(params), len(self.calls))
        if isinstance(r, Exception):
            raise r
        return r


class FakeClock:
    def __init__(self):
        self.now, self.sleeps = 1000.0, []

    def clock(self):
        return self.now

    def sleep(self, s):
        self.sleeps.append(s)
        self.now += s


def interval_of(params):
    for iv in SPEC.intervals:
        if (iv.window.symbol, iv.start_text, iv.end_text) == (params["symbols"], params["start"], params["end"]):
            return iv
    raise AssertionError("request outside the frozen intervals")


def default_trades(iv, missing=None):
    """Controls: one regular trade at +30 s. Missing minutes: `missing(minute)` -> list of trades."""
    out, n = [], 0
    for m in SPEC.minutes:
        if m.interval_id != iv.interval_id:
            continue
        if m.is_control:
            n += 1
            out.append(trade(m.start_ns + 30 * SEC, symbol=m.window.symbol, i=n))
        elif missing is not None:
            for t in missing(m):
                n += 1
                t["i"] = n
                out.append(t)
    return sorted(out, key=lambda t: parse_rfc3339_ns(t["t"]))


def scenario(missing=None, page_size=None, overrides=None):
    def handler(params, call_no):
        iv = interval_of(params)
        if overrides and iv.interval_id in overrides:
            return overrides[iv.interval_id](params, call_no)
        trades = default_trades(iv, missing)
        if page_size is None:
            return page(iv.window.symbol, trades)
        k = int(params.get("page_token", "0"))
        chunk = trades[k * page_size:(k + 1) * page_size]
        nxt = str(k + 1) if (k + 1) * page_size < len(trades) else None
        return page(iv.window.symbol, chunk, nxt)
    return handler


def make_client(handler, **limits):
    fc = FakeClock()
    lim = dict(C.REQUEST_LIMITS, **limits)
    tr = FakeTransport(handler)
    return TradesClient(tr, Credentials("k", SECRET_SENTINEL), SPEC.intervals, clock=fc.clock, sleep=fc.sleep,
                        wall=lambda: 0.0, limits=lim), tr, fc


def results_with(**overrides):
    """Default: every interval complete; controls price-setting; missing minutes empty."""
    res = {}
    for iv in SPEC.intervals:
        raw = overrides.get(iv.interval_id)
        if isinstance(raw, IntervalResult):
            res[iv.interval_id] = raw
            continue
        trades = default_trades(iv) if raw is None else raw
        projected, _ = parse_page(json.dumps({"trades": {iv.window.symbol: trades}, "next_page_token": None}).encode(),
                                  iv.window.symbol)
        res[iv.interval_id] = IntervalResult(True, None, tuple(projected))
    return res


def minute_outcome(results, interval_id, offset):
    _, minutes = classify(SPEC, results)
    return next(m for m in minutes if m.minute.interval_id == interval_id and m.minute.offset == offset)


# I01: SPY 2017-05-05T12:30Z, offsets -31..-24; missing -31,-29,-26,-25; controls -30,-28,-27,-24.
I01 = IV["I01"]
REL = I01.window.release_ns


def at(offset, sec=30.0):
    return REL + offset * NS_PER_MIN + int(sec * SEC)


def with_i01(*extra):
    base = default_trades(I01)
    return results_with(I01=sorted(base + list(extra), key=lambda t: parse_rfc3339_ns(t["t"])))


# --- 1. frozen specification -------------------------------------------------------------------------------------
def test_spec_identities_and_counts():
    assert SPEC.identities == C.SPEC_SHA256
    assert C.SAMPLE_MANIFEST_SHA256 == "2d603adf9dbc3d753f9230e782fddbba048f1800efda1130e029647a424d9e14"
    assert (len(SPEC.windows), len(SPEC.intervals), len(SPEC.minutes)) == (16, 60, 239)
    assert sum(not m.is_control for m in SPEC.minutes) == 110 and sum(m.is_control for m in SPEC.minutes) == 129
    assert [w.stratum for w in SPEC.windows] == list("AAAABBBBCCCCDDDD")


def test_spec_bytes_are_deterministic_and_rederived():
    sample = (REPO / C.SAMPLE_MANIFEST).read_bytes()
    a, b = spec_bytes(sample), spec_bytes(sample)
    assert a == b
    assert all((REPO / rel).read_bytes() == data for rel, data in a.items())
    assert json.loads(a[C.CONDITION_RULES]) == json.loads(json_bytes(rules_document()))


def test_spec_tampering_stops():
    real = {rel: (REPO / rel).read_bytes() for rel in C.SPEC_FILES}
    tampered = dict(real)
    tampered[C.SAMPLE_MANIFEST] = real[C.SAMPLE_MANIFEST].replace(b"-31;-29", b"-31;-28")
    with pytest.raises(PilotStop) as e:
        load_spec(REPO, read=tampered.__getitem__)
    assert e.value.code == "spec_identity_mismatch"


def test_spec_derivation_mismatch_stops(monkeypatch):
    real = {rel: (REPO / rel).read_bytes() for rel in C.SPEC_FILES}
    bad = real[C.REQUEST_INTERVALS].replace(b"I01,A", b"I01,B", 1)
    monkeypatch.setitem(C.SPEC_SHA256, C.REQUEST_INTERVALS, hashlib.sha256(bad).hexdigest())
    with pytest.raises(PilotStop) as e:
        load_spec(REPO, read={**real, C.REQUEST_INTERVALS: bad}.__getitem__)
    assert e.value.code == "spec_derivation_mismatch"


def test_intervals_are_inclusive_minute_bounds():
    assert (I01.start_text, I01.end_text) == ("2017-05-05T11:59:00Z", "2017-05-05T12:06:59.999999999Z")
    assert I01.end_ns - I01.start_ns + 1 == 8 * NS_PER_MIN


# --- 2. rule transcription ---------------------------------------------------------------------------------------
def test_rule_table_transcription():
    assert len(CONDITION_TABLE) == 38
    assert MINUTE_RULES[("I", "B")] == ("R", "R", "G")
    assert MINUTE_RULES[("T", "C")] == ("G", "G", "G")              # minute row (daily row differs)
    assert MINUTE_RULES[("Z", "B")] == ("R", "R", "G") and MINUTE_RULES[("P", "C")] == ("R", "R", "G")
    assert MINUTE_RULES[("M", "C")] == ("R", "R", "R")
    assert ("@", "B") not in MINUTE_RULES and (" ", "C") not in MINUTE_RULES
    assert MINUTE_RULES[("B", "B")] == ("R", "R", "G") and MINUTE_RULES[("B", "C")] == ("G", "G", "G")


def test_multiple_conditions_take_the_strictest_rule():
    assert combine([("G", "G", "G"), ("R", "R", "G")]) == ("R", "R", "G")
    assert combine([("Y", "G", "G"), ("G", "G", "G")]) == ("Y", "G", "G")
    assert evaluate_trade("QQQ", "C", ["@", "4", "I"], None).price_setting is False
    assert evaluate_trade("QQQ", "C", ["@", "F", "T"], None).price_setting is True
    assert evaluate_trade("SPY", "B", [" ", "Z"], None).rule_text == "RRG"
    assert evaluate_trade("SPY", "B", [], None).mapped is False


# --- 3. eligibility classification -------------------------------------------------------------------------------
def test_empty_missing_minute_is_no_reported_trades():
    m = minute_outcome(results_with(), "I01", -29)
    assert (m.outcome, m.counts["n_trades"]) == (C.NO_REPORTED_TRADES, 0)


def test_only_odd_lots_is_non_price_setting():
    m = minute_outcome(with_i01(trade(at(-29, 10), c=[" ", "I"]), trade(at(-29, 20), c=["I"])), "I01", -29)
    assert m.outcome == C.NON_PRICE_SETTING_TRADES_ONLY and m.counts["n_non_price_setting"] == 2


def test_normal_price_setting_trade_is_apparently_eligible():
    m = minute_outcome(with_i01(trade(at(-29))), "I01", -29)
    assert m.outcome == C.APPARENTLY_ELIGIBLE_NO_BAR and m.reasons == ()


@pytest.mark.parametrize("codes,expected", [
    ([" ", "T"], C.APPARENTLY_ELIGIBLE_NO_BAR), (["F", "T"], C.APPARENTLY_ELIGIBLE_NO_BAR),
    ([" ", "Z"], C.NON_PRICE_SETTING_TRADES_ONLY), ([" ", "T", "I"], C.NON_PRICE_SETTING_TRADES_ONLY),
    (["U"], C.NON_PRICE_SETTING_TRADES_ONLY), (["Q"], C.NON_PRICE_SETTING_TRADES_ONLY)])
def test_multiple_condition_codes(codes, expected):
    assert minute_outcome(with_i01(trade(at(-29), c=codes)), "I01", -29).outcome == expected


def test_mixed_eligible_and_ineligible_trades():
    m = minute_outcome(with_i01(trade(at(-29, 5), c=["I"]), trade(at(-29, 40))), "I01", -29)
    assert m.outcome == C.APPARENTLY_ELIGIBLE_NO_BAR and m.counts["n_non_price_setting"] == 1


@pytest.mark.parametrize("t,reason", [
    (dict(c=["@"]), "unmapped_conditions"),                       # '@' is not a tape-B code
    (dict(c=["?"]), "unmapped_conditions"), (dict(c=[]), "unmapped_conditions"),
    (dict(z="C"), "tape_mismatch"), (dict(u="canceled"), "invalidated_price_setting"),
    (dict(u="incorrect"), "invalidated_price_setting"), (dict(u="mystery"), "unknown_update")])
def test_inconclusive_trade_metadata(t, reason):
    m = minute_outcome(with_i01(trade(at(-29), **t)), "I01", -29)
    assert m.outcome == C.INCONCLUSIVE and reason in m.reasons


def test_corrected_trade_counts_as_valid():
    m = minute_outcome(with_i01(trade(at(-29), u="corrected")), "I01", -29)
    assert m.outcome == C.APPARENTLY_ELIGIBLE_NO_BAR and m.counts["n_corrected"] == 1


def test_timestamp_boundary_cases():
    near = minute_outcome(with_i01(trade(at(-29, 0.5))), "I01", -29)
    assert near.outcome == C.INCONCLUSIVE and "boundary_sensitive_price_setting" in near.reasons
    far = minute_outcome(with_i01(trade(at(-29, 1.5))), "I01", -29)
    assert far.outcome == C.APPARENTLY_ELIGIBLE_NO_BAR and far.counts["n_price_setting_boundary_10s"] == 1
    end = minute_outcome(with_i01(trade(at(-29, 59.9999))), "I01", -29)
    assert end.outcome == C.INCONCLUSIVE


def test_adjacent_minute_boundary_trade_makes_missing_minute_inconclusive():
    # -28 is a control; a price-setting trade 0.2 s after its start could belong to the missing minute -29.
    m = minute_outcome(with_i01(trade(at(-28, 0.2))), "I01", -29)
    assert m.outcome == C.INCONCLUSIVE and m.reasons == ("adjacent_boundary_price_setting",)
    assert minute_outcome(with_i01(trade(at(-28, 0.2))), "I01", -28).outcome == C.CONTROL_COMPATIBLE


def test_incomplete_interval_is_inconclusive():
    res = results_with(I01=IntervalResult(False, "page_limit"))
    m = minute_outcome(res, "I01", -31)
    assert m.outcome == C.INCONCLUSIVE and m.reasons == ("request_incomplete:page_limit",)
    assert minute_outcome(res, "I01", -30).outcome == C.CONTROL_INCONCLUSIVE


def test_control_minute_failures_fail_the_gate():
    base = [t for t in default_trades(I01) if not t["t"].startswith(rfc(at(-30))[:16])]
    res = results_with(I01=base + [])
    _, minutes = classify(SPEC, res)
    assert minute_outcome(res, "I01", -30).outcome == C.CONTROL_NO_REPORTED_TRADES
    gate = control_gate(minutes)
    assert gate["passed"] is False and gate["failing_minutes"] == ["2017-05-05T12:30:00Z|SPY|-30"]
    odd = sorted(base + [trade(at(-30), c=["I"])], key=lambda t: parse_rfc3339_ns(t["t"]))
    assert minute_outcome(results_with(I01=odd), "I01", -30).outcome == C.CONTROL_NON_PRICE_SETTING_ONLY
    assert evaluate_criteria(minutes, gate["passed"])["evaluated"] is False


def test_all_controls_compatible_by_default():
    _, minutes = classify(SPEC, results_with())
    assert control_gate(minutes)["passed"] is True


def test_preregistered_criteria_thresholds():
    _, minutes = classify(SPEC, results_with())
    crit = evaluate_criteria(minutes, True)
    assert crit["C_protocol_revision_documentation"]["met"] is True and crit["summary"] == "C-INDICATED"
    missing = [m for m in minutes if not m.minute.is_control]
    for m in missing:
        m.outcome = C.NO_REPORTED_TRADES
    for m in missing[:22]:
        m.outcome = C.INCONCLUSIVE                                 # 22/110 = 1/5 exactly: not > 1/5
    assert evaluate_criteria(minutes, True)["overall_inconclusive"]["met"] is False
    missing[22].outcome = C.INCONCLUSIVE                           # 23/110 > 1/5
    assert evaluate_criteria(minutes, True)["summary"] == "OVERALL-INCONCLUSIVE"
    for m in missing:
        m.outcome = C.APPARENTLY_ELIGIBLE_NO_BAR
    crit = evaluate_criteria(minutes, True)
    assert crit["B_alternative_provider_precondition"]["met"] is True
    assert crit["A_ingestion_repair_precondition"] == {
        "rule": crit["A_ingestion_repair_precondition"]["rule"], "bar_recheck_required": True,
        "evaluable_in_this_pilot": False}
    assert "does NOT authorize" in crit["disclaimer"]


# --- 4. client: pagination, errors, limits ----------------------------------------------------------------------
def test_pagination_and_request_parameters():
    client, tr, _ = make_client(scenario(page_size=2))
    trades = client.fetch_interval(I01)
    assert len(trades) == 4 and len(tr.calls) == 2
    url, p1, hdrs = tr.calls[0]
    assert url == "https://data.alpaca.markets/v2/stocks/trades"
    assert p1 == {"symbols": "SPY", "feed": "sip", "start": I01.start_text, "end": I01.end_text,
                  "limit": "10000", "sort": "asc"}
    assert tr.calls[1][1]["page_token"] == "1" and "asof" not in tr.calls[1][1]
    assert hdrs == ["APCA-API-KEY-ID", "APCA-API-SECRET-KEY"]
    assert all(isinstance(t, ProjectedTrade) and not hasattr(t, "p") and not hasattr(t, "s") for t in trades)


def test_repeated_page_token_and_duplicate_page():
    client, _, _ = make_client(lambda p, n: page("SPY", [trade(at(-30 + n - 1))], "same"))
    with pytest.raises(IntervalIncomplete) as e:
        client.fetch_interval(I01)
    assert e.value.reason == "repeated_page_token"
    same = page("SPY", [trade(at(-30), i=5)], "tok")              # byte-identical page served twice
    client, _, _ = make_client(lambda p, n: same)
    with pytest.raises(IntervalIncomplete) as e:
        client.fetch_interval(I01)
    assert e.value.reason == "duplicate_page"


def test_page_limit_is_incomplete():
    client, tr, _ = make_client(lambda p, n: page("SPY", [trade(at(-31) + n)], f"t{n}"), max_pages_per_interval=4)
    with pytest.raises(IntervalIncomplete) as e:
        client.fetch_interval(I01)
    assert e.value.reason == "page_limit" and len(tr.calls) == 4


@pytest.mark.parametrize("status", [401, 403])
def test_access_denied_stops_without_fallback(status):
    client, tr, _ = make_client(lambda p, n: HttpResponse(status, b'{"message":"forbidden"}'))
    with pytest.raises(AccessDenied) as e:
        client.fetch_interval(I01)
    assert e.value.code == f"http_{status}" and len(tr.calls) == 1 and tr.calls[0][1]["feed"] == "sip"


def test_429_is_retried_then_bounded():
    seq = iter([HttpResponse(429, b""), page("SPY", [trade(at(-30))])])
    client, tr, fc = make_client(lambda p, n: next(seq))
    assert len(client.fetch_interval(I01)) == 1 and len(tr.calls) == 2 and max(fc.sleeps) >= 1.0
    client, tr, _ = make_client(lambda p, n: HttpResponse(429, b""))
    with pytest.raises(IntervalIncomplete) as e:
        client.fetch_interval(I01)
    assert e.value.reason == "rate_limited" and len(tr.calls) == 1 + C.REQUEST_LIMITS["max_retries_429"]


def test_server_and_transport_errors_make_pagination_incomplete():
    def handler(p, n):
        return page("SPY", [trade(at(-31))], "next") if n == 1 else HttpResponse(503, b"")
    client, tr, _ = make_client(handler)
    with pytest.raises(IntervalIncomplete) as e:
        client.fetch_interval(I01)
    assert e.value.reason == "server_error" and len(tr.calls) == 2 + C.REQUEST_LIMITS["max_retries_transient"]
    client, _, _ = make_client(lambda p, n: TransportError("x"))
    with pytest.raises(IntervalIncomplete) as e:
        client.fetch_interval(I01)
    assert e.value.reason == "transport_error"


def test_unexpected_status_stops():
    client, _, _ = make_client(lambda p, n: HttpResponse(404, b""))
    with pytest.raises(PilotStop) as e:
        client.fetch_interval(I01)
    assert e.value.code == "http_status_404"


@pytest.mark.parametrize("body,code", [
    (b"not json", "response_not_json"),
    (json.dumps({"trades": {}}).encode(), "response_schema"),
    (json.dumps({"trades": {}, "next_page_token": None, "extra": 1}).encode(), "response_schema"),
    (json.dumps({"trades": {"QQQ": []}, "next_page_token": None}).encode(), "response_schema"),
    (json.dumps({"trades": {"SPY": [trade(1, drop=("s",))]}, "next_page_token": None}).encode(), "response_schema"),
    (json.dumps({"trades": {"SPY": [trade(1, extra={"q": 1})]}, "next_page_token": None}).encode(), "response_schema"),
    (json.dumps({"trades": {}, "next_page_token": ""}).encode(), "response_schema")])
def test_fail_closed_response_validation(body, code):
    client, _, _ = make_client(lambda p, n: HttpResponse(200, body))
    with pytest.raises(PilotStop) as e:
        client.fetch_interval(I01)
    assert e.value.code == code


def test_out_of_range_and_out_of_order_trades_stop():
    client, _, _ = make_client(lambda p, n: page("SPY", [trade(I01.end_ns + 1)]))
    with pytest.raises(PilotStop) as e:
        client.fetch_interval(I01)
    assert e.value.code == "response_out_of_range"
    client, _, _ = make_client(lambda p, n: page("SPY", [trade(at(-30)), trade(at(-31))]))
    with pytest.raises(PilotStop) as e:
        client.fetch_interval(I01)
    assert e.value.code == "response_order"


def test_oversized_response_and_duplicate_trades_are_incomplete():
    client, _, _ = make_client(lambda p, n: HttpResponse(200, b"", too_large=True))
    with pytest.raises(IntervalIncomplete) as e:
        client.fetch_interval(I01)
    assert e.value.reason == "response_too_large"
    client, _, _ = make_client(lambda p, n: page("SPY", [trade(at(-30), i=5), trade(at(-30), i=5)]))
    with pytest.raises(IntervalIncomplete) as e:
        client.fetch_interval(I01)
    assert e.value.reason == "duplicate_trade_record"


def test_request_limit_enforced_and_rate_spacing():
    client, tr, fc = make_client(lambda p, n: page("SPY", [trade(at(-31) + n)], f"t{n}"), max_requests=3)
    with pytest.raises(IntervalIncomplete) as e:
        client.fetch_interval(I01)
    assert e.value.reason == "request_limit_reached" and len(tr.calls) == 3 == client.requests_sent
    assert fc.sleeps and all(abs(s - 0.35) < 1e-9 for s in fc.sleeps)


def test_only_frozen_intervals_may_be_queried():
    from src.research.trade_pilot.spec import Interval
    client, tr, _ = make_client(scenario())
    with pytest.raises(PilotStop) as e:
        client.fetch_interval(Interval("I01", I01.window, -31, -20))
    assert e.value.code == "interval_not_authorized" and tr.calls == []


def test_requests_transport_caps_response_bytes_without_network(monkeypatch):
    import requests
    from src.research.trade_pilot.client import RequestsTransport

    class FakeResp:
        status_code, headers, closed = 200, {"X-RateLimit-Reset": "1700000000"}, False

        def iter_content(self, n):
            yield b"x" * 600
            yield b"y" * 600

        def close(self):
            FakeResp.closed = True

    seen = {}

    def fake_get(self, url, **kw):
        seen.update(kw)
        return FakeResp()
    monkeypatch.setattr(requests.Session, "get", fake_get)
    t = RequestsTransport()
    r = t.get("https://data.alpaca.markets/v2/stocks/trades", {"feed": "sip"}, {"h": "v"}, 1000, (1, 2))
    assert (r.status, r.too_large, r.body, r.rate_limit_reset) == (200, True, b"", 1700000000) and FakeResp.closed
    assert seen["stream"] is True and seen["allow_redirects"] is False and seen["timeout"] == (1, 2)
    r = t.get("u", {}, {}, 2000, (1, 2))
    assert (r.too_large, len(r.body)) == (False, 1200)

    def boom(self, url, **kw):
        raise requests.ConnectionError("secret-bearing message")
    monkeypatch.setattr(requests.Session, "get", boom)
    with pytest.raises(TransportError) as e:
        t.get("u", {}, {}, 10, (1, 2))
    assert str(e.value) == "request_failed"


def test_rfc3339_parsing_is_exact():
    assert parse_rfc3339_ns("2017-05-05T11:59:00.000000001Z") == I01.start_ns + 1
    assert parse_rfc3339_ns("2017-05-05T07:59:00.5-04:00") == I01.start_ns + SEC // 2
    with pytest.raises(PilotStop):
        parse_rfc3339_ns("2017-05-05T11:59:00")


def test_credentials_are_never_printable():
    creds = Credentials("KEY", SECRET_SENTINEL)
    assert SECRET_SENTINEL not in repr(creds) and SECRET_SENTINEL not in str(creds)
    with pytest.raises(PilotRefused) as e:
        Credentials.from_environment({"APCA_API_KEY_ID": "x"})
    assert e.value.code == "credentials_missing"


# --- 5. end-to-end synthetic runs and data minimization ----------------------------------------------------------
def _run(tmp_path, name, handler):
    fc = FakeClock()
    tr = FakeTransport(handler)
    res = R.run_synthetic_pilot(tr, tmp_path / name, clock=fc.clock, sleep=fc.sleep, wall=lambda: 0.0)
    return res, tr


def _all_text(out: Path) -> str:
    return "".join(p.read_text(encoding="utf-8") for p in sorted(out.iterdir()))


def test_end_to_end_complete_run_is_deterministic_and_minimized(tmp_path, caplog, capsys):
    caplog.set_level(logging.DEBUG)
    odd = lambda m: [trade(m.start_ns + 20 * SEC, c=[REG[m.window.symbol], "I"], symbol=m.window.symbol)] \
        if m.offset % 2 else []
    a, tr = _run(tmp_path, "a", scenario(missing=odd, page_size=3))
    b, _ = _run(tmp_path, "b", scenario(missing=odd, page_size=3))
    assert a.status == C.COMPLETE and a.published and b.status == C.COMPLETE
    assert sorted(p.name for p in (tmp_path / "a").iterdir()) == sorted(R.OUTPUT_FILES)
    for n in R.OUTPUT_FILES:
        assert (tmp_path / "a" / n).read_bytes() == (tmp_path / "b" / n).read_bytes(), n
    man = json.loads((tmp_path / "a" / "manifest.json").read_text())
    assert man["control_gate"]["passed"] is True and man["counts"]["intervals_incomplete"] == 0
    assert sum(man["missing_outcomes"].values()) == 110
    assert man["missing_outcomes"][C.NON_PRICE_SETTING_TRADES_ONLY] + man["missing_outcomes"][C.NO_REPORTED_TRADES] == 102
    assert man["missing_outcomes"][C.INCONCLUSIVE] == 8                # the eight outer-neighbour minutes
    assert man["preregistered_pilot_criteria"]["summary"] == "C-INDICATED"
    assert all(u == "https://data.alpaca.markets/v2/stocks/trades" and p["feed"] == "sip" for u, p, _ in tr.calls)
    text = _all_text(tmp_path / "a")
    logs = caplog.text + capsys.readouterr().out
    for needle in (str(PRICE_SENTINEL), str(SIZE_SENTINEL), "synthetic-secret", "APCA-API-SECRET-KEY"):
        assert needle not in text and needle not in logs
    header = (tmp_path / "a" / "trade_metadata.csv").read_text().split("\n")[0].split(",")
    assert "p" not in header and "s" not in header and "price" not in "".join(header)
    strata = (tmp_path / "a" / "stratum_summary.csv").read_text()
    assert "A,missing,NO_REPORTED_TRADES" in strata and "D,control,CONTROL_COMPATIBLE,28,28/28" in strata


def test_end_to_end_control_failure_is_method_check_failed(tmp_path):
    def broken(params, n):
        return page(params["symbols"], [])
    res, _ = _run(tmp_path, "x", scenario(overrides={"I58": broken}))
    assert res.status == C.METHOD_CHECK_FAILED and res.published
    man = json.loads((tmp_path / "x" / "manifest.json").read_text())
    assert man["preregistered_pilot_criteria"]["evaluated"] is False
    assert len(man["control_gate"]["failing_minutes"]) == 2


def test_end_to_end_access_denied_and_contract_stop(tmp_path):
    res, tr = _run(tmp_path, "denied", lambda p, n: HttpResponse(403, b""))
    assert res.status == C.ACCESS_DENIED and len(tr.calls) == 1
    assert sorted(p.name for p in (tmp_path / "denied").iterdir()) == ["manifest.json", "request_log.csv"]
    res, _ = _run(tmp_path, "stop", lambda p, n: page(p["symbols"], [trade(1, symbol=p["symbols"])]))
    assert res.status == C.STOP_INTEGRITY and res.reasons == ["response_out_of_range"]


def test_changed_request_limits_are_refused_by_the_frozen_protocol(tmp_path, monkeypatch):
    monkeypatch.setitem(C.REQUEST_LIMITS, "max_requests", 5)
    res, tr = _run(tmp_path, "lim", scenario())
    assert res.status == C.REFUSED and res.reasons == ["spec_derivation_mismatch"] and tr.calls == []


def test_end_to_end_request_limit_marks_remaining_intervals(tmp_path, monkeypatch):
    real_client = R.TradesClient
    monkeypatch.setattr(R, "TradesClient", lambda *a, **k: real_client(*a, limits=dict(C.REQUEST_LIMITS, max_requests=5), **k))
    res, tr = _run(tmp_path, "lim", scenario())
    assert len(tr.calls) == 5
    man = json.loads((tmp_path / "lim" / "manifest.json").read_text())
    assert man["counts"]["intervals_incomplete"] == 55 and res.status == C.METHOD_CHECK_FAILED


def test_existing_output_and_in_repo_output_refused(tmp_path):
    (tmp_path / "exists").mkdir()
    res, tr = _run(tmp_path, "exists", scenario())
    assert res.status == C.REFUSED and res.reasons == ["output_exists"] and tr.calls == []
    res = R.run_synthetic_pilot(FakeTransport(scenario()), REPO / "data" / "reports" / "never")
    assert res.status == C.REFUSED and not (REPO / "data" / "reports" / "never").exists()


def test_condition_codes_are_encoded_deterministically():
    assert encode_codes([" ", "@", "I"]) == "%20|@|I" and encode_codes(["|", ","]) == "%7C|%2C"


# --- 6. authorization -----------------------------------------------------------------------------------------------
def _record(**changes):
    key, rec = AUTH.expected_record_template()
    rec = dict(rec, authorized=True, pilot_code_sha256="a" * 64, pilot_test_sha256="b" * 64,
               third_party_versions={"python": "3", "requests": "2", "yaml": "6"}, approved_by="owner",
               approval_date="2026-10-20", expires_on="2026-10-27", statement="one pilot run")
    rec.update(changes)
    return rec


OUT = "data/reports/m4_trade_pilot/v1/run-01"
TODAY = dt.date(2026, 10, 21)


def test_valid_record_fields_pass():
    AUTH._check_record_fields(_record(), OUT, TODAY)
    assert set(_record()) == AUTH.AUTH_FIELDS and len(AUTH.AUTH_FIELDS) == 21


@pytest.mark.parametrize("change,code", [
    (dict(authorized=False), "authorization_not_granted"), (dict(authorized="true"), "authorization_not_granted"),
    (dict(pilot_scope="m4-i2-c-timestamp-coverage-audit-v1"), "authorization_scope"),
    (dict(sample_manifest_sha256="0" * 64), "spec_identity_mismatch"),
    (dict(request_intervals_sha256="0" * 64), "spec_identity_mismatch"),
    (dict(condition_rules_sha256="0" * 64), "spec_identity_mismatch"),
    (dict(endpoint="GET https://data.alpaca.markets/v2/stocks/trades/latest"), "endpoint_scope"),
    (dict(feed="iex"), "feed_scope"), (dict(symbols=["SPY"]), "symbol_scope"),
    (dict(request_limits=dict(C.REQUEST_LIMITS, max_requests=10_000)), "request_limits_mismatch"),
    (dict(credential_env_vars=["X"]), "credential_scope"),
    (dict(diagnostic_references={}), "reference_mismatch"),
    (dict(output_dir="data/reports/m4_trade_pilot/v1/run-02"), "output_dir_mismatch"),
    (dict(expires_on="2026-11-30"), "authorization_schema"), (dict(approval_date="2026-10-22"), "authorization_not_yet_valid"),
    (dict(approved_by=None), "authorization_schema"), (dict(statement="  "), "authorization_schema")])
def test_record_field_rejections(change, code):
    with pytest.raises(PilotRefused) as e:
        AUTH._check_record_fields(_record(**change), OUT, TODAY)
    assert e.value.code == code


@pytest.mark.parametrize("out", ["data/reports/m4_timestamp_audit/v1/run-01", "data/reports/m4_inventory/v1/run-01/x",
                                 "data/reports", "data/elsewhere/run-01"])
def test_protected_or_invalid_output_dirs(out):
    with pytest.raises(PilotRefused) as e:
        AUTH._check_record_fields(_record(output_dir=out), out, TODAY)
    assert e.value.code == "output_dir_invalid"


def test_expired_record():
    with pytest.raises(PilotRefused) as e:
        AUTH._check_record_fields(_record(), OUT, dt.date(2026, 10, 28))
    assert e.value.code == "authorization_expired"


class _Tripwire:
    def __init__(self, *a, **k):
        raise AssertionError("the real transport must not be constructed")


@pytest.mark.parametrize("path,code", [
    (None, "authorization_missing"), ("config/m4_inventory_execution_authorization_v1.yaml", "authorization_schema"),
    ("config/m4_timestamp_audit_authorization_v1.yaml", "authorization_schema")])
def test_real_mode_refused_without_pilot_authorization(tmp_path, monkeypatch, path, code):
    monkeypatch.setattr(R, "RequestsTransport", _Tripwire)
    monkeypatch.setenv("APCA_API_KEY_ID", "k")
    monkeypatch.setenv("APCA_API_SECRET_KEY", SECRET_SENTINEL)
    res = R.run_real_pilot(tmp_path / "out", None if path is None else REPO / path)
    assert res.status == C.REFUSED and res.reasons == [code] and not (tmp_path / "out").exists()


def test_real_mode_refuses_record_outside_repository(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "RequestsTransport", _Tripwire)
    rec = tmp_path / "auth.yaml"
    rec.write_text("m4_trade_pilot_authorization: {}\n")
    res = R.run_real_pilot(tmp_path / "out", rec)
    assert res.status == C.REFUSED and res.reasons == ["authorization_location"]


# --- 8. REVIEW BLOCKER 1: trade identity and correction conflicts --------------------------------------------------------
def _fetch(trades_pages):
    """Serve `trades_pages` (a list of trade lists) as consecutive pages of I01."""
    def handler(p, n):
        k = int(p.get("page_token", "0"))
        nxt = str(k + 1) if k + 1 < len(trades_pages) else None
        return page("SPY", trades_pages[k], nxt)
    client, _, _ = make_client(handler)
    return client.fetch_interval(I01)


@pytest.mark.parametrize("flag", ["canceled", "incorrect", "corrected"])
def test_same_identity_normal_plus_flagged_record_is_a_conflict(flag):
    normal, flagged = trade(at(-31), i=7), trade(at(-31), i=7, u=flag)
    with pytest.raises(IntervalIncomplete) as e:
        _fetch([[normal, flagged]])
    assert e.value.reason == "trade_identity_conflict"


def test_identity_conflict_across_pages():
    with pytest.raises(IntervalIncomplete) as e:
        _fetch([[trade(at(-31), i=7)], [trade(at(-31), i=7, u="canceled"), trade(at(-29), i=9)]])
    assert e.value.reason == "trade_identity_conflict"


def test_flagged_record_sharing_id_at_another_timestamp_is_a_conflict():
    with pytest.raises(IntervalIncomplete) as e:
        _fetch([[trade(at(-31, 10), i=7), trade(at(-31, 20), i=7, u="canceled")]])
    assert e.value.reason == "trade_identity_conflict"


def test_same_identity_different_conditions_without_flags_is_a_conflict():
    with pytest.raises(IntervalIncomplete) as e:
        _fetch([[trade(at(-31), i=7), trade(at(-31), i=7, c=[" ", "I"])]])
    assert e.value.reason == "trade_identity_conflict"


def test_exact_duplicate_without_correction():
    with pytest.raises(IntervalIncomplete) as e:
        _fetch([[trade(at(-31), i=7), trade(at(-31), i=7)]])
    assert e.value.reason == "duplicate_trade_record"


def test_independent_trades_with_different_ids_are_accepted():
    got = _fetch([[trade(at(-31), i=7), trade(at(-31), i=8), trade(at(-31), i=7, x="Q")]])
    assert len(got) == 3


def test_documented_correction_pair_and_single_flags_keep_their_meaning():
    pair = _fetch([[trade(at(-31, 10), i=7, u="incorrect"), trade(at(-31, 20), i=7, u="corrected")]])
    assert sorted(t.u for t in pair) == ["corrected", "incorrect"]
    res = with_i01(trade(at(-31, 10), i=901, u="incorrect"), trade(at(-31, 20), i=901, u="corrected"))
    assert minute_outcome(res, "I01", -31).outcome == C.APPARENTLY_ELIGIBLE_NO_BAR   # the valid correction
    assert minute_outcome(with_i01(trade(at(-31), i=902, u="canceled")), "I01", -31).outcome == C.INCONCLUSIVE
    assert minute_outcome(with_i01(trade(at(-31), i=903, u="corrected")), "I01", -31).outcome == \
        C.APPARENTLY_ELIGIBLE_NO_BAR


def test_conflict_in_missing_minute_is_never_eligibility_evidence(tmp_path):
    # Defense in depth: even if a conflicting retrieval reached the classifier, it is refused there.
    res = with_i01(trade(at(-31), i=900), trade(at(-31), i=900, u="canceled"))
    m = minute_outcome(res, "I01", -31)
    assert m.outcome == C.INCONCLUSIVE and m.reasons == ("request_incomplete:trade_identity_conflict",)
    # End to end through the client and runner.
    def conflicted(params, n):
        base = default_trades(I01)
        extra = [trade(at(-31), i=900), trade(at(-31), i=900, u="canceled")]
        return page("SPY", sorted(base + extra, key=lambda t: parse_rfc3339_ns(t["t"])))
    out, _ = _run(tmp_path, "c1", scenario(overrides={"I01": conflicted}))
    rows = (tmp_path / "c1" / "minute_classification.csv").read_text().split("\n")
    row = next(r for r in rows if r.startswith("2017-05-05T12:30:00Z|SPY|-31,"))
    assert row.endswith("INCONCLUSIVE,request_incomplete:trade_identity_conflict")
    assert C.APPARENTLY_ELIGIBLE_NO_BAR not in row


def test_conflict_in_control_minute_cannot_pass_the_gate(tmp_path):
    base = default_trades(I01)
    twin = dict(next(t for t in base if t["t"] == rfc(at(-30))), u="canceled")
    res = results_with(I01=sorted(base + [twin], key=lambda t: parse_rfc3339_ns(t["t"])))
    assert minute_outcome(res, "I01", -30).outcome == C.CONTROL_INCONCLUSIVE
    _, minutes = classify(SPEC, res)
    assert control_gate(minutes)["passed"] is False
    out, _ = _run(tmp_path, "c2", scenario(overrides={"I01": lambda p, n: page("SPY", sorted(
        base + [twin], key=lambda t: parse_rfc3339_ns(t["t"])))}))
    assert out.status == C.METHOD_CHECK_FAILED
    man = json.loads((tmp_path / "c2" / "manifest.json").read_text())
    assert man["preregistered_pilot_criteria"]["evaluated"] is False and man["intervals_incomplete"] == ["I01"]


# --- 9. REVIEW BLOCKER 2: strict API response types -----------------------------------------------------------------------
@pytest.mark.parametrize("payload", [
    {"trades": False, "next_page_token": None}, {"trades": 0, "next_page_token": None},
    {"trades": "", "next_page_token": None}, {"trades": None, "next_page_token": None},
    {"trades": {}, "next_page_token": None}, {"trades": [], "next_page_token": None},
    {"trades": {"SPY": {}}, "next_page_token": None}, {"trades": {"SPY": None}, "next_page_token": None},
    {"trades": {"SPY": False}, "next_page_token": None}, {"trades": {"SPY": []}, "next_page_token": False},
    {"trades": {"SPY": []}, "next_page_token": 0}, {"trades": {"SPY": []}, "next_page_token": ""},
    {"trades": {"SPY": []}, "next_page_token": "has space"}, {"trades": {"SPY": []}, "next_page_token": "x" * 2049},
    {"trades": {"SPY": []}}, {"next_page_token": None}, {"trades": {"SPY": []}, "next_page_token": None, "currency": 1},
    [], None])
def test_malformed_page_types_are_rejected(payload):
    with pytest.raises(PilotStop) as e:
        parse_page(json.dumps(payload).encode(), "SPY")
    assert e.value.code == "response_schema"


def test_codex_two_page_example_with_malformed_final_page_stops():
    pages = [page("SPY", [trade(at(-31))], "p2"), HttpResponse(200, b'{"trades": false, "next_page_token": null}')]
    client, tr, _ = make_client(lambda p, n: pages[n - 1])
    with pytest.raises(PilotStop) as e:
        client.fetch_interval(I01)
    assert e.value.code == "response_schema" and len(tr.calls) == 2


def test_malformed_page_never_becomes_no_reported_trades(tmp_path):
    bad = HttpResponse(200, b'{"trades": false, "next_page_token": null}')
    out, _ = _run(tmp_path, "bad", scenario(overrides={"I01": lambda p, n: bad}))
    assert out.status == C.STOP_INTEGRITY and out.reasons == ["response_schema"]
    assert sorted(p.name for p in (tmp_path / "bad").iterdir()) == ["manifest.json", "request_log.csv"]


def test_valid_empty_array_and_valid_multipage_are_accepted_and_distinct():
    assert parse_page(json.dumps({"trades": {"SPY": []}, "next_page_token": None}).encode(), "SPY") == ([], None)
    assert parse_page(json.dumps({"trades": {"SPY": []}, "next_page_token": "abc/+=_-.~"}).encode(), "SPY") == \
        ([], "abc/+=_-.~")
    got = _fetch([[trade(at(-31), i=1)], [trade(at(-30), i=2)], []])
    assert [t.i for t in got] == [1, 2]
    empty = results_with(I01=default_trades(I01))                    # -31 has a valid empty observation
    assert minute_outcome(empty, "I01", -29).outcome == C.NO_REPORTED_TRADES


# --- 10. REVIEW BLOCKER 3: strict RFC-3339 ------------------------------------------------------------------------------
T0 = 1493985540                         # 2017-05-05T11:59:00Z, computed independently (BSD `date -u`)


@pytest.mark.parametrize("text,expected", [
    ("2017-05-05T11:59:00Z", T0 * SEC), ("2017-05-05T11:59:00.123456789Z", T0 * SEC + 123456789),
    ("2017-05-05T11:59:00.1Z", T0 * SEC + 100000000), ("2017-05-05T13:59:00+02:00", T0 * SEC),
    ("2017-05-05T17:29:00+05:30", T0 * SEC), ("2017-05-05T07:59:00.5-04:00", T0 * SEC + SEC // 2),
    ("2017-05-05T11:59:59.999999999Z", 1493985599 * SEC + 999999999), ("2017-05-05T12:00:00Z", 1493985600 * SEC),
    ("2017-05-05T11:59:00+00:00", T0 * SEC), ("2016-02-29T00:00:00Z", 1456704000 * SEC)])
def test_valid_rfc3339_instants(text, expected):
    assert parse_rfc3339_ns(text) == expected


@pytest.mark.parametrize("text", [
    "2017-05-05T11:58:90Z", "2017-05-05T11:60:00Z", "2017-05-05T24:00:00Z", "2017-05-05T11:59:00+00:60",
    "2017-05-05T11:59:00+24:00", "2017-02-29T11:59:00Z", "2016-02-30T11:59:00Z", "2017-13-01T11:59:00Z",
    "2017-00-10T11:59:00Z", "2017-05-00T11:59:00Z", "2017-05-05T11:59:00", "2017-05-05T11:59:00.1234567891Z",
    "2017-05-05T11:59:00.Z", "2016-12-31T23:59:60Z", "2017-05-05 11:59:00Z", "2017-05-05T11:59Z",
    "2017-05-05T11:59:00+0400", "2017-05-05T11:59:00z", " 2017-05-05T11:59:00Z", "2017-05-05T11:59:00Z\n"])
def test_invalid_rfc3339_is_rejected_not_normalized(text):
    with pytest.raises(PilotStop) as e:
        parse_rfc3339_ns(text)
    assert e.value.code == "response_schema"


def test_non_string_timestamp_rejected():
    for v in (T0, None, 1.5, ["2017-05-05T11:59:00Z"]):
        with pytest.raises(PilotStop):
            parse_rfc3339_ns(v)


def test_codex_normalization_example_cannot_move_a_trade_between_minutes():
    t = trade(at(-31))
    t["t"] = "2017-05-05T11:58:90Z"                             # would have become 11:59:30Z (missing minute -31)
    client, _, _ = make_client(lambda p, n: page("SPY", [t]))
    with pytest.raises(PilotStop) as e:
        client.fetch_interval(I01)
    assert e.value.code == "response_schema"


# --- 11. REVIEW BLOCKER 4: unobserved outer neighbours (NOT FIXED: needs a protocol amendment) -------------------------
OUTER_EDGE_MINUTES = ["2017-05-05T12:30:00Z|SPY|-31", "2017-12-08T13:30:00Z|SPY|-31", "2017-10-13T12:30:00Z|SPY|-31",
                      "2017-08-11T12:30:00Z|SPY|-31", "2016-09-02T12:30:00Z|QQQ|-31", "2017-05-12T12:30:00Z|QQQ|+34",
                      "2017-10-13T12:30:00Z|QQQ|+34", "2018-10-05T12:30:00Z|SPY|-31"]


def test_exactly_eight_missing_minutes_have_an_unobserved_outer_neighbour():
    _, minutes = classify(SPEC, results_with())
    flagged = [m.minute.minute_id for m in minutes if not m.minute.is_control and m.outer_edge_unobserved]
    assert flagged == OUTER_EDGE_MINUTES


def test_b4_empty_missing_minute_with_unobserved_outer_neighbour_is_inconclusive():
    m = minute_outcome(results_with(), "I01", -31)
    assert m.outer_edge_unobserved and m.outcome == C.INCONCLUSIVE and m.reasons == ("outer_neighbor_unobserved",)


def test_b4_empty_missing_minute_with_both_neighbours_observed_is_unchanged():
    m = minute_outcome(results_with(), "I01", -29)
    assert not m.outer_edge_unobserved and m.outcome == C.NO_REPORTED_TRADES


def test_b4_clear_in_minute_eligible_trade_is_independent_of_the_unobserved_neighbour():
    m = minute_outcome(with_i01(trade(at(-31))), "I01", -31)
    assert m.outcome == C.APPARENTLY_ELIGIBLE_NO_BAR and m.reasons == ()


def test_b4_non_price_setting_only_at_outer_edge_is_inconclusive():
    m = minute_outcome(with_i01(trade(at(-31), c=[" ", "I"])), "I01", -31)
    assert m.outcome == C.INCONCLUSIVE and m.reasons == ("outer_neighbor_unobserved",)


def test_b4_price_setting_trade_near_the_edge():
    m = minute_outcome(with_i01(trade(at(-31, 0.4))), "I01", -31)
    assert m.outcome == C.INCONCLUSIVE and m.reasons == ("boundary_sensitive_price_setting", "outer_neighbor_unobserved")


def test_b4_unmapped_trade_near_the_edge():
    m = minute_outcome(with_i01(trade(at(-31, 0.4), c=["?"])), "I01", -31)
    assert m.outcome == C.INCONCLUSIVE and m.reasons == ("unmapped_conditions", "outer_neighbor_unobserved")


def test_b4_incomplete_interval_reason_is_unchanged():
    m = minute_outcome(results_with(I01=IntervalResult(False, "page_limit")), "I01", -31)
    assert m.outcome == C.INCONCLUSIVE and m.reasons == ("request_incomplete:page_limit",)


def test_b4_positive_control_at_window_edge_with_boundary_trade_stays_compatible():
    iv = next(i for i in SPEC.intervals if i.window.stratum == "D" and i.first_offset == -31)
    m0 = next(m for m in SPEC.minutes if m.interval_id == iv.interval_id and m.offset == -31)
    trades = [t for t in default_trades(iv) if parse_rfc3339_ns(t["t"]) // NS_PER_MIN != m0.start_ns // NS_PER_MIN]
    trades = sorted(trades + [trade(m0.start_ns + int(0.3 * SEC), symbol=m0.window.symbol)],
                    key=lambda t: parse_rfc3339_ns(t["t"]))
    m = minute_outcome(results_with(**{iv.interval_id: trades}), iv.interval_id, -31)
    assert m.outer_edge_unobserved and m.outcome == C.CONTROL_COMPATIBLE


def test_b4_all_eight_outer_edge_minutes_and_summaries_are_consistent(tmp_path):
    _, minutes = classify(SPEC, results_with())
    got = {m.minute.minute_id: m for m in minutes}
    assert [mid for mid, m in got.items() if not m.minute.is_control and m.outer_edge_unobserved] == OUTER_EDGE_MINUTES
    assert all(got[mid].outcome == C.INCONCLUSIVE and got[mid].reasons == ("outer_neighbor_unobserved",)
               for mid in OUTER_EDGE_MINUTES)
    crit = evaluate_criteria(minutes, True)
    assert crit["counts"][C.INCONCLUSIVE] == 8 and crit["overall_inconclusive"]["value"] == "8/110"
    assert crit["C_protocol_revision_documentation"]["value"] == "102/110" and crit["summary"] == "C-INDICATED"
    out, _ = _run(tmp_path, "b4", scenario())
    assert out.status == C.COMPLETE
    man = json.loads((tmp_path / "b4" / "manifest.json").read_text())
    assert man["missing_outcomes"][C.INCONCLUSIVE] == 8 and sum(man["missing_outcomes"].values()) == 110
    by = {s: man["outcomes_by_stratum"][s]["missing"][C.INCONCLUSIVE] for s in C.STRATA}
    assert by == {"A": 4, "B": 3, "C": 1, "D": 0}
    ws = (tmp_path / "b4" / "window_summary.csv").read_text().split("\n")[1:-1]
    assert sum(int(r.split(",")[7]) for r in ws) == 8
    ss = (tmp_path / "b4" / "stratum_summary.csv").read_text()
    assert "A,missing,INCONCLUSIVE,4,4/22" in ss and "B,missing,INCONCLUSIVE,3,83/83".replace("83/83", "3/83") in ss
    # 8 structural + 15 more = 23/110 > 1/5 -> overall inconclusive; 22 is not
    rest = [m for m in minutes if not m.minute.is_control and m.minute.minute_id not in OUTER_EDGE_MINUTES]
    for m in rest[:14]:
        m.outcome = C.INCONCLUSIVE
    assert evaluate_criteria(minutes, True)["overall_inconclusive"]["met"] is False
    rest[14].outcome = C.INCONCLUSIVE
    assert evaluate_criteria(minutes, True)["summary"] == "OVERALL-INCONCLUSIVE"


def test_d3_r1_amendment_is_documented_in_the_frozen_protocol():
    proto = json.loads((REPO / C.PILOT_PROTOCOL).read_bytes())
    (amend,) = proto["amendments"]
    assert amend["id"] == "D3-R1-outer-neighbor" and amend["approved_by"] == "handybald (project owner)"
    assert amend["original_protocol_sha256"] == "09bc21d87fd462ba11456fa349540e9d85dee61ef0ab66e04e75977721e800d8"
    assert C.PILOT_PROTOCOL_SHA256 != amend["original_protocol_sha256"]
    assert amend["affected_minutes"] == OUTER_EDGE_MINUTES and "PRE-EXECUTION" in amend["kind"]
    assert "outer_neighbor_unobserved" in amend["evidence_rule"]
    ri = proto["retrieval_integrity"]
    assert {"identity", "exact_duplicate", "documented_correction_pair", "unresolved_conflict", "no_inference",
            "malformed_responses"} <= set(ri) and "no new outcome" in ri["status"]
    dc = proto["decision_criteria"]                                      # thresholds unchanged by D3-R1
    assert (dc["overall_inconclusive"]["num"], dc["overall_inconclusive"]["den"]) == (1, 5)
    assert (dc["B_alternative_provider_precondition"]["num"], dc["B_alternative_provider_precondition"]["den"],
            dc["B_alternative_provider_precondition"]["min_windows"]) == (1, 5, 3)
    assert (dc["C_protocol_revision_documentation"]["num"], dc["C_protocol_revision_documentation"]["den"]) == (4, 5)
    assert proto["request_limits"] == C.REQUEST_LIMITS and proto["feed"] == "sip"


def test_d3_r1_affected_minutes_are_rederived_from_the_spec(monkeypatch):
    from src.research.trade_pilot import spec as S
    monkeypatch.setattr(S, "D3_R1_OUTER_EDGE_MINUTES", tuple(OUTER_EDGE_MINUTES[:-1]))
    with pytest.raises(PilotStop) as e:
        S.load_spec(REPO)
    assert e.value.code in ("spec_derivation_mismatch", "spec_amendment_mismatch")


def test_only_the_protocol_identity_changed():
    assert C.SPEC_SHA256 == {
        C.SAMPLE_MANIFEST: "2d603adf9dbc3d753f9230e782fddbba048f1800efda1130e029647a424d9e14",
        C.REQUEST_INTERVALS: "8646097a1999f9f0bfc5f2b7559517a7afb12ad6c89dc5e357f895da57d3f5ab",
        C.MINUTE_IDENTIFIERS: "95fbf59d1fee48e2b65a4ae43642b4c8f9c0a40d19fe7f9d74a83df9a4f8e381",
        C.CONDITION_RULES: "c27a0938176017ef637377594c6583e33a09348551fd16b95664f489261f72f3",
        C.PILOT_PROTOCOL: C.PILOT_PROTOCOL_SHA256}
    assert C.PILOT_PROTOCOL_SHA256 == "de14717b609bc9669d0ba1f588cdae6fef37ffebce0f1e7e6cafe075200ae2c6"


# --- 7. provenance and isolation --------------------------------------------------------------------------------------
def test_pilot_is_isolated_from_frozen_packages():
    files = pilot_files(REPO)
    assert "scripts/run_m4_trade_pilot.py" in files and "src/research/trade_pilot/client.py" in files
    assert not any("coverage_audit" in f or "predictive_value" in f for f in files)
    from src.research.coverage_audit.provenance import provenance_record as audit_prov
    assert audit_prov(REPO)["diagnostic_code"]["aggregate_sha256"] == \
        "b2db516d307a660673d926a04b9fe0f9ed0247e3fb954c677596bd60da7a9c6c"
