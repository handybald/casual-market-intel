"""Synthetic tests of the M4-v2 §AE2 pre-fit surprise diagnostics (methodology §AE2; approved clarification C1-C11).
Fully offline: fixtures live in temporary directories, every surprise value is synthetic, and the real §AE2 run is
never executed."""
from __future__ import annotations

import builtins
import csv
import dataclasses
import datetime as dt
import io
import itertools
import json
import os
import random
import shutil
import socket
import struct
import subprocess
import sys
from decimal import ROUND_HALF_EVEN, Decimal, getcontext
from fractions import Fraction
from pathlib import Path

import pyarrow as pa
import pytest

from src.research.m4v2_acquisition import contract as AC
from src.research.m4v2_ae2 import authorization as AUTH
from src.research.m4v2_ae2 import frozen as F
from src.research.m4v2_ae2 import population as POP
from src.research.m4v2_ae2 import runner as R
from src.research.m4v2_ae2 import sources as SRC
from src.research.m4v2_ae2 import stats as ST
from src.research.predictive_value.inventory.access import EVENT_SCHEMA, ProjectedParquetReader
from src.research.predictive_value.inventory.errors import ExecutionRefused, ForbiddenColumnRequest, InventoryStop
from tests import _m4v2_ae2_fixtures as AF
from tests import _m4v2_inventory_fixtures as FX

REPO = Path(__file__).resolve().parents[1]
STOP, COMPLETE, REFUSED = "STOP-INTEGRITY", "COMPLETE", "REFUSED"
getcontext().prec = 60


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
    return AF.build(tmp_path_factory.mktemp("ae2") / "root")


@pytest.fixture(scope="module")
def result(built, tmp_path_factory):
    res = R.run_synthetic_ae2(built.fixture, tmp_path_factory.mktemp("out") / "run")
    assert res.status == COMPLETE, res.reasons
    return res


def read_csv(path: Path):
    return list(csv.DictReader(io.StringIO(path.read_text())))


def copy_root(built, tmp_path) -> Path:
    root = tmp_path / "root"
    shutil.copytree(built.root, root)
    return root


def run_on(built, root, tmp_path, **replace):
    return R.run_synthetic_ae2(dataclasses.replace(built.fixture, root=root, **replace), tmp_path / "out")


# =====================================================================================================================
# Independent oracle (different algorithms: counting mid-ranks, Decimal square root, Decimal ROUND_HALF_EVEN)
# =====================================================================================================================
def oracle_midrank(values):
    return [Fraction(sum(1 for w in values if w < v)) + Fraction(sum(1 for w in values if w == v) + 1, 2) for v in values]


def oracle_rho_e6(x, y):
    n = len(x)
    if n < 2:
        return None
    rx, ry = oracle_midrank(x), oracle_midrank(y)
    mx, my = sum(rx) / n, sum(ry) / n
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    vx, vy = sum((a - mx) ** 2 for a in rx), sum((b - my) ** 2 for b in ry)
    if vx == 0 or vy == 0:
        return None
    num = Decimal(cov.numerator) / Decimal(cov.denominator) * Decimal(1_000_000)
    den = (Decimal((vx * vy).numerator) / Decimal((vx * vy).denominator)).sqrt()
    return int((num / den).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))


def oracle_outputs(root: Path, values) -> dict:
    """Re-derive all three CSVs from the fixture's known synthetic values and the D14 files (csv module only)."""
    d14 = root / F.D14_OUTPUT_DIR
    pe = read_csv(d14 / "panel_eligibility.csv")
    bars = {d: {(r["cluster_id"], r["symbol"]): r["status"] for r in read_csv(d14 / F.BAR_STATUS_FILE[d])} for d in F.DESIGNS}
    ev = {}
    for r in FX.event_rows():
        if r["ts"] is not None:
            ev[(r["event_family"], dt.datetime.fromtimestamp(r["ts"], tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))] = r
    dom = {}
    for r in pe:
        dom.setdefault((r["cluster_id"], r["event_family"]), {})[r["symbol"]] = r["panel_ok"] == "true"
    sign_rows, q_rows, s_rows = [], [], []
    for f in F.FAMILIES:
        pop = []
        for (cid, fam) in sorted(dom):
            if fam != f:
                continue
            e = ev[(f, cid)]
            v = values[e["event_id"]]
            if e["event_status"] == "usable" and e["surprise_std_status"] == "ok" and v is not None:
                pop.append((cid, v))
        n = len(pop)
        order = sorted(pop, key=lambda t: (abs(t[1]), t[0]))
        sizes = [n // 4 + (1 if i < n % 4 else 0) for i in range(4)]
        quart, pos = {}, 0
        for qi, size in enumerate(sizes, start=1):
            for cid, _v in order[pos:pos + size]:
                quart[cid] = qi
            pos += size
        for s in F.SYMBOLS:
            for d in F.DESIGNS:
                ind = {cid: (int(dom[(cid, f)][s]) if d == "C" else int(bars[d][(cid, s)] == "valid")) for cid, _v in pop}
                for sg in (-1, 0, 1):
                    g = [cid for cid, v in pop if (v > 0) - (v < 0) == sg]
                    sign_rows.append(f"{f},{s},{d},{sg},{len(g)},{sum(ind[c] for c in g)}")
                for q in (1, 2, 3, 4):
                    g = [cid for cid, _v in pop if quart[cid] == q]
                    q_rows.append(f"{f},{s},{d},{q},{len(g)},{sum(ind[c] for c in g)}")
                rho = oracle_rho_e6([abs(v) for _c, v in pop], [ind[c] for c, _v in pop])
                s_rows.append(f"{f},{s},{d},{n},{'' if rho is None else rho}")
    mk = lambda name, rows: (",".join(F.HEADERS[name]) + "\n" + "\n".join(rows) + "\n").encode()  # noqa: E731
    return {F.SIGN_FILE: mk(F.SIGN_FILE, sign_rows), F.QUARTILE_FILE: mk(F.QUARTILE_FILE, q_rows),
            F.SPEARMAN_FILE: mk(F.SPEARMAN_FILE, s_rows)}


def test_outputs_equal_the_independent_oracle_byte_for_byte(built, result):
    exp = oracle_outputs(built.root, built.values)
    for name, data in exp.items():
        assert (result.out_dir / name).read_bytes() == data, name


# =====================================================================================================================
# Exact statistics (C4-C8) against the clarification's hand-checked table and independent oracles
# =====================================================================================================================
@pytest.mark.parametrize("x,y,expected", [
    ([1, 2], [0, 1], 1_000_000),                                   # A no ties
    ([1, 1, 2, 2, 3, 5], [0, 1, 1, 0, 1, 1], 426401),              # B reference
    ([1, 2, 3, 4, 5], [0, 0, 1, 0, 1], 577350),                    # C ties in e only
    ([1, 1, 2, 2], [0, 0, 1, 1], 1_000_000),                       # D both tied
    ([1, 2, 3], [1, 1, 1], None),                                  # E all eligible
    ([1, 2, 3], [0, 0, 0], None),                                  # F none eligible
    ([4], [1], None), ([], [], None),                              # G n < 2
    ([1, 2, 3, 4], [1, 1, 0, 0], -894427),                         # H negative
    ([2, 2, 2], [0, 1, 1], None),                                  # H' constant |S|
    ([1, 2], [1, 0], -1_000_000),                                  # exactly -1
    ([1, 1, 1, 2], [1, 0, 1, 1], 333333),                          # J
])
def test_clarification_examples(x, y, expected):
    assert ST.spearman_rho_e6(x, y) == expected
    assert oracle_rho_e6(x, y) == expected


def test_shortcut_formula_and_tie_breaking_are_not_used():
    x, y = [1, 1, 2, 2, 3, 5], [0, 1, 1, 0, 1, 1]
    rx = [Fraction(r, 2) for r in ST.doubled_midranks(x)]
    ry = [Fraction(r, 2) for r in ST.doubled_midranks(y)]
    n = 6
    shortcut = 1 - Fraction(6) * sum((a - b) ** 2 for a, b in zip(rx, ry)) / (n * (n * n - 1))
    assert round(shortcut * 10 ** 6) == 528571 != ST.spearman_rho_e6(x, y)
    assert ST.doubled_midranks(x) == [3, 3, 7, 7, 10, 12]               # ties share mid-ranks (not broken)


@pytest.mark.parametrize("num,den,expected", [
    (1, 4, 0), (3, 4, 2), (5, 4, 2), (7, 4, 4), (-1, 4, 0), (-3, 4, -2), (-5, 4, -2), (-7, 4, -4),     # exact halves
    (1_000_001, 4, 500000), (1_000_003, 4, 500002), (2, 1, 2), (0, 9, 0),
    (999_999, 1, 999_999), (3, 2, 2), (-3, 2, -2),                      # 3/sqrt(2) = 2.1213...
])
def test_exact_integer_half_even_rounding(num, den, expected):
    assert ST.round_half_even_scaled(num, den) == expected
    exact = (Decimal(num) / Decimal(den).sqrt()).quantize(Decimal(1), rounding=ROUND_HALF_EVEN)
    assert int(exact) == expected


def test_spearman_agrees_with_oracle_on_random_tied_infinite_and_signed_zero_inputs():
    rnd = random.Random(20261102)
    pool = (0.0, -0.0, 0.5, 1.0, 1.0, 2.5, float("inf"), float("-inf"), 3.0)
    for _ in range(3000):
        n = rnd.randint(0, 30)
        s = [rnd.choice(pool) for _ in range(n)]
        e = [rnd.randint(0, 1) for _ in range(n)]
        x = [abs(v) for v in s]
        assert ST.spearman_rho_e6(x, e) == oracle_rho_e6(x, e)


def test_input_order_independence():
    x, y = [1, 1, 2, 2, 3, 5], [0, 1, 1, 0, 1, 1]
    assert {ST.spearman_rho_e6([x[i] for i in p], [y[i] for i in p]) for p in itertools.permutations(range(6))} == {426401}


def test_sign_abs_infinity_and_signed_zero():
    assert [ST.sign(v) for v in (-2.0, -0.0, 0.0, 3.0, float("-inf"), float("inf"))] == [-1, 0, 0, 1, -1, 1]
    assert ST.abs_value(float("-inf")) == float("inf") and str(ST.abs_value(-0.0)) == "0.0"
    assert ST.doubled_midranks([float("inf"), 5.0, float("inf"), 0.0, -0.0 * 1]) == [9, 6, 9, 3, 3]


@pytest.mark.parametrize("n,sizes", [(0, (0, 0, 0, 0)), (1, (1, 0, 0, 0)), (2, (1, 1, 0, 0)), (3, (1, 1, 1, 0)),
                                     (4, (1, 1, 1, 1)), (5, (2, 1, 1, 1)), (6, (2, 2, 1, 1)), (7, (2, 2, 2, 1)),
                                     (9, (3, 2, 2, 2)), (127, (32, 32, 32, 31))])
def test_quartile_sizes(n, sizes):
    assert ST.quartile_sizes(n) == sizes


def test_quartile_ties_broken_by_cluster_id_only():
    members = [(1.0, "2020-03"), (1.0, "2020-01"), (1.0, "2020-02"), (2.0, "2020-04")]
    assert ST.quartile_labels(members) == {"2020-01": 1, "2020-02": 2, "2020-03": 3, "2020-04": 4}
    all_tied = [(0.0, c) for c in ("b", "a", "d", "c", "e")]
    assert ST.quartile_labels(all_tied) == {"a": 1, "b": 1, "c": 2, "d": 3, "e": 4}
    assert ST.spearman_rho_e6([1, 1, 1, 2], [1, 0, 1, 1]) == 333333          # unchanged by the cluster order
    with pytest.raises(ValueError):
        ST.quartile_labels([(1.0, "a"), (2.0, "a")])


# =====================================================================================================================
# Population construction (C1-C3) end to end
# =====================================================================================================================
def _spearman_n(result):
    return {(r["event_family"], r["symbol"], r["design"]): int(r["n"]) for r in read_csv(result.out_dir / F.SPEARMAN_FILE)}


def test_population_sizes_follow_the_usable_predicate_and_include_good_friday(built, result):
    m = json.loads((result.out_dir / F.MANIFEST).read_bytes())
    dom = m["population"]["domain_family_clusters"]
    use = m["population"]["usable_family_clusters"]
    # D14 fixture: 128 NFP, 127 CPI clusters; CPI cluster 3 has no Core CPI; unusable: CPI_MOM@5 (event_status),
    # CORE_CPI_MOM@7 (surprise_std_status), NFP@8 (Arrow null)
    assert dom == {"CPI_MOM": 127, "CORE_CPI_MOM": 126, "NFP": 128}
    assert use == {"CPI_MOM": 126, "CORE_CPI_MOM": 125, "NFP": 127}
    assert set(_spearman_n(result).values()) == {126, 125, 127}
    gf = FX.cid(FX.NON_SESSION_IDX[0])
    assert built.values[f"NFP-{FX.day(FX.NON_SESSION_IDX[0]).isoformat()}"] == 1.0
    adm = SRC.admit(SRC.Profile("synthetic", built.root, lambda: built.fixture.binding_bytes, built.fixture.expected))
    pe, bars, table = SRC.read_semantic(SRC.Profile("synthetic", built.root, lambda: built.fixture.binding_bytes,
                                                    built.fixture.expected), adm)
    pop = POP.build(pe, bars, table)
    assert gf in {mm.cluster_id for mm in pop.members["NFP"]}                    # usable Good Friday kept, e = 0
    assert all(pop.indicator[(gf, "NFP", s, d)] == 0 for s in F.SYMBOLS for d in F.DESIGNS)
    assert FX.cid(8) not in {mm.cluster_id for mm in pop.members["NFP"]}         # Arrow null: not usable
    assert FX.cid(3) not in {mm.cluster_id for mm in pop.members["CORE_CPI_MOM"]}
    ineligible = [mm for mm in pop.members["CPI_MOM"] if pop.indicator[(mm.cluster_id, "CPI_MOM", "SPY", "C")] == 0]
    assert ineligible                                                            # eligibility-0 members retained


def test_cpi_and_core_cpi_are_separate_families_with_their_own_values(built):
    profile = SRC.Profile("synthetic", built.root, lambda: built.fixture.binding_bytes, built.fixture.expected)
    pop = POP.build(*SRC.read_semantic(profile, SRC.admit(profile)))
    c21 = FX.cid(21)
    cpi = {m.cluster_id: m for m in pop.members["CPI_MOM"]}[c21]
    core = {m.cluster_id: m for m in pop.members["CORE_CPI_MOM"]}[c21]
    assert cpi.event_id.startswith("CPI_MOM-") and core.event_id.startswith("CORE_CPI_MOM-") and cpi.event_id != core.event_id
    assert str(cpi.s) == "-0.0" and str(core.s) == "0.0"                          # each family keeps its own S
    for f in F.FAMILIES:
        ids = [m.cluster_id for m in pop.members[f]]
        assert len(ids) == len(set(ids))                                          # once per family


def test_infinities_and_signed_zero_end_to_end(built, result):
    rows = read_csv(result.out_dir / F.SIGN_FILE)
    zero_cpi = [r for r in rows if r["event_family"] == "CPI_MOM" and r["sign"] == "0"][0]
    n_zero = sum(1 for e, v in built.values.items() if e.startswith("CPI_MOM-") and v is not None and v == 0 and e != f"CPI_MOM-{FX.day(5).isoformat()}")
    assert int(zero_cpi["n_clusters"]) == n_zero                                  # -0.0 is in the zero group
    q = read_csv(result.out_dir / F.QUARTILE_FILE)
    assert all(r["quartile"] in ("1", "2", "3", "4") for r in q)


def test_output_schemas_grids_and_order(result):
    for name in (F.SIGN_FILE, F.QUARTILE_FILE, F.SPEARMAN_FILE):
        data = (result.out_dir / name).read_bytes()
        lines = data.decode().split("\n")
        assert data.endswith(b"\n") and b"\r" not in data and lines[0] == ",".join(F.HEADERS[name])
        assert len(lines) - 2 == F.GRID_ROWS[name]
        rows = [l.split(",") for l in lines[1:-1]]
        keys = [(F.FAMILIES.index(r[0]), F.SYMBOLS.index(r[1]), F.DESIGNS.index(r[2])) +
                ((int(r[3]),) if name != F.SPEARMAN_FILE else ()) for r in rows]
        assert keys == sorted(keys) and len(set(keys)) == len(keys)
        for r in rows:
            for fld in r[3:]:
                assert fld == "" or fld.lstrip("-").isdigit(), (name, r)
    assert sorted(os.listdir(result.out_dir)) == sorted(F.OUTPUT_FILES)


def test_zero_count_groups_and_undefined_rho_are_written(tmp_path):
    values = {k: (None if v is None else 1.0) for k, v in AF.synthetic_values().items()}   # every |S| equal
    b = AF.build(tmp_path / "root", values=values)
    res = R.run_synthetic_ae2(b.fixture, tmp_path / "out")
    assert res.status == COMPLETE
    rho = read_csv(res.out_dir / F.SPEARMAN_FILE)
    assert len(rho) == 18 and all(r["rho_e6"] == "" and int(r["n"]) > 0 for r in rho)      # Sxx = 0: undefined
    sign = read_csv(res.out_dir / F.SIGN_FILE)
    assert all(r["n_clusters"] == "0" for r in sign if r["sign"] in ("-1", "0")) and len(sign) == 54


def test_manifest_is_provenance_only_and_binds_identities(built, result):
    m = json.loads((result.out_dir / F.MANIFEST).read_bytes())
    ids = m["identities"]
    assert ids["clarification"]["sha256"] == F.CLARIFICATION["sha256"]
    assert ids["d14_binding"]["sha256"] == built.fixture.expected.binding_sha256
    assert ids["d14_binding"]["estar_v2"] == built.fixture.expected.estar_fingerprint
    assert ids["event_table"]["projection"] == list(F.EVENT_PROJECTION)
    assert "not computed" in ids["event_table"]["content_sha256"]
    assert len(ids["d14_outputs_verified"]) == 18
    assert m["outputs"] == {n: __import__("hashlib").sha256((result.out_dir / n).read_bytes()).hexdigest()
                            for n in (F.QUARTILE_FILE, F.SIGN_FILE, F.SPEARMAN_FILE)}
    assert "surprise_std\"" not in json.dumps({k: v for k, v in m.items() if k != "parameters" and k != "identities"})


# =====================================================================================================================
# Determinism
# =====================================================================================================================
def test_reruns_and_independent_fixtures_are_byte_identical(built, result, tmp_path):
    again = R.run_synthetic_ae2(built.fixture, tmp_path / "again")
    b2 = AF.build(tmp_path / "root2")
    other = R.run_synthetic_ae2(b2.fixture, tmp_path / "other")
    for name in F.OUTPUT_FILES:
        assert (again.out_dir / name).read_bytes() == (result.out_dir / name).read_bytes(), name
        assert (other.out_dir / name).read_bytes() == (result.out_dir / name).read_bytes(), name


def test_event_row_order_does_not_change_the_diagnostics(result, tmp_path):
    b = AF.build(tmp_path / "root", mutate=lambda rows: list(reversed(rows)))
    res = R.run_synthetic_ae2(b.fixture, tmp_path / "out")
    for name in (F.SIGN_FILE, F.QUARTILE_FILE, F.SPEARMAN_FILE):
        assert (res.out_dir / name).read_bytes() == (result.out_dir / name).read_bytes(), name


def test_outputs_are_never_overwritten(built, result):
    assert R.run_synthetic_ae2(built.fixture, result.out_dir).reasons == ["output_exists"]


# =====================================================================================================================
# Admission (C10) and identity failures
# =====================================================================================================================
def test_wrong_binding_hash_or_identity_stops(built, tmp_path):
    bad = dataclasses.replace(built.fixture.expected, binding_sha256="0" * 64)
    assert run_on(built, built.root, tmp_path, expected=bad).reasons == ["d14_binding_identity"]
    for fld in ("manifest_sha256", "estar_fingerprint", "trusted_fingerprint", "stage_b_sha256"):
        exp = dataclasses.replace(built.fixture.expected, **{fld: "f" * 64})
        res = R.run_synthetic_ae2(dataclasses.replace(built.fixture, expected=exp), tmp_path / f"o-{fld}")
        assert res.status == STOP and res.reasons == ["d14_binding_identity"], fld


def test_binding_verdict_must_be_go_eligible(built, tmp_path):
    data = AF.binding_bytes(built.root, verdict_override="NO GO")
    exp = dataclasses.replace(built.fixture.expected, binding_sha256=__import__("hashlib").sha256(data).hexdigest())
    res = R.run_synthetic_ae2(dataclasses.replace(built.fixture, binding_bytes=data, expected=exp), tmp_path / "out")
    assert res.status == STOP and res.reasons == ["d14_binding_identity"]


@pytest.mark.parametrize("target", ["panel_summary.csv", "family_status.csv", "bar_status_C.csv", "manifest.json"])
def test_modified_d14_output_stops(built, tmp_path, target):
    root = copy_root(built, tmp_path)
    p = root / F.D14_OUTPUT_DIR / target
    p.write_bytes(p.read_bytes() + b"\n")
    res = run_on(built, root, tmp_path)
    assert res.status == STOP and res.reasons == ["d14_output_identity"]


def test_extra_or_missing_d14_file_stops(built, tmp_path):
    root = copy_root(built, tmp_path)
    (root / F.D14_OUTPUT_DIR / "extra.csv").write_text("x\n")
    assert run_on(built, root, tmp_path).reasons == ["d14_output_identity"]
    root2 = tmp_path / "r2"
    shutil.copytree(built.root, root2)
    (root2 / F.D14_OUTPUT_DIR / "good_friday.csv").unlink()
    assert R.run_synthetic_ae2(dataclasses.replace(built.fixture, root=root2), tmp_path / "o2").reasons == ["d14_output_identity"]


def test_modified_event_table_or_stage_b_stops(built, tmp_path):
    root = copy_root(built, tmp_path)
    p = root / F.EVENT_TABLE
    p.write_bytes(p.read_bytes() + b"\0")
    assert run_on(built, root, tmp_path).reasons == ["event_table_identity"]
    root2 = tmp_path / "r2"
    shutil.copytree(built.root, root2)
    (root2 / F.STAGE_B_RECORD_PATH).write_text("changed\n")
    assert R.run_synthetic_ae2(dataclasses.replace(built.fixture, root=root2), tmp_path / "o2").reasons == ["stage_b_identity"]


@pytest.mark.parametrize("change", [{"sha256": "0" * 64}, {"tag": "m4-v2-no-such-tag"}, {"commit": "f" * 40}])
def test_incorrect_clarification_identity_stops(built, tmp_path, monkeypatch, change):
    monkeypatch.setattr(F, "CLARIFICATION", dict(F.CLARIFICATION, **change))
    res = R.run_synthetic_ae2(built.fixture, tmp_path / "out")
    assert res.status == STOP and res.reasons == ["clarification_identity"]


def test_clarification_admission_reads_the_committed_tagged_document():
    c = SRC.verify_clarification()
    assert c == F.CLARIFICATION and c["sha256"] == "94b4d5ecc31d469d08dd2146c5106494f22c013adf749808607a2d12e01da6fb"


# =====================================================================================================================
# Consistency checks over the full domain (C3.2-C3.12), unit level
# =====================================================================================================================
def _unit_inputs(events, panel=None):
    """Two NFP family-clusters; events: list of (event_id, family, cluster_id, symbol, status, sstatus, value|'null')."""
    c1, c2 = "2024-01-05T13:30:00Z", "2024-02-02T13:30:00Z"
    panel = panel or [{"cluster_id": c, "event_family": "NFP", "symbol": s, "panel_ok": "false"} for c in (c1, c2) for s in ("SPY", "QQQ")]
    bars = {d: [{"cluster_id": c, "symbol": s, "status": "valid"} for c in (c1, c2) for s in ("SPY", "QQQ")] for d in F.DESIGNS}
    cols = {c: [] for c in F.EVENT_PROJECTION}
    for eid, fam, cid, sym, st, sst, val in events:
        cols["event_id"].append(eid); cols["event_family"].append(fam)
        cols["release_timestamp_utc"].append(dt.datetime.strptime(cid, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc))
        cols["symbol"].append(sym); cols["event_status"].append(st); cols["surprise_std_status"].append(sst)
        cols["surprise_std"].append(None if val == "null" else val)
    table = pa.table({c: pa.array(v, type=pa.timestamp("us", tz="UTC") if c == "release_timestamp_utc" else
                                  (pa.float64() if c == "surprise_std" else pa.string())) for c, v in cols.items()})
    return panel, bars, table, (c1, c2)


def _ok_events(c1="2024-01-05T13:30:00Z", c2="2024-02-02T13:30:00Z", v1=1.0, v2=-2.0):
    return [(f"N{i}", "NFP", c, s, "usable", "ok", v) for i, (c, v) in enumerate(((c1, v1), (c2, v2))) for s in ("SPY", "QQQ")]


def test_unit_population_builds():
    panel, bars, table, (c1, c2) = _unit_inputs(_ok_events())
    pop = POP.build(panel, bars, table)
    assert [m.cluster_id for m in pop.members["NFP"]] == [c1, c2] and pop.members["CPI_MOM"] == ()


@pytest.mark.parametrize("case,code", [
    ("missing_event", "event_alignment"),
    ("two_event_ids", "event_alignment"),
    ("unexpected_symbol", "unexpected_event_symbol"),
    ("duplicate_row", "duplicate_event_symbol_row"),
    ("contradictory_row", "contradictory_event_symbol_rows"),
    ("inconsistent_status", "inconsistent_event_fields"),
    ("inconsistent_validity", "inconsistent_event_fields"),
    ("value_mismatch", "surprise_std_symbol_mismatch"),
    ("valid_nan", "surprise_std_valid_nan"),
    ("valid_nan_unusable_event", "surprise_std_valid_nan"),
    ("panel_ok_without_usable", "panel_ok_without_usable_surprise"),
    ("domain_shape", "domain_shape"),
])
def test_unit_integrity_stops(case, code):
    ev = _ok_events()
    panel = None
    if case == "missing_event":
        ev = [e for e in ev if e[0] != "N1"]
    elif case == "two_event_ids":
        ev = ev + [("X9", "NFP", ev[0][2], "SPY", "usable", "ok", 1.0)]
    elif case == "unexpected_symbol":
        ev = ev + [("N0", "NFP", ev[0][2], "DIA", "usable", "ok", 1.0)]
    elif case == "duplicate_row":
        ev = ev + [ev[0]]
    elif case == "contradictory_row":
        ev = ev + [ev[0][:6] + (7.0,)]
    elif case == "inconsistent_status":
        ev[1] = ev[1][:4] + ("excluded",) + ev[1][5:]
    elif case == "inconsistent_validity":
        ev[1] = ev[1][:6] + ("null",)
    elif case == "value_mismatch":
        ev[1] = ev[1][:6] + (1.5,)
    elif case == "valid_nan":
        ev[0] = ev[0][:6] + (float("nan"),); ev[1] = ev[1][:6] + (float("nan"),)
    elif case == "valid_nan_unusable_event":                    # checks run before usable-S selection
        ev[0] = ev[0][:4] + ("excluded",) + ev[0][5:6] + (float("nan"),)
        ev[1] = ev[1][:4] + ("excluded",) + ev[1][5:6] + (float("nan"),)
    elif case == "panel_ok_without_usable":
        ev[0] = ev[0][:6] + ("null",); ev[1] = ev[1][:6] + ("null",)
        c1 = ev[0][2]
        panel = [{"cluster_id": c, "event_family": "NFP", "symbol": s, "panel_ok": "true" if c == c1 else "false"}
                 for c in (c1, ev[2][2]) for s in ("SPY", "QQQ")]
    elif case == "domain_shape":
        panel = [{"cluster_id": ev[0][2], "event_family": "NFP", "symbol": "SPY", "panel_ok": "false"}]
    p, bars, table, _ = _unit_inputs(ev, panel)
    with pytest.raises(InventoryStop) as e:
        POP.build(p, bars, table)
    assert e.value.code == code


def test_unit_null_is_unusable_not_a_stop_and_signed_zero_infinity_are_usable():
    ev = _ok_events(v1=-0.0, v2=float("-inf"))
    ev += [("N2", "NFP", "2024-03-08T13:30:00Z", s, "usable", "ok", "null") for s in ("SPY", "QQQ")]
    panel, bars, table, (c1, c2) = _unit_inputs(ev)
    c3 = "2024-03-08T13:30:00Z"
    panel += [{"cluster_id": c3, "event_family": "NFP", "symbol": s, "panel_ok": "false"} for s in ("SPY", "QQQ")]
    for d in F.DESIGNS:
        bars[d] += [{"cluster_id": c3, "symbol": s, "status": "valid"} for s in ("SPY", "QQQ")]
    pop = POP.build(panel, bars, table)
    assert [m.cluster_id for m in pop.members["NFP"]] == [c1, c2]
    assert str(pop.members["NFP"][0].s) == "-0.0" and pop.members["NFP"][1].s == float("-inf")


def test_unit_mixed_signed_zero_rows_are_ieee_equal_not_a_mismatch():
    ev = _ok_events(v1=0.0)
    ev[1] = ev[1][:6] + (-0.0,)                                 # 0.0 on SPY, -0.0 on QQQ: IEEE-754 equal
    panel, bars, table, _ = _unit_inputs(ev)
    assert len(POP.build(panel, bars, table).members["NFP"]) == 2


# C3.5 exact-duplicate vs contradictory classification of a repeated (event_id, symbol) row: the complete projected row,
# surprise_std by its full binary64 encoding (no tolerance), Arrow null apart from every valid value.
_NEXT_UP_1 = struct.unpack(">d", struct.pack(">Q", struct.unpack(">Q", struct.pack(">d", 1.0))[0] + 1))[0]


@pytest.mark.parametrize("first,repeat,code", [
    (0.0, 1.0, "contradictory_event_symbol_rows"),              # Codex counterexample 1
    (-0.0, -1.0, "contradictory_event_symbol_rows"),            # Codex counterexample 2
    (0.0, 0.0, "duplicate_event_symbol_row"),
    (-0.0, -0.0, "duplicate_event_symbol_row"),
    (0.0, -0.0, "contradictory_event_symbol_rows"),             # different binary64 encodings: not an exact duplicate
    (-0.0, 0.0, "contradictory_event_symbol_rows"),
    (1.0, _NEXT_UP_1, "contradictory_event_symbol_rows"),       # one ulp apart
    (1.0, -1.0, "contradictory_event_symbol_rows"),
    (float("inf"), float("-inf"), "contradictory_event_symbol_rows"),
    (float("inf"), float("inf"), "duplicate_event_symbol_row"),
    (2.5, 2.5, "duplicate_event_symbol_row"),
    ("null", 0.0, "contradictory_event_symbol_rows"),
    (-0.0, "null", "contradictory_event_symbol_rows"),
    ("null", "null", "duplicate_event_symbol_row"),
])
def test_unit_repeated_row_classification_uses_the_complete_binary64_identity(first, repeat, code):
    ev = _ok_events(v1=first)
    ev = ev + [ev[0][:6] + (repeat,)]                           # a second SPY row of event N0
    panel, bars, table, _ = _unit_inputs(ev)
    with pytest.raises(InventoryStop) as e:
        POP.build(panel, bars, table)
    assert e.value.code == code


@pytest.mark.parametrize("field,value", [
    (1, "CPI_MOM"),                                             # event_family
    (2, "2024-01-05T13:31:00Z"),                                # release_timestamp_utc (outside the domain)
    (4, "excluded"),                                            # event_status
    (5, "missing"),                                             # surprise_std_status
])
def test_unit_repeated_row_differing_in_a_nonnumeric_field_is_contradictory(field, value):
    ev = _ok_events()
    rep = list(ev[0]); rep[field] = value
    ev = ev + [tuple(rep)]
    panel, bars, table, _ = _unit_inputs(ev)
    with pytest.raises(InventoryStop) as e:
        POP.build(panel, bars, table)
    assert e.value.code == "contradictory_event_symbol_rows"


def test_row_identity_is_collision_free_and_tags_null():
    def row(v):
        return ("N0", "NFP", 0, "SPY", "usable", "ok", v is not None, v, False)
    values = [0.0, -0.0, 1.0, -1.0, _NEXT_UP_1, 5e-324, -5e-324, float("inf"), float("-inf"), 2.5, None]
    ids = [POP._row_identity(row(v)) for v in values]
    assert len(set(ids)) == len(values)
    assert POP._row_identity(row(None))[7] == ("null",)
    assert POP._row_identity(row(-0.0))[7] == ("binary64", bytes.fromhex("8000000000000000"))


def test_unit_valid_nan_on_one_symbol_still_stops():
    ev = _ok_events()
    ev[0] = ev[0][:6] + (float("nan"),)                         # SPY NaN, QQQ 1.0: Arrow-valid NaN stop (C3.8)
    panel, bars, table, _ = _unit_inputs(ev)
    with pytest.raises(InventoryStop) as e:
        POP.build(panel, bars, table)
    assert e.value.code == "surprise_std_valid_nan"


def test_end_to_end_symbol_value_mismatch_stops(tmp_path):
    target = f"NFP-{FX.day(30).isoformat()}"

    def mutate(rows):
        return [dict(r, surprise_std=9.75) if (r["event_id"] == target and r["symbol"] == "QQQ") else r for r in rows]
    b = AF.build(tmp_path / "root", mutate=mutate)
    res = R.run_synthetic_ae2(b.fixture, tmp_path / "out")
    assert res.status == STOP and res.reasons == ["surprise_std_symbol_mismatch"]


# =====================================================================================================================
# Access boundary (C3; §AE2 data permissions)
# =====================================================================================================================
def test_semantic_reads_are_exactly_the_authorized_inputs(built, tmp_path, monkeypatch):
    import pyarrow.parquet as pq
    parsed, pq_calls = [], []
    real_parse, real_read = SRC._parse, pq.read_table
    monkeypatch.setattr(SRC, "_parse", lambda data, header, name: (parsed.append(name), real_parse(data, header, name))[1])

    def spy(source, *a, columns=None, **k):
        pq_calls.append((getattr(source, "name", str(source)), tuple(columns) if columns is not None else None))
        return real_read(source, *a, columns=columns, **k)
    monkeypatch.setattr(pq, "read_table", spy)
    res = R.run_synthetic_ae2(built.fixture, tmp_path / "out")
    assert res.status == COMPLETE
    assert sorted(parsed) == sorted(F.D14_SEMANTIC_INPUTS) and "family_status.csv" not in parsed
    assert pq_calls == [(str(built.root / F.EVENT_TABLE), F.EVENT_PROJECTION)]       # one projected read, 7 columns


def test_no_price_bearing_or_raw_file_is_opened(built, tmp_path, monkeypatch):
    opened = []
    real_open = io.open

    def spy(file, *a, **k):
        if not isinstance(file, int):
            opened.append(os.path.realpath(os.fspath(file)))
        return real_open(file, *a, **k)
    monkeypatch.setattr(builtins, "open", spy)
    monkeypatch.setattr(io, "open", spy)
    assert R.run_synthetic_ae2(built.fixture, tmp_path / "out").status == COMPLETE
    root = os.path.realpath(built.root)
    forbidden = [p for p in opened if p.startswith(root) and ("/data/raw/" in p or "/data/interim/" in p)]
    assert forbidden == []                                      # no acquisition body, normalized or historical bar file


@pytest.mark.parametrize("target", ["family_status.csv", "observation_detail.csv", "acq_normalized"])
def test_guard_refuses_unauthorized_semantic_opens(built, tmp_path, monkeypatch, target):
    real = ProjectedParquetReader.read
    path = (built.root / "data/interim/alpaca-sip-m4v2-acq-v2/SPY.parquet" if target == "acq_normalized"
            else built.root / F.D14_OUTPUT_DIR / target)

    def leaky(self, columns):
        open(path, "rb").close()
        return real(self, columns)
    monkeypatch.setattr(ProjectedParquetReader, "read", leaky)
    res = R.run_synthetic_ae2(built.fixture, tmp_path / "out")
    assert res.status == STOP and res.reasons == ["data_access_policy"]


def test_reader_refuses_forbidden_event_columns(built):
    reader = ProjectedParquetReader(built.root / F.EVENT_TABLE, "event_table", F.EVENT_PROJECTION, (), EVENT_SCHEMA)
    for col in ("actual", "spy_ret_5m", "release_id", "family_group"):
        with pytest.raises(ForbiddenColumnRequest):
            reader.read(list(F.EVENT_PROJECTION) + [col])


def test_synthetic_runs_refused_inside_repository(built, tmp_path):
    assert R.run_synthetic_ae2(dataclasses.replace(built.fixture, root=REPO), tmp_path / "o").status == REFUSED
    assert R.run_synthetic_ae2(built.fixture, REPO / "data" / "never").status == REFUSED
    assert not (REPO / "data" / "never").exists()


# =====================================================================================================================
# Real execution boundary (never executed): refusal before any input is read
# =====================================================================================================================
def test_real_run_refused_without_authorization_before_any_read(tmp_path, monkeypatch):
    opened = []
    real_open = io.open
    monkeypatch.setattr(builtins, "open", lambda f, *a, **k: (opened.append(os.fspath(f)), real_open(f, *a, **k))[1])
    for path in (None, REPO / F.AUTHORIZATION_PATH, tmp_path / "auth.yaml"):
        res = R.run_real_ae2(tmp_path / "out", path)
        assert res.status == REFUSED and res.reasons in (["authorization_missing"], ["authorization_location"])
    assert not any("/data/" in p or p.endswith(".parquet") for p in opened)
    assert not (REPO / F.REAL_OUTPUT_DIR).exists()


def _record(**over):
    rec = {"authorized": True, "ae2_scope": F.AE2_SCOPE, "d14_result_binding": dict(F.D14_BINDING),
           "estar_v2_fingerprint": F.ESTAR_V2_FINGERPRINT, "clarification": dict(F.CLARIFICATION),
           "event_table": {"path": F.EVENT_TABLE, "byte_sha256": AUTH.EVENT_TABLE_SHA256},
           "ae2_code_sha256": "1" * 64, "ae2_test_sha256": "2" * 64, "third_party_versions": {"python": "3"},
           "output_dir": F.REAL_OUTPUT_DIR, "approved_by": "owner", "approval_date": "2026-11-02",
           "expires_on": "2026-11-06", "statement": "s"}
    rec.update(over)
    return rec


@pytest.mark.parametrize("over,code", [
    ({"authorized": False}, "authorization_not_granted"),
    ({"ae2_scope": "x"}, "ae2_scope_mismatch"),
    ({"estar_v2_fingerprint": "0" * 64}, "d14_identity_mismatch"),
    ({"d14_result_binding": dict(F.D14_BINDING, sha256="0" * 64)}, "d14_identity_mismatch"),
    ({"clarification": dict(F.CLARIFICATION, sha256="0" * 64)}, "clarification_mismatch"),
    ({"event_table": {"path": F.EVENT_TABLE, "byte_sha256": "0" * 64}}, "event_table_mismatch"),
    ({"output_dir": "data/reports/elsewhere"}, "output_dir_mismatch"),
    ({"expires_on": "2026-12-31"}, "authorization_schema"),
    ({"approval_date": "2026-11-04"}, "authorization_not_yet_valid"),
    ({"approval_date": "2026-10-28", "expires_on": "2026-11-01"}, "authorization_expired"),
])
def test_record_field_checks(over, code):
    with pytest.raises(ExecutionRefused) as e:
        AUTH.check_record_fields(_record(**over), dt.date(2026, 11, 3))
    assert e.value.code == code
    AUTH.check_record_fields(_record(), dt.date(2026, 11, 3))


def test_strict_record_schema():
    import yaml
    good = yaml.safe_dump({AUTH.AUTH_KEY: _record()}).encode()
    assert AUTH.parse_record(good)["authorized"] is True
    for bad in (yaml.safe_dump({AUTH.AUTH_KEY: dict(_record(), extra=1)}).encode(),
                yaml.safe_dump({"other": _record()}).encode(), good + b"m4v2_ae2_authorization: {}\n"):
        with pytest.raises(ExecutionRefused):
            AUTH.parse_record(bad)


def test_authorization_pins_the_d14_bound_event_table_hash():
    m = json.loads((REPO / F.D14_BINDING["path"]).read_bytes()) if (REPO / F.D14_BINDING["path"]).is_file() else None
    if m is None:
        pytest.skip("D14 binding record not present")
    bound = {i["path"]: i["byte_sha256"] for i in m["data_provenance"]["inputs"]["files"]}
    assert bound[F.EVENT_TABLE] == AUTH.EVENT_TABLE_SHA256


def test_cli_has_no_default_action_and_real_is_refused():
    env = {k: v for k, v in os.environ.items() if k not in AC.CREDENTIAL_ENV_VARS}
    out = subprocess.run([sys.executable, "-W", "ignore", "scripts/run_m4v2_ae2.py"], cwd=REPO, capture_output=True,
                         text=True, env=env)
    assert out.returncode == 2
    out = subprocess.run([sys.executable, "-W", "ignore", "scripts/run_m4v2_ae2.py", "real", "--authorization",
                          F.AUTHORIZATION_PATH], cwd=REPO, capture_output=True, text=True, env=env)
    assert out.returncode == 3 and "authorization_missing" in out.stderr
    assert not (REPO / F.REAL_OUTPUT_DIR).exists()


# =====================================================================================================================
# Frozen constants and provenance
# =====================================================================================================================
def test_frozen_constants():
    assert F.EVENT_PROJECTION == ("event_id", "event_family", "release_timestamp_utc", "symbol", "event_status",
                                  "surprise_std_status", "surprise_std")
    assert F.HEADERS[F.SPEARMAN_FILE] == ("event_family", "symbol", "design", "n", "rho_e6")
    assert F.GRID_ROWS == {F.SIGN_FILE: 54, F.QUARTILE_FILE: 72, F.SPEARMAN_FILE: 18}
    assert F.ESTAR_V2_FINGERPRINT == "b2dbf70b3d256050be3a2ce84f4cdc1a0a45d61fed683999fb9c56323cf2a799"
    assert F.D14_MANIFEST_SHA256 == "8c41c4a7e3ce501887b21a58dc4024e181363f39d2490cacdff9b58f80a014e6"
    assert "family_status.csv" not in F.D14_SEMANTIC_INPUTS


def test_provenance_closure_covers_every_imported_local_module():
    import importlib
    from src.research.m4v2_ae2 import provenance as P
    for mod in ("runner", "authorization", "sources", "population", "diagnostics", "stats", "frozen", "provenance"):
        importlib.import_module(f"src.research.m4v2_ae2.{mod}")
    closure = set(P.behavior_files(REPO))
    loaded = {Path(m.__file__).resolve().relative_to(REPO).as_posix() for m in list(sys.modules.values())
              if getattr(m, "__file__", None) and str(m.__file__).startswith(str(REPO / "src"))
              and m.__name__.startswith("src.research.m4v2_ae2")}
    assert loaded <= closure, loaded - closure
