"""Synthetic tests of the M4-v2 outcome-free inventory (methodology §B-§AH). Fully offline: every fixture lives in
a temporary directory; no repository data is read; the real inventory is never executed."""
from __future__ import annotations

import builtins
import csv
import dataclasses
import datetime as dt
import io
import json
import os
import random
import shutil
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from src.data.market_exceptions import MarketExceptionRegistry
from src.research.m4v2_acquisition import contract as AC
from src.research.m4v2_acquisition import inventory as INV
from src.research.m4v2_inventory import authorization as AUTH
from src.research.m4v2_inventory import eligibility as EL
from src.research.m4v2_inventory import frozen as F
from src.research.m4v2_inventory import outputs as O
from src.research.m4v2_inventory import runner as R
from src.research.m4v2_inventory import sources as SRC
from src.research.predictive_value.inventory import calendar as V1CAL
from src.research.predictive_value.inventory import tables as V1T
from src.research.predictive_value.inventory.access import (EVENT_ALLOWED_COLUMNS, ProjectedParquetReader,
                                                            data_access_guard)
from src.research.predictive_value.inventory.errors import ExecutionRefused, ForbiddenColumnRequest, InventoryStop
from tests import _m4v2_inventory_fixtures as FX

REPO = Path(__file__).resolve().parents[1]
STOP, GO, NOGO, REFUSED = "STOP-INTEGRITY", "GO-ELIGIBLE", "NO GO", "REFUSED"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    def blocked(*a, **k):
        raise AssertionError("network access attempted in an offline test")
    for name in ("connect", "connect_ex"):
        monkeypatch.setattr(socket.socket, name, blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    for var in AC.CREDENTIAL_ENV_VARS:
        monkeypatch.delenv(var, raising=False)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    return FX.build(tmp_path_factory.mktemp("inv") / "root")


@pytest.fixture(scope="module")
def result(built, tmp_path_factory):
    out = tmp_path_factory.mktemp("out") / "run"
    res = R.run_synthetic_inventory(built.fixture, out)
    assert res.status == GO, res.reasons
    return res


def read_csv(out: Path, name: str):
    return list(csv.DictReader(io.StringIO((out / name).read_text())))


def obs_map(out: Path):
    return {(r["cluster_id"], r["symbol"], r["design"]): r for r in read_csv(out, "observation_detail.csv")}


def copy_fixture(built, tmp_path) -> Path:
    root = tmp_path / "root"
    shutil.copytree(built.root, root)
    return root


def run_on(built, root: Path, tmp_path, **replace):
    fx = dataclasses.replace(built.fixture, root=root, **replace)
    return R.run_synthetic_inventory(fx, tmp_path / "out")


def manifest_of(res):
    return json.loads((res.out_dir / O.MANIFEST).read_text())


def pair(existence=None, tau_ny=(8, 30), day=dt.date(2024, 3, 6), session=True, retrieval=F.COMPLETE, s34_after=False,
         missing=()):
    """A unit-level PairInput; existence defaults to all 70 bars present minus `missing`."""
    tau = int(dt.datetime(day.year, day.month, day.day, *tau_ny, tzinfo=SRC.NY).timestamp())
    if existence is None and session:
        existence = tuple(k not in set(missing) for k in FX.W)
    return EL.PairInput("c", "SPY", tau, session, SRC.sigma_s(day), s34_after, retrieval, existence)


EMPTY = MarketExceptionRegistry.empty()


# =====================================================================================================================
# 1-2. Trusted admission and provenance
# =====================================================================================================================
def test_admission_through_production_path_binds_the_trusted_snapshot(built, result):
    m = manifest_of(result)
    ts = m["trusted_snapshot"]
    assert ts["acquisition_id"] == AC.ACQUISITION_ID
    assert ts["final_dataset_fingerprint"] == built.verification.final_dataset_fingerprint
    assert ts["manifest_sha256"] == built.verification.manifest_sha256
    assert ts["stage_a"]["calendar_sha256"] == built.universe.calendar_sha256
    assert ts["stage_b_record_sha256"] == built.fixture.trusted.record_sha256
    assert m["profile"] == "synthetic" and m["execution_authorization"] is None
    assert result.stages == list(R.STAGES)


def test_untrusted_fingerprint_is_refused_by_admission(built, tmp_path):
    bad = dataclasses.replace(built.fixture.trusted, final_dataset_fingerprint="sha256:" + "0" * 64)
    res = run_on(built, copy_fixture(built, tmp_path), tmp_path, trusted=bad)
    assert res.status == STOP and res.reasons == ["snapshot_admission_refused"]
    assert manifest_of(res)["verdict"] == STOP and manifest_of(res)["outputs"] == {}


@pytest.mark.parametrize("target", ["projection", "interval_record", "manifest", "binding", "descriptor"])
def test_tampered_snapshot_metadata_is_refused(built, tmp_path, target):
    root = copy_fixture(built, tmp_path)
    lay = INV.Layout(root)
    p = getattr(lay, target)
    p.write_bytes(p.read_bytes().replace(b"\n", b"\n ", 1))
    res = run_on(built, root, tmp_path)
    assert res.status == STOP and res.reasons == ["snapshot_admission_refused"]


def test_unbound_or_wrong_identity_stage_b_record_is_never_trusted(built):
    t = INV.stage_b_record_template(built.verification)
    t[INV.STAGE_B_KEY].update(bound=False, verified_by="x", verification_date="2027-01-16", statement="x")
    import yaml
    with pytest.raises(INV.AcquisitionRefused) as e:
        INV.parse_stage_b_record(yaml.safe_dump(t).encode())
    assert e.value.code == "stage_b_not_bound"
    t[INV.STAGE_B_KEY].update(bound=True, acquisition_id="alpaca-sip-m4v2-acq-v1")
    with pytest.raises(INV.AcquisitionRefused) as e:
        INV.parse_stage_b_record(yaml.safe_dump(t).encode())
    assert e.value.code == "stage_b_identity_mismatch"


def test_profile_pin_must_equal_admitted_snapshot(built):
    profile = SRC.Profile("synthetic", built.root, built.fixture.registry_content_sha256, built.fixture.run01_sha256,
                          AC.ACQUISITION_ID, F.TRUSTED_FINGERPRINT,           # the REAL pin, not this fixture's
                          admit=lambda: INV.admit_for_inventory(built.root, built.fixture.trusted, built.universe),
                          historical_binding=lambda cfg: built.fixture.historical_binding,
                          is_session=lambda d: d not in built.fixture.non_session_dates)
    cfg = R.inherited_config("synthetic", built.fixture.registry_content_sha256)
    with pytest.raises(InventoryStop) as e:
        SRC.read_sources(profile, cfg)
    assert e.value.code == "fingerprint_untrusted"


@pytest.mark.parametrize("change,code", [
    ("registry", "registry_hash_mismatch"),
    ("research_end", "research_end_mismatch"),
    ("run01_hash", "run01_reference_mismatch"),
    ("registry_malformed", "registry_invalid"),
])
def test_input_identity_failures_stop(built, tmp_path, change, code):
    root = copy_fixture(built, tmp_path)
    kw = {}
    if change == "registry":
        kw["registry_content_sha256"] = "f" * 64
    elif change == "research_end":
        (root / F.RESEARCH_CONFIG).write_text("split:\n  research_end: '2026-10-31'\n")
    elif change == "run01_hash":
        kw["run01_sha256"] = dict(built.fixture.run01_sha256, **{"manifest.json": "e" * 64})
    elif change == "registry_malformed":
        (root / F.EXCEPTION_REGISTRY).write_text("entries:\n- id: x\n  classification: unknown_kind\n")
    res = run_on(built, root, tmp_path, **kw)
    assert res.status == STOP and res.reasons == [code]


def test_synthetic_runs_are_refused_inside_the_repository(built, tmp_path):
    fx = dataclasses.replace(built.fixture, root=REPO)
    assert R.run_synthetic_inventory(fx, tmp_path / "o").status == REFUSED
    assert R.run_synthetic_inventory(built.fixture, REPO / "data" / "never").status == REFUSED
    assert not (REPO / "data" / "never").exists()


# =====================================================================================================================
# 3. Metadata-only access: no raw body, no normalized Parquet, no forbidden column
# =====================================================================================================================
def test_no_price_bearing_file_is_opened(built, tmp_path, monkeypatch):
    opened = []
    real_open = io.open

    def spy(file, *a, **k):
        if not isinstance(file, int):
            opened.append(os.path.realpath(os.fspath(file)))
        return real_open(file, *a, **k)
    monkeypatch.setattr(builtins, "open", spy)
    monkeypatch.setattr(io, "open", spy)
    res = R.run_synthetic_inventory(built.fixture, tmp_path / "out")
    assert res.status == GO
    lay = INV.Layout(built.root)
    raw_bodies = [os.path.realpath(lay.raw_dir / s) for s in AC.SYMBOLS]
    normalized = {os.path.realpath(lay.normalized(s)) for s in AC.SYMBOLS}
    assert not any(p.startswith(r + os.sep) for p in opened for r in raw_bodies)
    assert not normalized & set(opened)
    assert os.path.realpath(lay.projection) in opened                     # the timestamp-only projection IS read


def test_guard_refuses_a_price_bearing_open_during_inventory(built, tmp_path):
    lay = INV.Layout(built.root)
    real_admit = lambda: INV.admit_for_inventory(built.root, built.fixture.trusted, built.universe)  # noqa: E731

    def leaky_admit():
        open(lay.normalized("SPY"), "rb").close()                          # a forbidden open
        return real_admit()
    profile = SRC.Profile("synthetic", built.root, built.fixture.registry_content_sha256, built.fixture.run01_sha256,
                          AC.ACQUISITION_ID, built.fixture.trusted.final_dataset_fingerprint, admit=leaky_admit,
                          historical_binding=lambda cfg: built.fixture.historical_binding,
                          is_session=lambda d: d not in built.fixture.non_session_dates)
    res = R._execute(profile, tmp_path / "out", revalidate=None, authorization=None)
    assert res.status == STOP and res.reasons == ["data_access_policy"]


def test_event_reader_refuses_forbidden_columns(built):
    reader = ProjectedParquetReader(built.root / F.EVENT_TABLE, "event_table", EVENT_ALLOWED_COLUMNS, ("surprise_std",))
    for col in ("actual", "spy_ret_5m", "surprise_std"):
        with pytest.raises(ForbiddenColumnRequest):
            reader.read([col])


def test_nyse_session_calendar_works_inside_the_guard():
    with data_access_guard([], [REPO / "data"]):
        is_session = SRC.nyse_is_session([dt.date(2023, 4, 3), dt.date(2023, 4, 12)])
    assert is_session(dt.date(2023, 4, 6)) and not is_session(dt.date(2023, 4, 7))      # Good Friday 2023


# =====================================================================================================================
# 4. Shared tables: byte identity with run-01
# =====================================================================================================================
@pytest.mark.parametrize("name", F.SHARED_TABLES)
def test_shared_table_mismatch_stops(built, tmp_path, name):
    root = copy_fixture(built, tmp_path)
    p = root / F.RUN01_DIR / name
    data = p.read_bytes()
    lines = data.split(b"\n")
    lines[1] = lines[1].replace(b"true", b"false") if b"true" in lines[1] else lines[1] + b"x"
    p.write_bytes(b"\n".join(lines))
    sha = dict(built.fixture.run01_sha256, **{name: O.sha256_bytes(p.read_bytes())})
    res = run_on(built, root, tmp_path, run01_sha256=sha)
    assert res.status == STOP and res.reasons == ["shared_table_mismatch"]


def test_shared_tables_are_byte_identical_to_the_reference(built, result):
    for name in F.SHARED_TABLES:
        assert (result.out_dir / name).read_bytes() == (built.root / F.RUN01_DIR / name).read_bytes()


def test_snapshot_must_be_planned_from_the_shared_calendar(built, tmp_path, monkeypatch):
    real = INV.admit_for_inventory

    def other_calendar(*a, **k):
        adm = real(*a, **k)
        return dataclasses.replace(adm, stage_a=dict(adm.stage_a, calendar_sha256="a" * 64))
    monkeypatch.setattr(INV, "admit_for_inventory", other_calendar)
    res = R.run_synthetic_inventory(built.fixture, tmp_path / "out")
    assert res.status == STOP and res.reasons == ["snapshot_calendar_mismatch"]


# =====================================================================================================================
# 5, 9, 13, 15. Precedence P0-P7 end to end (hand-derived expectations)
# =====================================================================================================================
@pytest.mark.parametrize("name", sorted(FX.SCENARIOS))
def test_scenario_statuses_match_hand_derivation(result, name):
    i, syms, _offs, expected = FX.SCENARIOS[name]
    got = obs_map(result.out_dir)
    for s in syms:
        assert tuple(got[(FX.cid(i), s, d)]["status"] for d in F.DESIGNS) == expected, (name, s)


def test_every_unlisted_session_pair_is_valid_in_every_design(result):
    exp = FX.expected_index_statuses()
    for k, r in obs_map(result.out_dir).items():
        if k not in exp:
            assert r["status"] == F.VALID, k


def test_good_friday_clusters_are_exchange_closed_session_with_boundary_roles(result):
    got = obs_map(result.out_dir)
    for i in FX.NON_SESSION_IDX:
        for s in ("SPY", "QQQ"):
            for d in F.DESIGNS:
                r = got[(FX.cid(i), s, d)]
                assert (r["status"], r["reason"], r["n"]) == (F.EXCHANGE_CLOSED_SESSION, F.EXCHANGE_CLOSED_SESSION, "")
    gf = read_csv(result.out_dir, "good_friday.csv")
    assert {r["cluster_id"] for r in gf} == {FX.cid(i) for i in FX.NON_SESSION_IDX}
    roles = {(r["cluster_id"], r["step_cluster_id"]): r["role"] for r in gf}
    cal = read_csv(result.out_dir, "calendar.csv")
    steps = [c["cluster_id"] for c in cal if c["is_eval_step"] == "true"]
    for i in FX.NON_SESSION_IDX:
        for st in steps:
            role = roles[(FX.cid(i), st)]
            if FX.cid(i) == st:
                assert role == "evaluation_step"
            elif FX.cid(i) > st:
                assert role == "future"
            else:
                assert role == "training" or role.startswith("validation_block_")
    prov = {(r["cluster_id"], r["symbol"]): r for r in read_csv(result.out_dir, "provenance_coverage.csv")}
    assert prov[(FX.cid(10), "SPY")]["retrieval_status"] == F.NO_INTERVAL_NON_SESSION
    assert prov[(FX.cid(20), "SPY")]["retrieval_status"] == F.COMPLETE and prov[(FX.cid(20), "SPY")]["n_bars"] == "70"


def test_later_failures_are_recorded_but_counted_once(result):
    r = obs_map(result.out_dir)[(FX.cid(40), "QQQ", F.A_PRIME)]
    assert r["status"] == F.PROVIDER_GAP_IN_WINDOW
    assert r["reason"] == "provider_gap_in_window:syn-gap-F;insufficient_market_window:10|11"
    summary = read_csv(result.out_dir, "status_summary.csv")
    total = sum(int(x["n_observations"]) for x in summary if x["design"] == F.A_PRIME)
    cal = read_csv(result.out_dir, "calendar.csv")
    n_obs = sum(len(c["families_present"].split(";")) for c in cal) * 2 * len(F.DECISION_AGES)
    assert total == n_obs                                                   # every observation exactly once


def test_research_end_cutoff_and_unplaceable_accounting(result):
    m = manifest_of(result)
    assert m["accounting"]["after_research_end"] == 1 and m["accounting"]["unplaceable"] == 2
    assert m["accounting"]["out_of_scope_events"] == 1
    cal = read_csv(result.out_dir, "calendar.csv")
    assert all(c["ny_date"] <= "2026-09-30" for c in cal) and len(cal) == FX.N_CLUSTERS
    assert {r["reason"] for r in read_csv(result.out_dir, "unplaceable.csv")} == {   # v1 order: null instant first
        "release_timestamp_null", "release_timestamp_not_minute_aligned"}


def test_existing_bar_inside_a_no_bar_exception_stops(tmp_path):
    entries = FX.scenario_registry_entries() + [FX._entry("syn-gap-over-bar", "provider_gap", 20, 3, 4, symbols=("SPY",))]
    b = FX.build(tmp_path / "root", registry_entries=entries)
    res = R.run_synthetic_inventory(b.fixture, tmp_path / "out")
    assert res.status == STOP and res.reasons == ["existing_bar_in_exception"]


# =====================================================================================================================
# 5-8, 11, 13. Unit-level precedence, references and boundaries (hand-checkable)
# =====================================================================================================================
def test_p1_provisional_and_p2_retrieval_incomplete():
    p = pair(s34_after=True)
    assert all(EL.evaluate(p, d, EMPTY).status == F.PROVISIONAL for d in F.DESIGNS)
    q = pair(retrieval="INCOMPLETE")
    for d in F.DESIGNS:
        o = EL.evaluate(q, d, EMPTY)
        assert o.status == F.RETRIEVAL_INCOMPLETE and o.reason == "retrieval_incomplete:INCOMPLETE"


def test_policy_c_retrieval_undeterminable_stops():
    with pytest.raises(InventoryStop) as e:
        EL.evaluate(EL.PairInput("c", "SPY", 0, True, -10 ** 9, False, F.COMPLETE, None), F.DESIGN_C, EMPTY)
    assert e.value.code == "retrieval_undeterminable"
    with pytest.raises(InventoryStop) as e:
        EL.evaluate(EL.PairInput("c", "SPY", 0, False, -10 ** 9, False, F.COMPLETE, (True,) * 70), F.DESIGN_C, EMPTY)
    assert e.value.code == "retrieval_undeterminable"


@pytest.mark.parametrize("g,k,present,expected", [
    (4, 0, [-5], -5), (4, 0, [-6], None), (4, 0, [-1, -5], -1), (0, 0, [-1], -1), (0, 0, [-2], None),
    (4, -30, [-35], -35), (4, -30, [-31, -35], -31), (4, -30, [-30], None), (0, -30, [-31], -31), (0, -30, [-32], None),
])
def test_reference_boundaries(g, k, present, expected):
    p = pair(existence=tuple(x in present for x in FX.W))
    assert EL.j_star(p, k, g) == expected
    assert EL.age(k, expected) == (None if expected is None else (k - 1) - expected)


def test_reference_never_precedes_the_session_start():
    # tau = 04:03 NY: s(-4) = 03:59 < sigma = 04:00, so only j in {-3, -2, -1} are admissible at k = 0.
    p = pair(tau_ny=(4, 3), existence=tuple(x == -4 for x in FX.W))
    assert EL.j_star(p, 0, 4) is None
    p = pair(tau_ny=(4, 3), existence=tuple(x == -3 for x in FX.W))
    assert EL.j_star(p, 0, 4) == -3
    full = pair(tau_ny=(4, 3))
    assert EL.evaluate(full, F.DESIGN_C, EMPTY).status == F.STALE_REFERENCE   # no R-30 at or after 04:00


@pytest.mark.parametrize("k", F.K_END)
def test_each_endpoint_offset_is_required_by_b_and_c(k):
    p = pair(missing=(k,))
    for d in (F.DESIGN_B, F.DESIGN_C):
        o = EL.evaluate(p, d, EMPTY)
        assert o.status == F.INSUFFICIENT_ENDPOINT and o.reason.startswith(f"{F.INSUFFICIENT_ENDPOINT}:{k}")
    assert EL.evaluate(p, F.A_PRIME, EMPTY).status == F.INSUFFICIENT_MARKET_WINDOW


@pytest.mark.parametrize("k", [k for k in range(1, 35) if k not in F.K_END])
def test_non_endpoint_post_release_minutes_are_not_required(k):
    p = pair(missing=(k,))
    assert EL.evaluate(p, F.DESIGN_B, EMPTY).status == F.VALID
    assert EL.evaluate(p, F.DESIGN_C, EMPTY).status == F.VALID
    assert EL.evaluate(p, F.A_PRIME, EMPTY).status == F.INSUFFICIENT_MARKET_WINDOW


@pytest.mark.parametrize("gap,ok", [(5, True), (6, False)])
def test_maximum_internal_gap_is_g_plus_one(gap, ok):
    missing = tuple(range(-20, -20 + gap - 1))                       # bars -21 and -20+gap-1 are gap apart
    o = EL.evaluate(pair(missing=missing), F.DESIGN_C, EMPTY)
    assert o.largest_gap == gap and (o.status == F.VALID) == ok
    assert EL.evaluate(pair(missing=missing), F.DESIGN_B, EMPTY).status == F.INSUFFICIENT_VOLATILITY_COVERAGE


def test_g0_requires_the_complete_pre_release_chain():
    assert EL.evaluate(pair(), F.DESIGN_B, EMPTY).n == 30
    o = EL.evaluate(pair(missing=(-15,)), F.DESIGN_B, EMPTY)
    assert o.status == F.INSUFFICIENT_VOLATILITY_COVERAGE and o.reason.endswith("max_gap|n_min")
    assert EL.evaluate(pair(missing=(-15,)), F.DESIGN_C, EMPTY).status == F.VALID


def test_examined_region_includes_l_g_only_for_design_c():
    assert EL.examined_region(F.A_PRIME, None) == (-31, 34)
    assert EL.examined_region(F.DESIGN_B, None) == (-31, 34)
    assert EL.examined_region(F.DESIGN_C, -31) == (-31, 34)
    assert EL.examined_region(F.DESIGN_C, -34) == (-34, 34)
    assert EL.examined_region(F.DESIGN_C, None) == (-35, 34)                 # labelling region [-31-G, -32]


def _registry(*entries):
    import yaml
    return MarketExceptionRegistry.from_dict(yaml.safe_load(FX.registry_bytes(entries)))


def test_integrity_stop_examines_only_bars_of_the_examined_region():
    p = pair()                                                     # all bars present; tau = 2024-03-06 08:30 NY
    tau = p.tau_s

    def entry(k0, k1):
        a, b = tau + 60 * k0, tau + 60 * k1
        e = FX._entry("u", "market_wide_halt", 0, 0, 1, symbols=("*",), provider="*", feed="*")
        la, lb = dt.datetime.fromtimestamp(a, tz=SRC.NY), dt.datetime.fromtimestamp(b, tz=SRC.NY)
        e.update(date=la.date().isoformat(), start_local=la.strftime("%H:%M"), end_local=lb.strftime("%H:%M"),
                 start_utc=FX.utc_text(a), end_utc=FX.utc_text(b))
        return e
    # [-35, -30) intersects F at -31: bars -31 (in region, inside the entry) -> STOP for every design
    with pytest.raises(InventoryStop) as e:
        EL.evaluate(p, F.DESIGN_C, _registry(entry(-35, -30)))
    assert e.value.code == "existing_bar_in_exception"
    # [-35, -31) does not intersect F (end = s(-31)): never evaluated, although bars -35..-32 lie inside it
    for d in F.DESIGNS:
        assert EL.evaluate(p, d, _registry(entry(-35, -31))).status == F.VALID
    # discriminating case: [-35, -30) intersects F, but its only existing bars (-35..-32) lie below A'/B's region F
    # (-31 missing). Not examined for A' and B (status P4); for C, j*(-30) = -32 puts bar -32 in region -> STOP.
    q = pair(missing=(-31,))
    halt = _registry(entry(-35, -30))
    for d in (F.A_PRIME, F.DESIGN_B):
        o = EL.evaluate(q, d, halt)
        assert o.status == F.HALT_OR_NO_TRADE and o.reason.startswith("halt_or_no_trade_in_window:u")
    with pytest.raises(InventoryStop) as e:
        EL.evaluate(q, F.DESIGN_C, halt)
    assert e.value.code == "existing_bar_in_exception"


def test_nesting_violation_stops():
    o = lambda st, d: EL.Observation("c", "SPY", d, st, st)  # noqa: E731
    ok = {("c", "SPY", F.A_PRIME): o("valid", F.A_PRIME), ("c", "SPY", F.DESIGN_B): o("valid", F.DESIGN_B),
          ("c", "SPY", F.DESIGN_C): o("valid", F.DESIGN_C)}
    EL.check_nesting(ok)
    for d in (F.DESIGN_B, F.DESIGN_C):
        bad = dict(ok)
        bad[("c", "SPY", d)] = o(F.STALE_REFERENCE, d)
        with pytest.raises(InventoryStop) as e:
            EL.check_nesting(bad)
        assert e.value.code == "nesting_violation"


# =====================================================================================================================
# 12. Independent oracle (coverage-property formulation of §R) on random existence patterns
# =====================================================================================================================
def oracle(existence, design, sigma_ok=lambda j: True):
    E = dict(zip(FX.W, existence))
    if design == F.A_PRIME:
        return F.VALID if all(E[k] for k in range(-31, 35)) else F.INSUFFICIENT_MARKET_WINDOW
    g = F.G_OF[design]
    if not all(E[k] for k in F.K_END):
        return F.INSUFFICIENT_ENDPOINT

    def asof_age(k):                                     # age of the most recent admissible bar before instant k
        for j in range(k - 1, k - 2 - g, -1):
            if E[j] and sigma_ok(j):
                return (k - 1) - j
        return None
    if asof_age(0) is None or asof_age(-30) is None:
        return F.STALE_REFERENCE
    covered = all(asof_age(k) is not None for k in range(-30, 1))   # §R coverage property (conditions 1-3)
    n = sum(1 for j in range(-30, 0) if E[j])                       # n = |J| - 1 = number of bars in [-30, -1]
    return F.VALID if covered and n >= F.N_MIN[g] else F.INSUFFICIENT_VOLATILITY_COVERAGE


def test_eligibility_agrees_with_an_independent_oracle_and_nests():
    rnd = random.Random(20261101)
    for trial in range(4000):
        p_keep = rnd.choice((0.55, 0.75, 0.9, 0.97, 1.0))
        existence = tuple(rnd.random() < p_keep for _ in FX.W)
        if trial % 7 == 0:                                            # long pre-release holes
            lo = rnd.randint(-35, -6)
            existence = tuple(False if lo <= k < lo + rnd.randint(1, 8) else e for k, e in zip(FX.W, existence))
        p = pair(existence=existence)
        obs = {(p.cluster_id, p.symbol, d): EL.evaluate(p, d, EMPTY) for d in F.DESIGNS}
        for d in F.DESIGNS:
            assert obs[(p.cluster_id, p.symbol, d)].status == oracle(existence, d), (trial, d)
        EL.check_nesting(obs)


# =====================================================================================================================
# 10. CPI / Core CPI shared clusters
# =====================================================================================================================
def test_cpi_and_core_cpi_share_one_cluster_and_one_bar_status(result):
    cal = read_csv(result.out_dir, "calendar.csv")
    cpi = [c for c in cal if c["group"] == "CPI"]
    assert len({c["cluster_id"] for c in cal}) == len(cal) == FX.N_CLUSTERS
    assert sum(c["families_present"] == "CPI_MOM;CORE_CPI_MOM" for c in cpi) == len(cpi) - 1
    assert [c["families_present"] for c in cpi if c["cluster_id"] == FX.cid(FX.CPI_WITHOUT_CORE_IDX)] == ["CPI_MOM"]
    pe = read_csv(result.out_dir, "panel_eligibility.csv")
    fam = {(r["cluster_id"], r["event_family"]): r["family_ok"] == "true" for r in read_csv(result.out_dir, "family_status.csv")}
    bar_c = {(r["cluster_id"], r["symbol"]): r["status"] for r in read_csv(result.out_dir, "bar_status_C.csv")}
    for r in pe:
        assert (r["panel_ok"] == "true") == (fam[(r["cluster_id"], r["event_family"])]
                                             and bar_c[(r["cluster_id"], r["symbol"])] == F.VALID)
    assert not fam[(FX.cid(5), "CPI_MOM")] and fam[(FX.cid(5), "CORE_CPI_MOM")]
    assert not fam[(FX.cid(7), "CORE_CPI_MOM")] and not fam[(FX.cid(8), "NFP")]


# =====================================================================================================================
# 14. §AB contract (inherited thresholds) at hand-checkable boundaries
# =====================================================================================================================
def _mini_calendar(n_before: int, n_after: int):
    cfg = R.inherited_config("synthetic", "0" * 64)
    events, i = [], 0
    for grp, fams in (("NFP", ("NFP",)), ("CPI", ("CPI_MOM", "CORE_CPI_MOM"))):
        for j in range(n_before + n_after):
            d = (dt.date(2022, 12, 28) - dt.timedelta(days=7 * (n_before - j))) if j < n_before else \
                (dt.date(2023, 1, 4) + dt.timedelta(days=7 * (j - n_before)))
            hour = 8 if grp == "NFP" else 9
            t = dt.datetime(d.year, d.month, d.day, hour, 30, tzinfo=SRC.NY)
            ns = int(t.timestamp()) * 1_000_000_000
            for f in fams:
                events.append(V1CAL.Event(f"{f}-{i}", f, grp, d.isoformat(), V1CAL.format_instant(ns), ns, True,
                                          "usable", "", "ok", True))
                i += 1
    cal = V1CAL.build_calendar(events, cfg)
    return cal, cfg, V1T.render_boundaries(V1CAL.compute_boundaries(cal.clusters, cfg))


@pytest.mark.parametrize("n_before,n_after,invalid_spy,expect", [
    (24, 24, 0, (GO, "GO-ELIGIBLE", "GO-ELIGIBLE")),
    (23, 24, 0, (NOGO, "NO GO", "QQQ-INFEASIBLE")),               # n_train 23 < 24
    (24, 23, 0, (NOGO, "NO GO", "QQQ-INFEASIBLE")),               # n_eval 23 < 24
    (24, 24, 1, (NOGO, "NO GO", "GO-ELIGIBLE")),                  # one SPY training cluster invalid -> 23
])
def test_ab_contract_boundaries(n_before, n_after, invalid_spy, expect):
    cal, cfg, bcsv = _mini_calendar(n_before, n_after)
    status = {(c.cluster_id, s): F.VALID for c in cal.clusters for s in ("SPY", "QQQ")}
    for c in [c for c in cal.clusters if not c.is_eval_step][:invalid_spy]:
        for cc in cal.clusters:
            if cc.instant_ns == c.instant_ns or (cc.group != c.group and abs(cc.instant_ns - c.instant_ns) < 4e12):
                status[(cc.cluster_id, "SPY")] = F.STALE_REFERENCE
    res = R.design_c_panels(cal, status, bcsv, cfg)
    spy = {p.panel_verdict for p in res["panels"] if p.symbol == "SPY"}
    qqq = {p.panel_verdict for p in res["panels"] if p.symbol == "QQQ"}
    assert (res["verdict"], spy.pop() if len(spy) == 1 else "mixed", qqq.pop() if len(qqq) == 1 else "mixed") == expect
    first = [r for r in res["counts"] if r.family == "NFP" and r.symbol == "QQQ"][0]
    assert first.n_train == n_before and first.n_fold1_train == n_before - n_before // 2      # v1 §4.3 (3)
    assert sum(first.n_val) == n_before // 2 and max(first.n_val) - min(first.n_val) <= 1


def test_fold_roles_are_shared_by_both_symbols_and_all_cpi_labels(result):
    counts = read_csv(result.out_dir, "counts.csv")
    by = {(r["event_family"], r["symbol"], r["step_cluster_id"]): r for r in counts}
    for (f, s, step), r in by.items():
        assert r["contract_ok"] in ("true", "false")
    blocks = read_csv(result.out_dir, "boundaries.csv")
    assert {b["group"] for b in blocks} == {"CPI", "NFP"}
    assert all(int(b["block"]) in (1, 2, 3, 4) for b in blocks)


# =====================================================================================================================
# 16-17. §AH outputs, serialization, fingerprints and byte-identical reruns
# =====================================================================================================================
def test_output_set_headers_and_serialization(result):
    names = sorted(os.listdir(result.out_dir))
    assert names == sorted(O.OUTPUT_FILES)
    from src.research.predictive_value.inventory.serialize import HEADERS as V1H
    for name in O.CSV_FILES:
        data = (result.out_dir / name).read_bytes()
        assert data.endswith(b"\n") and b"\r" not in data and not data.startswith(b"\xef\xbb\xbf")
        header = data.split(b"\n", 1)[0].decode()
        assert header == ",".join(O.HEADERS.get(name) or V1H[name])
        for line in data.decode().splitlines()[1:]:
            assert '"' not in line
            for fld in line.split(","):
                assert not ("." in fld and fld.replace(".", "").replace("-", "").isdigit()), (name, fld)   # no floats
    m = manifest_of(result)
    raw = (result.out_dir / O.MANIFEST).read_bytes()
    assert raw == O.json_bytes(m)
    for name in O.CSV_FILES:
        assert m["outputs"][name] == O.sha256_bytes((result.out_dir / name).read_bytes())
    assert m["estar_fingerprint"] == O.estar_fingerprint(m["outputs"]) and m["estar_id"] == O.estar_id(m["estar_fingerprint"])
    assert m["estar_id"].startswith("Estar-v2-") and m["nesting_verified"] is True
    assert m["protocol"] == {"tag": "m4-v2-methodology-protocol", "commit": AC.METHODOLOGY_COMMIT}
    assert O.MANIFEST not in m["outputs"] and m["estar_fingerprint"] not in json.dumps(m["outputs"])


def test_existence_c_lists_exactly_the_design_c_valid_pairs(result):
    ex = read_csv(result.out_dir, "existence_C.csv")
    valid = {(r["cluster_id"], r["symbol"]) for r in read_csv(result.out_dir, "bar_status_C.csv") if r["status"] == F.VALID}
    assert {(r["cluster_id"], r["symbol"]) for r in ex} == valid
    row = [r for r in ex if (r["cluster_id"], r["symbol"]) == (FX.cid(28), "SPY")][0]
    assert row["existence"] == "".join("1" if k in FX.SPARSE_N15 else "0" for k in FX.W)


def test_cross_version_reconciliation_rows(result):
    rows = read_csv(result.out_dir, "cross_version_reconciliation.csv")
    keyed = {(r["cluster_id"], r["symbol"]): r for r in rows}
    r = keyed[(FX.cid(20), "SPY")]                           # old data lacks -10; new snapshot complete
    assert (r["old_status"], r["new_status"]) == ("insufficient_market_window", "valid")
    assert r["old_existence"][-10 + 35] == "0" and r["new_existence"] == "1" * 70
    assert (r["old_dataset_id"], r["new_dataset_id"]) == (F.HISTORICAL_DATASET_ID, AC.ACQUISITION_ID)
    assert r["explanation"] == "unknown"
    for i in FX.NON_SESSION_IDX:
        assert keyed[(FX.cid(i), "SPY")]["new_status"] == F.EXCHANGE_CLOSED_SESSION
        assert keyed[(FX.cid(i), "SPY")]["new_existence"] == "0" * 70          # no interval: no bar in the snapshot
    assert (FX.cid(21), "SPY") not in keyed and len(rows) == 21


def test_reruns_are_byte_identical(built, result, tmp_path):
    again = R.run_synthetic_inventory(built.fixture, tmp_path / "again")
    assert again.status == GO
    for name in O.OUTPUT_FILES:
        assert (again.out_dir / name).read_bytes() == (result.out_dir / name).read_bytes(), name


def test_independently_built_fixture_gives_identical_outputs(result, tmp_path):
    b = FX.build(tmp_path / "root2")
    res = R.run_synthetic_inventory(b.fixture, tmp_path / "out2")
    for name in O.OUTPUT_FILES:
        assert (res.out_dir / name).read_bytes() == (result.out_dir / name).read_bytes(), name


def test_outputs_are_never_overwritten(built, result):
    res = R.run_synthetic_inventory(built.fixture, result.out_dir)
    assert res.status == "EXECUTION-FAILED" and res.reasons == ["output_exists"]


# =====================================================================================================================
# 18. Malformed inputs and unexpected columns
# =====================================================================================================================
def test_missing_event_column_stops(tmp_path):
    b = FX.build(tmp_path / "root", drop_event_column="event_status")
    res = R.run_synthetic_inventory(b.fixture, tmp_path / "out")
    assert res.status == STOP and res.reasons == ["unexpected_schema"]


def test_wrong_typed_historical_bars_stop(built, tmp_path):
    import pyarrow as pa
    import pyarrow.parquet as pq
    root = copy_fixture(built, tmp_path)
    p = root / F.HISTORICAL_BARS_TEMPLATE.format(symbol="SPY", year=2022)
    pq.write_table(pa.table({"timestamp_utc": pa.array([1, 2]), "symbol": pa.array(["SPY", "SPY"])}), p)
    res = run_on(built, root, tmp_path)
    assert res.status == STOP and res.reasons == ["historical_identity_mismatch"]   # identity before schema
    cfg = R.inherited_config("synthetic", built.fixture.registry_content_sha256)
    rebound = FX.historical_binding(root, cfg)                       # even if (wrongly) re-bound, the schema stops
    res = R.run_synthetic_inventory(dataclasses.replace(built.fixture, root=root, historical_binding=rebound),
                                    tmp_path / "out2")
    assert res.status == STOP and res.reasons == ["unexpected_schema"]


def test_unknown_design_and_out_of_window_offsets_stop():
    with pytest.raises(InventoryStop):
        EL.evaluate(pair(), "D", EMPTY)
    with pytest.raises(InventoryStop):
        pair().E(35)


# =====================================================================================================================
# Real execution boundary (never executed): refusal before any input is read
# =====================================================================================================================
def test_real_inventory_is_refused_without_a_committed_authorization(tmp_path, monkeypatch):
    opened = []
    real_open = io.open
    monkeypatch.setattr(builtins, "open", lambda f, *a, **k: (opened.append(os.fspath(f)), real_open(f, *a, **k))[1])
    for path in (None, REPO / F.AUTHORIZATION_PATH, tmp_path / "auth.yaml"):
        res = R.run_real_inventory(tmp_path / "out", path)
        assert res.status == REFUSED and res.reasons in (["authorization_missing"], ["authorization_location"])
    assert not any("/data/" in p for p in opened)
    assert not (tmp_path / "out").exists() and not (REPO / F.REAL_OUTPUT_DIR).exists()


def test_record_outside_canonical_location_is_refused(tmp_path):
    p = tmp_path / "auth.yaml"
    p.write_text("m4v2_inventory_authorization: {}\n")
    with pytest.raises(ExecutionRefused) as e:
        AUTH.authorize_real(p, REPO, REPO / F.REAL_OUTPUT_DIR)
    assert e.value.code == "authorization_location"


def _record(**over):
    rec = {"authorized": True, "inventory_scope": F.INVENTORY_SCOPE, "acquisition_id": F.TRUSTED_ACQUISITION_ID,
           "final_dataset_fingerprint": F.TRUSTED_FINGERPRINT, "stage_b_record_sha256": "1" * 64,
           "methodology": AUTH.expected_methodology(), "recovery_amendment": dict(F.RECOVERY_AMENDMENT),
           "inventory_code_sha256": "2" * 64, "inventory_test_sha256": "3" * 64, "third_party_versions": {"python": "3"},
           "output_dir": F.REAL_OUTPUT_DIR, "approved_by": "owner", "approval_date": "2026-11-01",
           "expires_on": "2026-11-05", "statement": "s"}
    rec.update(over)
    return rec


@pytest.mark.parametrize("over,code", [
    ({"authorized": False}, "authorization_not_granted"),
    ({"inventory_scope": "x"}, "inventory_scope_mismatch"),
    ({"acquisition_id": "alpaca-sip-m4v2-acq-v1"}, "trusted_snapshot_mismatch"),
    ({"final_dataset_fingerprint": "sha256:" + "0" * 64}, "trusted_snapshot_mismatch"),
    ({"output_dir": "data/reports/elsewhere"}, "output_dir_mismatch"),
    ({"expires_on": "2026-12-31"}, "authorization_schema"),
    ({"approval_date": "2026-11-03"}, "authorization_not_yet_valid"),
    ({"expires_on": "2026-11-01", "approval_date": "2026-10-30"}, "authorization_expired"),
])
def test_record_field_checks(over, code):
    rec = _record(**over)
    today = dt.date(2026, 11, 2)
    with pytest.raises(ExecutionRefused) as e:
        AUTH.check_record_fields(rec, today)
    assert e.value.code == code
    AUTH.check_record_fields(_record(), today)


def test_strict_record_schema():
    import yaml
    good = yaml.safe_dump({AUTH.AUTH_KEY: _record()}).encode()
    assert AUTH.parse_record(good)["authorized"] is True
    for bad in (yaml.safe_dump({AUTH.AUTH_KEY: dict(_record(), extra=1)}).encode(),
                yaml.safe_dump({"other": _record()}).encode(), good + b"m4v2_inventory_authorization: {}\n"):
        with pytest.raises(ExecutionRefused):
            AUTH.parse_record(bad)


def test_cli_has_no_default_action_and_real_is_refused():
    py = sys.executable
    env = {k: v for k, v in os.environ.items() if k not in AC.CREDENTIAL_ENV_VARS}
    out = subprocess.run([py, "-W", "ignore", "scripts/run_m4v2_inventory.py"], cwd=REPO, capture_output=True,
                         text=True, env=env)
    assert out.returncode == 2
    out = subprocess.run([py, "-W", "ignore", "scripts/run_m4v2_inventory.py", "real", "--authorization",
                          F.AUTHORIZATION_PATH], cwd=REPO, capture_output=True, text=True, env=env)
    assert out.returncode == 3 and "authorization_missing" in out.stderr
    assert not (REPO / F.REAL_OUTPUT_DIR).exists()


# =====================================================================================================================
# Reuse evidence and frozen constants
# =====================================================================================================================
def test_frozen_constants_transcribe_the_protocol():
    assert F.K_END == (0, 4, 5, 9, 14, 19, 29, 34) and F.WINDOW == (-35, 34) and F.F_REGION == (-31, 34)
    assert F.G_OF == {"B": 0, "C": 4} and F.N_MIN == {0: 30, 4: 15} and F.CONFIRMATORY_DESIGN == "C"
    assert F.INHERITED_THRESHOLDS == {"n_min_train": 24, "min_fold1_train": 12, "min_val_block": 2, "n_folds": 4,
                                      "min_n_eval": 24}
    assert F.REGISTRY_CONTENT_SHA256.startswith("12ec83cf") and F.RUN01_SHA256["boundaries.csv"].startswith("00fea228")
    assert F.TRUSTED_FINGERPRINT == "sha256:5c590db758c9c5086c4c870ae8380aa6291a8e72381e6dcef80fe7adf6bb54b1"
    cfg = R.inherited_config("synthetic", "0" * 64)
    assert cfg.target_completion_minutes == 35 and cfg.families == ("CPI_MOM", "CORE_CPI_MOM", "NFP")
    assert cfg.evaluation_start == dt.datetime(2023, 1, 1, 5, tzinfo=dt.timezone.utc)


@pytest.mark.skipif(not (REPO / F.RUN01_DIR / "manifest.json").is_file(), reason="run-01 manifest not present locally")
def test_reused_m4v1_code_is_byte_identical_to_the_code_that_produced_run01():
    """The reused v1 calendar, boundary, family, step-count, serialization and access code is exactly the code
    fingerprinted in the run-01 manifest (metadata only; no inventory input is read)."""
    import hashlib
    m = json.loads((REPO / F.RUN01_DIR / "manifest.json").read_bytes())
    files = {f["path"]: f["sha256"] for f in m["code_fingerprint"]["behavior_code"]["files"]}
    from src.research.m4v2_inventory import provenance as P
    reused = [p for p in P.behavior_files(REPO)
              if p.startswith("src/research/predictive_value/") or p.startswith("src/data/") or p == "src/__init__.py"]
    assert "src/research/predictive_value/inventory/calendar.py" in reused and "src/data/market_exceptions.py" in reused
    for p in reused:                       # every reused v1 / registry file was fingerprinted by run-01, unchanged
        assert p in files, p
        assert hashlib.sha256((REPO / p).read_bytes()).hexdigest() == files[p], p


def test_provenance_closure_covers_every_imported_local_module():
    from src.research.m4v2_inventory import provenance as P
    closure = set(P.behavior_files(REPO))
    import importlib
    for mod in ("runner", "authorization", "sources", "outputs", "eligibility", "provenance", "frozen"):
        importlib.import_module(f"src.research.m4v2_inventory.{mod}")
    loaded = {Path(m.__file__).resolve().relative_to(REPO).as_posix() for m in list(sys.modules.values())
              if getattr(m, "__file__", None) and str(m.__file__).startswith(str(REPO / "src"))
              and (m.__name__.startswith("src.research.m4v2_inventory") or m.__name__.startswith("src.data")
                   or m.__name__.startswith("src.research.predictive_value"))}
    assert loaded <= closure, loaded - closure


# =====================================================================================================================
# D14-IMPL-CORRECTION A: historical (policy-B) identities from the independent C3 binding
# =====================================================================================================================
def _hist_path(symbol, year):
    return F.HISTORICAL_BARS_TEMPLATE.format(symbol=symbol, year=year)


def _rewrite_historical(path: Path, drop_one=False, shift_minutes=0):
    """Rewrite a synthetic historical year file (timestamps re-read through the projected reader only)."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    t = pq.read_table(path, columns=["timestamp_utc", "symbol"])
    ts = t.column("timestamp_utc").to_pylist()
    if drop_one:
        ts = ts[:5] + ts[6:]
    ts = [x + dt.timedelta(minutes=shift_minutes) for x in ts]
    n = len(ts)
    pq.write_table(pa.table({"timestamp_utc": pa.array(ts, type=pa.timestamp("us", tz="UTC")),
                             "symbol": pa.array([t.column("symbol")[0].as_py()] * n, type=pa.string()),
                             "open": pa.array([1.0] * n), "close": pa.array([1.0] * n),
                             "volume": pa.array([1] * n, type=pa.int64())}), path)


def test_codex_counterexample_historical_timestamp_removal_stops(built, tmp_path):
    """Codex: remove one historical SPY timestamp; run-01 references and the trusted snapshot unchanged."""
    root = copy_fixture(built, tmp_path)
    p = root / _hist_path("SPY", 2022)
    before = O.sha256_bytes(p.read_bytes())
    _rewrite_historical(p, drop_one=True)
    assert O.sha256_bytes(p.read_bytes()) != before
    res = run_on(built, root, tmp_path)
    assert res.status == STOP and res.reasons == ["historical_identity_mismatch"] and res.status != GO
    m = manifest_of(res)
    assert m["verdict"] == STOP and m["outputs"] == {} and m["historical_binding"] is None
    assert not (res.out_dir / "cross_version_reconciliation.csv").exists()


@pytest.mark.parametrize("symbol", ["SPY", "QQQ"])
def test_modified_historical_file_stops(built, tmp_path, symbol):
    root = copy_fixture(built, tmp_path)
    p = root / _hist_path(symbol, 2023)
    p.write_bytes(p.read_bytes() + b"\0")
    res = run_on(built, root, tmp_path)
    assert res.status == STOP and res.reasons == ["historical_identity_mismatch"]


def test_missing_bound_historical_file_stops(built, tmp_path):
    root = copy_fixture(built, tmp_path)
    (root / _hist_path("QQQ", 2016)).unlink()
    res = run_on(built, root, tmp_path)
    assert res.status == STOP and res.reasons == ["missing_input_file"]


def test_valid_looking_file_from_another_dataset_stops(built, tmp_path):
    root = copy_fixture(built, tmp_path)
    _rewrite_historical(root / _hist_path("SPY", 2024), shift_minutes=1)      # same schema, other content
    res = run_on(built, root, tmp_path)
    assert res.status == STOP and res.reasons == ["historical_identity_mismatch"]


@pytest.mark.parametrize("change", ["file_digest", "path_set", "descriptor_digest", "descriptor_fingerprint"])
def test_incorrect_expected_historical_identity_stops(built, tmp_path, change):
    root = copy_fixture(built, tmp_path)
    hb = built.fixture.historical_binding
    if change == "file_digest":
        hb = dataclasses.replace(hb, files=dict(hb.files, **{_hist_path("SPY", 2021): "0" * 64}))
    elif change == "path_set":
        files = dict(hb.files)
        files.pop(_hist_path("QQQ", 2026))
        hb = dataclasses.replace(hb, files=files)
    elif change == "descriptor_digest":
        hb = dataclasses.replace(hb, descriptor_sha256="0" * 64)
    elif change == "descriptor_fingerprint":
        FX.write_historical_descriptor(root, fingerprint="sha256:" + "9" * 64)
        cfg = R.inherited_config("synthetic", built.fixture.registry_content_sha256)
        hb = FX.historical_binding(root, cfg)                     # descriptor digest matches, fingerprint does not
    res = R.run_synthetic_inventory(dataclasses.replace(built.fixture, root=root, historical_binding=hb),
                                    tmp_path / "out")
    expected = "historical_binding_invalid" if change == "path_set" else "historical_identity_mismatch"
    assert res.status == STOP and res.reasons == [expected]


def test_c3_binding_is_read_from_the_committed_record_and_pinned():
    """The real binding: git objects of the pinned commit, never the working tree (metadata only; no data read)."""
    import hashlib
    import yaml
    cfg = R.inherited_config("real", F.REGISTRY_CONTENT_SHA256)
    hb = SRC.load_c3_binding(REPO, cfg)
    blob = subprocess.run(["git", "show", f"{F.C3_AUTHORIZATION['commit']}:{F.C3_AUTHORIZATION['path']}"], cwd=REPO,
                          capture_output=True, check=True).stdout
    assert hashlib.sha256(blob).hexdigest() == F.C3_AUTHORIZATION["sha256"] == hb.source_sha256
    bound = yaml.safe_load(blob)["m4_timestamp_audit_authorization"]["expected_input_byte_sha256"]
    assert len(hb.files) == 22 and all(bound[k] == v for k, v in hb.files.items())
    assert tuple(sorted(hb.files)) == SRC.expected_historical_paths(cfg)
    assert hb.descriptor_sha256 == bound[F.HISTORICAL_DESCRIPTOR]
    assert (hb.dataset_id, hb.dataset_fingerprint) == (F.HISTORICAL_DATASET_ID, F.HISTORICAL_FINGERPRINT)


@pytest.mark.parametrize("change,code", [
    ({"sha256": "0" * 64}, "historical_binding_mismatch"),
    ({"commit": "f" * 40}, "historical_binding_unavailable"),
    ({"path": "config/does_not_exist.yaml"}, "historical_binding_unavailable"),
])
def test_incorrect_c3_identity_stops(monkeypatch, change, code):
    monkeypatch.setattr(F, "C3_AUTHORIZATION", dict(F.C3_AUTHORIZATION, **change))
    with pytest.raises(InventoryStop) as e:
        SRC.load_c3_binding(REPO, R.inherited_config("real", F.REGISTRY_CONTENT_SHA256))
    assert e.value.code == code


def test_c3_record_with_a_different_path_set_or_run01_reference_is_invalid():
    import yaml
    cfg = R.inherited_config("real", F.REGISTRY_CONTENT_SHA256)
    blob = subprocess.run(["git", "show", f"{F.C3_AUTHORIZATION['commit']}:{F.C3_AUTHORIZATION['path']}"], cwd=REPO,
                          capture_output=True, check=True).stdout
    for mutate in ("drop_file", "extra_file", "run01"):
        raw = yaml.safe_load(blob)
        h = raw["m4_timestamp_audit_authorization"]["expected_input_byte_sha256"]
        if mutate == "drop_file":
            h.pop(_hist_path("SPY", 2019))
        elif mutate == "extra_file":
            h[_hist_path("SPY", 2015)] = "0" * 64
        else:
            h[f"{F.RUN01_DIR}/bar_status.csv"] = "0" * 64
        with pytest.raises(InventoryStop) as e:
            SRC.binding_from_record(yaml.safe_dump(raw).encode(), cfg, "p", "0" * 40, "0" * 64)
        assert e.value.code == "historical_binding_invalid", mutate


def test_verified_binding_is_recorded_and_cited_as_historical_provenance(built, result):
    m = manifest_of(result)
    hb = built.fixture.historical_binding
    assert m["historical_binding"] == hb.record()
    inputs = {r["path"]: r for r in m["inputs"]}
    for rel, sha in hb.files.items():
        assert inputs[rel]["byte_sha256"] == inputs[rel]["bound_sha256"] == sha
    for r in read_csv(result.out_dir, "cross_version_reconciliation.csv"):
        year = r["cluster_id"][:4]
        assert r["old_provenance"] == (f"dataset_fingerprint:{F.HISTORICAL_FINGERPRINT}|binding:{hb.source_path}@"
                                       f"{hb.source_commit}|file_sha256:{hb.files[_hist_path(r['symbol'], int(year))]}")


def test_historical_files_are_read_as_timestamps_and_symbols_only(built, tmp_path, monkeypatch):
    import pyarrow.parquet as pq
    calls = []
    real = pq.read_table

    def spy(source, *a, columns=None, **k):
        calls.append((getattr(source, "name", str(source)), tuple(columns) if columns is not None else None))
        return real(source, *a, columns=columns, **k)
    monkeypatch.setattr(pq, "read_table", spy)
    res = R.run_synthetic_inventory(built.fixture, tmp_path / "out")
    assert res.status == GO
    hist = [c for c in calls if "/alpaca/sip/" in c[0]]
    assert len(hist) == 22 and all(cols == ("timestamp_utc", "symbol") for _p, cols in hist)
    assert all(cols is not None for _p, cols in calls)                    # no unprojected Parquet read at all


def test_historical_data_never_enters_eligibility(built, tmp_path):
    """Old existence differs at (20, SPY) and (10, QQQ); the trusted-snapshot statuses are unaffected."""
    root = copy_fixture(built, tmp_path)
    res = run_on(built, root, tmp_path)
    got = obs_map(res.out_dir)
    assert got[(FX.cid(20), "SPY", F.A_PRIME)]["status"] == F.VALID         # old lacks -10; new snapshot complete


# =====================================================================================================================
# D14-IMPL-CORRECTION B: 70-character 0/1 reconciliation bitmaps
# =====================================================================================================================
def test_reconciliation_bitmaps_are_always_70_binary_characters(result):
    import re
    rows = read_csv(result.out_dir, "cross_version_reconciliation.csv")
    assert rows
    for r in rows:
        for f in ("old_existence", "new_existence"):
            assert re.fullmatch(r"[01]{70}", r[f]), (r["cluster_id"], r["symbol"], f, r[f])


def test_good_friday_rows_zero_new_bitmap_and_preserve_history_and_p0(result):
    keyed = {(r["cluster_id"], r["symbol"]): r for r in read_csv(result.out_dir, "cross_version_reconciliation.csv")}
    got = obs_map(result.out_dir)
    for i in FX.NON_SESSION_IDX:
        for s in ("SPY", "QQQ"):
            r = keyed[(FX.cid(i), s)]
            assert r["new_existence"] == "0" * 70 and r["new_provenance"] == "interval:none:no_interval_non_session"
            assert r["new_status"] == F.EXCHANGE_CLOSED_SESSION
            assert all(got[(FX.cid(i), s, d)]["status"] == F.EXCHANGE_CLOSED_SESSION for d in F.DESIGNS)
            missing = FX.OLD_MISSING.get((i, s), ())
            assert r["old_existence"] == "".join("0" if k in missing else "1" for k in FX.W)
    assert keyed[(FX.cid(10), "QQQ")]["old_existence"].count("0") == 2       # partial historical availability
    assert keyed[(FX.cid(60), "SPY")]["old_existence"] == "1" * 70          # complete historical availability
    assert all(r["cluster_id"] != FX.cid(10) for r in read_csv(result.out_dir, "existence_C.csv"))   # no bar invented


def test_valid_session_row_keeps_the_snapshot_bitmap(result):
    keyed = {(r["cluster_id"], r["symbol"]): r for r in read_csv(result.out_dir, "cross_version_reconciliation.csv")}
    r = keyed[(FX.cid(22), "SPY")]                                          # miss_m31: new snapshot lacks -31
    assert r["new_existence"] == "".join("0" if k == -31 else "1" for k in FX.W)
    assert r["new_provenance"].startswith(f"interval:{FX.cid(22)}|SPY:COMPLETE")


def test_reconciliation_pattern_units():
    other_closed = EL.PairInput("2024-12-25T13:30:00Z", "SPY", 0, False, -10 ** 9, False, F.NO_INTERVAL_NON_SESSION,
                                None)
    assert EL.reconciliation_pattern(other_closed) == "0" * 70              # any frozen non-session cluster
    full = pair()
    assert EL.reconciliation_pattern(full) == "1" * 70
    for bad in (EL.PairInput("c", "SPY", 0, True, -10 ** 9, False, F.COMPLETE, None),          # session, no interval
                EL.PairInput("c", "SPY", 0, False, -10 ** 9, False, "INCOMPLETE", None)):      # not the frozen case
        with pytest.raises(InventoryStop) as e:
            EL.reconciliation_pattern(bad)
        assert e.value.code == "retrieval_undeterminable"


def test_missing_interval_during_a_session_is_never_zero_filled(built, tmp_path, monkeypatch):
    real = INV.admit_for_inventory

    def drop_one(*a, **k):
        adm = real(*a, **k)
        return dataclasses.replace(adm, intervals=tuple(iv for iv in adm.intervals
                                                        if iv.interval_id != f"{FX.cid(20)}|SPY"))
    monkeypatch.setattr(INV, "admit_for_inventory", drop_one)
    res = R.run_synthetic_inventory(built.fixture, tmp_path / "out")
    assert res.status == STOP and res.reasons == ["retrieval_undeterminable"]
