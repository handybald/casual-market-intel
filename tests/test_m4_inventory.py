"""M4-I1 outcome-free feasibility inventory -- synthetic-fixture tests only (revision 3).

No test reads real data rows: every input is generated under pytest's tmp_path. The real-data entry
point is exercised only on refusal paths that fire before any data access; the authorization gate's
positive path is exercised in a throwaway sandbox git repository (also under tmp_path) and never
followed by an execution. No authorization file is created in the repository.
"""
from __future__ import annotations

import datetime as dt
import glob
import hashlib
import importlib.util
import json
import logging
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from src.research import filters                                                                  # noqa: E402
from src.research.predictive_value.inventory import (                                             # noqa: E402
    EXECUTION_FAILED, GO_ELIGIBLE, NO_GO, QQQ_INFEASIBLE, REFUSED, STOP_INTEGRITY, DataAccessPolicyError,
    EstarUnsupported, ExecutionRefused, ForbiddenColumnRequest, InventoryStop, load_config, load_estar,
    run_real_inventory, run_synthetic_inventory, verify_reproduction)
from src.research.predictive_value.inventory import authorization as auth_mod                     # noqa: E402
from src.research.predictive_value.inventory import frozen as F                                   # noqa: E402
from src.research.predictive_value.inventory import publish as publish_mod                        # noqa: E402
from src.research.predictive_value.inventory import runner as runner_mod                          # noqa: E402
from src.research.predictive_value.inventory.estar import (TrustedContext,                        # noqa: E402
                                                            trusted_context_for_current_code)
from src.research.predictive_value.inventory.access import (                                      # noqa: E402
    BAR_ALLOWED_COLUMNS, EVENT_ALLOWED_COLUMNS, EVENT_SCHEMA, EVENT_VALIDITY_ONLY_COLUMNS, ProjectedParquetReader,
    data_access_guard)
from src.research.predictive_value.inventory.calendar import block_sizes                          # noqa: E402
from src.research.predictive_value.inventory.feasibility import check_target_completion           # noqa: E402
from src.research.predictive_value.inventory.paths import canonical_input                         # noqa: E402
from src.research.predictive_value.inventory.provenance import (TEST_FILES, behavior_files,       # noqa: E402
                                                                 provenance_record, third_party_versions)
from src.research.predictive_value.inventory.serialize import (CSV_FILES, OUTPUT_FILES,          # noqa: E402
                                                                estar_fingerprint, estar_id, json_bytes, parse_csv)
from tests._m4_inventory_fixtures import (                                                        # noqa: E402
    MARKER_STRINGS, BarSpec, EventSpec, append_rows, build_fixture, cpi_instant, default_events, event_table_of,
    mutate_rows, nfp_instant, registry_entry, write_config_mapping)

UTC = dt.timezone.utc
SCRIPT = REPO_ROOT / "scripts" / "run_m4_inventory.py"
NS_MIN = 60 * 10**9


# ------------------------------------------------------------------------------------------------
# helpers
# ------------------------------------------------------------------------------------------------
def run_fx(tmp_path, name="a", **kw):
    fx = build_fixture(tmp_path / f"root_{name}", **kw)
    out = tmp_path / f"out_{name}"
    return fx, run_synthetic_inventory(fx.root, out), out


def trust(fx, **kw):
    """Trusted identities from the loading context: executing code + re-hashed fixture inputs."""
    return trusted_context_for_current_code(inputs_root=fx.root, **kw)


def rows(out, name):
    return parse_csv(name, (out / name).read_bytes())


def manifest(out):
    return json.loads((out / "manifest.json").read_text(encoding="utf-8"))


def cid(t: dt.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def bar_status(out):
    return {(r["cluster_id"], r["symbol"]): r["status"] for r in rows(out, "bar_status.csv")}


def panel_ok(out):
    return {(r["cluster_id"], r["event_family"], r["symbol"]): r["panel_ok"] == "true"
            for r in rows(out, "panel_eligibility.csv")}


def summary(out):
    return {(r["event_family"], r["symbol"]): r for r in rows(out, "panel_summary.csv")}


@pytest.fixture
def read_spy(monkeypatch):
    """Records every pyarrow read: kind, projection and source file name."""
    calls = []
    real_table, real_schema = pq.read_table, pq.read_schema

    def table(source, *a, columns=None, **kw):
        calls.append(("table", tuple(columns) if columns is not None else None, getattr(source, "name", None)))
        return real_table(source, *a, columns=columns, **kw)

    def schema(source, *a, **kw):
        calls.append(("schema", None, getattr(source, "name", None)))
        return real_schema(source, *a, **kw)
    monkeypatch.setattr(pq, "read_table", table)
    monkeypatch.setattr(pq, "read_schema", schema)
    return calls


# ------------------------------------------------------------------------------------------------
# Basics, simultaneous CPI/Core, exact minimum
# ------------------------------------------------------------------------------------------------
def test_fully_eligible_release(tmp_path):
    fx, res, out = run_fx(tmp_path)
    assert res.status == GO_ELIGIBLE and res.reasons == [] and res.published
    assert sorted(os.listdir(out)) == sorted(OUTPUT_FILES)
    assert set(bar_status(out).values()) == {"valid"} and all(panel_ok(out).values())
    est = load_estar(out, fx.config_path, "synthetic", trust(fx))
    assert est.estar_id == res.estar_id and len(est.outer_steps) == 48


def test_simultaneous_cpi_core_share_one_cluster(tmp_path):
    _, _, out = run_fx(tmp_path)
    c = cid(cpi_instant(2023, 3))
    cal = {r["cluster_id"]: r for r in rows(out, "calendar.csv")}
    assert cal[c]["families_present"] == "CPI_MOM;CORE_CPI_MOM" and cal[c]["group"] == "CPI"
    assert sum(1 for r in rows(out, "bar_status.csv") if r["cluster_id"] == c) == 2
    counts = {(r["event_family"], r["symbol"], r["step_cluster_id"]): r for r in rows(out, "counts.csv")}
    for s in ("SPY", "QQQ"):
        a, b = counts[("CPI_MOM", s, c)], counts[("CORE_CPI_MOM", s, c)]
        assert {k: v for k, v in a.items() if k != "event_family"} == {k: v for k, v in b.items() if k != "event_family"}


def test_exact_minimum_training_count_passes_and_one_less_fails(tmp_path):
    _, res, out = run_fx(tmp_path, "min", events=default_events(n_pre=24, n_eval=24))
    assert res.status == GO_ELIGIBLE
    first = rows(out, "counts.csv")[0]
    assert (first["n_train"], first["n_fold1_train"]) == ("24", "12")
    assert [first[f"n_val_{k}"] for k in range(1, 5)] == ["3", "3", "3", "3"]
    assert run_fx(tmp_path, "below", events=default_events(n_pre=23, n_eval=24))[1].status == NO_GO


# ------------------------------------------------------------------------------------------------
# Bar existence, exceptions, precedence
# ------------------------------------------------------------------------------------------------
def test_missing_minute_duplicate_and_invalid_bar_timestamps(tmp_path):
    t1, t2 = cpi_instant(2021, 3), cpi_instant(2021, 4)
    _, res, out = run_fx(tmp_path, "miss", bars=BarSpec(drop={(t1, "SPY"): {34}, (t2, "SPY"): {-31}}))
    st = bar_status(out)
    assert st[(cid(t1), "SPY")] == st[(cid(t2), "SPY")] == "insufficient_market_window"
    assert st[(cid(t1), "QQQ")] == "valid" and res.status == GO_ELIGIBLE
    t = cpi_instant(2022, 5)
    _, res, out = run_fx(tmp_path, "dup", bars=BarSpec(duplicate={(t, "QQQ", 0)}))
    assert res.status == STOP_INTEGRITY and res.reasons == ["duplicate_bar_timestamp"]
    assert os.listdir(out) == ["manifest.json"] and manifest(out)["verdict"] == STOP_INTEGRITY
    assert run_fx(tmp_path, "mis", bars=BarSpec(misaligned={(t, "SPY", 3)}))[1].reasons == ["bar_timestamp_not_minute_aligned"]
    assert run_fx(tmp_path, "naive", naive_bars=True)[1].reasons == ["bar_timestamp_naive"]


def test_unplaceable_and_inconsistent_event_timestamps(tmp_path):
    evs = default_events() + [EventSpec("NFP-NOALIGN", "NFP", nfp_instant(2026, 2), minute_aligned=False),
                              EventSpec("NFP-NULLTS", "NFP", None),
                              EventSpec("NFP-FLAGNULL", "NFP", nfp_instant(2026, 3), minute_aligned=None)]
    _, res, out = run_fx(tmp_path, "unpl", events=evs)
    assert res.status == GO_ELIGIBLE
    assert {(r["event_id"], r["reason"]) for r in rows(out, "unplaceable.csv")} == {
        ("NFP-NOALIGN", "release_timestamp_not_minute_aligned"), ("NFP-NULLTS", "release_timestamp_null"),
        ("NFP-FLAGNULL", "minute_aligned_flag_null")}
    bad = default_events() + [EventSpec("NFP-SECS", "NFP", nfp_instant(2026, 4) + dt.timedelta(seconds=7), make_bars=False)]
    assert run_fx(tmp_path, "secs", events=bad)[1].reasons == ["inconsistent_event_fields"]


def test_provider_gap_registered_exceptions_and_half_open_edges(tmp_path):
    t1, t2, t3, t4 = cpi_instant(2021, 6), nfp_instant(2021, 7), cpi_instant(2021, 8), nfp_instant(2021, 10)
    t5 = cpi_instant(2021, 11)
    reg = [registry_entry("gap1", "provider_gap", ["SPY"], t1 - dt.timedelta(minutes=5), t1 + dt.timedelta(minutes=5)),
           registry_entry("tff1", "temporary_fetch_failure", ["QQQ"], t2, t2 + dt.timedelta(minutes=1)),
           registry_entry("halt1", "market_wide_halt", ["*"], t3 + dt.timedelta(minutes=10), t3 + dt.timedelta(minutes=25)),
           registry_entry("cl1", "exchange_closed", ["*"], t4 + dt.timedelta(minutes=34), t4 + dt.timedelta(minutes=40)),
           registry_entry("edge", "provider_gap", ["SPY"], t5 - dt.timedelta(minutes=40), t5 - dt.timedelta(minutes=31))]
    _, _, out = run_fx(tmp_path, registry_entries=reg)
    st = bar_status(out)
    assert (st[(cid(t1), "SPY")], st[(cid(t1), "QQQ")]) == ("provider_gap_in_window", "valid")
    assert (st[(cid(t2), "QQQ")], st[(cid(t2), "SPY")]) == ("provider_gap_in_window", "valid")
    assert st[(cid(t3), "SPY")] == st[(cid(t3), "QQQ")] == "halt_or_no_trade_in_window"
    assert st[(cid(t4), "SPY")] == "exchange_closed"
    assert st[(cid(t5), "SPY")] == "valid"                       # an entry ending at tau-31 does not intersect


def test_spy_eligible_qqq_ineligible(tmp_path):
    t = nfp_instant(2022, 2)
    _, _, out = run_fx(tmp_path, bars=BarSpec(drop={(t, "QQQ"): {10}}))
    po = panel_ok(out)
    assert po[(cid(t), "NFP", "SPY")] and not po[(cid(t), "NFP", "QQQ")]


def test_exclusion_precedence(tmp_path):
    t_gap, t_cl, t_halt = cpi_instant(2021, 5), nfp_instant(2021, 6), cpi_instant(2021, 7)
    late = dt.datetime(2026, 10, 1, 3, 40, tzinfo=UTC)          # 2026-09-30 23:40 ET; tau+34 falls on 10-01 ET
    reg = [registry_entry("g", "provider_gap", ["SPY"], t_gap, t_gap + dt.timedelta(minutes=2)),
           registry_entry("h", "market_wide_halt", ["*"], t_gap, t_gap + dt.timedelta(minutes=2)),
           registry_entry("c", "exchange_closed", ["*"], t_cl, t_cl + dt.timedelta(minutes=1)),
           registry_entry("h2", "market_wide_halt", ["*"], t_cl, t_cl + dt.timedelta(minutes=1)),
           registry_entry("h3", "market_wide_halt", ["*"], t_halt, t_halt + dt.timedelta(minutes=1)),
           registry_entry("gl", "provider_gap", ["SPY"], late, late + dt.timedelta(minutes=1))]
    bars = BarSpec(drop={(t_gap, "SPY"): {0}, (t_halt, "SPY"): {0}, (late, "SPY"): {0}})
    _, _, out = run_fx(tmp_path, events=default_events() + [EventSpec("NFP-LATE", "NFP", late)], bars=bars,
                       registry_entries=reg)
    st = bar_status(out)
    assert st[(cid(late), "SPY")] == "provisional"
    assert st[(cid(t_gap), "SPY")] == "provider_gap_in_window"
    assert st[(cid(t_cl), "SPY")] == "exchange_closed"
    assert st[(cid(t_halt), "SPY")] == "halt_or_no_trade_in_window"


# ------------------------------------------------------------------------------------------------
# Mandatory 1-4: surprise predicate
# ------------------------------------------------------------------------------------------------
def test_m01_to_m04_surprise_predicate_value_classes(tmp_path):
    path = tmp_path / "s.parquet"
    values = [1.5, None, float("nan"), float("inf"), float("-inf"), -0.0]
    pq.write_table(pa.table({"surprise_std": pa.array(values, pa.float64()), "actual": pa.array([0.0] * 6)}), path)
    reader = ProjectedParquetReader(path, "event_table", EVENT_ALLOWED_COLUMNS, EVENT_VALIDITY_ONLY_COLUMNS, EVENT_SCHEMA)
    valid, valid_nan = reader.validity_flags("surprise_std")
    assert valid == [True, False, True, True, True, True]               # independent truth table (amendment A.3)
    assert valid_nan == [False, False, True, False, False, False]        # only the valid IEEE NaN is flagged
    assert reader.usable_value_mask("surprise_std") == valid
    numpy_read = pd.read_parquet(path)["surprise_std"]                    # no pandas metadata -> numpy float64
    nullable = pd.read_parquet(path, dtype_backend="numpy_nullable")["surprise_std"]
    assert str(numpy_read.dtype) == "float64" and str(nullable.dtype) == "Float64"
    assert numpy_read.notna().tolist() == [True, False, False, True, True, True]
    assert nullable.notna().tolist() == [True, False, True, True, True, True]
    # The two pandas representations DISAGREE exactly on the valid NaN (index 2) and agree with Arrow
    # validity everywhere else: hence the valid NaN is a STOP, never an eligibility decision.
    disagree = [a != b for a, b in zip(numpy_read.notna(), nullable.notna())]
    assert disagree == valid_nan
    df = pd.DataFrame({"event_status": ["usable"] * 6, "surprise_std_status": ["ok"] * 6, "surprise_std": numpy_read})
    m2 = filters.usable_std_surprise(df).tolist()
    assert [m for m, n in zip(m2, valid_nan) if not n] == [v for v, n in zip(valid, valid_nan) if not n]


def test_surprise_value_classes_in_family_reasons(tmp_path):
    evs = default_events()
    by = {e.event_id: e for e in evs}
    by["CPI-202106"].surprise_std, by["CORE-202106"].surprise_std = "null", "null"
    by["CPI-202107"].surprise_std, by["CORE-202107"].surprise_std = "posinf", "neginf"
    by["CPI-202104"].event_status = "excluded"
    by["CORE-202104"].surprise_std_status = "insufficient_history"
    by["NFP-202104"].event_status = None
    _, _, out = run_fx(tmp_path, events=evs)
    fam = {r["event_id"]: (r["family_ok"], r["reason"]) for r in rows(out, "family_status.csv")}
    assert fam["CPI-202106"] == fam["CORE-202106"] == ("false", "surprise_std_null")
    assert fam["CPI-202107"] == fam["CORE-202107"] == ("true", "usable")
    assert fam["CPI-202104"] == ("false", "event_status:excluded")
    assert fam["CORE-202104"] == ("false", "surprise_std_status:insufficient_history")
    assert fam["NFP-202104"] == ("false", "event_status:null")


# ------------------------------------------------------------------------------------------------
# Mandatory 5-6: path isolation
# ------------------------------------------------------------------------------------------------
def test_m05_symlink_escaping_fixture_root_is_refused(tmp_path, read_spy):
    fx = build_fixture(tmp_path / "root")
    outside = tmp_path / "outside" / "2020.parquet"
    outside.parent.mkdir()
    target = fx.root / "data/interim/alpaca/sip/SPY/1min/raw/2020.parquet"
    shutil.copy(target, outside)
    target.unlink()
    target.symlink_to(outside)
    res = run_synthetic_inventory(fx.root, tmp_path / "o1")
    assert res.status == STOP_INTEGRITY and res.reasons == ["path_authorization"]
    assert not [c for c in read_spy if c[0] == "table"]               # refused before any read
    fx2 = build_fixture(tmp_path / "root2")                           # directory symlink to REAL repository data
    ev = fx2.root / "data/processed/event_response"
    shutil.rmtree(ev)
    ev.symlink_to(REPO_ROOT / "data/processed/event_response")
    read_spy.clear()
    res2 = run_synthetic_inventory(fx2.root, tmp_path / "o2")
    assert res2.status == STOP_INTEGRITY and res2.reasons == ["path_authorization"]
    assert not any(c[2] and str(REPO_ROOT / "data") in str(c[2]) for c in read_spy)
    fx3 = build_fixture(tmp_path / "root3")                           # symlinked configuration
    moved = tmp_path / "cfg_elsewhere.yaml"
    shutil.move(str(fx3.config_path), moved)
    fx3.config_path.symlink_to(moved)
    res3 = run_synthetic_inventory(fx3.root, tmp_path / "o3")
    assert (res3.status, res3.reasons) == (REFUSED, ["path_authorization"])


def test_m06_relative_path_traversal_is_refused(tmp_path, read_spy):
    root = tmp_path / "r"
    (root / "data").mkdir(parents=True)
    for bad in ("../x.parquet", "data/../../x", "/etc/passwd", "data/./x", "data//x"):
        with pytest.raises(InventoryStop) as e:
            canonical_input(root, bad)
        assert e.value.code == "path_authorization"
    fx = build_fixture(tmp_path / "fx")
    raw = dict(fx.raw_config, inputs=dict(fx.raw_config["inputs"], event_table="../evil.parquet"))
    write_config_mapping(fx.root, raw)
    res = run_synthetic_inventory(fx.root, tmp_path / "o")
    assert res.status == REFUSED and res.reasons == ["configuration_mismatch"] and read_spy == []


def test_synthetic_root_may_not_overlap_the_repository(tmp_path):
    for root in (REPO_ROOT, REPO_ROOT / "data", Path(REPO_ROOT.anchor)):
        res = run_synthetic_inventory(root, tmp_path / "o")
        assert res.status == REFUSED and res.reasons == ["synthetic_root_invalid"]


# ------------------------------------------------------------------------------------------------
# Mandatory 7-10: frozen constants cannot be changed by configuration
# ------------------------------------------------------------------------------------------------
_TH = F.INVENTORY_THRESHOLDS["thresholds"]
FROZEN_MUTATIONS = {
    "two_bar_window": {"window_minutes": {"first": -1, "last": 0}},
    "bar_count": {"window_bar_count": 2},
    "research_end": {"research_end": "2026-12-31"},
    "primary_symbol": {"primary_symbol": "QQQ"},
    "secondary_symbol": {"secondary_symbol": "SPY"},
    "symbols": {"symbols": ["SPY"]},
    "families": {"families": ["CPI_MOM", "NFP"]},
    "groups": {"groups": {"CPI": ["CPI_MOM"], "NFP": ["CORE_CPI_MOM", "NFP"]}},
    "decision_ages": {"decision_ages_minutes": [1, 5, 15]},
    "horizon": {"horizon_minutes": 1},
    "max_age": {"max_decision_age_minutes": 0},
    "evaluation_start": {"evaluation_start_utc": "2024-01-01T05:00:00Z"},
    "timezone": {"ny_timezone": "UTC"},
    "usable_status": {"usable_event_status": "any"},
    "n_min_train": {"thresholds": dict(_TH, n_min_train=999)},
    "n_min_train_float": {"thresholds": dict(_TH, n_min_train=24.0)},
    "min_val_block": {"thresholds": dict(_TH, min_val_block=1)},
    "min_fold1": {"thresholds": dict(_TH, min_fold1_train=11)},
    "n_folds": {"thresholds": dict(_TH, n_folds=3)},
    "min_n_eval": {"thresholds": dict(_TH, min_n_eval=0)},
    "bar_years": {"inputs": dict(F.FROZEN_INPUTS, bar_years=[2020, 2021])},
    "market": {"market": {"provider": "other", "feed": "sip"}},
    "protocol": {"protocol": {"tag": "m4-methodology-protocol-v1", "commit": "0" * 40}},
    "inventory_version": {"inventory_version": 2},
    "event_hash": {"frozen_hashes": {"registry_content_sha256": "0" * 64, "event_table_content_sha256": "1" * 64,
                                     "market_dataset_fingerprint": F.FROZEN_DATA_IDENTITY["market_dataset_fingerprint"]}},
    "extra_key": {"tuning_knob": 1},
}


@pytest.mark.parametrize("name", sorted(FROZEN_MUTATIONS))
def test_m07_to_m10_frozen_constant_mutations_are_rejected_before_reading(tmp_path, read_spy, name):
    fx = build_fixture(tmp_path / "root", config_overrides=FROZEN_MUTATIONS[name])
    res = run_synthetic_inventory(fx.root, tmp_path / "out")
    assert res.status == REFUSED and res.reasons == ["configuration_mismatch"], name
    assert read_spy == [] and not (tmp_path / "out").exists()


def test_real_profile_requires_frozen_registry_identity(tmp_path):
    fx = build_fixture(tmp_path / "root")
    with pytest.raises(ExecutionRefused):
        load_config(fx.config_path, "real")
    load_config(REPO_ROOT / "config/m4_inventory_v1.yaml", "real")       # the repository file is frozen-valid


# ------------------------------------------------------------------------------------------------
# Mandatory 11-12: E* bound to configuration and protocol; stored flags never trusted
# ------------------------------------------------------------------------------------------------
def _reseal(out: Path) -> None:
    """Forge consistent hashes after tampering, as an attacker or a buggy writer would."""
    m = manifest(out)
    m["outputs"] = {n: hashlib.sha256((out / n).read_bytes()).hexdigest() for n in CSV_FILES}
    m["estar_fingerprint"] = estar_fingerprint(m["outputs"])
    m["estar_id"] = estar_id(m["estar_fingerprint"])
    (out / "manifest.json").write_bytes(json_bytes(m))


def test_m11_estar_loaded_with_wrong_configuration(tmp_path):
    fx, res, out = run_fx(tmp_path)
    assert load_estar(out, fx.config_path, "synthetic", trust(fx)).estar_id == res.estar_id
    other = tmp_path / "other.yaml"
    other.write_text(fx.config_path.read_text(encoding="utf-8") + "# harmless comment, different bytes\n", encoding="utf-8")
    with pytest.raises(EstarUnsupported, match="different configuration"):
        load_estar(out, other, "synthetic", trust(fx))
    for change in ({"thresholds": dict(_TH, n_min_train=999)}, {"research_end": "2026-12-31"}):
        p = tmp_path / "bad.yaml"
        p.write_text(yaml.safe_dump(dict(fx.raw_config, **change)), encoding="utf-8")
        with pytest.raises(EstarUnsupported, match="configuration rejected"):
            load_estar(out, p, "synthetic", trust(fx))
    with pytest.raises(EstarUnsupported):
        load_estar(out, fx.config_path, "real", trust(fx))                            # wrong profile


def test_m12_estar_wrong_protocol_identity_and_forged_derived_tables(tmp_path):
    fx, _, out = run_fx(tmp_path)
    t1 = tmp_path / "t1"
    shutil.copytree(out, t1)
    m = manifest(t1)
    m["protocol"]["commit"] = "0" * 40
    (t1 / "manifest.json").write_bytes(json_bytes(m))
    with pytest.raises(EstarUnsupported, match="protocol identity"):
        load_estar(t1, fx.config_path, "synthetic", trust(fx))
    t2 = tmp_path / "t2"                                          # forged contract_ok, hashes resealed
    shutil.copytree(out, t2)
    text = (t2 / "counts.csv").read_text(encoding="utf-8").replace(",true\n", ",false\n", 1)
    (t2 / "counts.csv").write_text(text, encoding="utf-8")
    _reseal(t2)
    with pytest.raises(EstarUnsupported, match="counts.csv"):
        load_estar(t2, fx.config_path, "synthetic", trust(fx))
    t3 = tmp_path / "t3"                                          # forged boundary, hashes resealed
    shutil.copytree(out, t3)
    lines = (t3 / "boundaries.csv").read_text(encoding="utf-8").split("\n")
    step, group, block, start, end = lines[1].split(",")
    lines[1] = ",".join([step, group, block, "2000-01-03T14:30:00Z", end])
    (t3 / "boundaries.csv").write_text("\n".join(lines), encoding="utf-8")
    _reseal(t3)
    with pytest.raises(EstarUnsupported, match="global boundary table"):
        load_estar(t3, fx.config_path, "synthetic", trust(fx))
    ok, bad = verify_reproduction(out, t3)
    assert not ok and "boundaries.csv" in bad


def test_estar_refuses_non_go_inventory(tmp_path):
    fx, _, out = run_fx(tmp_path, events=default_events(n_pre=20))
    with pytest.raises(EstarUnsupported):
        load_estar(out, fx.config_path, "synthetic", trust(fx))


# ------------------------------------------------------------------------------------------------
# Mandatory 13-16: event-level integrity
# ------------------------------------------------------------------------------------------------
def test_m13_to_m16_event_level_integrity(tmp_path):
    base = event_table_of(default_events())

    def target(r):
        return r["event_id"] == "CPI-202105" and r["symbol"] == "QQQ"
    cases = {
        "family_group": (mutate_rows(base, target, family_group="other"), "inconsistent_event_fields"),
        "release_date": (mutate_rows(base, target, release_date_et="2021-05-13"), "inconsistent_event_fields"),
        "exact_dup": (append_rows(base, target), "duplicate_event_symbol_row"),
        "contradictory_dup": (append_rows(base, target, event_status="excluded"), "contradictory_event_symbol_rows"),
        "symbol": (mutate_rows(base, target, symbol="DIA"), "unexpected_event_symbol"),
    }
    for name, (table, code) in cases.items():
        _, res, out = run_fx(tmp_path, name, event_table=table)
        assert (res.status, res.reasons) == (STOP_INTEGRITY, [code]), name
        assert os.listdir(out) == ["manifest.json"]


# ------------------------------------------------------------------------------------------------
# Feasibility at every step and fold
# ------------------------------------------------------------------------------------------------
def test_first_step_insufficient(tmp_path):
    _, res, out = run_fx(tmp_path, events=default_events(n_pre=20, n_eval=24))
    first = rows(out, "counts.csv")[0]
    assert res.status == NO_GO and first["n_train"] == "20" and first["contract_ok"] == "false"
    assert manifest(out)["estar_id"] is None and manifest(out)["estar_fingerprint"]


def test_later_step_insufficient(tmp_path):
    drop = {(cpi_instant(y, m), "SPY"): {0} for (y, m) in [(2023, 11), (2023, 12), (2024, 1), (2024, 2), (2024, 3)]}
    _, res, out = run_fx(tmp_path, events=default_events(n_pre=30, n_eval=36), bars=BarSpec(drop=drop))
    cpi_spy = [r for r in rows(out, "counts.csv") if r["event_family"] == "CPI_MOM" and r["symbol"] == "SPY"]
    failing = [r for r in cpi_spy if r["contract_ok"] == "false"]
    assert cpi_spy[0]["contract_ok"] == "true" and failing
    assert all(int(r["n_train"]) >= 24 for r in failing)
    assert min(int(r[f"n_val_{k}"]) for r in failing for k in range(1, 5)) < 2
    assert res.status == NO_GO and "no_go_panel:CPI_MOM:SPY:contract" in res.reasons


def test_empty_inner_validation_block(tmp_path):
    _, res, out = run_fx(tmp_path, events=default_events(n_pre=2, n_eval=24))
    b = [r for r in rows(out, "boundaries.csv") if r["step_cluster_id"] == cid(nfp_instant(2023, 1)) and r["group"] == "NFP"]
    assert [r["block_start_utc"] == r["block_end_utc"] for r in b] == [False, True, True, True]
    first = [r for r in rows(out, "counts.csv") if r["event_family"] == "NFP"][0]
    assert [first[f"n_val_{k}"] for k in range(1, 5)] == ["1", "0", "0", "0"] and res.status == NO_GO


def test_zero_eligible_evaluation_observations(tmp_path):
    evs = default_events()
    for e in evs:
        if e.family == "CPI_MOM" and e.instant.year >= 2023:
            e.event_status = "excluded"
    _, res, out = run_fx(tmp_path, "spy", events=evs)
    s = summary(out)[("CPI_MOM", "SPY")]
    assert (s["n_eval"], s["n_train_first_step"], s["panel_verdict"]) == ("0", "", NO_GO) and res.status == NO_GO
    drop = {(nfp_instant(y, m), "QQQ"): {5} for y in (2023, 2024) for m in range(1, 13)}
    _, res2, out2 = run_fx(tmp_path, "qqq", bars=BarSpec(drop=drop))
    assert summary(out2)[("NFP", "QQQ")]["panel_verdict"] == QQQ_INFEASIBLE
    assert res2.status == GO_ELIGIBLE and res2.reasons == ["qqq_infeasible_panel:NFP:QQQ:n_eval"]


def test_no_leakage_across_train_validation(tmp_path):
    fx, _, out = run_fx(tmp_path, bars=BarSpec(drop={(cpi_instant(2022, 6), "QQQ"): {1}}))
    est = load_estar(out, fx.config_path, "synthetic", trust(fx))
    inst = {c.cluster_id: c.instant_ns for c in est.calendar}
    for (f, s, step) in est.counts:
        hist = [inst[c] for c in est.training_history(f, s, step)]
        assert step not in est.training_history(f, s, step) and all(x < inst[step] for x in hist)
        for b in est.boundaries[(step, fx.config.group_of[f])]:
            t_k = {x for x in hist if x < b.start_ns}
            v_k = {x for x in hist if b.start_ns <= x < b.end_ns}
            assert not (t_k & v_k) and b.end_ns <= inst[step]
            assert all(x + 35 * NS_MIN <= b.start_ns for x in t_k)


def test_no_silent_observation_dropping(tmp_path):
    evs = default_events() + [EventSpec("NFP-AFTER", "NFP", nfp_instant(2026, 11)), EventSpec("NFP-NULL", "NFP", None),
                              EventSpec("OTHER-1", "PPI_MOM", cpi_instant(2022, 1))]
    _, res, out = run_fx(tmp_path, events=evs)
    acc = res.accounting
    assert acc["in_scope_events"] == (acc["placed_in_calendar"] + acc["unplaceable"] + acc["after_research_end"]
                                      + acc["in_both_group_clusters"])
    assert (acc["unplaceable"], acc["after_research_end"], acc["out_of_scope_events"]) == (1, 1, 1)
    cal, fam = rows(out, "calendar.csv"), rows(out, "family_status.csv")
    assert len(fam) == acc["placed_in_calendar"] and len(rows(out, "bar_status.csv")) == 2 * len(cal)
    assert len(rows(out, "panel_eligibility.csv")) == 2 * len(fam)


# ------------------------------------------------------------------------------------------------
# Mandatory 17, 25, 26: atomic publication
# ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("fail_at", [1, 4, 8, 9])            # 9 = the manifest, written last
def test_m17_partial_write_failure_publishes_nothing(tmp_path, monkeypatch, fail_at):
    fx = build_fixture(tmp_path / "root")
    real = publish_mod._write_file
    calls = []

    def flaky(path, data):
        calls.append(path.name)
        if len(calls) == fail_at:
            raise OSError("injected")
        return real(path, data)
    monkeypatch.setattr(publish_mod, "_write_file", flaky)
    out = tmp_path / "out"
    res = run_synthetic_inventory(fx.root, out)
    assert res.status == EXECUTION_FAILED and res.reasons == ["output_write_failed"] and not res.published
    assert not out.exists() and not glob.glob(str(tmp_path / ".out.partial-*"))
    assert not [p for p in glob.glob(str(tmp_path / "**" / "manifest.json"), recursive=True)]


def test_m17b_rename_failure_publishes_nothing(tmp_path, monkeypatch):
    fx = build_fixture(tmp_path / "root")

    def boom(src, dst):
        raise OSError("injected")
    monkeypatch.setattr(publish_mod, "_rename", boom)
    res = run_synthetic_inventory(fx.root, tmp_path / "out")
    assert res.status == EXECUTION_FAILED and not (tmp_path / "out").exists()
    assert not glob.glob(str(tmp_path / ".out.partial-*"))


def test_m25_successful_publication_is_atomic_and_manifest_last(tmp_path, monkeypatch):
    fx = build_fixture(tmp_path / "root")
    order, seen = [], {}
    real_write, real_rename = publish_mod._write_file, publish_mod._rename

    def write(p, d):
        order.append(p.name)
        return real_write(p, d)

    def rename(src, dst):
        seen["exists"] = os.path.lexists(dst)
        seen["files"] = sorted(os.listdir(src))
        return real_rename(src, dst)
    monkeypatch.setattr(publish_mod, "_write_file", write)
    monkeypatch.setattr(publish_mod, "_rename", rename)
    out = tmp_path / "out"
    res = run_synthetic_inventory(fx.root, out)
    assert res.status == GO_ELIGIBLE and order[-1] == "manifest.json" and order[:-1] == sorted(CSV_FILES)
    assert seen == {"exists": False, "files": sorted(OUTPUT_FILES)}
    assert sorted(os.listdir(out)) == sorted(OUTPUT_FILES) and not glob.glob(str(tmp_path / ".out.partial-*"))


def test_m26_previous_successful_output_survives_later_failed_run(tmp_path):
    fx, res, out = run_fx(tmp_path)
    before = {n: (out / n).read_bytes() for n in OUTPUT_FILES}
    fx2 = build_fixture(tmp_path / "root2", events=default_events(n_pre=20))
    res2 = run_synthetic_inventory(fx2.root, out)
    assert res2.status == EXECUTION_FAILED and res2.reasons == ["output_exists"]
    assert {n: (out / n).read_bytes() for n in OUTPUT_FILES} == before
    assert load_estar(out, fx.config_path, "synthetic", trust(fx)).estar_id == res.estar_id


# ------------------------------------------------------------------------------------------------
# Mandatory 18-19 and structured errors
# ------------------------------------------------------------------------------------------------
def test_m18_corrupted_parquet_is_stop_integrity(tmp_path):
    fx = build_fixture(tmp_path / "r1")
    (fx.root / "data/processed/event_response/event_response_v2.parquet").write_bytes(b"PAR1 not really parquet")
    res = run_synthetic_inventory(fx.root, tmp_path / "o1")
    assert (res.status, res.reasons) == (STOP_INTEGRITY, ["malformed_parquet"])
    fx2 = build_fixture(tmp_path / "r2")
    p = fx2.root / "data/interim/alpaca/sip/QQQ/1min/raw/2022.parquet"
    p.write_bytes(p.read_bytes()[:40])
    assert run_synthetic_inventory(fx2.root, tmp_path / "o2").reasons == ["malformed_parquet"]


def test_m19_missing_expected_year_file(tmp_path):
    fx = build_fixture(tmp_path / "r")
    (fx.root / "data/interim/alpaca/sip/QQQ/1min/raw/2016.parquet").unlink()
    res = run_synthetic_inventory(fx.root, tmp_path / "o")
    assert (res.status, res.reasons) == (STOP_INTEGRITY, ["missing_input_file"])


def test_unexpected_schema_and_integrity_codes(tmp_path):
    base = build_fixture(tmp_path / "base")
    table = pq.read_table(base.root / "data/processed/event_response/event_response_v2.parquet")
    idx = table.schema.get_field_index
    cases = {
        "missing_status": (table.drop(["surprise_std_status"]), "unexpected_schema"),
        "string_surprise": (table.set_column(idx("surprise_std"), "surprise_std", pa.array(["x"] * table.num_rows)),
                            "unexpected_schema"),
        "naive_release": (table.set_column(idx("release_timestamp_utc"), "release_timestamp_utc",
                                           table.column("release_timestamp_utc").cast(pa.timestamp("ns"))),
                          "event_timestamp_naive"),
    }
    for name, (t, code) in cases.items():
        assert run_fx(tmp_path, name, event_table=t)[1].reasons == [code], name
    assert run_fx(tmp_path, "sym", bars=BarSpec(extra_symbol_value="DIA"))[1].reasons == ["bar_symbol_mismatch"]
    clash = default_events() + [EventSpec("NFP-CLASH", "NFP", cpi_instant(2022, 3))]
    _, res, out = run_fx(tmp_path, "clash", events=clash)
    assert res.status == NO_GO and res.reasons == [f"both_groups_at_cluster:{cid(cpi_instant(2022, 3))}"]
    assert os.listdir(out) == ["manifest.json"]
    dupfam = default_events() + [EventSpec("CPI-DUP", "CPI_MOM", cpi_instant(2022, 4))]
    assert run_fx(tmp_path, "dupfam", events=dupfam)[1].reasons == ["duplicate_family_instant"]
    rid = default_events()
    rid[0].release_id = "2019-01-01T00:00:00+00:00"
    assert run_fx(tmp_path, "rid", events=rid)[1].reasons == ["release_id_cluster_mismatch"]
    assert run_fx(tmp_path, "end", research_end="2026-08-31")[1].reasons == ["research_end_mismatch"]


def test_unexpected_exception_never_yields_go(tmp_path, monkeypatch):
    fx = build_fixture(tmp_path / "root")

    def broken(*a, **k):
        return 1 / 0
    monkeypatch.setattr(runner_mod, "step_counts", broken)
    res = run_synthetic_inventory(fx.root, tmp_path / "out")
    assert res.status == EXECUTION_FAILED and res.reasons == ["unexpected_error:ZeroDivisionError"]
    assert not (tmp_path / "out").exists()


# ------------------------------------------------------------------------------------------------
# Mandatory 20-23: authorization at the execution boundary
# ------------------------------------------------------------------------------------------------
def test_m20_unauthorized_direct_api_execution(tmp_path, read_spy):
    res = run_real_inventory(tmp_path / "o", None)
    assert res.status == REFUSED and res.reasons == ["authorization_missing"] and read_spy == []
    fake = tmp_path / "auth.yaml"
    fake.write_text("m4_inventory_execution_authorization: {authorized: true}\n", encoding="utf-8")
    res = run_real_inventory(tmp_path / "o", fake)
    assert res.reasons == ["authorization_location"] and read_spy == [] and not (tmp_path / "o").exists()
    fx = build_fixture(tmp_path / "root")
    forged = auth_mod.ExecutionGrant("synthetic", str(fx.root), fx.config.source_sha256, "", None, "{}", None, 12345)
    res = runner_mod._execute(forged, fx.config, tmp_path / "o2")
    assert res.status == REFUSED and res.reasons == ["unauthorized_execution"] and read_spy == []
    grant, _cfg = auth_mod.synthetic_grant(fx.root)
    other = load_config(REPO_ROOT / "config/m4_inventory_v1.yaml", "real")
    assert runner_mod._execute(grant, other, tmp_path / "o3").reasons == ["unauthorized_execution"]


def _git(repo, *args):
    return subprocess.run(["git", "-c", "user.name=sandbox", "-c", "user.email=sandbox@example.invalid", *args],
                          cwd=str(repo), capture_output=True, text=True, check=True)


APPROVED_RECORD = ("<!-- m4-approval-record\napproval_status: APPROVED\napproved_by: sandbox reviewer\n"
                   "approval_date: 2026-10-11\n-->\n")


def _sandbox_tree(repo, amendment=None):
    """Copies of the inventory code/config, synthetic stand-ins for the frozen documents, and an
    amendment carrying a POSITIVE approval record (sandbox only)."""
    for rel in behavior_files(REPO_ROOT) + list(TEST_FILES) + [F.CANONICAL_CONFIG_PATH]:
        dst = repo / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO_ROOT / rel, dst)
    docs = {F.PROTOCOL_DOC: "# sandbox protocol\n", F.PROBLEM_DEFINITION_DOC: "# sandbox problem definition\n",
            F.AMENDMENT_PATH: amendment if amendment is not None else "# sandbox amendment\n\n" + APPROVED_RECORD}
    for rel, text in docs.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")
    (repo / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")


@pytest.fixture
def sandbox(tmp_path):
    """A throwaway git repository with a copy of the inventory code, config and an APPROVED sandbox
    amendment; sandbox tags stand in for the frozen references. No inventory is ever executed in it."""
    repo = tmp_path / "sandbox"
    _sandbox_tree(repo)
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "sandbox")
    _git(repo, "tag", "-a", "proto", "-m", "p")
    _git(repo, "tag", "-a", "pd", "-m", "d")
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    return repo, {"protocol": {"tag": "proto", "commit": head}, "problem_definition": {"tag": "pd", "commit": head}}


def _authorize(repo, refs, **override):
    cfg_sha = hashlib.sha256((repo / F.CANONICAL_CONFIG_PATH).read_bytes()).hexdigest()
    prov = provenance_record(repo, F.CANONICAL_CONFIG_PATH, cfg_sha)
    body = {"authorized": True, "execution_scope": auth_mod.EXECUTION_SCOPE, "protocol": refs["protocol"],
            "problem_definition": refs["problem_definition"],
            "amendment": {"path": F.AMENDMENT_PATH, "status": "APPROVED",
                          "git_blob": _git(repo, "rev-parse", f"HEAD:{F.AMENDMENT_PATH}").stdout.strip()},
            "configuration": {"path": F.CANONICAL_CONFIG_PATH, "sha256": cfg_sha},
            "behavior_code_sha256": prov["behavior_code"]["aggregate_sha256"],
            "test_files_sha256": prov["test_files"]["aggregate_sha256"],
            "third_party_versions": third_party_versions(), "dependency_scope": prov["dependency_scope"],
            "data_root": ".", "expected_input_byte_sha256": None, "approved_by": "sandbox", "approval_date": "2026-10-11", "statement": "sandbox gate test; never executed"}
    body.update(override)
    path = repo / "config" / "sandbox_authorization.yaml"
    path.write_text(yaml.safe_dump({auth_mod.AUTH_KEY: body}), encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "authorize")
    return path


def test_m21_to_m23_authorization_gate_in_sandbox(sandbox):
    repo, refs = sandbox
    path = _authorize(repo, refs)
    grant, cfg = auth_mod.authorize_real(path, repo_root=repo, refs=refs)      # positive gate only; never executed
    assert grant.mode == "real" and cfg.profile == "real"
    dep = repo / "src/data/market_exceptions.py"                               # (23) dependency mutation
    dep.write_text(dep.read_text(encoding="utf-8") + "\n# behavior-affecting edit\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "dependency changed")
    with pytest.raises(ExecutionRefused) as e:
        auth_mod.authorize_real(path, repo_root=repo, refs=refs)
    assert e.value.code == "code_provenance_mismatch"                          # (21) stale authorization
    path = _authorize(repo, refs)
    auth_mod.authorize_real(path, repo_root=repo, refs=refs)
    cfg_file = repo / F.CANONICAL_CONFIG_PATH                                  # (22) uncommitted change
    cfg_file.write_text(cfg_file.read_text(encoding="utf-8") + "# edit\n", encoding="utf-8")
    with pytest.raises(ExecutionRefused) as e:
        auth_mod.authorize_real(path, repo_root=repo, refs=refs)
    assert e.value.code == "uncommitted_source"
    _git(repo, "checkout", "--", F.CANONICAL_CONFIG_PATH)
    (repo / "src/research/predictive_value/inventory/extra.py").write_text("X = 1\n", encoding="utf-8")
    with pytest.raises(ExecutionRefused) as e:                                 # (22) untracked code
        auth_mod.authorize_real(path, repo_root=repo, refs=refs)
    assert e.value.code == "untracked_code"


def test_authorization_binding_fields_in_sandbox(sandbox):
    repo, refs = sandbox
    cases = {"authorization_not_granted": {"authorized": False},
             "authorization_scope": {"execution_scope": "something-else"},
             "data_root_mismatch": {"data_root": "/elsewhere"},
             "dependency_mismatch": {"third_party_versions": {"numpy": "0", "pyarrow": "0", "python": "0", "yaml": "0"}},
             "configuration_mismatch": {"configuration": {"path": F.CANONICAL_CONFIG_PATH, "sha256": "0" * 64}},
             "amendment_not_approved": {"amendment": {"path": F.AMENDMENT_PATH, "status": "DRAFT", "git_blob": "x"}},
             "frozen_reference_mismatch": {"protocol": {"tag": "proto", "commit": "0" * 40}},
             "code_provenance_mismatch": {"dependency_scope": "some other discovery model"}}
    for code, override in cases.items():
        path = _authorize(repo, refs, **override)
        with pytest.raises(ExecutionRefused) as e:
            auth_mod.authorize_real(path, repo_root=repo, refs=refs)
        assert e.value.code == code, code
    for text in ("Status: DRAFT. NOT YET APPROVED.\n",
                 "# amendment without any draft wording and without an approval record\n",
                 APPROVED_RECORD.replace("APPROVED\n", "DRAFT_NOT_APPROVED\n", 1),
                 APPROVED_RECORD.replace("sandbox reviewer", "none"),
                 APPROVED_RECORD + APPROVED_RECORD):
        (repo / F.AMENDMENT_PATH).write_text(text, encoding="utf-8")
        _git(repo, "commit", "-q", "-am", "amendment variant")
        path = _authorize(repo, refs)
        with pytest.raises(ExecutionRefused) as e:
            auth_mod.authorize_real(path, repo_root=repo, refs=refs)
        assert e.value.code == "amendment_not_approved", text


def test_provenance_covers_behavior_affecting_dependencies():
    files = behavior_files(REPO_ROOT)
    for required in ("src/data/market_exceptions.py", "src/__init__.py", "src/data/__init__.py",
                     "scripts/run_m4_inventory.py", "src/research/predictive_value/inventory/frozen.py"):
        assert required in files
    assert not any("information_decay" in f for f in files)
    rec = provenance_record(REPO_ROOT, F.CANONICAL_CONFIG_PATH, "x" * 64)
    assert rec["behavior_code"]["file_count"] == len(files)
    assert set(rec["third_party_versions"]) == {"numpy", "pyarrow", "python", "yaml"}


# ------------------------------------------------------------------------------------------------
# Mandatory 24: CLI exit codes
# ------------------------------------------------------------------------------------------------
def _cli(*args):
    return subprocess.run([sys.executable, "-B", str(SCRIPT), *args], cwd=str(REPO_ROOT), capture_output=True, text=True)


def test_m24_cli_exit_codes(tmp_path):
    assert _cli().returncode == 2
    fx = build_fixture(tmp_path / "go")
    p = _cli("synthetic", "--fixture-root", str(fx.root), "--out", str(tmp_path / "o_go"))
    assert p.returncode == 0 and "status: GO-ELIGIBLE" in p.stdout
    fx = build_fixture(tmp_path / "nogo", events=default_events(n_pre=20))
    assert _cli("synthetic", "--fixture-root", str(fx.root), "--out", str(tmp_path / "o_ng")).returncode == 10
    fx = build_fixture(tmp_path / "stop", bars=BarSpec(duplicate={(cpi_instant(2022, 1), "SPY", 2)}))
    p = _cli("synthetic", "--fixture-root", str(fx.root), "--out", str(tmp_path / "o_st"))
    assert p.returncode == 20 and "STOP-INTEGRITY" in p.stderr
    assert _cli("synthetic", "--fixture-root", str(fx.root), "--out", str(tmp_path / "o_st")).returncode == 30
    assert _cli("synthetic", "--fixture-root", str(REPO_ROOT), "--out", str(tmp_path / "o_r")).returncode == 3
    p = _cli("real", "--out", str(tmp_path / "o_real"))
    assert p.returncode == 3 and not (tmp_path / "o_real").exists()


def test_cli_import_has_no_side_effects(monkeypatch):
    called = []
    spec = importlib.util.spec_from_file_location("m4_inventory_cli_under_test", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: called.append(a))
    spec.loader.exec_module(mod)
    assert called == [] and callable(mod.main)


# ------------------------------------------------------------------------------------------------
# Mandatory 27-28: global boundaries; determinism
# ------------------------------------------------------------------------------------------------
def _expected_blocks(scheduled, cutoff, k=4):
    """Independent re-derivation of §4.3 (3) for one (step, group)."""
    before = [t for t in scheduled if t < cutoff]
    v = len(before) // 2
    region = before[len(before) - v:]
    sizes = [v // k + (1 if i < v % k else 0) for i in range(k)]
    out, pos = [], 0
    for size in sizes:
        chunk = region[pos:pos + size]
        nxt = region[pos + size] if pos + size < len(region) else cutoff
        start = chunk[0] if chunk else nxt
        out.append((cid(start), cid(nxt)))
        pos += size
    return out


def test_m27_boundary_table_is_global(tmp_path):
    _, res, out = run_fx(tmp_path, "all")
    assert res.stages == list(runner_mod.STAGES)
    assert res.stages.index("boundaries_fingerprinted") < res.stages.index("bar_status") < res.stages.index("panel_eligibility")
    months = [(2020 + (6 + i) // 12, (6 + i) % 12 + 1) for i in range(54)]   # 2020-07 .. 2024-12
    cpi = [cpi_instant(y, m) for (y, m) in months]
    for step in (cpi_instant(2023, 1), cpi_instant(2023, 5), cpi_instant(2024, 11)):
        got = [(r["block_start_utc"], r["block_end_utc"]) for r in rows(out, "boundaries.csv")
               if r["step_cluster_id"] == cid(step) and r["group"] == "CPI"]
        assert got == _expected_blocks(cpi, step)
    evs = default_events()                         # heavy family- and symbol-specific ineligibility ...
    for e in evs:
        if e.family == "CORE_CPI_MOM" and e.instant.year == 2022:
            e.surprise_std_status = "insufficient_history"
    drop = {(cpi_instant(2022, m), "QQQ"): {0} for m in range(1, 13)}
    drop.update({(nfp_instant(2021, m), "SPY"): {3} for m in range(1, 13)})
    _, _, out2 = run_fx(tmp_path, "masked", events=evs, bars=BarSpec(drop=drop))
    assert (out / "boundaries.csv").read_bytes() == (out2 / "boundaries.csv").read_bytes()   # ... moves nothing
    assert "symbol" not in rows(out, "boundaries.csv")[0] and "event_family" not in rows(out, "boundaries.csv")[0]


def test_m28_byte_identical_repeated_synthetic_runs(tmp_path):
    fx, _, o1 = run_fx(tmp_path)
    assert run_synthetic_inventory(fx.root, tmp_path / "o2").status == GO_ELIGIBLE
    ok, bad = verify_reproduction(o1, tmp_path / "o2")
    assert ok and bad == []
    _, _, o3 = run_fx(tmp_path, "shuf", shuffle_seed=7)
    for name in CSV_FILES:
        assert (o1 / name).read_bytes() == (o3 / name).read_bytes(), name


def test_outputs_do_not_depend_on_local_timezone(tmp_path, monkeypatch):
    _, _, o1 = run_fx(tmp_path, "utc")
    monkeypatch.setenv("TZ", "Asia/Kolkata")
    time.tzset()
    try:
        _, _, o2 = run_fx(tmp_path, "tz")
    finally:
        monkeypatch.delenv("TZ", raising=False)
        time.tzset()
    for name in CSV_FILES:
        assert (o1 / name).read_bytes() == (o2 / name).read_bytes(), name


# ------------------------------------------------------------------------------------------------
# Reader boundary and leakage
# ------------------------------------------------------------------------------------------------
def test_unauthorized_column_access_is_refused(tmp_path):
    fx = build_fixture(tmp_path / "root")
    ev = fx.root / "data/processed/event_response/event_response_v2.parquet"
    reader = ProjectedParquetReader(ev, "event_table", EVENT_ALLOWED_COLUMNS, EVENT_VALIDITY_ONLY_COLUMNS, EVENT_SCHEMA)
    for col in ("actual", "forecast", "surprise_raw", "post5m_ret", "expected_post5m_ret", "surprise_std"):
        with pytest.raises(ForbiddenColumnRequest):
            reader.read(["event_id", col])
    with pytest.raises(ForbiddenColumnRequest):
        reader.usable_value_mask("actual")
    bars = ProjectedParquetReader(fx.root / "data/interim/alpaca/sip/SPY/1min/raw/2022.parquet", "bars:x",
                                  BAR_ALLOWED_COLUMNS)
    for col in ("open", "high", "low", "close", "volume", "vwap", "transactions"):
        with pytest.raises(ForbiddenColumnRequest):
            bars.read([col])


def test_reads_are_always_explicit_allowlisted_projections(tmp_path, read_spy):
    _, res, _ = run_fx(tmp_path)
    tables = [c[1] for c in read_spy if c[0] == "table"]
    assert res.status == GO_ELIGIBLE and tables and None not in tables
    allowed = set(EVENT_ALLOWED_COLUMNS) | set(EVENT_VALIDITY_ONLY_COLUMNS) | set(BAR_ALLOWED_COLUMNS)
    assert set().union(*map(set, tables)) <= allowed
    assert all("surprise_std" not in c or c == ("surprise_std",) for c in tables)


def test_forbidden_columns_present_but_unread_and_no_values_leak(tmp_path, caplog):
    caplog.set_level(logging.DEBUG, logger="m4.inventory")
    _, res, out = run_fx(tmp_path, "go")
    _, res2, out2 = run_fx(tmp_path, "stop", bars=BarSpec(duplicate={(cpi_instant(2022, 1), "SPY", 2)}))
    assert res.status == GO_ELIGIBLE and res2.status == STOP_INTEGRITY
    with pytest.raises(ForbiddenColumnRequest) as exc:
        ProjectedParquetReader(tmp_path / "root_go/data/processed/event_response/event_response_v2.parquet",
                               "event_table", EVENT_ALLOWED_COLUMNS).read(["close"])
    blobs = [p.read_bytes().decode("utf-8") for d in (out, out2) for p in d.iterdir()] + [caplog.text, str(exc.value)]
    for marker in MARKER_STRINGS:
        assert not any(marker in b for b in blobs), marker


def test_guard_is_active_inside_a_run(tmp_path, monkeypatch):
    from src.research.predictive_value.inventory import bars as bars_mod
    fx = build_fixture(tmp_path / "root")
    decoy = fx.root / "data/processed/event_response/event_response_windows.parquet"
    pq.write_table(pa.table({"ret": [0.0777777]}), decoy)
    real = bars_mod.load_bar_minutes

    def sneaky(inputs, cfg, symbol):
        open(decoy, "rb").close()
        return real(inputs, cfg, symbol)
    monkeypatch.setattr(runner_mod, "load_bar_minutes", sneaky)
    res = run_synthetic_inventory(fx.root, tmp_path / "out")
    assert (res.status, res.reasons) == (STOP_INTEGRITY, ["data_access_policy"])


def test_data_access_guard_refuses_non_allowlisted_files(tmp_path):
    root = tmp_path / "r"
    (root / "data").mkdir(parents=True)
    allowed, other, elsewhere = root / "data" / "ok.parquet", root / "data" / "secret.parquet", tmp_path / "x.parquet"
    for p in (allowed, other, elsewhere):
        pq.write_table(pa.table({"x": [1]}), p)
    with data_access_guard([allowed], [root / "data"]):
        open(allowed, "rb").close()
        for p in (other, elsewhere):
            with pytest.raises(DataAccessPolicyError):
                open(p, "rb")
    open(other, "rb").close()


def test_target_completion_and_block_partition_units():
    cut = 10**15
    check_target_completion([cut - 35 * NS_MIN], cut, 35, "ok")
    with pytest.raises(InventoryStop) as e:
        check_target_completion([cut - 34 * NS_MIN], cut, 35, "x")
    assert e.value.code == "target_completion_violation"
    for n in range(0, 301):                    # exhaustive property check (no hypothesis dependency)
        sizes = block_sizes(n // 2, 4)
        assert sum(sizes) == n // 2 and max(sizes) - min(sizes) <= 1 and sizes == sorted(sizes, reverse=True)


# ================================================================================================
# Revision 3: targeted regression tests (synthetic fixtures and sandbox git repositories only)
# ================================================================================================
import dataclasses                                                                                # noqa: E402
from zoneinfo import ZoneInfo                                                                     # noqa: E402

import numpy as np                                                                                # noqa: E402
import pyarrow.compute as pc                                                                      # noqa: E402

NY = ZoneInfo("America/New_York")


def _cfg_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --- 1, 2, 20: grant freshness and configuration binding (synthetic boundary) --------------------
def test_r3_01_stale_grant_after_config_mutation_is_refused(tmp_path, read_spy):
    fx = build_fixture(tmp_path / "root")
    grant, cfg = auth_mod.synthetic_grant(fx.root)
    fx.config_path.write_text(fx.config_path.read_text(encoding="utf-8") + "# edited after the grant\n",
                              encoding="utf-8")
    res = runner_mod._execute(grant, cfg, tmp_path / "out")
    assert res.status == REFUSED and res.reasons == ["stale_grant"]
    assert read_spy == [] and not (tmp_path / "out").exists()


def test_r3_20_frozen_constant_mutation_after_grant_rejected_before_input_io(tmp_path, read_spy):
    fx = build_fixture(tmp_path / "root")
    grant, cfg = auth_mod.synthetic_grant(fx.root)
    write_config_mapping(fx.root, dict(fx.raw_config, window_minutes={"first": -1, "last": 0}))
    res = runner_mod._execute(grant, cfg, tmp_path / "out")
    assert res.status == REFUSED and res.reasons == ["configuration_mismatch"]
    assert read_spy == [] and not (tmp_path / "out").exists()


def test_r3_02_forged_config_object_retaining_old_hash_is_refused(tmp_path, read_spy):
    fx = build_fixture(tmp_path / "root")
    grant, cfg = auth_mod.synthetic_grant(fx.root)
    forged = dataclasses.replace(cfg, window_first=-1, window_last=0)
    assert forged.source_sha256 == cfg.source_sha256 == _cfg_sha(fx.config_path)   # the old hash is kept
    res = runner_mod._execute(grant, forged, tmp_path / "out")
    assert res.status == REFUSED and res.reasons == ["configuration_object_mismatch"]
    assert read_spy == [] and not (tmp_path / "out").exists()
    for change in ({"thresholds": dataclasses.replace(cfg.thresholds, n_min_train=1)}, {"research_end": dt.date(2030, 1, 1)},
                   {"groups": ("NFP", "CPI")}, {"source_sha256": "0" * 64}):
        res = runner_mod._execute(grant, dataclasses.replace(cfg, **change), tmp_path / "out")
        assert res.status == REFUSED and not (tmp_path / "out").exists(), change
    assert runner_mod._execute(grant, cfg, tmp_path / "out").status == GO_ELIGIBLE   # the honest object still runs


# --- 3, 4, 5, 7, 17: real-mode binding in sandbox repositories (never executed) -----------------
def _sandbox_grant(sandbox):
    repo, refs = sandbox
    path = _authorize(repo, refs)
    grant, cfg = auth_mod.authorize_real(path, repo_root=repo, refs=refs)
    return repo, refs, path, grant, cfg


def test_r3_real_grant_is_revalidated_and_bound_to_executing_code_root(sandbox, tmp_path, monkeypatch, read_spy):
    repo, refs, path, grant, cfg = _sandbox_grant(sandbox)
    res = runner_mod._execute(grant, cfg, tmp_path / "o")          # sandbox repo is not the executing code root
    assert res.status == REFUSED and res.reasons == ["code_root_mismatch"]
    assert read_spy == [] and not (tmp_path / "o").exists()
    monkeypatch.setattr(auth_mod, "CODE_ROOT", repo)                # revalidation only; nothing is executed
    assert auth_mod.revalidate_grant(grant, cfg) == cfg
    with pytest.raises(ExecutionRefused) as e:
        auth_mod.revalidate_grant(grant, dataclasses.replace(cfg, window_first=-1, window_last=0))
    assert e.value.code == "configuration_object_mismatch"


def test_r3_03_modified_authorization_document_invalidates_grant(sandbox, monkeypatch):
    repo, refs, path, grant, cfg = _sandbox_grant(sandbox)
    monkeypatch.setattr(auth_mod, "CODE_ROOT", repo)
    text = path.read_text(encoding="utf-8").replace("sandbox gate test; never executed", "a different statement")
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ExecutionRefused) as e:                      # uncommitted edit
        auth_mod.revalidate_grant(grant, cfg)
    assert e.value.code == "uncommitted_source"
    _git(repo, "commit", "-q", "-am", "authorization edited")
    with pytest.raises(ExecutionRefused) as e:                      # committed edit: identity changed
        auth_mod.revalidate_grant(grant, cfg)
    assert e.value.code == "stale_grant"


def test_r3_04_modified_frozen_methodology_document(sandbox, monkeypatch):
    repo, refs, path, grant, cfg = _sandbox_grant(sandbox)
    monkeypatch.setattr(auth_mod, "CODE_ROOT", repo)
    doc = repo / F.PROTOCOL_DOC
    doc.write_text(doc.read_text(encoding="utf-8") + "edited in the working tree\n", encoding="utf-8")
    for state in ("working tree only", "committed at HEAD"):
        if state == "committed at HEAD":
            _git(repo, "commit", "-q", "-am", "protocol document edited at HEAD")
        with pytest.raises(ExecutionRefused) as e:
            auth_mod.revalidate_grant(grant, cfg)
        assert e.value.code == "frozen_document_mismatch", state
        with pytest.raises(ExecutionRefused) as e:
            auth_mod.authorize_real(path, repo_root=repo, refs=refs)
        assert e.value.code == "frozen_document_mismatch", state
    assert _git(repo, "merge-base", "--is-ancestor", refs["protocol"]["commit"], "HEAD").returncode == 0  # ancestor ok


def test_r3_07_changed_dependency_after_grant_issuance(sandbox, monkeypatch):
    repo, refs, path, grant, cfg = _sandbox_grant(sandbox)
    monkeypatch.setattr(auth_mod, "CODE_ROOT", repo)
    dep = repo / "src/data/market_exceptions.py"
    dep.write_text(dep.read_text(encoding="utf-8") + "\n# behavior-affecting edit after the grant\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "dependency changed after grant")
    with pytest.raises(ExecutionRefused) as e:
        auth_mod.revalidate_grant(grant, cfg)
    assert e.value.code == "code_provenance_mismatch"
    cfg_file = repo / F.CANONICAL_CONFIG_PATH                     # and a committed configuration edit
    _git(repo, "revert", "--no-edit", "HEAD")
    cfg_file.write_text(cfg_file.read_text(encoding="utf-8") + "# committed edit\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "config changed after grant")
    with pytest.raises(ExecutionRefused) as e:
        auth_mod.revalidate_grant(grant, cfg)
    assert e.value.code == "configuration_mismatch"


def test_r3_05_amendment_requires_positive_approval_record():
    text = (REPO_ROOT / F.AMENDMENT_PATH).read_text(encoding="utf-8")
    record = auth_mod.parse_approval_record(text)                  # the repository amendment (document text only)
    assert record == {"approval_status": "APPROVED", "approved_by": "handybald (project owner)",
                      "approval_date": "2026-10-13"}
    stripped = text.replace("NOT APPROVED", "").replace("NOT YET APPROVED", "").replace("DRAFT", "")
    with pytest.raises(ExecutionRefused) as e:                     # absence of draft wording is not approval
        auth_mod.parse_approval_record(stripped.split("<!-- m4-approval-record")[0])
    assert e.value.code == "amendment_not_approved"


def test_r3_17_uncommitted_code_refused_before_and_accepted_after_commit(tmp_path):
    """Commit-independent replacement of the revision-2 m22 test: the condition is created in a
    sandbox repository, so the test does not depend on the development repository's git state."""
    repo = tmp_path / "precommit"
    _sandbox_tree(repo)
    _git(repo, "init", "-q")
    code = ["src/research/predictive_value", "scripts/run_m4_inventory.py"]
    _git(repo, "add", "-A", "--", ".", *[f":!{c}" for c in code])
    _git(repo, "commit", "-q", "-m", "everything except the inventory code")
    _git(repo, "tag", "-a", "proto", "-m", "p")
    _git(repo, "tag", "-a", "pd", "-m", "d")
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    refs = {"protocol": {"tag": "proto", "commit": head}, "problem_definition": {"tag": "pd", "commit": head}}
    assert _git(repo, "ls-files", "--others", "--exclude-standard", "--", *code).stdout.strip()   # really untracked
    cfg_sha = _cfg_sha(repo / F.CANONICAL_CONFIG_PATH)
    prov = provenance_record(repo, F.CANONICAL_CONFIG_PATH, cfg_sha)
    body = {"authorized": True, "execution_scope": auth_mod.EXECUTION_SCOPE, "protocol": refs["protocol"],
            "problem_definition": refs["problem_definition"],
            "amendment": {"path": F.AMENDMENT_PATH, "status": "APPROVED",
                          "git_blob": _git(repo, "rev-parse", f"HEAD:{F.AMENDMENT_PATH}").stdout.strip()},
            "configuration": {"path": F.CANONICAL_CONFIG_PATH, "sha256": cfg_sha},
            "behavior_code_sha256": prov["behavior_code"]["aggregate_sha256"],
            "test_files_sha256": prov["test_files"]["aggregate_sha256"], "third_party_versions": third_party_versions(),
            "dependency_scope": prov["dependency_scope"], "data_root": ".", "expected_input_byte_sha256": None, "approved_by": "sandbox",
            "approval_date": "2026-10-11", "statement": "sandbox; never executed"}
    auth = repo / "config" / "sandbox_authorization.yaml"
    auth.write_text(yaml.safe_dump({auth_mod.AUTH_KEY: body}), encoding="utf-8")
    _git(repo, "add", "--", "config/sandbox_authorization.yaml")
    _git(repo, "commit", "-q", "-m", "authorization only")
    with pytest.raises(ExecutionRefused) as e:                     # pre-commit: refused
        auth_mod.authorize_real(auth, repo_root=repo, refs=refs)
    assert e.value.code == "untracked_code"
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "inventory code committed")
    grant, cfg = auth_mod.authorize_real(auth, repo_root=repo, refs=refs)   # post-commit: gate passes (no execution)
    assert grant.mode == "real" and cfg.source_sha256 == cfg_sha


# --- 6: dependency discovery through parent initializers ------------------------------------------
def test_r3_06_parent_init_imports_are_discovered(tmp_path):
    tree = {"src/__init__.py": "from src.hidden import X\n",
            "src/hidden.py": "from src.deeper import Y\nX = Y\n",
            "src/deeper.py": "Y = 1\n",
            "src/research/__init__.py": "",
            "src/research/predictive_value/__init__.py": "",
            "src/research/predictive_value/mod.py": "Z = 2\n",
            "src/unrelated.py": "W = 3\n"}
    for rel, text in tree.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(text, encoding="utf-8")
    expected = ["src/__init__.py", "src/deeper.py", "src/hidden.py", "src/research/__init__.py",
                "src/research/predictive_value/__init__.py", "src/research/predictive_value/mod.py"]
    assert behavior_files(tmp_path) == expected
    before = provenance_record(tmp_path, "c", "0" * 64)["behavior_code"]["aggregate_sha256"]
    (tmp_path / "src/hidden.py").write_text("from src.deeper import Y\nX = Y + 1\n", encoding="utf-8")
    changed = provenance_record(tmp_path, "c", "0" * 64)["behavior_code"]["aggregate_sha256"]
    assert changed != before                                        # the hidden dependency is fingerprinted
    (tmp_path / "src/unrelated.py").write_text("W = 4\n", encoding="utf-8")         # outside the closure
    assert provenance_record(tmp_path, "c", "0" * 64)["behavior_code"]["aggregate_sha256"] == changed


# --- 8, 9, 10: E* calendar semantics are recomputed, never trusted --------------------------------
def _tamper_calendar(src: Path, dst: Path, edit) -> Path:
    shutil.copytree(src, dst)
    lines = (dst / "calendar.csv").read_text(encoding="utf-8").split("\n")
    header = lines[0].split(",")
    body = [dict(zip(header, ln.split(","))) for ln in lines[1:] if ln]
    edit(body)
    text = "\n".join([lines[0]] + [",".join(r[h] for h in header) for r in body]) + "\n"
    (dst / "calendar.csv").write_text(text, encoding="utf-8")
    _reseal(dst)
    return dst


def test_r3_08_to_10_calendar_semantics_rejected_after_reseal(tmp_path):
    fx, res, out = run_fx(tmp_path)
    assert res.status == GO_ELIGIBLE

    def shift_ny_date(body):
        d = dt.date.fromisoformat(body[3]["ny_date"])
        body[3]["ny_date"] = (d + dt.timedelta(days=1)).isoformat()

    def first_eval_index(body):
        return next(i for i, r in enumerate(body) if r["is_eval_step"] == "true")

    def flip_eval(body):
        body[first_eval_index(body) - 1]["is_eval_step"] = "true"

    def cross_month(body):                                          # changes regime and N4 offset
        r = body[first_eval_index(body)]
        r["ny_date"] = "2022-12-31"

    def regroup(body):
        r = next(r for r in body if r["group"] == "CPI")
        r["group"] = "NFP"

    def reorder_families(body):
        r = next(r for r in body if ";" in r["families_present"])
        r["families_present"] = ";".join(reversed(r["families_present"].split(";")))

    def swap_rows(body):
        body[4], body[5] = body[5], body[4]

    def instant_mismatch(body):
        body[2]["instant_utc"] = body[2]["instant_utc"].replace(":30:00Z", ":31:00Z")

    cases = {"ny_date": (shift_ny_date, "ny_date"), "eval": (flip_eval, "evaluation membership"),
             "regime_n4": (cross_month, "ny_date"), "group": (regroup, "group of"),
             "families": (reorder_families, "families_present"), "order": (swap_rows, "chronological"),
             "instant": (instant_mismatch, "calendar.csv is not canonical")}
    for name, (edit, msg) in cases.items():
        bad = _tamper_calendar(out, tmp_path / f"t_{name}", edit)
        with pytest.raises(EstarUnsupported, match=msg):
            load_estar(bad, fx.config_path, "synthetic", trust(fx))
    est = load_estar(out, fx.config_path, "synthetic", trust(fx))
    for c in est.calendar:                                          # independent derivation from the UTC instant
        local = dt.datetime.fromtimestamp(c.instant_ns / 1e9, tz=UTC).astimezone(NY).date()
        assert c.ny_date == local
        assert est.regimes[c.cluster_id] == (1 if local < dt.date(2020, 3, 1) else 2 if local < dt.date(2022, 1, 1) else 3)
        assert est.n4_offsets[c.cluster_id] == 12 * (local.year - 2023) + local.month - 1
        assert c.is_eval_step == (c.instant_ns >= int(dt.datetime(2023, 1, 1, 5, tzinfo=UTC).timestamp()) * 10**9)


# --- 11, 12, 13: manifest provenance against trusted identities -----------------------------------
def _tamper_manifest(src: Path, dst: Path, edit) -> Path:
    shutil.copytree(src, dst)
    m = manifest(dst)
    edit(m)
    (dst / "manifest.json").write_bytes(json_bytes(m))
    _reseal(dst)
    return dst


def test_r3_11_12_empty_code_fingerprint_and_inputs_rejected(tmp_path):
    fx, _, out = run_fx(tmp_path)
    cases = {"code": (lambda m: m.update(code_fingerprint={}), "code_fingerprint"),
             "inputs": (lambda m: m.update(inputs=[]), "inputs field"),
             "missing_field": (lambda m: m.pop("parameters"), "manifest fields"),
             "extra_field": (lambda m: m.update(note="x"), "manifest fields"),
             "files_empty": (lambda m: m["code_fingerprint"]["behavior_code"].update(files=[], file_count=0),
                             "behavior_code"),
             "input_dropped": (lambda m: m.update(inputs=m["inputs"][1:]), "exactly the inventory input"),
             "input_type": (lambda m: m["inputs"][0].update(byte_sha256=7), "input record")}
    for name, (edit, msg) in cases.items():
        bad = _tamper_manifest(out, tmp_path / f"m_{name}", edit)
        with pytest.raises(EstarUnsupported, match=msg):
            load_estar(bad, fx.config_path, "synthetic", trust(fx))


def test_r3_13_provenance_mismatch_despite_valid_csv_hashes(tmp_path):
    fx, res, out = run_fx(tmp_path)
    with pytest.raises(EstarUnsupported, match="no trusted identity"):
        load_estar(out, fx.config_path, "synthetic")

    def forge_code(m):                                              # self-consistent, but not the trusted code
        beh = m["code_fingerprint"]["behavior_code"]
        beh["files"][0]["sha256"] = "f" * 64
        beh["aggregate_sha256"] = hashlib.sha256(json.dumps([[f["path"], f["sha256"]] for f in beh["files"]],
                                                            separators=(",", ":")).encode()).hexdigest()
    bad = _tamper_manifest(out, tmp_path / "forged_code", forge_code)
    with pytest.raises(EstarUnsupported, match="behavior_code differs from the trusted"):
        load_estar(bad, fx.config_path, "synthetic", trust(fx))
    with pytest.raises(EstarUnsupported, match="behavior_code differs from the trusted"):
        load_estar(out, fx.config_path, "synthetic", dataclasses.replace(trust(fx), behavior_code_sha256="0" * 64))
    true_inputs = {r["path"]: r["byte_sha256"] for r in manifest(out)["inputs"]}
    assert load_estar(out, fx.config_path, "synthetic", trust(fx, input_byte_sha256=true_inputs)).estar_id == res.estar_id
    wrong = dict(true_inputs, **{F.FROZEN_INPUTS["research_config"]: "0" * 64})
    with pytest.raises(EstarUnsupported, match="input file identities"):
        load_estar(out, fx.config_path, "synthetic", trust(fx, input_byte_sha256=wrong))
    with pytest.raises(EstarUnsupported, match="trusted expected identifier"):
        load_estar(out, fx.config_path, "synthetic",
                   dataclasses.replace(trust(fx), expected_estar_id="Estar-v1-0000000000000000"))
    rc = fx.root / F.FROZEN_INPUTS["research_config"]               # an input changed after the inventory ran
    rc.write_text(rc.read_text(encoding="utf-8") + "# changed\n", encoding="utf-8")
    with pytest.raises(EstarUnsupported, match="input file identities"):
        load_estar(out, fx.config_path, "synthetic", trust(fx))


# --- 14, 15: manifest construction failures are structured -----------------------------------------
def _boom(*a, **k):
    raise RuntimeError("injected")


@pytest.mark.parametrize("target", ["_base_manifest", "json_bytes"])
def test_r3_14_15_manifest_construction_failure_is_execution_failed(tmp_path, monkeypatch, target):
    fx, first, good = run_fx(tmp_path, "good")
    assert first.status == GO_ELIGIBLE
    before = {n: (good / n).read_bytes() for n in OUTPUT_FILES}
    monkeypatch.setattr(runner_mod, target, _boom)
    res = run_synthetic_inventory(fx.root, tmp_path / "out_fail")
    assert res.status == EXECUTION_FAILED and res.reasons == ["manifest_construction_failed:RuntimeError"]
    assert not res.published and res.estar_id is None and not (tmp_path / "out_fail").exists()
    assert not [p for p in tmp_path.iterdir() if ".partial-" in p.name]
    with pytest.raises(EstarUnsupported):
        load_estar(tmp_path / "out_fail", fx.config_path, "synthetic", trust(fx))
    assert run_synthetic_inventory(fx.root, good).reasons == ["output_exists"]
    assert {n: (good / n).read_bytes() for n in OUTPUT_FILES} == before
    stop = build_fixture(tmp_path / "stop", bars=BarSpec(duplicate={(cpi_instant(2022, 1), "SPY", 2)}))
    res = run_synthetic_inventory(stop.root, tmp_path / "out_stop")
    assert res.status == EXECUTION_FAILED and res.reasons == ["stop_manifest_construction_failed:RuntimeError"]
    assert not (tmp_path / "out_stop").exists()
    spec = importlib.util.spec_from_file_location(f"m4_cli_{target}", SCRIPT)
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    assert cli.main(["synthetic", "--fixture-root", str(fx.root), "--out", str(tmp_path / "out_cli")]) == 30
    assert not (tmp_path / "out_cli").exists()
    assert load_estar(good, fx.config_path, "synthetic", trust(fx)).estar_id == first.estar_id


# --- 16: canonical group order ---------------------------------------------------------------------
def test_r3_16_yaml_group_order_permutation(tmp_path):
    base_fx, base, base_out = run_fx(tmp_path, "base")
    fx = build_fixture(tmp_path / "root_perm")
    canonical = "groups: {CPI: [CPI_MOM, CORE_CPI_MOM], NFP: [NFP]}"
    text = fx.config_path.read_text(encoding="utf-8")
    assert text.count(canonical) == 1
    fx.config_path.write_text(text.replace(canonical, "groups:\n  NFP: [NFP]\n  CPI: [CPI_MOM, CORE_CPI_MOM]"),
                              encoding="utf-8")
    assert list(yaml.safe_load(fx.config_path.read_text(encoding="utf-8"))["groups"]) == ["NFP", "CPI"]
    out = tmp_path / "out_perm"
    res = run_synthetic_inventory(fx.root, out)
    assert res.status == GO_ELIGIBLE and res.estar_id == base.estar_id
    for name in CSV_FILES:                                          # canonical outputs independent of key order
        assert (out / name).read_bytes() == (base_out / name).read_bytes(), name
    first_step = rows(out, "boundaries.csv")[0]["step_cluster_id"]
    order = [r["group"] for r in rows(out, "boundaries.csv") if r["step_cluster_id"] == first_step]
    assert list(dict.fromkeys(order)) == ["CPI", "NFP"]             # frozen order: CPI before NFP
    m = manifest(out)
    assert m["parameters"]["configuration"]["sha256"] == _cfg_sha(fx.config_path)   # bound to the actual bytes
    assert m["parameters"]["configuration"]["sha256"] != manifest(base_out)["parameters"]["configuration"]["sha256"]
    for i, bad in enumerate(("groups: {CPI: [CPI_MOM], NFP: [NFP, CORE_CPI_MOM]}",       # membership change
                             "groups: {CPI: [CORE_CPI_MOM, CPI_MOM], NFP: [NFP]}",       # member order change
                             "groups: {CPI: [CPI_MOM, CORE_CPI_MOM], NFP: [NFP], X: []}")):
        f2 = build_fixture(tmp_path / f"root_bad{i}")
        f2.config_path.write_text(f2.config_path.read_text(encoding="utf-8").replace(canonical, bad), encoding="utf-8")
        r = run_synthetic_inventory(f2.root, tmp_path / f"out_bad{i}")
        assert r.status == REFUSED and r.reasons == ["configuration_mismatch"], bad


# --- 18, 19: pandas representations and the valid IEEE NaN -----------------------------------------
def _flags(path):
    reader = ProjectedParquetReader(path, "event_table", EVENT_ALLOWED_COLUMNS, EVENT_VALIDITY_ONLY_COLUMNS, EVENT_SCHEMA)
    return reader.validity_flags("surprise_std")


def test_r3_18_canonical_pandas_nullable_parquet_metadata(tmp_path):
    p = tmp_path / "nullable.parquet"
    pd.DataFrame({"surprise_std": pd.array([1.5, None, float("inf"), float("-inf")], dtype="Float64")}).to_parquet(p)
    meta = [c for c in pq.read_schema(p).pandas_metadata["columns"] if c["name"] == "surprise_std"][0]
    assert meta["numpy_type"] == "Float64"
    back = pd.read_parquet(p)["surprise_std"]                       # default read restores the nullable dtype
    assert str(back.dtype) == "Float64"
    valid, valid_nan = _flags(p)
    assert valid == [True, False, True, True] and valid_nan == [False] * 4
    assert back.notna().tolist() == valid
    assert pd.read_parquet(p, dtype_backend="numpy_nullable")["surprise_std"].notna().tolist() == valid
    assert pd.Series(back.to_numpy(dtype="float64", na_value=np.nan)).notna().tolist() == valid
    # The M2 producer construction (surprise.py: Float64 from a Python list) normalizes NaN to NA,
    # and both its Float64 and float64 writes store null, never a valid NaN.
    produced = pd.array([0.75, None, float("nan"), -2.0], dtype="Float64")
    for i, ser in enumerate((pd.Series(produced), pd.Series(produced).astype("float64"))):
        q = tmp_path / f"producer{i}.parquet"
        pd.DataFrame({"surprise_std": ser}).to_parquet(q)
        assert _flags(q) == ([True, False, False, True], [False] * 4)
    # A valid NaN needs an operation the producer does not perform (unmasked Float64 arithmetic).
    x = pd.array([0.0, 1.0], dtype="Float64")
    q = tmp_path / "arith.parquet"
    pd.DataFrame({"surprise_std": x / x}).to_parquet(q)
    assert _flags(q) == ([True, True], [True, False])


def test_r3_19_valid_ieee_nan_is_stop_integrity_not_an_eligibility_decision(tmp_path):
    evs = default_events()
    next(e for e in evs if e.event_id == "CPI-202106").surprise_std = "nan"
    fx, res, out = run_fx(tmp_path, "nan", events=evs)
    assert res.status == STOP_INTEGRITY and res.reasons == ["surprise_std_valid_nan"]
    assert os.listdir(out) == ["manifest.json"] and manifest(out)["verdict"] == STOP_INTEGRITY
    table = pq.read_table(fx.root / F.FROZEN_INPUTS["event_table"], columns=["surprise_std"]).column(0)
    assert pc.sum(pc.and_(table.is_valid(), pc.is_nan(table))).as_py() == 2      # both symbol rows, Arrow-valid
    nulls = default_events()
    next(e for e in nulls if e.event_id == "CPI-202106").surprise_std = "null"
    _, res_null, out_null = run_fx(tmp_path, "null", events=nulls)
    assert res_null.status == GO_ELIGIBLE                           # a null is the canonical encoding: ineligible
    fam = {r["event_id"]: r["reason"] for r in rows(out_null, "family_status.csv")}
    assert fam["CPI-202106"] == "surprise_std_null"


# ================================================================================================
# Final correction: execution provenance in load_estar is checked against a TRUSTED historical
# execution identity. Expected identities come from the repository/environment (`trust`), from a
# committed authorization record, or from test constants -- never from the manifest being loaded.
# ================================================================================================
from src.research.predictive_value.inventory import provenance as provenance_mod                 # noqa: E402
from src.research.predictive_value.inventory.estar import trusted_context_from_authorization      # noqa: E402

HIST_VERSIONS = {"numpy": "1.21.0", "pyarrow": "9.0.0", "python": "3.8.10", "yaml": "5.4"}


def _agg(files):
    """Independent restatement of the documented aggregate formula (for SELF-CONSISTENT forgeries)."""
    return hashlib.sha256(json.dumps([[f["path"], f["sha256"]] for f in files], separators=(",", ":")).encode()).hexdigest()


def _drop_test_file(m):
    t = m["code_fingerprint"]["test_files"]
    t["files"] = t["files"][:1]
    t["file_count"], t["aggregate_sha256"] = 1, _agg(t["files"])


def _forge_test_hash(m):
    t = m["code_fingerprint"]["test_files"]
    t["files"][0]["sha256"] = "e" * 64
    t["aggregate_sha256"] = _agg(t["files"])


def _forge_everything(m):
    """Every provenance member replaced, every aggregate recomputed: internally consistent."""
    c = m["code_fingerprint"]
    for key in ("behavior_code", "test_files"):
        for f in c[key]["files"]:
            f["sha256"] = "d" * 64
        c[key]["aggregate_sha256"] = _agg(c[key]["files"])
    c["third_party_versions"] = {"numpy": "FAKE", "pyarrow": "FAKE", "python": "FAKE", "yaml": "FAKE"}
    c["dependency_scope"] = "forged scope"


def _set(key, value):
    return lambda m: m["code_fingerprint"].__setitem__(key, value)


PROVENANCE_TAMPERS = {
    "01_empty_versions": (_set("third_party_versions", {}), "third_party_versions must map"),
    "02_missing_dependency": (lambda m: m["code_fingerprint"]["third_party_versions"].pop("numpy"),
                              "third_party_versions must map"),
    "03_forged_versions": (_set("third_party_versions", {"numpy": "FAKE", "pyarrow": "FAKE", "python": "FAKE",
                                                         "yaml": "FAKE"}), "third_party_versions differ"),
    "03b_one_forged_version": (lambda m: m["code_fingerprint"]["third_party_versions"].__setitem__("pyarrow", "0.0.1"),
                               "third_party_versions differ"),
    "03c_version_wrong_type": (lambda m: m["code_fingerprint"]["third_party_versions"].__setitem__("numpy", 2),
                               "third_party_versions must map"),
    "04_incorrect_key": (lambda m: m["code_fingerprint"]["third_party_versions"].__setitem__(
        "pyyaml", m["code_fingerprint"]["third_party_versions"].pop("yaml")), "third_party_versions must map"),
    "05_empty_test_files": (_set("test_files", {}), "test_files provenance is missing"),
    "05b_test_files_no_entries": (lambda m: m["code_fingerprint"]["test_files"].update(
        files=[], file_count=0, aggregate_sha256=_agg([])), "test_files provenance is missing"),
    "06_missing_test_file": (_drop_test_file, "test_files does not list exactly"),
    "07_forged_test_hash": (_forge_test_hash, "test_files differs from the trusted"),
    "07b_test_count_wrong_type": (lambda m: m["code_fingerprint"]["test_files"].__setitem__("file_count", "2"),
                                  "test_files provenance is missing"),
    "08_null_scope": (_set("dependency_scope", None), "dependency_scope must be a non-empty string"),
    "08b_empty_scope": (_set("dependency_scope", ""), "dependency_scope must be a non-empty string"),
    "09_incorrect_scope": (_set("dependency_scope", "dynamic imports included"), "dependency_scope differs"),
    "10_self_consistent_forgery": (_forge_everything, "behavior_code differs from the trusted"),
    "14_behavior_aggregate": (lambda m: m["code_fingerprint"]["behavior_code"].__setitem__("aggregate_sha256", "0" * 64),
                              "behavior_code aggregate does not match"),
    "14b_test_aggregate": (lambda m: m["code_fingerprint"]["test_files"].__setitem__("aggregate_sha256", "0" * 64),
                           "test_files aggregate does not match"),
    "14c_unsorted_behavior": (lambda m: m["code_fingerprint"]["behavior_code"].update(
        files=list(reversed(m["code_fingerprint"]["behavior_code"]["files"])),
        aggregate_sha256=_agg(list(reversed(m["code_fingerprint"]["behavior_code"]["files"])))), "not canonical"),
    "14d_extra_member": (lambda m: m["code_fingerprint"]["test_files"].__setitem__("note", "x"),
                         "test_files provenance is missing"),
}


@pytest.fixture(scope="module")
def go_inventory(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("prov")
    fx = build_fixture(tmp / "root")
    out = tmp / "out"
    res = run_synthetic_inventory(fx.root, out)
    assert res.status == GO_ELIGIBLE
    return fx, res, out


@pytest.mark.parametrize("name", sorted(PROVENANCE_TAMPERS))
def test_final_provenance_tampering_rejected_despite_unchanged_estar(go_inventory, tmp_path, name):
    fx, res, out = go_inventory
    edit, msg = PROVENANCE_TAMPERS[name]
    bad = _tamper_manifest(out, tmp_path / "bad", edit)
    for csv in CSV_FILES:                                            # the E* content is untouched
        assert (bad / csv).read_bytes() == (out / csv).read_bytes()
    m = manifest(bad)
    assert m["estar_fingerprint"] == res.estar_fingerprint and m["estar_id"] == res.estar_id
    assert estar_id(estar_fingerprint({n: hashlib.sha256((bad / n).read_bytes()).hexdigest() for n in CSV_FILES})) \
        == res.estar_id
    with pytest.raises(EstarUnsupported, match=msg):
        load_estar(bad, fx.config_path, "synthetic", trust(fx))


def test_final_11_trusted_context_must_be_complete(go_inventory):
    fx, _, out = go_inventory
    good = trust(fx)
    with pytest.raises(TypeError):                                   # identities are required, no defaults
        TrustedContext(good.behavior_code_sha256, inputs_root=fx.root)
    incomplete = {"behavior_none": {"behavior_code_sha256": None}, "tests_empty": {"test_files_sha256": ""},
                  "tests_short": {"test_files_sha256": "abc"}, "versions_empty": {"third_party_versions": {}},
                  "versions_missing": {"third_party_versions": {k: v for k, v in good.third_party_versions.items()
                                                                if k != "python"}},
                  "versions_none": {"third_party_versions": None}, "scope_none": {"dependency_scope": None},
                  "scope_empty": {"dependency_scope": ""}, "no_inputs": {"inputs_root": None, "input_byte_sha256": None}}
    for name, change in incomplete.items():
        with pytest.raises(EstarUnsupported, match="trusted context incomplete|no trusted input identity"):
            load_estar(out, fx.config_path, "synthetic", dataclasses.replace(good, **change))
    with pytest.raises(EstarUnsupported, match="no trusted identity context"):
        load_estar(out, fx.config_path, "synthetic", dict(vars(good)))


def test_final_12_historical_environment_accepted_without_current_versions(tmp_path, monkeypatch):
    fx = build_fixture(tmp_path / "root")
    with monkeypatch.context() as mp:                                # the run happened under other libraries
        mp.setattr(provenance_mod, "third_party_versions", lambda: dict(HIST_VERSIONS))
        res = run_synthetic_inventory(fx.root, tmp_path / "out")
    assert res.status == GO_ELIGIBLE
    out = tmp_path / "out"
    assert manifest(out)["code_fingerprint"]["third_party_versions"] == HIST_VERSIONS      # recorded at execution
    current = trust(fx)                                              # load-time environment differs
    assert dict(current.third_party_versions) != HIST_VERSIONS
    historical = dataclasses.replace(current, third_party_versions=dict(HIST_VERSIONS))    # expected, from the test
    assert load_estar(out, fx.config_path, "synthetic", historical).estar_id == res.estar_id
    with pytest.raises(EstarUnsupported, match="third_party_versions differ"):
        load_estar(out, fx.config_path, "synthetic", current)


def test_final_13_valid_provenance_accepted(go_inventory):
    fx, res, out = go_inventory
    est = load_estar(out, fx.config_path, "synthetic", trust(fx))
    assert est.estar_id == res.estar_id and est.fingerprint == res.estar_fingerprint


# ================================================================================================
# Authorization -> TrustedContext: a committed record must be SEMANTICALLY valid at its anchor
# commit before it can establish trust. All repositories are disposable (tmp_path); no record is
# ever created in the research repository; nothing is executed against real data.
# ================================================================================================
AUTH_REL = "config/sandbox_authorization.yaml"


@pytest.fixture
def historical(tmp_path, monkeypatch):
    """A synthetic GO inventory plus a sandbox repository whose canonical configuration is that
    inventory's configuration. For this test only, the fixture's registry identity stands in for the
    frozen registry identity (the real profile otherwise accepts only the real registry)."""
    fx = build_fixture(tmp_path / "root")
    monkeypatch.setitem(F.FROZEN_DATA_IDENTITY, "registry_content_sha256",
                        fx.raw_config["frozen_hashes"]["registry_content_sha256"])
    repo = tmp_path / "sandbox"
    _sandbox_tree(repo)
    shutil.copy(fx.config_path, repo / F.CANONICAL_CONFIG_PATH)
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "sandbox")
    _git(repo, "tag", "-a", "proto", "-m", "p")
    _git(repo, "tag", "-a", "pd", "-m", "d")
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    refs = {"protocol": {"tag": "proto", "commit": head}, "problem_definition": {"tag": "pd", "commit": head}}
    return {"fx": fx, "repo": repo, "refs": refs, "tmp": tmp_path}


def _run(h, name="out", versions=None, monkeypatch=None):
    out = h["tmp"] / name
    if versions is None:
        res = run_synthetic_inventory(h["fx"].root, out)
    else:
        with monkeypatch.context() as mp:                            # the historical execution environment
            mp.setattr(provenance_mod, "third_party_versions", lambda: dict(versions))
            res = run_synthetic_inventory(h["fx"].root, out)
    assert res.status == GO_ELIGIBLE
    return res, out


def _record(h, **override):
    _authorize(h["repo"], h["refs"], **override)
    return _git(h["repo"], "rev-parse", "HEAD").stdout.strip()


def _ctx(h, commit, **kw):
    return trusted_context_from_authorization(commit, AUTH_REL, repo_root=h["repo"], inputs_root=h["fx"].root,
                                              refs=h["refs"], **kw)


def _refused(h, commit, code, **kw):
    with pytest.raises(EstarUnsupported) as e:
        _ctx(h, commit, **kw)
    assert str(e.value) == f"trusted execution record invalid: {code}"


# Independently stated expectations: (record override, expected refusal code).
INVALID_RECORDS = {
    "01_authorized_false": ({"authorized": False}, "authorization_not_granted"),
    "01b_authorized_string": ({"authorized": "true"}, "authorization_not_granted"),
    "02_execution_scope": ({"execution_scope": "m4-i1-outcome-free-inventory-real-v2"}, "authorization_scope"),
    "03_config_sha": ({"configuration": {"path": F.CANONICAL_CONFIG_PATH, "sha256": "0" * 64}}, "configuration_mismatch"),
    "03b_config_path": ({"configuration": {"path": "config/other.yaml", "sha256": "0" * 64}}, "configuration_mismatch"),
    "04_amendment_draft": ({"amendment": {"path": F.AMENDMENT_PATH, "status": "DRAFT", "git_blob": None}},
                           "amendment_not_approved"),
    "05_amendment_blob": ({"amendment": {"path": F.AMENDMENT_PATH, "status": "APPROVED", "git_blob": "0" * 40}},
                          "amendment_mismatch"),
    "06_protocol_tag_unknown": ({"protocol": {"tag": "no-such-tag", "commit": None}}, "frozen_reference_mismatch"),
    "07_protocol_commit": ({"protocol": {"tag": "proto", "commit": "1" * 40}}, "frozen_reference_mismatch"),
    "08_problem_definition": ({"problem_definition": {"tag": "pd", "commit": "2" * 40}}, "frozen_reference_mismatch"),
    "09_behavior_code": ({"behavior_code_sha256": "a" * 64}, "code_provenance_mismatch"),
    "09b_test_files": ({"test_files_sha256": "b" * 64}, "code_provenance_mismatch"),
    "10_dependency_scope": ({"dependency_scope": "static and dynamic imports"}, "code_provenance_mismatch"),
    "10b_versions_empty": ({"third_party_versions": {}}, "dependency_mismatch"),
    "10c_versions_key": ({"third_party_versions": {"numpy": "1", "pyarrow": "1", "python": "1", "pyyaml": "1"}},
                         "dependency_mismatch"),
    "10d_data_root": ({"data_root": "/elsewhere"}, "data_root_mismatch"),
    "10e_inputs_schema": ({"expected_input_byte_sha256": {"data/x.parquet": "0" * 64}}, "input_identity_schema"),
    "10f_approval_date": ({"approval_date": "yesterday"}, "authorization_schema"),
}


@pytest.mark.parametrize("name", sorted(INVALID_RECORDS))
def test_auth_ctx_committed_but_invalid_record_is_rejected(historical, name):
    override, code = INVALID_RECORDS[name]
    h = historical
    for key in ("protocol", "problem_definition"):                   # fill placeholders from the sandbox refs
        if key in override and override[key]["commit"] is None:
            override = dict(override, **{key: dict(override[key], commit=h["refs"][key]["commit"])})
    commit = _record(h, **override)
    assert _git(h["repo"], "status", "--porcelain").stdout.strip() == ""   # committed and unmodified
    _refused(h, commit, code)


def test_auth_ctx_the_five_reviewer_counterexamples_cannot_load_estar(historical):
    h = historical
    res, out = _run(h)
    cases = [({"authorized": False}, "authorization_not_granted"),
             ({"execution_scope": "other"}, "authorization_scope"),
             ({"configuration": {"path": F.CANONICAL_CONFIG_PATH, "sha256": "0" * 64}}, "configuration_mismatch"),
             ({"amendment": {"path": F.AMENDMENT_PATH, "status": "DRAFT", "git_blob": "x"}}, "amendment_not_approved"),
             ({"protocol": {"tag": "nonexistent-tag", "commit": "0" * 40}}, "frozen_reference_mismatch")]
    for override, code in cases:
        _refused(h, _record(h, **override), code)
    assert load_estar(out, h["fx"].config_path, "synthetic", _ctx(h, _record(h))).estar_id == res.estar_id


def test_auth_ctx_06_tag_missing_from_repository(historical):
    h = historical
    commit = _record(h)
    _ctx(h, commit)                                                  # valid while the tag exists
    _git(h["repo"], "tag", "-d", "proto")
    _refused(h, commit, "frozen_reference_mismatch")


def test_auth_ctx_11_missing_or_malformed_trust_anchor(historical):
    h = historical
    commit = _record(h)
    for bad in (None, "", commit[:12], "HEAD", "proto", "f" * 40):
        _refused(h, bad, "authorization_anchor")
    for path in ("", "/abs/auth.yaml", "../auth.yaml", "config/./a.yaml"):
        with pytest.raises(EstarUnsupported, match="authorization_anchor"):
            trusted_context_from_authorization(commit, path, repo_root=h["repo"], inputs_root=h["fx"].root,
                                               refs=h["refs"])
    with pytest.raises(EstarUnsupported, match="authorization_missing"):
        trusted_context_from_authorization(commit, "config/absent.yaml", repo_root=h["repo"],
                                           inputs_root=h["fx"].root, refs=h["refs"])
    first = _git(h["repo"], "rev-list", "--max-parents=0", "HEAD").stdout.strip()   # commit without a record
    _refused(h, first, "authorization_missing")
    rec = h["repo"] / AUTH_REL                                       # a record missing one identity field
    body = yaml.safe_load(rec.read_text(encoding="utf-8"))
    del body[auth_mod.AUTH_KEY]["dependency_scope"]
    rec.write_text(yaml.safe_dump(body), encoding="utf-8")
    _git(h["repo"], "commit", "-q", "-am", "record without dependency_scope")
    _refused(h, _git(h["repo"], "rev-parse", "HEAD").stdout.strip(), "authorization_schema")
    blob = _git(h["repo"], "rev-parse", f"{commit}:{AUTH_REL}").stdout.strip()
    _refused(h, commit, "authorization_anchor", expected_record_blob="0" * 40)       # wrong expected identity
    _ctx(h, commit, expected_record_blob=blob)                                      # right expected identity


def test_auth_ctx_12_self_consistent_but_unauthorized_record(historical):
    """Every identity in the record is computed from its own commit, and it says authorized: true --
    but the amendment at that commit is not positively approved. Being committed and internally
    consistent does not establish trust."""
    h = historical
    amend = h["repo"] / F.AMENDMENT_PATH
    amend.write_text("# sandbox amendment\n\n" + APPROVED_RECORD.replace(
        "approval_status: APPROVED", "approval_status: DRAFT_NOT_APPROVED"), encoding="utf-8")
    _git(h["repo"], "commit", "-q", "-am", "amendment back to draft")
    commit = _record(h)                                              # status APPROVED + the draft's true blob
    record = yaml.safe_load(_git(h["repo"], "show", f"{commit}:{AUTH_REL}").stdout)[auth_mod.AUTH_KEY]
    assert record["authorized"] is True and record["amendment"]["status"] == "APPROVED"
    assert record["amendment"]["git_blob"] == _git(h["repo"], "rev-parse", f"{commit}:{F.AMENDMENT_PATH}").stdout.strip()
    _refused(h, commit, "amendment_not_approved")


def test_auth_ctx_09_code_at_anchor_commit_differs_from_record(historical):
    h = historical
    commit = _record(h)
    dep = h["repo"] / "src/data/market_exceptions.py"                # code changed in a LATER commit: the
    dep.write_text(dep.read_text(encoding="utf-8") + "\n# later edit\n", encoding="utf-8")   # anchor still validates
    _git(h["repo"], "commit", "-q", "-am", "later code change")
    _ctx(h, commit)
    record = (h["repo"] / AUTH_REL).read_text(encoding="utf-8")      # the same record re-committed on top of the
    (h["repo"] / AUTH_REL).write_text(record + "# recommitted\n", encoding="utf-8")       # changed code is invalid
    _git(h["repo"], "commit", "-q", "-am", "stale record recommitted")
    _refused(h, _git(h["repo"], "rev-parse", "HEAD").stdout.strip(), "code_provenance_mismatch")


def test_auth_ctx_13_correct_historical_authorization_loads_estar(historical):
    h = historical
    res, out = _run(h)
    commit = _record(h)
    ctx = _ctx(h, commit)
    record = yaml.safe_load(_git(h["repo"], "show", f"{commit}:{AUTH_REL}").stdout)[auth_mod.AUTH_KEY]
    assert (ctx.behavior_code_sha256, ctx.test_files_sha256, dict(ctx.third_party_versions), ctx.dependency_scope,
            ctx.configuration_sha256) == (record["behavior_code_sha256"], record["test_files_sha256"],
                                          record["third_party_versions"], record["dependency_scope"],
                                          record["configuration"]["sha256"])
    assert ctx.configuration_sha256 == hashlib.sha256(h["fx"].config_path.read_bytes()).hexdigest()
    est = load_estar(out, h["fx"].config_path, "synthetic", ctx)
    assert est.estar_id == res.estar_id and est.fingerprint == res.estar_fingerprint
    (h["repo"] / AUTH_REL).write_text("garbage: [\n", encoding="utf-8")   # working tree is irrelevant: the
    assert load_estar(out, h["fx"].config_path, "synthetic", _ctx(h, commit)).estar_id == res.estar_id  # anchor is git


def test_auth_ctx_14_historical_environment_and_different_identity(historical, monkeypatch):
    h = historical
    res, out = _run(h, "hist", versions=HIST_VERSIONS, monkeypatch=monkeypatch)
    assert dict(third_party_versions()) != HIST_VERSIONS            # the load-time environment differs
    commit = _record(h, third_party_versions=dict(HIST_VERSIONS))
    ctx = _ctx(h, commit)
    assert load_estar(out, h["fx"].config_path, "synthetic", ctx).estar_id == res.estar_id
    with pytest.raises(ExecutionRefused) as e:                       # purpose A still requires the current env
        auth_mod.authorize_real(h["repo"] / AUTH_REL, repo_root=h["repo"], refs=h["refs"])
    assert e.value.code == "dependency_mismatch"
    other = _ctx(h, _record(h))                                      # a DIFFERENT valid historical identity
    with pytest.raises(EstarUnsupported, match="third_party_versions differ"):
        load_estar(out, h["fx"].config_path, "synthetic", other)
    with pytest.raises(EstarUnsupported, match="trusted authorized configuration"):   # another authorized config
        load_estar(out, h["fx"].config_path, "synthetic", dataclasses.replace(ctx, configuration_sha256="c" * 64))


@pytest.mark.parametrize("attack", ["versions_empty", "versions_fake", "test_files_empty", "scope_none"])
def test_auth_ctx_15_reviewer_manifest_attacks_rejected_under_authorized_context(historical, attack):
    h = historical
    res, out = _run(h)
    ctx = _ctx(h, _record(h))
    edit = {"versions_empty": _set("third_party_versions", {}),
            "versions_fake": _set("third_party_versions", {"numpy": "FAKE", "pyarrow": "FAKE", "python": "FAKE",
                                                           "yaml": "FAKE"}),
            "test_files_empty": _set("test_files", {}), "scope_none": _set("dependency_scope", None)}[attack]
    bad = _tamper_manifest(out, h["tmp"] / f"bad_{attack}", edit)
    assert manifest(bad)["estar_id"] == res.estar_id                 # E* identity unchanged by the attack
    with pytest.raises(EstarUnsupported):
        load_estar(bad, h["fx"].config_path, "synthetic", ctx)
    assert load_estar(out, h["fx"].config_path, "synthetic", ctx).estar_id == res.estar_id
