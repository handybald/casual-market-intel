"""S1 tests: deterministic M4-v2 predictive core (design C, G = 4) on synthetic data only.

Independent oracles (never the production code checking itself):
  * features: exact rational arithmetic (fractions.Fraction) of the §H/§Q/§S formulas, and the P2 §Q worked examples;
  * ridge: a 50-digit decimal.Decimal implementation (two-pass standardization, Gauss-Jordan elimination with
    partial pivoting) of P1 §6.1-§6.2;
  * walk-forward: an independent membership derivation from the scheduled calendar (P1 §4.3) with the Decimal ridge
    and the P1 §5.3 tie rule; λ may differ only inside the P1 §5.3 near-tie band (1e-9 relative), predictions within
    1e-10 relative;
  * fold counts: the frozen M4-v1 `step_counts` (the inventory's own contract arithmetic).
No test reads repository data, real prices, real surprises or E*-v2.
"""
from __future__ import annotations

import ast
import builtins
import datetime as dt
import io
import math
import os
import random
import socket
from dataclasses import replace
from decimal import Decimal, getcontext
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from src.research.m4v2_predictive import design as DS
from src.research.m4v2_predictive import features as FE
from src.research.m4v2_predictive import frozen as F
from src.research.m4v2_predictive import outputs as OUT
from src.research.m4v2_predictive import ridge as RG
from src.research.m4v2_predictive import schedule as SC
from src.research.m4v2_predictive import targets as TG
from src.research.m4v2_predictive import walkforward as WF
from src.research.m4v2_predictive.provenance import TEST_FILES, behavior_files, provenance_record
from src.research.m4v2_predictive.window import (DecisionView, FeatureCutoffViolation, Window, session_start_s,
                                                 window_from_bars)
from src.research.predictive_value.inventory.calendar import Cluster
from src.research.predictive_value.inventory.errors import InventoryStop
from src.research.predictive_value.inventory.feasibility import step_counts
from tests import _m4v2_predictive_fixtures as FX

REPO = Path(__file__).resolve().parents[1]
UTC = dt.timezone.utc
getcontext().prec = 50
KS = list(range(F.WINDOW[0], F.WINDOW[1] + 1))


# =====================================================================================================================
# helpers: hand-built windows
# =====================================================================================================================
TAU = dt.datetime(2021, 3, 10, 13, 30, tzinfo=UTC)


def make_window(closes_by_k, tau=TAU, symbol="SPY", cid="2021-03-10T13:30:00Z") -> Window:
    bars = [(tau + dt.timedelta(minutes=k), symbol, float(c)) for k, c in sorted(closes_by_k.items())]
    return window_from_bars(cid, symbol, tau, bars)


def full_closes(fn=lambda k: 100.0 * (1.0 + 0.001 * math.sin(k))):
    return {k: fn(k) for k in KS}


def protocol_example_2_closes():
    """P2 §Q Example 2: b(-31), b(-32) missing, j_0 = -33; gaps alternate 3, 1; +0.003 per 3-gap, -0.001 per 1-gap."""
    chain = [-33, -30, -29, -26, -25, -22, -21, -18, -17, -14, -13, -10, -9, -6, -5, -2, -1]
    closes = {-35: 99.0, -34: 99.5}
    c = 100.0
    closes[-33] = c
    for a, b in zip(chain, chain[1:]):
        c = c * (1.003 if b - a == 3 else 0.999)
        closes[b] = c
    for k in range(0, 35):
        closes[k] = 101.0 + 0.01 * k
    return closes, chain


# =====================================================================================================================
# independent oracles
# =====================================================================================================================
def frac_features(closes, j0, j30, chain_bars, a):
    C = {k: Fraction(v) for k, v in closes.items()}
    q = C[j0] / C[j30] - 1
    r = [C[chain_bars[m]] / C[chain_bars[m - 1]] - 1 for m in range(1, len(chain_bars))]
    gaps = [chain_bars[m] - chain_bars[m - 1] for m in range(1, len(chain_bars))]
    T = chain_bars[-1] - chain_bars[0]
    mu = sum(r) / T
    ssr = sum((rm - mu * g) ** 2 for rm, g in zip(r, gaps))
    D = T - Fraction(sum(g * g for g in gaps), T)
    u2 = ssr / D
    m = C[a - 1] / C[j0] - 1
    return q, u2, m


def D(x) -> Decimal:
    return Decimal(repr(float(x)))


def dec_fit(X, y):
    n, p = len(X), len(X[0])
    Xd = [[D(v) for v in row] for row in X]
    yd = [D(v) for v in y]
    mean = [sum(Xd[i][j] for i in range(n)) / n for j in range(p)]
    sd = [(sum((Xd[i][j] - mean[j]) ** 2 for i in range(n)) / n).sqrt() for j in range(p)]
    Z = [[(Xd[i][j] - mean[j]) / sd[j] for j in range(p)] for i in range(n)]
    ybar = sum(yd) / n
    G = [[sum(Z[i][a] * Z[i][b] for i in range(n)) / n for b in range(p)] for a in range(p)]
    g = [sum(Z[i][a] * (yd[i] - ybar) for i in range(n)) / n for a in range(p)]
    return mean, sd, ybar, G, g


def dec_solve(A, b):
    n = len(A)
    M = [list(A[i]) + [b[i]] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        M[col], M[piv] = M[piv], M[col]
        for r in range(n):
            if r != col:
                fac = M[r][col] / M[col][col]
                M[r] = [M[r][j] - fac * M[col][j] for j in range(n + 1)]
    return [M[i][n] / M[i][i] for i in range(n)]


def dec_predict(fit, X_new, lam):
    mean, sd, ybar, G, g = fit
    p = len(mean)
    lamd = D(lam)
    beta = dec_solve([[G[a][b] + (lamd if a == b else 0) for b in range(p)] for a in range(p)], g)
    return [ybar + sum(((D(x[j]) - mean[j]) / sd[j]) * beta[j] for j in range(p)) for x in X_new]


def oracle_select(objs):
    m = min(objs)
    bound = (Decimal(1) + Decimal("1e-12")) * m
    return max(i for i, o in enumerate(objs) if o <= bound)


def oracle_blocks(clusters, step, group, k=4):
    sched = [c.instant_ns for c in clusters if c.group == group and c.instant_ns < step.instant_ns]
    n = len(sched)
    v = n // 2
    q, r = divmod(v, k)
    sizes = [q + 1 if i < r else q for i in range(k)]
    idx, out = n - v, []
    for size in sizes:
        start = sched[idx] if idx < n else step.instant_ns
        end = sched[idx + size] if idx + size < n else step.instant_ns
        out.append((start, end))
        idx += size
    return out


def oracle_walkforward(b, families=F.FAMILIES, symbols=F.SYMBOLS, ages=F.DECISION_AGES):
    """Independent re-derivation of membership, fits, λ and predictions (Decimal)."""
    inst = {c.cluster_id: c.instant_ns for c in b.clusters}
    out = {}
    for f in families:
        g = F.GROUP_OF[f]
        for s in symbols:
            elig = [c for c in b.clusters if b.panel_ok.get((c.cluster_id, f, s), False)]
            for a in ages:
                for c in elig:
                    if not c.is_eval_step:
                        continue
                    train = [t for t in elig if t.instant_ns < c.instant_ns]
                    blocks = oracle_blocks(b.clusters, c, g)
                    res = {}
                    for model in F.MODELS:
                        def x(cl):
                            w = b.windows[(cl.cluster_id, s)]
                            fr = FE.build_features(DecisionView(w, a))
                            row = list(fr.values())
                            if model == F.F1:
                                row.append(b.surprise[(cl.cluster_id, f)])
                            return row

                        def y(cl):
                            w = b.windows[(cl.cluster_id, s)]
                            return w.C(a + 4) / w.C(a - 1) - 1.0
                        sq = [Decimal(0)] * 25
                        nv = 0
                        for (start, end) in blocks:
                            tk = [t for t in train if t.instant_ns < start]
                            vk = [t for t in train if start <= t.instant_ns < end]
                            fit = dec_fit([x(t) for t in tk], [y(t) for t in tk])
                            for i, lam in enumerate(F.lambda_grid()):
                                pred = dec_predict(fit, [x(v) for v in vk], lam)
                                sq[i] += sum((D(y(v)) - pv) ** 2 for v, pv in zip(vk, pred))
                            nv += len(vk)
                        objs = [q / nv for q in sq]
                        idx = oracle_select(objs)
                        fit = dec_fit([x(t) for t in train], [y(t) for t in train])
                        preds = {i: dec_predict(fit, [x(c)], lam)[0] for i, lam in enumerate(F.lambda_grid())}
                        res[model] = (idx, objs, preds)
                    out[TG.ObsKey(c.cluster_id, f, s, a)] = (res, [t.cluster_id for t in train], blocks, inst)
    return out


# =====================================================================================================================
# A. time alignment and windows
# =====================================================================================================================
def test_window_offsets_existence_and_out_of_window_bars():
    closes = full_closes()
    closes[-36] = 50.0                                       # outside K_ext: not part of the window (§G)
    closes[35] = 50.0
    del closes[-12], closes[3]
    w = make_window(closes)
    assert len(w.existence) == 70 and w.tau_s == int(TAU.timestamp())
    for k in KS:
        assert w.E(k) == (k not in (-12, 3))
        assert w.s(k) == w.tau_s + 60 * k
        if w.E(k):
            assert w.C(k) == closes[k]
    with pytest.raises(InventoryStop):
        w.C(-12)                                              # never filled
    with pytest.raises(InventoryStop):
        w.E(35)


@pytest.mark.parametrize("case,code", [
    ("duplicate", "duplicate_bar"), ("misaligned", "timestamp_not_minute_aligned"), ("naive", "timezone_naive_timestamp"),
    ("symbol", "symbol_mismatch"), ("zero_close", "invalid_close"), ("nan_close", "invalid_close"),
    ("negative_close", "invalid_close"),
])
def test_window_integrity_stops(case, code):
    bars = [(TAU + dt.timedelta(minutes=k), "SPY", 100.0) for k in KS]
    if case == "duplicate":
        bars.append((TAU + dt.timedelta(minutes=4), "SPY", 100.1))
    elif case == "misaligned":
        bars[3] = (TAU + dt.timedelta(minutes=-32, seconds=30), "SPY", 100.0)
    elif case == "naive":
        bars[0] = (bars[0][0].replace(tzinfo=None), "SPY", 100.0)
    elif case == "symbol":
        bars[0] = (bars[0][0], "QQQ", 100.0)
    elif case == "zero_close":
        bars[5] = (bars[5][0], "SPY", 0.0)
    elif case == "nan_close":
        bars[5] = (bars[5][0], "SPY", float("nan"))
    elif case == "negative_close":
        bars[5] = (bars[5][0], "SPY", -1.0)
    with pytest.raises(InventoryStop) as e:
        window_from_bars("c", "SPY", TAU, bars)
    assert e.value.code == code


def test_session_start_is_0400_new_york_in_both_dst_regimes():
    for tau, expect in ((dt.datetime(2021, 1, 12, 13, 30, tzinfo=UTC), dt.datetime(2021, 1, 12, 9, 0, tzinfo=UTC)),
                        (dt.datetime(2021, 7, 13, 12, 30, tzinfo=UTC), dt.datetime(2021, 7, 13, 8, 0, tzinfo=UTC))):
        assert session_start_s(int(tau.timestamp())) == int(expect.timestamp())


@pytest.mark.parametrize("a", F.DECISION_AGES)
def test_decision_view_refuses_every_offset_at_or_after_the_age(a):
    v = DecisionView(make_window(full_closes()), a)
    assert v.E(a - 1) and v.C(a - 1) > 0
    for k in range(a, 35):
        with pytest.raises(FeatureCutoffViolation):
            v.E(k)
        with pytest.raises(FeatureCutoffViolation):
            v.C(k)
    p = v.pair_input()
    assert p.E(a - 1)
    with pytest.raises(FeatureCutoffViolation):
        p.E(a)
    with pytest.raises(AttributeError):
        v.age = 30


# =====================================================================================================================
# B. features
# =====================================================================================================================
def test_u_star_protocol_example_1_complete_window():
    """P2 §Q Example 1: alternating +0.003/-0.001 on a complete window -> U* = 0.0020342 (= M4-v1 U)."""
    closes, c = {}, 100.0
    for k in KS:
        closes[k] = c
        if -31 <= k <= -2:
            c *= 1.003 if (k + 31) % 2 == 0 else 0.999
    fr = FE.build_features(DecisionView(make_window(closes), 1))
    assert fr.j_star_0 == -1 and fr.j_star_minus_30 == -31 and len(fr.chain_bars) == 31
    assert round(fr.U_star, 7) == 0.0020342
    r = [closes[j] / closes[j - 1] - 1 for j in range(-30, 0)]
    assert math.isclose(fr.U_star, float(np.std(r, ddof=1)), rel_tol=1e-12)     # U* = U on complete windows


def test_u_star_protocol_example_2_irregular_window_and_fraction_oracle():
    closes, chain = protocol_example_2_closes()
    fr = FE.build_features(DecisionView(make_window(closes), 5))
    assert fr.j_star_minus_30 == -33 and fr.j_star_0 == -1 and fr.chain_bars == tuple(chain)
    assert round(fr.U_star, 7) == 0.0011047                                        # P2 §Q table
    q, u2, m = frac_features(closes, -1, -33, chain, 5)
    assert math.isclose(fr.Q_star, float(q), rel_tol=1e-12)
    assert math.isclose(fr.U_star, math.sqrt(float(u2)), rel_tol=1e-12)
    assert math.isclose(fr.M_star, float(m), rel_tol=1e-12)


@pytest.mark.parametrize("a", F.DECISION_AGES)
def test_stale_references_q_m_and_ages_against_exact_rationals(a):
    closes = full_closes(lambda k: 100.0 + 0.37 * k + 0.011 * k * k)
    for k in (-1, -2, -31, -32):                              # j*(0) = -3 (age 2); j*(-30) = -33 (age 2)
        del closes[k]
    fr = FE.build_features(DecisionView(make_window(closes), a))
    assert fr.j_star_0 == -3 and fr.j_star_minus_30 == -33
    chain = tuple([-33] + [j for j in range(-30, 0) if j in closes])
    assert fr.chain_bars == chain
    q, u2, m = frac_features(closes, -3, -33, chain, a)
    assert fr.Q_star == pytest.approx(float(q), rel=1e-12)
    assert fr.U_star == pytest.approx(math.sqrt(float(u2)), rel=1e-12)
    assert fr.M_star == pytest.approx(float(m), rel=1e-12)


@pytest.mark.parametrize("missing,code", [
    ((-1, -2, -3, -4, -5), "ineligible_input_stale_reference"),          # no bar in [-5, -1]: R0 undefined
    ((-31, -32, -33, -34, -35), "ineligible_input_stale_reference"),     # no bar in [-35, -31]: R-30 undefined
    ((-20, -19, -18, -17, -16), "ineligible_input_coverage"),            # a gap of 6 > G + 1
    (tuple(range(-30, -14)), "ineligible_input_coverage"),               # gaps > 5 and n < 15
])
def test_g4_coverage_violations_stop_instead_of_dropping(missing, code):
    closes = full_closes()
    for k in missing:
        closes.pop(k, None)
    with pytest.raises(InventoryStop) as e:
        FE.build_features(DecisionView(make_window(closes), 1))
    assert e.value.code == code


def test_coverage_boundaries_n_15_and_a_gap_of_5_are_admissible():
    closes = full_closes()
    for k in range(-30, 0):
        if k not in set(range(-30, 0, 2)):                    # 15 bars in [-30, -1]: n = 15 exactly
            del closes[k]
    fr = FE.build_features(DecisionView(make_window(closes), 1))
    assert len(fr.chain_bars) - 1 == 15
    closes = full_closes()
    for k in (-20, -19, -18, -17):                            # one gap of exactly 5 = G + 1
        del closes[k]
    fr = FE.build_features(DecisionView(make_window(closes), 1))
    assert max(b - a for a, b in zip(fr.chain_bars, fr.chain_bars[1:])) == 5


def test_missing_anchor_stops_only_its_age():
    closes = full_closes()
    del closes[14]                                            # anchor of a = 15
    w = make_window(closes)
    for a in (1, 5, 30):
        FE.build_features(DecisionView(w, a))
    with pytest.raises(InventoryStop) as e:
        FE.build_features(DecisionView(w, 15))
    assert e.value.code == "ineligible_input_anchor"


def test_as_of_reference_never_crosses_the_session_start():
    """τ = 04:33 ET: s(-33) = 04:00 = σ(τ). Bars at -35, -34 precede the session and are never a reference."""
    tau = dt.datetime(2021, 2, 9, 9, 33, tzinfo=UTC)          # 04:33 EST
    closes = full_closes()
    for k in (-33, -32, -31):
        del closes[k]
    w = make_window(closes, tau=tau, cid="2021-02-09T09:33:00Z")
    assert w.s(-33) == w.sigma_s
    with pytest.raises(InventoryStop) as e:
        FE.build_features(DecisionView(w, 1))
    assert e.value.code == "ineligible_input_stale_reference"
    closes[-33] = 100.0                                        # at the session start: admissible
    fr = FE.build_features(DecisionView(make_window(closes, tau=tau, cid="2021-02-09T09:33:00Z"), 1))
    assert fr.j_star_minus_30 == -33


@pytest.mark.parametrize("a", F.DECISION_AGES)
def test_features_invariant_to_every_bar_after_the_decision_time(a):
    base = make_window(full_closes())
    fr = FE.build_features(DecisionView(base, a))
    rng = random.Random(a)
    closes = full_closes()
    for k in range(a, 35):
        closes[k] = closes[k] * (1.0 + 0.05 * rng.random())   # every later close changes
    for k in range(a, 35):
        if k not in F.ANCHOR_OFFSETS + F.ENDPOINT_OFFSETS and rng.random() < 0.5:
            del closes[k]                                      # and later existence changes
    assert FE.build_features(DecisionView(make_window(closes), a)) == fr
    closes2 = full_closes()
    closes2[a - 1] *= 1.01                                     # the anchor is decision-time information
    assert FE.build_features(DecisionView(make_window(closes2), a)).M_star != fr.M_star


def test_feature_module_never_imports_the_target_store():
    tree = ast.parse((REPO / "src/research/m4v2_predictive/features.py").read_text())
    names = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | \
            {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not any(m and m.endswith("targets") for m in names)


# =====================================================================================================================
# C. targets and the sealed store
# =====================================================================================================================
@pytest.mark.parametrize("a", F.DECISION_AGES)
def test_target_formula_endpoints_and_off_by_one(a):
    closes = full_closes(lambda k: 100.0 * math.exp(0.0007 * k + 0.0001 * k * k))
    w = make_window(closes)
    y = TG.target_value(w, a)
    assert y == closes[a + 4] / closes[a - 1] - 1.0
    assert y != closes[a + 5] / closes[a - 1] - 1.0 if a + 5 <= 34 else True
    assert y != closes[a + 4] / closes[a] - 1.0
    assert y != closes[a + 3] / closes[a - 1] - 1.0
    assert (a - 1, a + 4) == (F.ANCHOR_OFFSETS[F.DECISION_AGES.index(a)], F.ENDPOINT_OFFSETS[F.DECISION_AGES.index(a)])


@pytest.mark.parametrize("a", F.DECISION_AGES)
@pytest.mark.parametrize("which", ["anchor", "endpoint"])
def test_missing_target_bar_stops_and_is_never_filled(a, which):
    closes = full_closes()
    del closes[a - 1 if which == "anchor" else a + 4]
    with pytest.raises(InventoryStop) as e:
        TG.target_value(make_window(closes), a)
    assert e.value.code == "missing_target_endpoint"


def test_target_store_doors_and_step_bound_access():
    b = FX.build()
    ev = sorted(b.targets.evaluation_keys, key=lambda k: (b.targets.instant(k.cluster_id), k))
    obs = ev[0]
    with pytest.raises(TG.TargetAccessRefused):
        b.targets.evaluation(obs)
    b.targets.ledger.persist(obs, F.F0, 0.001, 3)
    with pytest.raises(TG.TargetAccessRefused):
        b.targets.evaluation(obs)                              # one prediction is not enough
    b.targets.ledger.persist(obs, F.F1, 0.002, 4)
    assert isinstance(b.targets.evaluation(obs), float)
    with pytest.raises(InventoryStop):
        b.targets.ledger.persist(obs, F.F0, 0.003, 3)          # append-only
    with pytest.raises(AttributeError):
        b.targets.extra = 1
    assert not hasattr(b.targets, "training")                  # the caller-cutoff door no longer exists
    # completion inequality τ + a + 5 min <= limit, unchanged (the schedule's assertion returns no values)
    hist = TG.ObsKey(b.clusters[0].cluster_id, b.clusters[0].families[0], "SPY", 30)
    inst = b.targets.instant(hist.cluster_id)
    insts = b.sample.instants()
    with pytest.raises(InventoryStop) as e:
        SC.assert_complete(insts, (hist,), inst + 35 * F.NS_PER_MIN - 1)
    assert e.value.code == "target_completion_violation"
    assert SC.assert_complete(insts, (hist,), inst + 35 * F.NS_PER_MIN) is None


# =====================================================================================================================
# D. paired design
# =====================================================================================================================
def test_paired_design_one_index_and_s_only_in_f1():
    b = FX.build()
    keys = b.design.index
    x0, x1 = b.design.paired(keys)
    assert x0.shape == (len(keys), 3) and x1.shape == (len(keys), 4)
    assert np.array_equal(x0, x1[:, :3])
    for i, k in enumerate(keys):
        assert x1[i, 3] == b.surprise[(k.cluster_id, k.family)]
    pos = {k: i for i, k in enumerate(keys)}
    for k in keys:
        if k.family == "CPI_MOM":
            kc = TG.ObsKey(k.cluster_id, "CORE_CPI_MOM", k.symbol, k.age)
            if kc in pos:
                assert np.array_equal(x0[pos[k]], x0[pos[kc]])                # one price path per cluster-symbol
    inst = [b.design.instant(k) for k in keys]
    assert inst == sorted(inst)


def test_design_rejects_misalignment_and_non_finite_s():
    b = FX.build()
    rows = {k: b.design.feature_row(k) for k in b.design.index}
    s = {k: b.surprise[(k.cluster_id, k.family)] for k in b.design.index}
    inst = {c.cluster_id: c.instant_ns for c in b.clusters}
    k0 = b.design.index[0]
    bad = dict(s)
    del bad[k0]
    with pytest.raises(InventoryStop):
        DS.PairedDesign(rows, bad, inst)
    bad = dict(s)
    bad[k0] = float("nan")
    with pytest.raises(InventoryStop) as e:
        DS.PairedDesign(rows, bad, inst)
    assert e.value.code == "non_finite_surprise"
    other = next(k for k in b.design.index if k.age != k0.age)
    wrong = dict(rows)
    wrong[k0] = rows[other]
    with pytest.raises(InventoryStop):
        DS.PairedDesign(wrong, s, inst)


# =====================================================================================================================
# E. ridge versus the Decimal oracle; guards; ties
# =====================================================================================================================
def _random_problem(rng, n, p, scale=(1e-3, 2e-3, 5e-3, 1.0)):
    X = [[rng.gauss(0.0, scale[j % len(scale)]) + (0.01 if j == 1 else 0.0) for j in range(p)] for _ in range(n)]
    y = [0.3 * X[i][0] - 0.2 * X[i][p - 1] * 1e-3 + rng.gauss(0.0, 1e-3) for i in range(n)]
    return X, y


@pytest.mark.parametrize("seed,n,p", [(1, 12, 3), (2, 13, 4), (3, 30, 4), (4, 64, 3)])
def test_ridge_path_matches_decimal_oracle(seed, n, p):
    rng = random.Random(seed)
    X, y = _random_problem(rng, n, p)
    Xn = [[rng.gauss(0.0, 2e-3) for _ in range(p)] for _ in range(5)]
    path = RG.fit_path(np.asarray(X), y)
    preds = path.predict(np.asarray(Xn))
    fit = dec_fit(X, y)
    assert path.intercept == pytest.approx(float(fit[2]), rel=1e-13, abs=1e-18)
    for j in range(p):
        assert path.standardizer.mean[j] == pytest.approx(float(fit[0][j]), rel=1e-12, abs=1e-18)
        assert path.standardizer.sd[j] == pytest.approx(float(fit[1][j]), rel=1e-12)
    for i, lam in enumerate(F.lambda_grid()):
        ref = dec_predict(fit, Xn, lam)
        for r in range(len(Xn)):
            assert preds[i, r] == pytest.approx(float(ref[r]), rel=1e-10, abs=1e-16)


def test_intercept_is_unpenalized_and_s_is_penalized_like_every_column():
    rng = random.Random(11)
    X, y = _random_problem(rng, 40, 4)
    X = np.asarray(X)
    path = RG.fit_path(X, y)
    assert path.intercept == pytest.approx(sum(y) / len(y), rel=1e-14)
    shrink = [float(np.linalg.norm(path.betas[i])) for i in range(25)]
    assert all(a >= b for a, b in zip(shrink, shrink[1:]))              # monotone shrinkage of ALL slopes
    assert abs(path.betas[-1][3]) < abs(path.betas[0][3])                 # S (column 4) is shrunk too
    # scale invariance: S is standardized before the penalty, so rescaling S leaves predictions unchanged
    X2 = X.copy()
    X2[:, 3] *= 1e4
    p1 = path.predict(X[:3])
    p2 = RG.fit_path(X2, y).predict(X2[:3])
    assert np.allclose(p1, p2, rtol=1e-9, atol=0)
    # a mutated estimator that leaves S unpenalized gives different predictions (the test can tell them apart)
    fit = dec_fit(X.tolist(), y)
    mean, sd, ybar, G, g = fit
    lam = D(F.lambda_grid()[20])
    beta = dec_solve([[G[a][b] + (lam if a == b and a < 3 else 0) for b in range(4)] for a in range(4)], g)
    unpen = [ybar + sum(((D(x[j]) - mean[j]) / sd[j]) * beta[j] for j in range(4)) for x in X[:3].tolist()]
    assert not np.allclose(p1[20], [float(v) for v in unpen], rtol=1e-6, atol=0)


@pytest.mark.parametrize("column,code", [
    ([1.0] * 20, "standardization_guard"),                                   # zero variance
    ([1.0 + (5e-5 if i % 2 else -5e-5) for i in range(20)], "standardization_guard"),   # SD = 5e-5 <= 1e-4 · 1
    ([1e-13 * (i % 2) for i in range(20)], "standardization_guard"),        # SD = 5e-14 <= 1e-12
])
def test_standardization_guard_aborts_and_never_drops_a_column(column, code):
    rng = random.Random(3)
    X = np.asarray([[rng.gauss(0, 1), rng.gauss(0, 1), c] for c in column])
    with pytest.raises(RG.RidgeAbort) as e:
        RG.fit_path(X, [rng.gauss(0, 1) for _ in column])
    assert e.value.code == code


def test_standardization_guard_threshold_boundary_passes_just_above():
    col = [1.0 + (1.0001e-4 if i % 2 else -1.0001e-4) for i in range(20)]   # SD = 1.0001e-4 > 1e-4·|1.0|
    rng = random.Random(4)
    X = np.asarray([[rng.gauss(0, 1), c] for c in col])
    RG.fit_path(X, [rng.gauss(0, 1) for _ in col])


def test_system_guards():
    lam = 1e-3
    with pytest.raises(RG.RidgeAbort) as e:
        RG.check_system(np.array([[1.0, 1.0 + 2e-12], [1.0 + 2e-12, 1.0]]), np.array([0.0, 2.0]), lam)
    assert e.value.code == "gram_entry_guard"
    with pytest.raises(RG.RidgeAbort) as e:
        RG.check_system(np.eye(2), np.array([-0.6e-3, 1.0]), lam)                # λ - 6e-4 < λ/2
    assert e.value.code == "eigenvalue_guard"
    spec = replace(F.PROTOCOL_SPEC, cond_max=10.0)
    with pytest.raises(RG.RidgeAbort) as e:
        RG.check_system(np.eye(2), np.array([0.0, 1.0]), 0.05, spec)             # (1.05/0.05) = 21 > 10
    assert e.value.code == "condition_number_guard"
    RG.check_system(np.eye(2), np.array([0.0, 1.0]), lam)                        # cond = 1001 <= 1e12
    with pytest.raises(RG.RidgeAbort) as e:
        RG.fit_path(np.asarray([[1.0, 2.0], [2.0, 1.0], [3.0, 5.0]]), [0.1, float("inf"), 0.2])
    assert e.value.code == "non_finite_value"


def test_lambda_selection_ties_and_near_ties():
    L = len(F.lambda_grid())
    assert RG.select_lambda([1.0] * L) == L - 1                                    # exact tie -> largest λ
    o = [2.0] * L
    o[5] = 1.0
    o[9] = 1.0 + 5e-13                                                             # within (1 + 1e-12)·min
    o[13] = 1.0 + 2e-12                                                            # outside the band
    assert RG.select_lambda(o) == 9
    o = [3.0 - 0.1 * i for i in range(L)]
    assert RG.select_lambda(o) == L - 1
    o = [abs(i - 7) + 1.0 for i in range(L)]
    assert RG.select_lambda(o) == 7
    with pytest.raises(RG.RidgeAbort):
        RG.select_lambda([1.0] * (L - 1))
    with pytest.raises(RG.RidgeAbort):
        RG.select_lambda([float("nan")] + [1.0] * (L - 1))


def test_target_uncorrelated_with_features_gives_exact_ties_and_the_largest_lambda():
    # g = 0 in exact arithmetic (y symmetric, x antisymmetric) -> β(λ) = 0 for every λ -> tied objectives; in float64
    # g is ~1e-18 from summation rounding, so the objectives agree far inside the (1 + 1e-12) tie band
    X = np.asarray([[-2.0, -1.0], [-1.0, 2.0], [1.0, -2.0], [2.0, 1.0]] * 3)
    y = [1.0, 2.0, 2.0, 1.0] * 3
    path = RG.fit_path(X, y)
    assert np.max(np.abs(path.betas)) < 1e-15
    pred = path.predict(np.asarray([[0.5, 0.5], [3.0, -1.0]]))
    obj = ((np.asarray([1.0, 2.0])[None, :] - pred) ** 2).mean(axis=1)
    assert RG.select_lambda(obj) == len(F.lambda_grid()) - 1


def test_lambda_grid_formula():
    for k, lam in enumerate(F.lambda_grid()):
        ref = Decimal(10) ** (Decimal(-3) + Decimal(6 * k) / Decimal(24))
        assert abs(Decimal(repr(lam)) - ref) <= ref * Decimal("4e-16")
    assert F.PROTOCOL_SPEC.lambdas == F.lambda_grid()
    s = F.PROTOCOL_SPEC
    assert (s.n_folds, s.n_min_train, s.min_fold1_train, s.min_val_block) == (4, 24, 12, 2)
    assert (s.tie_rel_tol, s.sd_abs_tol, s.sd_rel_tol, s.cond_max, s.gram_tol, s.eig_floor_fraction) == \
        (1e-12, 1e-12, 1e-4, 1e12, 1e-12, 0.5)
    assert F.G == 4 and F.DESIGN == "C" and F.N_MIN_CHAIN == 15 and F.MAX_GAP == 5


# =====================================================================================================================
# F. walk-forward: oracle, membership, folds, contract, CPI/Core CPI
# =====================================================================================================================
@pytest.fixture(scope="module")
def built():
    return FX.build()


@pytest.fixture(scope="module")
def result(built):
    return WF.run_walkforward(built.sample, built.design, built.targets)


@pytest.fixture(scope="module")
def oracle(built):
    return oracle_walkforward(built, symbols=("SPY",))


def test_walkforward_matches_the_independent_decimal_oracle(result, oracle):
    by = {r.obs: r for r in result.losses}
    checked = near_ties = 0
    for obs, (res, train_ids, blocks, _inst) in oracle.items():
        r = by[obs]
        for model, idx_prod, yhat in ((F.F0, r.lambda_index_f0, r.yhat_f0), (F.F1, r.lambda_index_f1, r.yhat_f1)):
            idx_ref, objs, preds = res[model]
            if idx_prod != idx_ref:
                lo, hi = sorted((objs[idx_prod], objs[idx_ref]))
                assert (hi - lo) <= Decimal("1e-9") * lo, f"{obs} {model}: λ differs outside the near-tie band"
                near_ties += 1
            assert yhat == pytest.approx(float(preds[idx_prod]), rel=1e-10, abs=1e-15)
            checked += 1
    assert checked == 2 * len(oracle) and len(oracle) == sum(1 for r in result.losses if r.obs.symbol == "SPY")
    assert near_ties <= 2


def test_membership_matches_the_independent_derivation(result, oracle):
    plans = {p.obs: p for p in result.plans}
    for obs, (_res, train_ids, blocks, _inst) in oracle.items():
        p = plans[obs]
        assert [k.cluster_id for k in p.train] == train_ids
        assert [(fd.start_ns, fd.end_ns) for fd in p.folds] == blocks
        for fd in p.folds:
            assert all(k.age == obs.age and k.family == obs.family and k.symbol == obs.symbol for k in fd.train + fd.validation)


def test_contract_counts_equal_the_frozen_v1_step_counts(built, result):
    cfg = SimpleNamespace(families=F.FAMILIES, group_of=F.GROUP_OF, symbols=F.SYMBOLS, target_completion_minutes=35,
                          thresholds=SimpleNamespace(n_min_train=24, min_fold1_train=12, min_val_block=2, n_folds=4))
    frozen = {(sc.family, sc.symbol, sc.step_cluster_id): sc for sc in step_counts(built.clusters, built.panel_ok,
                                                                                   list(built.blocks), cfg)}
    seen = set()
    for p in result.plans:
        sc = frozen[(p.obs.family, p.obs.symbol, p.obs.cluster_id)]
        assert (len(p.train), len(p.folds[0].train), tuple(len(fd.validation) for fd in p.folds)) == \
            (sc.n_train, sc.n_fold1_train, tuple(sc.n_val))
        assert sc.contract_ok
        seen.add((p.obs.family, p.obs.symbol, p.obs.cluster_id))
    assert seen == set(frozen)


def test_every_cluster_has_one_role_per_step_and_fold_across_panels_and_ages(result):
    roles = {}
    for p in result.plans:
        g = F.GROUP_OF[p.obs.family]
        step = p.obs.cluster_id
        for fd in p.folds:
            for k in fd.train:
                assert roles.setdefault((step, g, fd.block, k.cluster_id), "train") == "train"
            for k in fd.validation:
                assert roles.setdefault((step, g, fd.block, k.cluster_id), "validation") == "validation"
            assert {k.cluster_id for k in fd.train}.isdisjoint({k.cluster_id for k in fd.validation})
            assert all(k.cluster_id != step for k in fd.train + fd.validation)


def test_each_age_is_fitted_separately_and_f0_f1_select_lambda_separately(result):
    for p in result.plans:
        assert all(k.age == p.obs.age for k in p.train)
    tr = {(t.obs, t.model): t for t in result.traces}
    assert len(tr) == 2 * len(result.plans)
    assert any(r.lambda_index_f0 != r.lambda_index_f1 for r in result.losses)
    for r in result.losses:
        assert tr[(r.obs, F.F0)].lambda_index == r.lambda_index_f0 and tr[(r.obs, F.F1)].lambda_index == r.lambda_index_f1


def test_non_session_cluster_is_scheduled_but_never_predicted(built, result):
    ns = [c for c in built.clusters if c.cluster_id in built.non_session]
    assert len(ns) == 2 and not any(built.panel_ok[(c.cluster_id, f, s)] for c in ns for f in c.families for s in F.SYMBOLS)
    assert any(c.is_eval_step for c in ns)
    assert not any(p.obs.cluster_id in {c.cluster_id for c in ns} for p in result.plans)
    starts = {b.start_ns for b in built.blocks} | {b.end_ns for b in built.blocks}
    assert any(c.instant_ns in starts for c in ns)                # still in the scheduled boundary arithmetic
    assert all((c.cluster_id, s) not in built.windows for c in ns for s in F.SYMBOLS)


def test_cpi_and_core_cpi_share_f0_exactly_when_membership_coincides(result):
    by = {r.obs: r for r in result.losses}
    plans = {p.obs: p for p in result.plans}
    pairs = 0
    for obs, r in by.items():
        if obs.family != "CPI_MOM":
            continue
        oc = TG.ObsKey(obs.cluster_id, "CORE_CPI_MOM", obs.symbol, obs.age)
        rc = by.get(oc)
        if rc is None:
            continue
        same = [k.cluster_id for k in plans[obs].train] == [k.cluster_id for k in plans[oc].train]
        if same:
            assert (r.yhat_f0, r.lambda_index_f0, r.yhat_g1, r.y) == (rc.yhat_f0, rc.lambda_index_f0, rc.yhat_g1, rc.y)
            pairs += 1
    assert pairs > 0
    assert any(by[o].yhat_f1 != by[TG.ObsKey(o.cluster_id, "CORE_CPI_MOM", o.symbol, o.age)].yhat_f1
               for o in by if o.family == "CPI_MOM")


def test_cpi_core_mask_difference_breaks_identity_only_where_membership_differs():
    b = FX.build(core_mask_differs=True)
    r = WF.run_walkforward(b.sample, b.design, b.targets)
    by = {x.obs: x for x in r.losses}
    plans = {p.obs: p for p in r.plans}
    differs = 0
    for obs in by:
        if obs.family != "CPI_MOM":
            continue
        oc = TG.ObsKey(obs.cluster_id, "CORE_CPI_MOM", obs.symbol, obs.age)
        if oc not in by:
            continue
        if [k.cluster_id for k in plans[obs].train] == [k.cluster_id for k in plans[oc].train]:
            assert by[obs].yhat_f0 == by[oc].yhat_f0
        else:
            differs += 1
    assert differs > 0


def test_contract_failure_aborts_before_any_fit(monkeypatch):
    b = FX.build(n_per_group=20, n_eval_per_group=4)
    calls = []
    monkeypatch.setattr(WF, "fit_path", lambda *a, **k: calls.append(1))
    with pytest.raises(WF.TrainingContractFailure):
        WF.run_walkforward(b.sample, b.design, b.targets)
    assert calls == []


def _extra_before(target, gap_minutes):
    t = target.instant_ns - gap_minutes * F.NS_PER_MIN
    tdt = dt.datetime.fromtimestamp(t // 1_000_000_000, tz=UTC)
    return Cluster(tdt.strftime("%Y-%m-%dT%H:%M:%SZ"), t, "CPI", tdt.date(), ("CPI_MOM", "CORE_CPI_MOM"), False)


def _close_pair_calendar(gap_minutes: int, before_eval: bool):
    """A synthetic CPI cluster `gap_minutes` before either the first CPI evaluation step (the outer cutoff) or a
    cluster that is an inner-block start (the T_k limit) in the resulting boundary table."""
    clusters = FX.synthetic_calendar(40, 6)
    cpi = [c for c in clusters if c.group == "CPI"]
    if before_eval:
        extra = _extra_before(cpi[-6], gap_minutes)
        return sorted(clusters + [extra], key=lambda c: c.instant_ns), extra
    for target in cpi[18:30]:
        extra = _extra_before(target, gap_minutes)
        cal = sorted(clusters + [extra], key=lambda c: c.instant_ns)
        if any(b.group == "CPI" and b.start_ns == target.instant_ns for b in FX.blocks_for(cal)):
            return cal, extra
    raise AssertionError("no block-start cluster found")


@pytest.mark.parametrize("before_eval", [True, False])
def test_target_completion_is_asserted_per_age_and_aborts(before_eval):
    """A training cluster 20 minutes before a cutoff: complete for a = 1, 5 (τ + 6, τ + 10 <= cutoff) but not for
    a = 15 (τ + 20 min) ... the frozen rule is an assertion, so the run aborts at the first violating age."""
    clusters, extra = _close_pair_calendar(19, before_eval)
    base = FX.build()
    windows = dict(base.windows)
    surprise = dict(base.surprise)
    panel_ok = dict(base.panel_ok)
    rng = random.Random(5)
    for s in F.SYMBOLS:
        windows[(extra.cluster_id, s)] = window_from_bars(extra.cluster_id, s, FX.instant(extra),
                                                          FX.bars_for(extra, s, FX.complete_existence(),
                                                                      FX.price_path(rng, 0.0, s)))
        for f in extra.families:
            panel_ok[(extra.cluster_id, f, s)] = True
    for f in extra.families:
        surprise[(extra.cluster_id, f)] = 0.25
    b = FX.assemble(clusters, windows, surprise, panel_ok)
    with pytest.raises(InventoryStop) as e:
        WF.plan_steps(b.sample)
    assert e.value.code == "target_completion_violation" and "/a15 " in e.value.detail


# =====================================================================================================================
# G. leakage: training-preprocessing invariance, validation sensitivity, evaluation isolation, later information
# =====================================================================================================================
def _plan(result, family="CPI_MOM", symbol="SPY", age=1, which=-1):
    ps = [p for p in result.plans if (p.obs.family, p.obs.symbol, p.obs.age) == (family, symbol, age)]
    return ps[which]


def _traces(result, obs):
    return {t.model: t for t in result.traces if t.obs == obs}


def test_training_preprocessing_is_invariant_to_validation_and_evaluation_rows(built, result):
    p = _plan(result)
    v1 = {k.cluster_id for k in p.folds[0].validation}
    # perturb S (an F1 feature) and Y(1) (via C(5)) of every fold-1 validation cluster and of the evaluation cluster
    changes = {(c, p.obs.family): built.surprise[(c, p.obs.family)] + 3.0 for c in v1 | {p.obs.cluster_id}}
    b2 = FX.with_surprise(built, changes)
    for c in v1 | {p.obs.cluster_id}:
        b2 = FX.with_window(b2, (c, p.obs.symbol), lambda w: FX.replace_close(w, 5, 1.01))
    r2 = WF.run_walkforward(b2.sample, b2.design, b2.targets)
    t1, t2 = _traces(result, p.obs), _traces(r2, p.obs)
    for m in F.MODELS:
        assert t1[m].fold_standardizers[0] == t2[m].fold_standardizers[0]      # T_1 statistics untouched
        assert t1[m].fold_intercepts[0] == t2[m].fold_intercepts[0]
    # the evaluation row alone never touches any training statistic at its own step
    b3 = FX.with_surprise(built, {(p.obs.cluster_id, p.obs.family): 9.0})
    b3 = FX.with_window(b3, (p.obs.cluster_id, p.obs.symbol), lambda w: FX.replace_close(w, 5, 1.02))
    r3 = WF.run_walkforward(b3.sample, b3.design, b3.targets)
    t3 = _traces(r3, p.obs)
    for m in F.MODELS:
        assert t1[m].fold_standardizers == t3[m].fold_standardizers
        assert t1[m].fold_intercepts == t3[m].fold_intercepts
        assert t1[m].outer_standardizer == t3[m].outer_standardizer
        assert t1[m].objectives == t3[m].objectives and t1[m].lambda_index == t3[m].lambda_index


def test_validation_labels_may_change_lambda_and_the_choice_matches_the_oracle(built, result):
    """Validation sensitivity: λ is chosen BY the validation data, so changing it may change λ -- and whatever λ is
    chosen must equal the independent oracle's choice on the changed data."""
    p = _plan(result, "NFP", "SPY", 1, -1)
    changed_any = False
    for factor in (1.004, 0.996, 1.008):
        b2 = built
        for fd in p.folds:
            for k in fd.validation:
                b2 = FX.with_window(b2, (k.cluster_id, "SPY"), lambda w, f=factor: FX.replace_close(w, 5, f))
        r2 = WF.run_walkforward(b2.sample, b2.design, b2.targets)
        got = {r.obs: r for r in r2.losses}[p.obs]
        ref = oracle_walkforward(b2, families=("NFP",), symbols=("SPY",), ages=(1,))[p.obs][0]
        for model, idx in ((F.F0, got.lambda_index_f0), (F.F1, got.lambda_index_f1)):
            idx_ref, objs, _ = ref[model]
            if idx != idx_ref:
                lo, hi = sorted((objs[idx], objs[idx_ref]))
                assert hi - lo <= Decimal("1e-9") * lo
        base = {r.obs: r for r in result.losses}[p.obs]
        changed_any |= (got.lambda_index_f0, got.lambda_index_f1) != (base.lambda_index_f0, base.lambda_index_f1)
    assert changed_any, "the fixture should exhibit at least one validation-driven λ change"


@pytest.mark.parametrize("a", F.DECISION_AGES)
def test_evaluation_target_never_changes_its_own_prediction_or_lambda(built, result, a):
    p = _plan(result, "CPI_MOM", "QQQ", a, -2)
    b2 = FX.with_window(built, (p.obs.cluster_id, "QQQ"), lambda w: FX.replace_close(w, a + 4, 1.05))
    r2 = WF.run_walkforward(b2.sample, b2.design, b2.targets)
    before = {r.obs: r for r in result.losses}
    after = {r.obs: r for r in r2.losses}
    for o in (p.obs, TG.ObsKey(p.obs.cluster_id, "CORE_CPI_MOM", "QQQ", a)):
        if o in before:
            x, y = before[o], after[o]
            assert (x.yhat_f0, x.yhat_f1, x.lambda_index_f0, x.lambda_index_f1, x.yhat_g1) == \
                   (y.yhat_f0, y.yhat_f1, y.lambda_index_f0, y.lambda_index_f1, y.yhat_g1)
            assert x.y != y.y
    inst = built.design.instant(p.obs)
    for o, x in before.items():
        if built.design.instant(o) < inst:
            assert x == after[o]


def test_later_information_never_changes_earlier_predictions(built, result):
    cut = sorted({p.obs.cluster_id for p in result.plans})[len({p.obs.cluster_id for p in result.plans}) // 2]
    cut_ns = {c.cluster_id: c.instant_ns for c in built.clusters}[cut]
    b2 = built
    later = [c for c in built.clusters if c.instant_ns > cut_ns]
    b2 = FX.with_surprise(b2, {(c.cluster_id, f): -built.surprise[(c.cluster_id, f)] - 1.0 for c in later
                               for f in c.families})
    for c in later:
        for s in F.SYMBOLS:
            if (c.cluster_id, s) in b2.windows:
                b2 = FX.with_window(b2, (c.cluster_id, s), lambda w: replace(
                    w, closes=tuple(None if v is None else v * (1.0 + 0.03 * ((i % 7) - 3)) for i, v in enumerate(w.closes))))
    r2 = WF.run_walkforward(b2.sample, b2.design, b2.targets)
    before = {r.obs: r for r in result.losses}
    after = {r.obs: r for r in r2.losses}
    n = 0
    for o, x in before.items():
        if built.design.instant(o) <= cut_ns:
            assert after[o] == x
            n += 1
    assert n > 0


# =====================================================================================================================
# H. losses, determinism, outputs, data boundary, provenance
# =====================================================================================================================
def test_paired_losses_and_summaries(result):
    for r in result.losses:
        assert r.d == (r.y - r.yhat_f0) ** 2 - (r.y - r.yhat_f1) ** 2
        assert r.mae_diff == abs(r.y - r.yhat_f0) - abs(r.y - r.yhat_f1)
    sm = WF.summarize(result.losses)
    for s in sm:
        rs = [r for r in result.losses if (r.obs.family, r.obs.symbol, r.obs.age) == (s.family, s.symbol, s.age)]
        assert s.n_eval == len(rs) and s.delta_l_hat == math.fsum(r.d for r in rs) / len(rs)
    assert len(sm) == 24


def test_g1_is_the_training_mean_of_y(built, result):
    plans = {p.obs: p for p in result.plans}
    for r in result.losses[:20]:
        ys = [built.windows[(k.cluster_id, k.symbol)].C(k.age + 4) / built.windows[(k.cluster_id, k.symbol)].C(k.age - 1) - 1
              for k in plans[r.obs].train]
        assert r.yhat_g1 == pytest.approx(math.fsum(ys) / len(ys), rel=1e-13)


def test_outputs_are_byte_identical_across_reruns_and_independent_rebuilds(result):
    a = OUT.render(result, WF.summarize(result.losses))
    b1 = FX.build()
    r1 = WF.run_walkforward(b1.sample, b1.design, b1.targets)
    b = OUT.render(r1, WF.summarize(r1.losses))
    assert a == b
    assert a["losses.csv"].count(b"\n") == len(result.losses) + 1 and b"\r" not in a["losses.csv"]
    first = a["losses.csv"].split(b"\n")[0].decode()
    assert tuple(first.split(",")) == OUT.HEADERS["losses.csv"]
    line = a["losses.csv"].split(b"\n")[1].decode().split(",")
    assert float(line[7]) == result.losses[0].yhat_f0                     # repr round-trips exactly


def test_a_different_seed_changes_outputs(result):
    b = FX.build(seed=8)
    r = WF.run_walkforward(b.sample, b.design, b.targets)
    assert OUT.render(r, WF.summarize(r.losses)) != OUT.render(result, WF.summarize(result.losses))


def test_no_repository_data_file_or_network_is_touched(monkeypatch):
    opened = []
    real_open = io.open
    monkeypatch.setattr(builtins, "open", lambda f, *a, **k: (opened.append(os.fspath(f)), real_open(f, *a, **k))[1])

    def no_net(*a, **k):
        raise AssertionError("network access attempted")
    monkeypatch.setattr(socket, "socket", no_net)
    monkeypatch.setattr(socket, "create_connection", no_net)
    b = FX.build(seed=3)
    WF.run_walkforward(b.sample, b.design, b.targets)
    data_dir = str(REPO / "data")
    assert not any(os.path.realpath(p).startswith(data_dir) for p in opened if isinstance(p, str))


def test_provenance_closure_and_candidate_aggregates():
    files = behavior_files(REPO)
    for m in ("design", "features", "frozen", "outputs", "provenance", "ridge", "targets", "walkforward", "window",
              "__init__"):
        assert f"src/research/m4v2_predictive/{m}.py" in files
    assert "src/research/m4v2_inventory/eligibility.py" in files
    assert "src/research/predictive_value/inventory/feasibility.py" in files
    rec = provenance_record(REPO)
    assert rec["behavior_code"]["file_count"] == len(files)
    assert [f["path"] for f in rec["test_files"]["files"]] == sorted(TEST_FILES)
    assert len(rec["behavior_code"]["aggregate_sha256"]) == 64


# =====================================================================================================================
# I. correction regressions (M4-v2-PRED-IMPL-01-CORRECTION)
# =====================================================================================================================
# --- defect 1: finite inputs whose float64 intermediates overflow -------------------------------------------------
def _overflow_column(n=12, scale=1e200):
    return [scale * (-1) ** i for i in range(n)]


def test_overflowing_variance_of_finite_inputs_stops():
    col = _overflow_column()
    X = np.asarray([[c, float(i), (i % 3) * 1.0] for i, c in enumerate(col)])
    assert np.all(np.isfinite(X))
    with np.errstate(over="ignore"):
        old_sd = np.sqrt(((X - X.sum(axis=0) / 12) ** 2).sum(axis=0) / 12)
    assert math.isinf(old_sd[0]) and old_sd[0] > max(1e-12, 1e-4 * 0.0)  # what the unpatched comparison accepted
    exact_sd = (sum((D(c) - 0) ** 2 for c in col) / 12).sqrt()         # finite in exact arithmetic: 1e200
    assert exact_sd == Decimal("1e200")
    for fn in (lambda: RG.standardize_fit(X), lambda: RG.fit_path(X, [0.001 * i for i in range(12)])):
        with pytest.raises(RG.RidgeAbort) as e:
            fn()
        assert e.value.code == "non_finite_value"


def test_overflowing_target_mean_stops():
    X = np.asarray([[float(i), (i % 3) * 1.0] for i in range(12)])
    with pytest.raises(RG.RidgeAbort) as e:
        RG.fit_path(X, [1.7e308] * 6 + [1.7e308] * 6)                   # Σ y overflows; each y is finite
    assert e.value.code == "non_finite_value"


def test_large_but_representable_scale_is_still_accepted_and_matches_decimal():
    col = _overflow_column(scale=1e150)
    X = np.asarray([[c, float(i)] for i, c in enumerate(col)])
    st = RG.standardize_fit(X)
    assert st.sd[0] == float((sum(D(c) ** 2 for c in col) / 12).sqrt()) == 1e150


def test_overflow_reached_through_the_walkforward_pipeline_stops(built):
    train_clusters = [c for c in built.clusters if not c.is_eval_step and c.group == "NFP"
                      and c.cluster_id not in built.non_session][:2]
    b2 = FX.with_surprise(built, {(train_clusters[0].cluster_id, "NFP"): 1e200, (train_clusters[1].cluster_id, "NFP"): -1e200})
    with pytest.raises(RG.RidgeAbort) as e:
        WF.run_walkforward(b2.sample, b2.design, b2.targets)
    assert e.value.code == "non_finite_value"


# --- defect 2: malformed boundary tables --------------------------------------------------------------------------
def _block_variant(built, kind):
    step = next(c for c in built.clusters if c.is_eval_step and c.group == "CPI")
    bl = sorted((x for x in built.blocks if x.step_cluster_id == step.cluster_id and x.group == "CPI"), key=lambda x: x.block)
    rest = tuple(x for x in built.blocks if not (x.step_cluster_id == step.cluster_id and x.group == "CPI"))
    first = built.clusters[0]
    v = {
        "repeated": [replace(bl[0], block=i) for i in (1, 2, 3, 4)],
        "duplicate_row": bl + [bl[2]],
        "swapped": [replace(bl[1], block=1), replace(bl[0], block=2), bl[2], bl[3]],
        "missing": bl[:3],
        "overlap": [bl[0], replace(bl[1], start_ns=bl[1].start_ns - 1), bl[2], bl[3]],
        "gap": [replace(bl[0], end_ns=bl[0].end_ns - 1), bl[1], bl[2], bl[3]],
        "inverted": [replace(bl[0], start_ns=bl[0].end_ns + 1), bl[1], bl[2], bl[3]],
        "past_cutoff": [bl[0], bl[1], bl[2], replace(bl[3], end_ns=bl[3].end_ns + 1)],
        "last_short": [bl[0], bl[1], bl[2], replace(bl[3], end_ns=bl[3].end_ns - 60)],
        "shifted": [replace(bl[0], end_ns=bl[0].end_ns + 60), replace(bl[1], start_ns=bl[1].start_ns + 60), bl[2], bl[3]],
        "fifth_block": bl + [replace(bl[3], block=5)],
        "non_eval_step": bl + [replace(bl[0], step_cluster_id=first.cluster_id)],
        "legitimate": bl,
    }[kind]
    return WF.FrozenSample(built.sample.clusters, rest + tuple(v), built.sample.panel_ok)


@pytest.mark.parametrize("kind,code", [
    ("repeated", "boundary_table_invalid"), ("duplicate_row", "boundary_table_invalid"),
    ("swapped", "boundary_table_invalid"), ("missing", "boundary_table_invalid"), ("overlap", "boundary_table_invalid"),
    ("gap", "boundary_table_invalid"), ("inverted", "boundary_table_invalid"), ("past_cutoff", "boundary_table_invalid"),
    ("last_short", "boundary_table_invalid"), ("shifted", "boundary_table_mismatch"),
    ("fifth_block", "boundary_table_invalid"), ("non_eval_step", "boundary_table_invalid"),
])
def test_malformed_boundary_tables_stop_before_any_fit(built, monkeypatch, kind, code):
    sample = _block_variant(built, kind)
    calls = []
    monkeypatch.setattr(WF, "fit_path", lambda *a, **k: calls.append(1))
    fb = FX.fresh(built)
    with pytest.raises(InventoryStop) as e:
        WF.run_walkforward(sample, fb.design, fb.targets)
    assert e.value.code == code and calls == []


def test_legitimate_boundary_table_is_accepted_and_equals_the_independent_partition(built):
    WF.validate_boundaries(_block_variant(built, "legitimate"))
    rows = {(b.step_cluster_id, b.group): [] for b in built.blocks}
    for b in sorted(built.blocks, key=lambda x: x.block):
        rows[(b.step_cluster_id, b.group)].append((b.start_ns, b.end_ns))
    steps = {c.cluster_id: c for c in built.clusters}
    for (step, g), got in rows.items():
        assert got == oracle_blocks(built.clusters, steps[step], g)       # independent of compute_boundaries
    assert set(rows) == {(c.cluster_id, g) for c in built.clusters if c.is_eval_step for g in F.GROUPS}


def test_boundary_table_of_another_calendar_is_rejected(built):
    other = FX.blocks_for([c for c in built.clusters if c.cluster_id != built.clusters[5].cluster_id])
    sample = WF.FrozenSample(built.sample.clusters, other, built.sample.panel_ok)
    with pytest.raises(InventoryStop) as e:
        WF.validate_boundaries(sample)
    assert e.value.code == "boundary_table_mismatch"


def test_partition_and_cpi_core_role_assertions(built, result):
    WF._check_partition_and_roles(result.plans)                           # the legitimate plans pass
    p = next(x for x in result.plans if x.obs.family == "CORE_CPI_MOM")
    f = p.folds
    broken = replace(p, folds=(f[0], replace(f[1], validation=f[1].validation[1:]), f[2], f[3]))
    with pytest.raises(InventoryStop) as e:
        WF._check_partition_and_roles([broken])
    assert e.value.code == "fold_leakage"
    q = next(x for x in result.plans if x.obs.family == "CPI_MOM" and x.obs.cluster_id == p.obs.cluster_id
             and x.obs.symbol == p.obs.symbol and x.obs.age == p.obs.age)
    k0 = q.folds[1].validation[0]
    moved = TG.ObsKey(k0.cluster_id, q.obs.family, q.obs.symbol, q.obs.age)
    lying = replace(q, folds=(replace(q.folds[0], train=q.folds[0].train + (moved,)),) + q.folds[1:])
    with pytest.raises(InventoryStop):
        WF._check_partition_and_roles([p, lying])


# --- defect 3: TargetStore training-access bypass -----------------------------------------------------------------
def _ordered_eval(b):
    return sorted(b.targets.evaluation_keys, key=lambda k: (b.targets.instant(k.cluster_id), k))


def _ordered_plans(b, family, symbol, age):
    return [p for p in b.targets.plans() if (p.obs.family, p.obs.symbol, p.obs.age) == (family, symbol, age)]


def _predict_all_before(b, plan):
    """Simulate legitimate chronology: persist both predictions of every evaluation observation before `plan`."""
    for p in b.targets.plans():
        if p.cutoff_ns < plan.cutoff_ns and not b.targets.ledger.has_pair(p.obs):
            b.targets.ledger.persist(p.obs, F.F0, 0.0, 0)
            b.targets.ledger.persist(p.obs, F.F1, 0.0, 0)


def test_step_capabilities_take_no_keys_times_or_intervals():
    b = FX.build()
    p = _ordered_plans(b, "CPI_MOM", "SPY", 1)[0]
    acc = b.targets.session(p.obs)
    assert acc.plan is p and acc.cutoff_ns == p.cutoff_ns
    for call in (lambda: acc.outer_training((p.obs,)), lambda: acc.fold_training(p.train, 0),
                 lambda: acc.validation((p.obs,), 0, 1 << 62)):
        with pytest.raises(TypeError):
            call()                                                        # no caller-supplied keys, times or windows
    assert not hasattr(b.targets, "training")
    with pytest.raises(AttributeError):
        acc.plan = p


def test_store_is_single_use_and_bound_to_the_sample(built):
    fb = FX.fresh(built)
    WF.run_walkforward(fb.sample, fb.design, fb.targets)
    with pytest.raises(InventoryStop) as e:
        WF.run_walkforward(fb.sample, fb.design, fb.targets)
    assert e.value.code == "target_store_reused"
    ev = next(iter(sorted(built.sample.evaluation_keys())))
    po = dict(built.panel_ok)
    po[(ev.cluster_id, ev.family, ev.symbol)] = False
    other = FX.assemble(built.clusters, built.windows, built.surprise, po, built.blocks)
    with pytest.raises(InventoryStop) as e:
        WF.run_walkforward(built.sample, FX.fresh(built).design, other.targets)
    assert e.value.code == "design_alignment"


def test_walkforward_reads_targets_only_through_step_sessions(built, monkeypatch):
    seen = []
    real = TG.TargetStore.session

    def spy(self, obs):
        seen.append(obs)
        return real(self, obs)
    monkeypatch.setattr(TG.TargetStore, "session", spy)
    fb = FX.fresh(built)
    r = WF.run_walkforward(fb.sample, fb.design, fb.targets)
    assert set(seen) == {p.obs for p in r.plans} and len(seen) == 2 * len(r.plans)


# --- defect 4: future existence through the decision-time view ----------------------------------------------------
@pytest.mark.parametrize("a", F.DECISION_AGES)
def test_decision_view_exposes_no_future_existence_by_any_interface(a):
    closes = full_closes()
    w = make_window(closes)
    v = DecisionView(w, a)
    assert not hasattr(v, "_w") and not any(isinstance(getattr(v, n), Window) for n in v.__slots__)
    assert len(v._exist) == len(v._closes) == a + 35                       # offsets -35 .. a-1 only
    p = v.pair_input()
    assert p.existence[:a + 35] == w.existence[:a + 35] and not any(p.existence[a + 35:])
    with pytest.raises(FeatureCutoffViolation):
        p.pattern()
    with pytest.raises(FeatureCutoffViolation):
        p.E(a)
    with pytest.raises(FeatureCutoffViolation):
        v.E(34)


@pytest.mark.parametrize("a", F.DECISION_AGES)
def test_future_existence_mutation_including_k_end_bars_never_changes_features(a):
    base = FE.build_features(DecisionView(make_window(full_closes()), a))
    rng = random.Random(100 + a)
    for trial in range(5):
        closes = full_closes()
        for k in range(a, 35):
            if rng.random() < 0.5:
                del closes[k]                                               # any later bar, endpoints included
        v = DecisionView(make_window(closes), a)
        assert FE.build_features(v) == base
        p = v.pair_input()
        assert not any(p.existence[a + 35:])                               # the view cannot even see the change


# =====================================================================================================================
# J. correction-02 regressions: full-identity target capabilities and Standardizer state
# =====================================================================================================================
def _alias_case():
    """Codex's counterexample: an NFP/SPY/a1 evaluation observation, its CPI_MOM alias, a later CPI_MOM/SPY/a1 session,
    an empty ledger."""
    b = FX.build()
    nfp = _ordered_plans(b, "NFP", "SPY", 1)[0].obs
    alias = TG.ObsKey(nfp.cluster_id, "CPI_MOM", "SPY", 1)
    later = next(p for p in _ordered_plans(b, "CPI_MOM", "SPY", 1) if p.cutoff_ns > b.targets.instant(nfp.cluster_id))
    return b, nfp, alias, later


def _forge(b, plan, **changes):
    forged = replace(plan, **changes)
    return TG.StepTargets(b.targets, forged)


def test_codex_family_alias_cannot_release_the_unpredicted_nfp_target():
    b, nfp, alias, later = _alias_case()
    assert len(b.targets.ledger) == 0 and alias not in b.sample.eligible_keys()
    nfp_y = TG.target_value(b.windows[(nfp.cluster_id, "SPY")], 1)
    returned = []
    attempts = [
        lambda: b.targets.session(alias),                                   # the alias is no evaluation observation
        lambda: b.targets.evaluation(alias),
        lambda: b.targets.evaluation(nfp),                                  # not predicted
        lambda: _forge(b, later, train=later.train + (alias,)).outer_training(),
        lambda: b.targets._TargetStore__release(replace(later, train=later.train + (alias,)), "outer", None),
        lambda: b.targets.ledger.persist(alias, F.F0, 0.0, 0),
    ]
    for fn in attempts:
        with pytest.raises(TG.TargetAccessRefused):
            returned.append(fn())
    # the legitimate later CPI session releases only its own canonical CPI history -- never the alias or the NFP target
    acc = b.targets.session(later.obs)
    assert alias not in acc.plan.train and all(k.family == "CPI_MOM" for k in acc.plan.train)
    released = acc.outer_training()
    assert len(released) == len(later.train) and nfp_y not in released
    assert released == tuple(TG.target_value(b.windows[(k.cluster_id, k.symbol)], k.age) for k in later.train)
    assert not returned


@pytest.mark.parametrize("direction", ["nfp_as_cpi", "cpi_as_nfp", "cpi_as_core_ineligible"])
def test_family_aliases_in_both_directions_are_refused(direction):
    b = FX.build()
    if direction == "nfp_as_cpi":
        real = _ordered_plans(b, "NFP", "QQQ", 5)[0].obs
        alias = TG.ObsKey(real.cluster_id, "CPI_MOM", real.symbol, real.age)
    elif direction == "cpi_as_nfp":
        real = _ordered_plans(b, "CPI_MOM", "QQQ", 5)[0].obs
        alias = TG.ObsKey(real.cluster_id, "NFP", real.symbol, real.age)
    else:                                                                    # a Core CPI key the sample never declared
        po = {k: v for k, v in b.panel_ok.items()}
        real = _ordered_plans(b, "CPI_MOM", "SPY", 15)[0].obs
        po[(real.cluster_id, "CORE_CPI_MOM", real.symbol)] = False
        b = FX.assemble(b.clusters, b.windows, b.surprise, po, b.blocks)
        alias = TG.ObsKey(real.cluster_id, "CORE_CPI_MOM", real.symbol, real.age)
    assert alias not in b.sample.eligible_keys()
    for fn in (lambda: b.targets.session(alias), lambda: b.targets.evaluation(alias),
               lambda: b.targets.ledger.persist(alias, F.F1, 0.0, 0)):
        with pytest.raises(TG.TargetAccessRefused):
            fn()
    host = next(p for p in b.targets.plans() if (p.obs.family, p.obs.symbol, p.obs.age) == (alias.family, alias.symbol, alias.age)
                and p.cutoff_ns > b.targets.instant(alias.cluster_id))
    _predict_all_before(b, host)
    with pytest.raises(TG.TargetAccessRefused):
        _forge(b, host, train=host.train + (alias,)).outer_training()
    with pytest.raises(TG.TargetAccessRefused):
        b.targets._TargetStore__release(replace(host, train=host.train + (alias,)), "outer", None)


@pytest.mark.parametrize("kind", ["symbol", "age", "unknown_cluster", "unknown_family"])
def test_symbol_age_and_unknown_aliases_never_stand_in_for_an_observation(kind):
    b = FX.build()
    obs = _ordered_plans(b, "CPI_MOM", "SPY", 1)[0].obs
    alias = {"symbol": TG.ObsKey(obs.cluster_id, obs.family, "QQQ", obs.age),
             "age": TG.ObsKey(obs.cluster_id, obs.family, obs.symbol, 30),
             "unknown_cluster": TG.ObsKey("1999-01-01T00:00:00Z", obs.family, obs.symbol, obs.age),
             "unknown_family": TG.ObsKey(obs.cluster_id, "PPI", obs.symbol, obs.age)}[kind]
    if alias in b.targets.evaluation_keys:
        # a different, legitimate observation: its own target only, and only after its own two predictions
        with pytest.raises(TG.TargetAccessRefused):
            b.targets.evaluation(alias)
        b.targets.ledger.persist(alias, F.F0, 0.0, 0)
        b.targets.ledger.persist(alias, F.F1, 0.0, 0)
        own = TG.target_value(b.windows[(alias.cluster_id, alias.symbol)], alias.age)
        assert b.targets.evaluation(alias) == own
        assert own != TG.target_value(b.windows[(obs.cluster_id, obs.symbol)], obs.age)
        with pytest.raises(TG.TargetAccessRefused):
            b.targets.evaluation(obs)                                        # obs itself is still sealed
    else:
        for fn in (lambda: b.targets.session(alias), lambda: b.targets.evaluation(alias),
                   lambda: b.targets.ledger.persist(alias, F.F0, 0.0, 0)):
            with pytest.raises(TG.TargetAccessRefused):
                fn()


@pytest.mark.parametrize("block", [0, 5, -1, 1.0, "1", True, None])
def test_invented_validation_blocks_are_refused(block):
    b = FX.build()
    p = _ordered_plans(b, "NFP", "SPY", 1)[0]
    with pytest.raises(TG.TargetAccessRefused):
        b.targets.session(p.obs).validation(block)
    with pytest.raises(TG.TargetAccessRefused):
        b.targets.session(p.obs).fold_training(block)


def test_forged_fold_windows_or_plans_are_refused_even_with_store_objects():
    b = FX.build()
    p = _ordered_plans(b, "NFP", "SPY", 1)[0]
    fd = p.folds[0]
    minute = replace(fd, start_ns=fd.start_ns, end_ns=fd.start_ns + F.NS_PER_MIN, validation=fd.validation[:1])
    for forged in (replace(p, folds=(minute,) + p.folds[1:]), replace(p, cutoff_ns=p.cutoff_ns + 10 ** 15),
                   replace(p, train=p.train + (p.obs,))):
        with pytest.raises(TG.TargetAccessRefused):
            TG.StepTargets(b.targets, forged).validation(1)
        with pytest.raises(TG.TargetAccessRefused):
            TG.StepTargets(b.targets, forged).outer_training()


def test_wrong_step_or_fold_roles_cannot_be_borrowed():
    b = FX.build()
    ps = _ordered_plans(b, "NFP", "SPY", 1)
    first, second = ps[0], ps[1]
    # the second step's validation blocks contain the first step's evaluation observation only after it is predicted
    assert first.obs in second.train
    with pytest.raises(TG.TargetAccessRefused):
        b.targets.session(second.obs).outer_training()
    holders = [fd.block for fd in second.folds if first.obs in fd.validation or first.obs in fd.train]
    for k in holders:
        with pytest.raises(TG.TargetAccessRefused):
            b.targets.session(second.obs).validation(k) if first.obs in second.folds[k - 1].validation \
                else b.targets.session(second.obs).fold_training(k)
    # a capability belongs to its own plan: fold k of step 1 never yields step 2's membership
    v1 = b.targets.session(first.obs).validation(1)
    assert len(v1) == len(first.folds[0].validation)


def test_current_evaluation_target_is_never_in_any_training_or_validation_set(result):
    for p in result.plans:
        assert p.obs not in p.train and all(p.obs not in fd.train + fd.validation for fd in p.folds)
        assert all(k.cluster_id != p.obs.cluster_id for k in p.train)


def test_legitimate_chronology_releases_completed_history_and_validation_scoring():
    b = FX.build()
    p = _ordered_plans(b, "NFP", "QQQ", 15)[-1]
    with pytest.raises(TG.TargetAccessRefused):
        b.targets.session(p.obs).outer_training()                            # earlier steps not yet predicted
    _predict_all_before(b, p)
    acc = b.targets.session(p.obs)
    expect = lambda keys: tuple(TG.target_value(b.windows[(k.cluster_id, k.symbol)], k.age) for k in keys)  # noqa: E731
    assert acc.outer_training() == expect(p.train)
    for fd in p.folds:
        assert acc.fold_training(fd.block) == expect(fd.train)
        assert acc.validation(fd.block) == expect(fd.validation)
    with pytest.raises(TG.TargetAccessRefused):
        b.targets.evaluation(p.obs)
    b.targets.ledger.persist(p.obs, F.F0, 0.1, 1)
    with pytest.raises(TG.TargetAccessRefused):
        b.targets.evaluation(p.obs)
    b.targets.ledger.persist(p.obs, F.F1, 0.2, 2)
    assert b.targets.evaluation(p.obs) == expect((p.obs,))[0]


# --- Standardizer state ---------------------------------------------------------------------------------------------
def test_codex_standardizer_counterexample_stops_before_any_prediction():
    x = np.array([[-1e200], [1e200]])
    with pytest.raises(RG.RidgeAbort) as e:
        RG.Standardizer((0.0,), (float("inf"),), 2)
    assert e.value.code == "non_finite_value"
    # a state forged past the constructor is still rejected at both public application points
    forged = object.__new__(RG.Standardizer)
    for name, value in (("mean", (0.0,)), ("sd", (float("inf"),)), ("n", 2)):
        object.__setattr__(forged, name, value)
    with pytest.raises(RG.RidgeAbort):
        RG.standardize_apply(forged, x)
    with pytest.raises(RG.RidgeAbort):
        RG.RidgePath(forged, 0.0, np.ones((25, 1))).predict(x)
    path = object.__new__(RG.RidgePath)
    for name, value in (("standardizer", forged), ("intercept", 0.0), ("betas", np.ones((25, 1))),
                        ("spec", F.PROTOCOL_SPEC)):
        object.__setattr__(path, name, value)
    with pytest.raises(RG.RidgeAbort):
        path.predict(x)


@pytest.mark.parametrize("mean,sd,n,code", [
    ((0.0,), (float("inf"),), 2, "non_finite_value"),
    ((0.0,), (float("nan"),), 2, "non_finite_value"),
    ((float("inf"),), (1.0,), 2, "non_finite_value"),
    ((float("nan"),), (1.0,), 2, "non_finite_value"),
    ((0.0,), (0.0,), 2, "standardization_guard"),
    ((0.0,), (-1.0,), 2, "standardization_guard"),
    ((0.0, 1.0), (1.0,), 2, "shape_mismatch"),
    ((), (), 2, "shape_mismatch"),
    ((0.0,), (1.0,), 0, "shape_mismatch"),
    ((0.0,), (1.0,), True, "shape_mismatch"),
    ([0.0], [1.0], 2, "shape_mismatch"),
])
def test_invalid_standardizer_state_is_rejected_on_construction(mean, sd, n, code):
    with pytest.raises(RG.RidgeAbort) as e:
        RG.Standardizer(mean, sd, n)
    assert e.value.code == code


def test_frozen_sd_guard_applies_to_supplied_state_at_every_application():
    st = RG.Standardizer((1.0,), (5e-5,), 10)                               # SD <= 1e-4 · |mean|: violates §6.3
    with pytest.raises(RG.RidgeAbort) as e:
        RG.standardize_apply(st, np.array([[1.0]]))
    assert e.value.code == "standardization_guard"
    with pytest.raises(RG.RidgeAbort):
        RG.RidgePath(st, 0.0, np.zeros((25, 1)))


@pytest.mark.parametrize("bad", ["betas_shape", "betas_nan", "intercept_nan", "x_columns", "x_nan"])
def test_ridge_path_state_and_inputs_are_validated(bad):
    st = RG.Standardizer((0.0, 1.0), (1.0, 2.0), 5)
    betas = np.zeros((25, 2))
    x = np.array([[0.5, 1.5]])
    if bad == "betas_shape":
        with pytest.raises(RG.RidgeAbort):
            RG.RidgePath(st, 0.0, np.zeros((24, 2)))
    elif bad == "betas_nan":
        betas[3, 1] = float("nan")
        with pytest.raises(RG.RidgeAbort):
            RG.RidgePath(st, 0.0, betas)
    elif bad == "intercept_nan":
        with pytest.raises(RG.RidgeAbort):
            RG.RidgePath(st, float("nan"), betas)
    elif bad == "x_columns":
        with pytest.raises(RG.RidgeAbort) as e:
            RG.RidgePath(st, 0.0, betas).predict(np.array([[0.5]]))
        assert e.value.code == "shape_mismatch"
    else:
        with pytest.raises(RG.RidgeAbort):
            RG.RidgePath(st, 0.0, betas).predict(np.array([[float("nan"), 1.0]]))
    assert np.array_equal(RG.RidgePath(st, 0.25, np.zeros((25, 2))).predict(x), np.full((25, 1), 0.25))


def test_extreme_but_valid_supplied_state_is_accepted_and_exact():
    st = RG.Standardizer((1e300,), (1e297,), 3)                             # 1e297 > 1e-4 · 1e300 = 1e296
    z = RG.standardize_apply(st, np.array([[1e300 + 2e297]]))
    assert z[0, 0] == pytest.approx(float((D(1e300 + 2e297) - D(1e300)) / D(1e297)), rel=1e-12)
    path = RG.RidgePath(st, -0.5, np.full((25, 1), 2.0))
    assert np.allclose(path.predict(np.array([[1e300]])), -0.5, rtol=0, atol=1e-12)
