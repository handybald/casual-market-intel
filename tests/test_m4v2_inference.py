"""S2 tests: the frozen P1 §9-§10 inference candidates, the candidate-C diagnostic, test-family validation and Holm,
on synthetic loss-difference sequences only. References come from tests/_m4v2_inference_oracles.py, which never calls
the production code (closed-form Student-t series in Decimal, exact Fraction HAC, explicit index loops, exact
square-comparison exceedance counts, brute-force subset enumeration, the literal Holm definition)."""
from __future__ import annotations

import ast
import math
import random
from dataclasses import replace
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

from src.research.m4v2_inference import blocks as BL
from src.research.m4v2_inference import bootstrap as BS
from src.research.m4v2_inference import family as FAM
from src.research.m4v2_inference import frozen as F
from src.research.m4v2_inference import hac as HAC
from src.research.m4v2_inference import holm as HOLM
from src.research.m4v2_inference import results as RES
from src.research.m4v2_inference import seeds as SD
from src.research.m4v2_inference import signflip as SF
from src.research.m4v2_inference import tdist as TD
from src.research.m4v2_inference.errors import InferenceStop
from src.research.m4v2_inference.provenance import TEST_FILES, behavior_files, provenance_record
from tests import _m4v2_inference_oracles as O

REPO = Path(__file__).resolve().parents[1]


def series(seed: int, n: int, mean: float = 2e-8, sd: float = 1e-7, ar: float = 0.3):
    rng = random.Random(seed)
    out, e = [], 0.0
    for _ in range(n):
        e = ar * e + rng.gauss(0.0, sd)
        out.append(mean + e)
    return out


def rel_close(a, b, tol):
    a, b = float(a), float(b)
    return a == b or abs(a - b) <= tol * max(abs(a), abs(b))


# =====================================================================================================================
# A. frozen specification and identities
# =====================================================================================================================
def test_spec_defaults_and_quantile_indices():
    s = F.PROTOCOL_SPEC
    assert (s.n_bootstrap, s.degenerate_tol, s.alpha, s.c_max_blocks, s.min_n_confirmatory) == (1999, 1e-30, Fraction(1, 20), 16, 24)
    assert [s.quantile_index(q) for q in (s.two_sided_lo, Fraction(1, 20), s.one_sided, s.two_sided_hi)] == [50, 100, 1900, 1950]
    assert s.seed_prefix == "m4_predictive_value|v1|"
    with pytest.raises(InferenceStop) as e:
        F.InferenceSpec(n_bootstrap=1000)                                   # (B + 1)·α must stay integral
    assert e.value.code == "invalid_inference_spec"


def test_canonical_test_ids_in_p1_42_order():
    ids = F.canonical_test_ids("SPY")
    assert len(ids) == 12 == len(set(ids)) == F.FAMILY_SIZE
    assert ids[:5] == ("H1-SPY-CPI_MOM-a1", "H1-SPY-CPI_MOM-a5", "H1-SPY-CPI_MOM-a15", "H1-SPY-CPI_MOM-a30",
                       "H1-SPY-CORE_CPI_MOM-a1")
    assert ids[-1] == "H1-SPY-NFP-a30"
    assert F.canonical_test_ids("QQQ")[0] == "H1-QQQ-CPI_MOM-a1"
    assert F.SELECTABLE_CANDIDATES == ("A", "B") and F.CANDIDATE_C not in F.SELECTABLE_CANDIDATES


# =====================================================================================================================
# B. bandwidth and block geometry
# =====================================================================================================================
def test_bandwidth_exact_integer_rule_against_references():
    for n in range(1, 2001):
        assert HAC.bandwidth(n) == O.bandwidth_ref(n)
    with localcontext() as ctx:
        ctx.prec = 60
        for n in list(range(2, 400)) + [1000, 2000]:
            v = 4 * (Decimal(n) / 100) ** (Decimal(2) / Decimal(9))
            assert HAC.bandwidth(n) == int(v)                              # floor of the 60-digit value
    assert (HAC.bandwidth(27), HAC.bandwidth(28), HAC.bandwidth(100)) == (2, 3, 4)


def test_frozen_p1_10_table_and_block_extremes():
    table = {24: (3, 8, 2), 25: (3, 9, 2), 26: (3, 9, 2), 27: (3, 9, 2), 28: (4, 7, 3), 29: (4, 8, 3),
             30: (4, 8, 3), 36: (4, 9, 3), 40: (4, 10, 3), 45: (4, 12, 3)}
    for n, (ell, m, L) in table.items():
        assert (BL.block_length(n), BL.block_count(n), HAC.bandwidth(n)) == (ell, m, L)
    counts = {n: BL.block_count(n) for n in range(24, 201)}
    assert min(counts.values()) == 7 and [n for n, m in counts.items() if m == 7] == [28]
    for n in range(1, 3000):
        assert BL.block_length(n) == O.block_length_ref(n)
    assert 64 ** (1 / 3) < 4 and BL.block_length(64) == 4 and BL.block_length(65) == 5 and BL.block_length(27) == 3


def test_resample_indices_from_fixed_starts_match_explicit_loops():
    for n in (24, 28, 45, 7):
        ell, m = BL.block_length(n), BL.block_count(n)
        rng = np.random.Generator(np.random.PCG64(1234 + n))
        starts = rng.integers(0, n - ell + 1, size=(17, m), dtype=np.int64)
        idx = BL.resample_indices(starts, n)
        d = list(range(100, 100 + n))
        for b in range(17):
            assert [d[i] for i in idx[b]] == O.resample_ref(d, starts[b], n)
        assert idx.shape == (17, n) and idx.min() >= 0 and idx.max() <= n - 1


@pytest.mark.parametrize("bad", ["shape", "low", "high", "float"])
def test_invalid_bootstrap_dimensions_stop(bad):
    n, m = 28, 7
    starts = np.zeros((5, m), dtype=np.int64)
    if bad == "shape":
        starts = np.zeros((5, m + 1), dtype=np.int64)
    elif bad == "low":
        starts[0, 0] = -1
    elif bad == "high":
        starts[0, 0] = n - 4 + 1                                           # beyond n - ℓ
    else:
        starts = starts.astype(float)
    with pytest.raises(InferenceStop) as e:
        BL.resample_indices(starts, n)
    assert e.value.code == "invalid_bootstrap_dimensions"


# =====================================================================================================================
# C. Student-t numerics against the closed form
# =====================================================================================================================
DFS = (1, 2, 3, 4, 5, 6, 7, 9, 10, 15, 22, 23, 28, 29, 30, 41, 42, 43, 44, 49, 60, 99, 120)
TS = (0.0, 1e-12, 1e-6, 0.05, 0.5, 1.0, 1.6, 2.0, 2.4, 3.0, 4.5, 7.0, 12.0, 30.0, 100.0, 1e3, 1e5)


def _ref(t, nu):
    p = TD.t_sf(t, nu)                       # only used to choose the reference precision, never as the reference value
    digits = 0 if p <= 0 else max(0, int(-math.log10(p)))
    return O.t_sf_ref(t, nu, prec=60 + digits)


@pytest.mark.parametrize("nu", DFS)
def test_t_survival_matches_closed_form_to_1e_12_relative(nu):
    worst = 0.0
    for t in TS + tuple(-t for t in TS if t):
        got = TD.t_sf(t, nu)
        if got < 1e-250:
            continue
        ref = _ref(t, nu)
        err = abs(Decimal(repr(got)) - ref) / ref
        worst = max(worst, float(err))
    assert worst <= 1e-12, f"ν = {nu}: worst relative error {worst:.3e}"


def test_t_survival_deep_tails_and_analytic_cauchy():
    for t in (1e2, 1e4, 1e6, 1e9):                                         # ν = 1: SF = 1/2 - atan(t)/π
        with localcontext() as ctx:
            ctx.prec = 80
            ref = Decimal("0.5") - O.dec_atan(Decimal(repr(t))) / O.dec_pi()
        assert rel_close(TD.t_sf(t, 1), ref, 1e-12)
    for nu, t in ((5, 1e5), (44, 50.0), (120, 20.0), (2, 1e10), (29, 200.0)):
        got = TD.t_sf(t, nu)
        assert 0 < got < 1e-12
        assert rel_close(got, _ref(t, nu), 1e-12)


def test_t_survival_symmetry_monotonicity_and_edges():
    for nu in (1, 5, 42):
        for t in (0.3, 1.7, 3.2, 9.0):
            assert abs(TD.t_sf(t, nu) + TD.t_sf(-t, nu) - 1.0) <= 2e-16
        grid = [x / 50 for x in range(-500, 501)]
        vals = [TD.t_sf(t, nu) for t in grid]
        assert all(a >= b for a, b in zip(vals, vals[1:]))
        assert TD.t_sf(0.0, nu) == 0.5 and TD.t_sf(math.inf, nu) == 0.0 and TD.t_sf(-math.inf, nu) == 1.0
    for bad in (0, -3, 2.0, True):
        with pytest.raises(InferenceStop):
            TD.t_sf(1.0, bad)
    with pytest.raises(InferenceStop):
        TD.t_sf(float("nan"), 5)


@pytest.mark.parametrize("nu", (1, 2, 3, 5, 10, 22, 23, 27, 28, 29, 41, 42, 43, 44, 49, 60, 99, 120))
def test_t_critical_values_match_closed_form(nu):
    for upper in (Fraction(1, 40), Fraction(1, 20)):
        got = TD.t_upper_quantile(float(upper), nu)
        ref = O.t_upper_quantile_ref(upper, nu)
        assert rel_close(got, ref, 1e-12), (nu, upper, got, ref)
        assert TD.t_sf(got, nu) <= float(upper) < TD.t_sf(math.nextafter(got, 0.0), nu)
    assert TD.t_quantile(0.975, nu) == TD.t_upper_quantile(1.0 - 0.975, nu)


def test_cauchy_critical_value_is_analytic():
    with localcontext() as ctx:                                            # ν = 1: t_{0.975} = tan(0.475π)
        ctx.prec = 60
        ref = O.t_upper_quantile_ref(Fraction(1, 40), 1)
    assert rel_close(TD.t_upper_quantile(0.025, 1), ref, 1e-12)
    assert rel_close(TD.t_upper_quantile(0.025, 1), math.tan(0.475 * math.pi), 1e-12)


# =====================================================================================================================
# D. candidate A
# =====================================================================================================================
def _check_a_against_oracle(d):
    n = len(d)
    r = HAC.candidate_a(d)
    L = O.bandwidth_ref(n)
    mean, omega = O.hac_exact(d, L)
    assert r.details["L"] == L and r.details["df"] == n - 1 and r.n == n and not r.degenerate and r.selectable
    assert rel_close(r.d_bar, mean, 1e-13)
    s = math.sqrt(float(omega) / n)
    assert rel_close(r.details["s"], s, 1e-12)
    with localcontext() as ctx:
        ctx.prec = 60
        T_ref = (Decimal(mean.numerator) / Decimal(mean.denominator)) / \
                (Decimal(omega.numerator) / Decimal(omega.denominator) / n).sqrt()
    assert rel_close(r.statistic, T_ref, 1e-11)
    assert rel_close(r.p_raw, O.t_sf_ref(float(T_ref), n - 1, prec=80), 1e-10)
    q975 = O.t_upper_quantile_ref(Fraction(1, 40), n - 1)
    q95 = O.t_upper_quantile_ref(Fraction(1, 20), n - 1)
    assert rel_close(r.interval_lo, float(mean) - float(q975) * s, 1e-10)
    assert rel_close(r.interval_hi, float(mean) + float(q975) * s, 1e-10)
    assert rel_close(r.lower_bound, float(mean) - float(q95) * s, 1e-10)
    return r


def test_candidate_a_hand_example():
    d = [3e-4, -1e-4, 2e-4, 0.0, 1e-4, -1e-4]
    r = _check_a_against_oracle(d)
    assert r.details["L"] == 2
    mean, omega = O.hac_exact(d, 2)
    assert mean == Fraction(sum(Fraction(x) for x in d)) / 6
    # γ̂ terms by hand (divisor n = 6) for the exact binary64 inputs
    x = [Fraction(v) for v in d]
    g = [sum((x[t] - mean) * (x[t - l] - mean) for t in range(l, 6)) / 6 for l in range(3)]
    assert omega == g[0] + 2 * (Fraction(2, 3) * g[1] + Fraction(1, 3) * g[2])


@pytest.mark.parametrize("seed,n", [(1, 24), (2, 28), (3, 43), (4, 45), (5, 100), (6, 12)])
def test_candidate_a_matches_exact_oracle(seed, n):
    _check_a_against_oracle(series(seed, n))


def test_candidate_a_sign_orientation():
    d = series(7, 30, mean=5e-8)
    a, b = HAC.candidate_a(d), HAC.candidate_a([-v for v in d])
    assert a.statistic > 0 and b.statistic == -a.statistic
    assert abs(a.p_raw + b.p_raw - 1.0) <= 1e-15 and a.p_raw < 0.5 < b.p_raw


def test_candidate_a_degenerate_and_threshold():
    c = HAC.candidate_a([1.5e-7] * 30)
    assert c.degenerate and c.p_raw == 1.0 and c.interval_lo == c.interval_hi == c.d_bar and c.statistic is None
    assert c.lower_bound is None                                           # S2-U3: not defined by P1 §10.A
    tiny = [1e-20 * ((-1) ** i) for i in range(30)]                        # Ω̂ ≈ 1e-40 <= 1e-30
    assert HAC.candidate_a(tiny).degenerate
    above = [1e-13 * ((-1) ** i) for i in range(30)]                       # Ω̂ ≈ 1e-26 > 1e-30
    _, om = O.hac_exact(above, HAC.bandwidth(30))
    assert float(om) > 1e-30 and not HAC.candidate_a(above).degenerate


@pytest.mark.parametrize("bad", [[float("nan")] * 30, [1.0] * 29 + [float("inf")], [1e200 * (-1) ** i for i in range(30)], [1.0]])
def test_candidate_a_non_finite_overflow_and_length_stop(bad):
    with pytest.raises(InferenceStop) as e:
        HAC.candidate_a(bad)
    assert e.value.code in ("non_finite_value", "invalid_series_length")


# =====================================================================================================================
# E. candidate B
# =====================================================================================================================
@pytest.mark.parametrize("seed,n,parts", [
    (11, 28, ("synthetic", "B", "H1-SPY-NFP-a30")),
    (12, 24, ("synthetic", "B", "H1-SPY-CPI_MOM-a1")),
    (13, 45, ("synthetic", "B", "H1-QQQ-CORE_CPI_MOM-a15")),
])
def test_candidate_b_matches_exact_oracle(seed, n, parts):
    d = series(seed, n, mean=3e-8)
    r = BS.candidate_b(d, parts)
    starts = O.starts_ref(parts, n, 1999)
    count, tstars, T_ref, s_ref = O.bootstrap_ref(d, starts)
    assert r.details["exceedances"] == count and r.p_raw == float(Fraction(1 + count, 2000))
    assert rel_close(r.statistic, T_ref, 1e-11) and rel_close(r.details["s"], s_ref, 1e-12)
    got = BS.studentized_resamples(np.asarray(d), r.d_bar, starts, HAC.bandwidth(n), F.PROTOCOL_SPEC)
    assert all(rel_close(g, t, 1e-9) for g, t in zip(got, tstars))
    for key, k in (("q_0.025", 50), ("q_0.95", 1900), ("q_0.975", 1950)):
        assert rel_close(r.details[key], O.order_statistic_ref(tstars, k), 1e-9)
    assert rel_close(r.interval_lo, r.d_bar - r.details["q_0.975"] * r.details["s"], 1e-15)
    assert rel_close(r.interval_hi, r.d_bar - r.details["q_0.025"] * r.details["s"], 1e-15)
    assert rel_close(r.lower_bound, r.d_bar - r.details["q_0.95"] * r.details["s"], 1e-15)
    assert (r.details["block_length"], r.details["block_count"]) == (BL.block_length(n), BL.block_count(n))


def test_candidate_b_centering_uses_the_original_mean():
    d = series(14, 28, mean=4e-8)
    parts = ("synthetic", "B", "centering")
    r = BS.candidate_b(d, parts)
    starts = O.starts_ref(parts, 28, 1999)
    raw = np.asarray(d)[BL.resample_indices(starts, 28)]
    means = raw.sum(axis=1) / 28
    t = BS.studentized_resamples(np.asarray(d), r.d_bar, starts, 3, F.PROTOCOL_SPEC)
    assert np.all(np.sign(t) == np.sign(means - r.d_bar))                 # T*_b centred at d̄, not at 0


def test_seed_derivation_known_answers_and_m3_cross_check():
    from src.research.information_decay import seeds as M3
    cases = {
        ("realdata", "B", "H1-SPY-CPI_MOM-a1"): ("7b8da3bb28fb1a1e61e6baa10716128ae4cf1f0e1590a34e56fb7ea731bba35d", 8902952062623095326),
        ("synthetic", "B", "H1-SPY-NFP-a30"): ("073e6a38f0391f7948a09db26c1a1e9609ccf1b038ac1625d350a63ebb82bbc3", 521971399602544505),
        ("inf", "select", "N1", "D1", 7, "B", "H1-QQQ-CORE_CPI_MOM-a15"):
            ("745b6aee4ef30b535316bba772c05f18cc73ea9502bc0226d09c29ee58efefd6", 8384412703039621971),
    }
    import hashlib
    for parts, (digest, seed) in cases.items():
        key = SD.seed_key(parts)
        assert key == "m4_predictive_value|v1|" + "|".join(str(p) for p in parts)
        assert hashlib.sha256(key.encode("utf-8")).hexdigest() == digest
        assert SD.derive_seed(parts) == seed == int(digest[:16], 16) == O.seed_ref(parts)
    m3spec = replace(F.PROTOCOL_SPEC, seed_prefix="m3_information_decay|v1|")
    for parts in (("a", 1, "b"), ("power", "N3", 25, 7)):
        assert SD.derive_seed(parts, m3spec) == M3.derive_seed(*parts)       # same convention as the frozen M3 code
    for bad in ((), ("a|b",), ["list"]):
        with pytest.raises(InferenceStop):
            SD.seed_key(bad)


def test_bootstrap_streams_are_deterministic_and_distinct():
    assert np.__version__ == "2.0.2"                                         # bit identity is claimed for this version
    parts = ("synthetic", "B", "H1-SPY-NFP-a30")
    s1 = BL.draw_starts(SD.rng_for(parts), 28, 1999)
    s2 = BL.draw_starts(SD.rng_for(parts), 28, 1999)
    assert np.array_equal(s1, s2) and s1.shape == (1999, 7) and s1.dtype == np.int64
    assert s1[:2].tolist() == [[5, 6, 15, 13, 1, 23, 24], [7, 10, 21, 22, 3, 15, 8]]
    assert s1.min() >= 0 and s1.max() <= 24 and set(np.unique(s1)) == set(range(25))
    other = BL.draw_starts(SD.rng_for(("synthetic", "B", "H1-SPY-NFP-a15")), 28, 1999)
    assert not np.array_equal(s1, other) and np.mean(s1 == other) < 0.1
    d = series(15, 28)
    r1, r2 = BS.candidate_b(d, parts), BS.candidate_b(d, parts)
    assert r1 == r2 and RES.canonical_bytes(RES.as_record(r1)) == RES.canonical_bytes(RES.as_record(r2))
    r3 = BS.candidate_b(d, ("synthetic", "B", "H1-SPY-NFP-a15"))
    assert r3.details["seed_key"] != r1.details["seed_key"] and (r3.details["q_0.975"], r3.details["exceedances"]) != \
        (r1.details["q_0.975"], r1.details["exceedances"])


def test_degenerate_original_sample_uses_no_randomness(monkeypatch):
    monkeypatch.setattr(BS, "rng_for", lambda *a, **k: (_ for _ in ()).throw(AssertionError("RNG used")))
    r = BS.candidate_b([2e-8] * 28, ("synthetic", "B", "deg"))
    assert r.degenerate and r.p_raw == 1.0 and r.interval_lo == r.interval_hi == r.d_bar
    assert r.statistic is None and r.lower_bound is None


def _plateau_starts(n_pos, n_neg, B=1999, seed=3):
    """n = 28 (ℓ = 4, m = 7): series 2e-6 on [0, 14), -1e-6 on [14, 28) with a single bump to keep the original
    sample non-degenerate. Starts in [0, 10] stay on the positive plateau, [14, 24] on the negative one."""
    rng = np.random.Generator(np.random.PCG64(seed))
    starts = rng.integers(0, 25, size=(B, 7), dtype=np.int64)
    starts[:n_pos] = 0                                                     # resample = 7 copies of d[0:4]: constant
    starts[n_pos:n_pos + n_neg] = 20                                       # resample = 7 copies of d[20:24]: constant
    return starts


def _plateau_series():
    d = [2e-6] * 14 + [-1e-6] * 14
    d[12] = 2.5e-6
    return d


@pytest.mark.parametrize("n_pos,n_neg,expect", [
    (60, 60, ("-inf", "inf", None)),          # ≥ 50 of each infinity: both two-sided endpoints infinite
    (120, 0, ("-inf", None, "-inf")),        # ≥ 100 +∞: q*_0.95 = +∞ too, the lower bound is -∞
    (0, 60, (None, "inf", None)),
    (10, 10, (None, None, None)),            # fewer than 50: all finite
])
def test_degenerate_resamples_give_signed_infinities_and_infinite_endpoints(n_pos, n_neg, expect):
    d = _plateau_series()
    starts = _plateau_starts(n_pos, n_neg)
    r = BS.candidate_b(d, ("synthetic", "B", "plateau"), starts=starts)
    t = BS.studentized_resamples(np.asarray(d), r.d_bar, starts, 3, F.PROTOCOL_SPEC)
    assert np.all(t[:n_pos] == np.inf) and np.all(t[n_pos:n_pos + n_neg] == -np.inf)
    count, tstars, T_ref, _ = O.bootstrap_ref(d, starts)
    assert r.details["exceedances"] == count and r.p_raw == float(Fraction(1 + count, 2000))
    for key, k in (("q_0.025", 50), ("q_0.95", 1900), ("q_0.975", 1950)):
        ref = O.order_statistic_ref(tstars, k)
        assert (math.isinf(ref) and r.details[key] == ref) or rel_close(r.details[key], ref, 1e-9)
    lo, hi, lb = expect
    assert (lo is None and math.isfinite(r.interval_lo)) or r.interval_lo == float(lo)
    assert (hi is None and math.isfinite(r.interval_hi)) or r.interval_hi == float(hi)
    assert (lb is None and math.isfinite(r.lower_bound)) or r.lower_bound == float(lb)
    rec = RES.as_record(r)
    assert all(v != "nan" for v in rec.values())


def test_order_statistic_stable_ties_and_nan_stop():
    v = np.array([3.0, 1.0, 2.0, 1.0, np.inf, -np.inf, 2.0])
    assert [BS.order_statistic(v, k) for k in range(1, 8)] == sorted(v.tolist())
    with pytest.raises(InferenceStop):
        BS.order_statistic(np.array([1.0, np.nan]), 1)
    with pytest.raises(InferenceStop):
        BS.order_statistic(v, 0)


def test_bootstrap_p_value_resolution_and_minimum():
    d = [1e-6 + 1e-9 * ((-1) ** i) for i in range(40)]                     # T huge: no resample reaches it
    r = BS.candidate_b(d, ("synthetic", "B", "strong"))
    assert r.p_raw == 1 / 2000 and r.details["exceedances"] == 0
    r2 = BS.candidate_b(series(16, 40), ("synthetic", "B", "res"))
    assert r2.p_raw == float(Fraction(1 + r2.details["exceedances"], 2000)) and 1 / 2000 <= r2.p_raw <= 1.0


def test_bootstrap_injected_starts_shape_is_validated():
    with pytest.raises(InferenceStop):
        BS.candidate_b(series(17, 28), ("s",), starts=np.zeros((100, 7), dtype=np.int64))
    with pytest.raises(InferenceStop):
        BS.candidate_b(series(17, 28), ("s",), starts=np.full((1999, 7), 25, dtype=np.int64))


def test_bootstrap_overflow_from_finite_inputs_stops():
    with pytest.raises(InferenceStop) as e:
        BS.candidate_b([1e200 * (-1) ** i for i in range(28)], ("s",))
    assert e.value.code == "non_finite_value"


# =====================================================================================================================
# F. candidate C (diagnostic only)
# =====================================================================================================================
@pytest.mark.parametrize("seed,n", [(21, 24), (22, 28), (23, 45), (24, 10), (25, 30)])
def test_candidate_c_matches_brute_force(seed, n):
    d = series(seed, n, mean=1e-8)
    r = SF.candidate_c(d)
    p, interval, m = O.candidate_c_ref(d)
    assert r.p_raw == float(p) and (r.interval_lo, r.interval_hi) == interval and r.details["block_count"] == m
    assert r.details["k"] == (2 ** m) // 40 and r.details["subsets"] == 2 ** m - 1
    assert r.selectable is False and r.candidate == "C" and r.statistic is None and r.lower_bound is None


def test_candidate_c_k_zero_interval_and_p_resolution():
    r = SF.candidate_c(series(26, 10))                                    # m = 4: k = ⌊16/40⌋ = 0
    assert (r.interval_lo, r.interval_hi) == (-math.inf, math.inf)
    r28 = SF.candidate_c([1e-6] * 28)                                     # all μ_A > 0: p = 1/2^7
    assert r28.details["block_count"] == 7 and r28.p_raw == 1 / 128
    neg = SF.candidate_c([-1e-6] * 24)                                    # all μ_A <= 0: p = (1 + 255)/256 = 1
    assert neg.p_raw == 1.0


def test_candidate_c_monte_carlo_branch_is_not_implemented():
    assert BL.block_count(100) == 20
    with pytest.raises(InferenceStop) as e:
        SF.candidate_c(series(27, 100))
    assert e.value.code == "candidate_c_not_ready"


def test_candidate_c_can_never_enter_a_family():
    r = SF.candidate_c(series(28, 30))
    with pytest.raises(InferenceStop) as e:
        FAM.member("SPY", "NFP", 1, "C", r)
    assert e.value.code == "non_selectable_candidate"


# =====================================================================================================================
# G. family validation and Holm
# =====================================================================================================================
def fam(symbol="SPY", ps=None, candidate="A", n=43, design="C"):
    ids = F.canonical_test_ids(symbol)
    ps = ps or [0.5] * 12
    out = []
    for (f, a), p in zip([(f, a) for f in F.FAMILIES for a in F.DECISION_AGES], ps):
        out.append(FAM.FamilyMember(F.make_test_id(symbol, f, a), symbol, f, a, design, n, candidate, float(p)))
    assert [m.test_id for m in out] == list(ids)
    return out


def check_against_ref(symbol, members):
    rows = HOLM.holm(symbol, members)
    ref = O.holm_ref([(m.test_id, m.p_raw) for m in members], F.canonical_test_ids(symbol))
    for r in rows:
        k, _, canon, rej = ref[r.test_id]
        assert (r.rank, r.p_holm, r.reject) == (k, canon, rej)
        assert r.reject == (r.p_holm <= 0.05)                             # decision consistent with the reported p̃
    assert [r.test_id for r in rows] == list(F.canonical_test_ids(symbol))
    return rows


def test_holm_hand_cases():
    assert all(r.reject and r.p_holm == 0.0 for r in check_against_ref("SPY", fam(ps=[0.0] * 12)))
    assert all(not r.reject and r.p_holm == 1.0 for r in check_against_ref("SPY", fam(ps=[1.0] * 12)))
    eq = check_against_ref("SPY", fam(ps=[0.004] * 12))
    assert all(r.p_holm == float(12 * Fraction(0.004)) and r.reject for r in eq)      # 0.048 for every test
    assert [r.rank for r in eq] == list(range(1, 13))                                    # ties in canonical order
    inc = [0.001 * (k + 1) for k in range(12)]
    rows = check_against_ref("SPY", fam(ps=inc))
    assert rows[0].p_holm == float(12 * Fraction(0.001)) and rows[0].reject
    rows = check_against_ref("SPY", fam(ps=list(reversed(inc))))
    assert rows[-1].rank == 1
    rng = random.Random(5)
    for _ in range(200):
        ps = [rng.choice([rng.random() * 0.02, rng.random(), 0.003, 0.004]) for _ in range(12)]
        check_against_ref("SPY", fam(ps=ps))
        check_against_ref("QQQ", fam("QQQ", ps=ps))


def canonical_boundary(mult):
    """Largest binary64 p whose canonical product fl(mult·p) (exact product rounded once) is <= float(1/20)."""
    p = 0.05 / mult
    while float(Fraction(p) * mult) > 0.05:
        p = math.nextafter(p, 0.0)
    while float(Fraction(math.nextafter(p, 1.0)) * mult) <= 0.05:
        p = math.nextafter(p, 1.0)
    return p


def test_holm_exact_threshold_and_adjacent_floats():
    p0 = canonical_boundary(12)
    assert check_against_ref("SPY", fam(ps=[p0] + [1.0] * 11))[0].reject
    assert not check_against_ref("SPY", fam(ps=[math.nextafter(p0, 1.0)] + [1.0] * 11))[0].reject
    p1 = canonical_boundary(11)                                           # second step: tiny first p, 11·p_(2)
    rows = check_against_ref("SPY", fam(ps=[1e-9, p1] + [1.0] * 10))
    assert rows[0].reject and rows[1].reject
    rows = check_against_ref("SPY", fam(ps=[1e-9, math.nextafter(p1, 1.0)] + [1.0] * 10))
    assert rows[0].reject and not rows[1].reject


def test_holm_tie_order_never_changes_values_or_decisions():
    ps = [0.003, 0.003, 0.02, 0.003, 0.5, 0.5, 0.0041, 0.0041, 0.9, 0.0, 0.0, 0.3]
    rows = check_against_ref("SPY", fam(ps=ps))
    by_p = {}
    for r in rows:
        by_p.setdefault(r.p_raw, set()).add((r.p_holm, r.reject))
    assert all(len(v) == 1 for v in by_p.values())


def test_holm_wrong_multiplier_mutation_is_detected():
    ps = [0.0045] + [0.9] * 11
    rows = HOLM.holm("SPY", fam(ps=ps))
    mutated = min(1.0, 11 * 0.0045)                                        # (12 - j) instead of (13 - j)
    assert mutated <= 0.05 and not rows[0].reject and rows[0].p_holm == float(12 * Fraction(0.0045))


def test_holm_one_changed_raw_p_moves_exactly_the_right_outputs():
    base = [0.001, 0.2, 0.03, 0.6, 0.004, 0.9, 0.05, 0.01, 0.7, 0.002, 0.3, 0.08]
    a = check_against_ref("SPY", fam(ps=base))
    changed = list(base)
    changed[3] = 0.0005
    b = check_against_ref("SPY", fam(ps=changed))
    assert a != b and b[3].rank == 1


@pytest.mark.parametrize("case,code", [
    ("missing", "incomplete_family"), ("duplicate", "duplicate_test"), ("mixed_symbols", "mixed_symbols"),
    ("design_b", "non_confirmatory_design"), ("design_a_prime", "non_confirmatory_design"),
    ("candidate_c", "non_selectable_candidate"), ("n_23", "insufficient_evaluation_steps"),
    ("p_nan", "invalid_p_value"), ("p_above_1", "invalid_p_value"), ("p_negative", "invalid_p_value"),
    ("mixed_candidates", "mixed_candidates"), ("bad_id", "invalid_test_id"), ("wrong_age", "invalid_test_id"),
    ("qqq_incomplete", "incomplete_family"), ("unknown_symbol", "invalid_family"),
])
def test_family_validation_stops(case, code):
    m = fam()
    symbol = "SPY"
    if case == "missing":
        m = m[:11]
    elif case == "duplicate":
        m = m[:11] + [m[0]]
    elif case == "mixed_symbols":
        m = m[:11] + [fam("QQQ")[11]]
    elif case == "design_b":
        m[2] = replace(m[2], design="B")
    elif case == "design_a_prime":
        m[2] = replace(m[2], design="A_prime")
    elif case == "candidate_c":
        m = fam(candidate="C")
    elif case == "n_23":
        m[4] = replace(m[4], n=23)
    elif case == "p_nan":
        m[0] = replace(m[0], p_raw=float("nan"))
    elif case == "p_above_1":
        m[0] = replace(m[0], p_raw=1.5)
    elif case == "p_negative":
        m[0] = replace(m[0], p_raw=-0.1)
    elif case == "mixed_candidates":
        m[6] = replace(m[6], candidate="B")
    elif case == "bad_id":
        m[0] = replace(m[0], test_id="H1-SPY-CPI-a1")
    elif case == "wrong_age":
        m[0] = replace(m[0], age=5)
    elif case == "qqq_incomplete":
        symbol, m = "QQQ", fam("QQQ")[:11]                                 # S2-U2: refused, never re-weighted
    elif case == "unknown_symbol":
        symbol = "DIA"
    with pytest.raises(InferenceStop) as e:
        HOLM.holm(symbol, m)
    assert e.value.code == code


def test_complete_qqq_family_is_separate_and_valid():
    rows = HOLM.holm("QQQ", fam("QQQ", ps=[0.001] * 12, candidate="B"))
    assert all(r.test_id.startswith("H1-QQQ-") for r in rows) and len(rows) == 12
    with pytest.raises(InferenceStop):
        HOLM.holm("SPY", fam("QQQ"))


def test_members_from_candidate_results_and_n_threshold():
    a = HAC.candidate_a(series(31, 24))
    mb = FAM.member("SPY", "NFP", 30, "C", a)
    assert (mb.test_id, mb.n, mb.candidate, mb.p_raw) == ("H1-SPY-NFP-a30", 24, "A", a.p_raw)
    small = HAC.candidate_a(series(32, 12))                                # fine for the pure function ...
    members = fam()
    members[11] = FAM.member("SPY", "NFP", 30, "C", small)
    with pytest.raises(InferenceStop) as e:                                # ... but never in a confirmatory family
        HOLM.holm("SPY", members)
    assert e.value.code == "insufficient_evaluation_steps"


# =====================================================================================================================
# H. records, determinism, isolation, provenance
# =====================================================================================================================
def test_canonical_records_are_deterministic_and_reject_nan():
    r = BS.candidate_b(_plateau_series(), ("synthetic", "B", "plateau"), starts=_plateau_starts(60, 60))
    rec = RES.as_record(r)
    assert rec["interval_lo"] == "-inf" and rec["interval_hi"] == "inf" and rec["candidate"] == "B"
    assert RES.canonical_bytes(rec) == RES.canonical_bytes(RES.as_record(r)) and RES.canonical_bytes(rec).endswith(b"\n")
    with pytest.raises(InferenceStop):
        RES.canonical_bytes({"x": float("nan")})
    with pytest.raises(InferenceStop):
        RES.CandidateResult("A", True, 30, 0.0, None, 1.5, 0.0, 0.0, None, False)
    with pytest.raises(InferenceStop):
        RES.CandidateResult("A", True, 30, 0.0, float("nan"), 0.5, 0.0, 0.0, None, False)


def test_package_imports_no_s1_data_reader_or_runner():
    forbidden = ("m4v2_predictive", "m4v2_inventory", "m4v2_ae2", "m4v2_acquisition", "predictive_value",
                 "information_decay", "pandas", "pyarrow", "scipy", "requests")
    for f in sorted((REPO / "src/research/m4v2_inference").glob("*.py")):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        names = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)] + \
                [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
        assert not any(x in name for name in names for x in forbidden), f.name
    files = behavior_files(REPO)
    assert files == sorted(["src/__init__.py", "src/research/__init__.py"] +
                           [f"src/research/m4v2_inference/{p.name}" for p in (REPO / "src/research/m4v2_inference").glob("*.py")])


def test_provenance_record_and_test_aggregate():
    rec = provenance_record(REPO)
    assert rec["behavior_code"]["file_count"] == len(behavior_files(REPO))
    assert [f["path"] for f in rec["test_files"]["files"]] == sorted(TEST_FILES)
    assert rec["runtime_versions"]["dist:numpy"] == "2.0.2" and rec["runtime_versions"]["python"].startswith("3.12")


# =====================================================================================================================
# I. exact-boundary branches
# =====================================================================================================================
def test_degenerate_resample_with_mean_exactly_equal_to_the_original_is_plus_infinity():
    """P1 §10.B: T*_b = +∞ if d̄*_b - d̄ >= 0. Values 1.0, 0.5, 1.5 make d̄ = 1.0 exactly; a resample of the
    constant 1.0 run has d̄* - d̄ = 0 exactly and Ω̂* = 0, so T*_b must be +∞ (and counts as an exceedance)."""
    d = [1.0] * 28
    d[24], d[25], d[26], d[27] = 0.5, 1.5, 0.5, 1.5
    starts = np.zeros((1999, 7), dtype=np.int64)
    starts[:, 0] = np.arange(1999) % 25                                    # some variety in the first block
    starts[:100] = 0                                                       # 100 resamples of the constant 1.0 run
    r = BS.candidate_b(d, ("synthetic", "B", "tie"), starts=starts)
    assert r.d_bar == 1.0 and not r.degenerate
    t = BS.studentized_resamples(np.asarray(d), r.d_bar, starts, 3, F.PROTOCOL_SPEC)
    assert np.all(t[:100] == np.inf)
    count, _, _, _ = O.bootstrap_ref(d, starts)
    assert r.details["exceedances"] == count >= 100


def test_final_holm_step_equal_to_alpha_is_rejected():
    """Inclusive rule (correction 01, defect 1): the last step has multiplier 1, p̃ = p_(12) = 0.05, the canonical
    binary64 of 1/20, so it is rejected. (The pre-correction code compared Fraction(0.05) = 0.0500000000000000027...
    with the rational 1/20 and returned p_holm = 0.05 with reject = False.)"""
    rows = check_against_ref("SPY", fam(ps=[0.0] * 11 + [0.05]))
    last = rows[-1]
    assert last.rank == 12 and last.p_holm == 0.05 and last.reject
    assert all(r.reject for r in rows[:-1])


def test_candidate_c_counts_subset_means_exactly_equal_to_zero():
    d = [1.0, 1.0, 1.0, -1.0, -1.0, -1.0] * 4                               # n = 24, ℓ = 3: block sums ±3
    r = SF.candidate_c(d)
    p, interval, m = O.candidate_c_ref(d)
    assert r.p_raw == float(p) and (r.interval_lo, r.interval_hi) == interval
    from math import comb                                                  # μ_A <= 0 iff #negative >= #positive blocks
    assert p == Fraction(1 + sum(comb(4, i) * comb(4, j) for i in range(5) for j in range(5) if i + j > 0 and i <= j), 256)


# =====================================================================================================================
# J. correction 01 regressions (four independently reproduced defects)
# =====================================================================================================================
# --- J1. Holm inclusive equality and the canonical binary64 representation -------------------------------------------
def b_member(test_id_index, result, symbol="SPY"):
    f, a = [(f, a) for f in F.FAMILIES for a in F.DECISION_AGES][test_id_index]
    return FAM.member(symbol, f, a, "C", result)


def test_holm_final_two_steps_at_one_fortieth_are_rejected():
    rows = check_against_ref("SPY", fam(ps=[0.0] * 10 + [0.025, 0.025]))
    assert [(r.rank, r.p_holm, r.reject) for r in rows[-2:]] == [(11, 0.05, True), (12, 0.05, True)]
    assert Fraction(0.025) * 2 > Fraction(1, 20)                          # the exact product of the binary64 inputs ...
    assert 2 * 0.025 == 0.05                                              # ... is canonically 0.05: inclusive


def test_holm_first_step_at_float_alpha_over_twelve():
    p = 0.05 / 12                                                         # 12·p is <= 1/20 exactly and canonically 0.05
    assert Fraction(p) * 12 <= Fraction(1, 20) and float(Fraction(p) * 12) == 0.05
    rows = check_against_ref("SPY", fam(ps=[p] + [1.0] * 11))
    assert rows[0].rank == 1 and rows[0].p_holm == 0.05 and rows[0].reject
    nxt = math.nextafter(p, 1.0)
    rows = check_against_ref("SPY", fam(ps=[nxt] + [1.0] * 11))
    assert rows[0].p_holm > 0.05 and not rows[0].reject


def test_candidate_b_probability_exactly_100_of_2000_is_rejected_at_the_last_step():
    """A real candidate-B result with exactly 99 exceedances (99 degenerate +∞ resamples, 1,900 -∞): p = 100/2000."""
    d = _plateau_series()
    r = BS.candidate_b(d, ("synthetic", "B", "p100"), starts=_plateau_starts(99, 1900))
    assert r.details["exceedances"] == 99 and r.p_raw == float(Fraction(100, 2000)) == 0.05
    strong = BS.candidate_b([1e-6 + 1e-9 * ((-1) ** i) for i in range(40)], ("synthetic", "B", "strong"))
    assert strong.p_raw == 1 / 2000
    members = [b_member(i, strong) for i in range(11)] + [b_member(11, r)]
    rows = check_against_ref("SPY", members)
    assert rows[-1].rank == 12 and rows[-1].p_holm == 0.05 and rows[-1].reject
    exact = O.holm_count_ref([(m.test_id, 1 if m.p_raw == 1 / 2000 else 100) for m in members],
                             F.canonical_test_ids("SPY"))
    assert all(rw.reject == exact[rw.test_id][2] for rw in rows)


def test_binary64_holm_decisions_equal_the_exact_bootstrap_count_rule():
    """Every count k = 1..2000 and multiplier 1..12: fl(mult·float(k/2000)) <= 0.05 iff mult·k <= 100 exactly;
    random count families: identical decisions to the exact rule, values within one binary64 ulp."""
    for k in range(1, 2001):
        p = float(Fraction(k, 2000))
        for mult in range(1, 13):
            assert (min(1.0, mult * p) <= 0.05) == (mult * k <= 100), (k, mult)
    rng = random.Random(11)
    ids = F.canonical_test_ids("SPY")
    for _ in range(300):
        counts = [rng.choice([1, 2, 4, 5, 8, 9, 10, 11, 20, 25, 50, 51, 99, 100, 101, rng.randint(1, 2000)])
                  for _ in range(12)]
        rows = HOLM.holm("SPY", fam(ps=[float(Fraction(k, 2000)) for k in counts], candidate="B"))
        exact = O.holm_count_ref(list(zip(ids, counts)), ids)
        for rw in rows:
            k, val, rej = exact[rw.test_id]
            assert rw.rank == k and rw.reject == rej
            assert abs(rw.p_holm - float(val)) <= math.ulp(float(val))


@pytest.mark.parametrize("step", range(1, 13))
def test_holm_adjacent_binary64_values_at_every_step(step):
    """Target at rank `step` (multiplier 13 - step), preceded by zeros and followed by ones: the canonical boundary
    float is rejected with p̃ <= 0.05, the next float up is not, and the next float down is."""
    mult = 13 - step
    pb = canonical_boundary(mult)
    for p, expect in ((pb, True), (math.nextafter(pb, 0.0), True), (math.nextafter(pb, 1.0), False)):
        rows = check_against_ref("SPY", fam(ps=[0.0] * (step - 1) + [p] + [1.0] * (12 - step)))
        tgt = rows[step - 1]
        assert tgt.rank == step and tgt.reject is expect and (tgt.p_holm <= 0.05) is expect
    if mult in (1, 2, 4, 5, 10):                                          # exact divisors of 1/20: p̃ is exactly 0.05
        rows = check_against_ref("SPY", fam(ps=[0.0] * (step - 1) + [0.05 / mult] + [1.0] * (12 - step)))
        assert rows[step - 1].p_holm == 0.05 and rows[step - 1].reject


def test_old_and_new_decisions_differ_only_when_the_reported_value_is_exactly_alpha():
    """The pre-correction rule (exact rational p̃ <= 1/20) and the canonical rule (binary64 p̃ <= 0.05) disagree only
    for p̃ in (1/20, float(0.05)], i.e. exactly when the reported p̃ is 0.05."""
    rng = random.Random(12)
    ids = F.canonical_test_ids("SPY")
    differ = 0
    for _ in range(400):
        ps = [rng.choice([0.0, 1.0, rng.random() * 0.01, 0.05 / rng.randint(1, 12), 0.025, 0.05,
                          math.nextafter(0.05 / rng.randint(1, 12), rng.choice([0.0, 1.0]))]) for _ in range(12)]
        rows = check_against_ref("SPY", fam(ps=ps))
        ref = O.holm_ref(list(zip(ids, ps)), ids)
        for rw in rows:
            old = ref[rw.test_id][1] <= Fraction(1, 20)
            if old != rw.reject:
                differ += 1
                assert rw.reject and rw.p_holm == 0.05
    assert differ > 0


def test_holm_ties_and_running_maximum_propagation():
    tied = check_against_ref("SPY", fam(ps=[0.005] * 3 + [1.0] * 9))     # 12·0.005 = 0.06 for all three ties
    assert {(r.p_holm, r.reject) for r in tied[:3]} == {(float(Fraction(0.005) * 12), False)}
    tied = check_against_ref("SPY", fam(ps=[0.05 / 12] * 3 + [1.0] * 9))  # tied at the boundary: all rejected
    assert all(r.p_holm == 0.05 and r.reject for r in tied[:3])
    carry = check_against_ref("SPY", fam(ps=[0.004, 0.0046, 0.0049, 0.005] + [1.0] * 8))
    assert carry[0].reject and carry[0].p_holm == float(Fraction(0.004) * 12)
    assert not carry[1].reject and carry[1].p_holm == float(Fraction(0.0046) * 11) > 0.05
    assert 10 * 0.0049 <= 0.05 and carry[2].p_holm == carry[1].p_holm and not carry[2].reject   # max carries forward
    assert not carry[3].reject
    eq = check_against_ref("SPY", fam(ps=[0.05 / 12, 0.0042] + [1.0] * 10))    # 11·0.0042 < 0.05 but max is 0.05
    assert eq[1].p_holm == 0.05 and eq[1].reject
    assert all(r.p_holm == 0.0 and r.reject for r in check_against_ref("SPY", fam(ps=[0.0] * 12)))
    assert all(r.p_holm == 1.0 and not r.reject for r in check_against_ref("SPY", fam(ps=[1.0] * 12)))


# --- J2. Student-t near zero ----------------------------------------------------------------------------------------
TINY_TS = (5e-324, 1e-323, 2.5e-320, 1e-310, 2.2250738585072014e-308, 1e-300, 1e-200, 1e-170, 1e-160, 1.4e-154,
           1.5e-154, 2e-154, 1e-150, 1e-100, 1e-50, 1e-30, 1e-20, 1e-18, 1e-17, 2e-17, 3e-17, 5e-17, 7e-17, 1e-16,
           3e-16, 1e-15, 1e-14, 1e-13)


@pytest.mark.parametrize("nu", (1, 2, 3, 5, 10, 22, 23, 27, 42, 99, 120))
def test_t_survival_near_zero_against_exact_input_reference(nu):
    """Exact-input high-precision closed form (not the incomplete beta): where the true deviation from ½ is below
    half the binary64 spacing (2^-55) the result is exactly ½ (correctly rounded); elsewhere within one ulp and
    within the 1e-12 S2-E4 acceptance."""
    for t in TINY_TS:
        for tt in (t, -t):
            got = TD.t_sf(tt, nu)
            ref = O.t_sf_ref_exact(tt, nu)
            dev = abs(ref - Decimal("0.5"))
            if dev < Decimal(2) ** -55:
                assert got == 0.5 == float(ref), (nu, tt)
            else:
                assert abs(Decimal(got) - ref) <= Decimal(math.ulp(got)), (nu, tt, got, ref)
                assert abs(Decimal(got) - ref) / ref <= Decimal("1e-12")
            assert TD.t_sf(tt, nu) + TD.t_sf(-tt, nu) == 1.0
    measurable = [t for t in TINY_TS if TD.t_sf(t, nu) < 0.5]
    assert measurable and min(measurable) <= 1e-16                        # nearby values do differ from ½


def test_t_survival_near_zero_monotone_across_the_underflow_branch():
    for nu in (1, 7, 120):
        boundary = 1.4916681462400413e-154 * math.sqrt(nu)                  # r² = t²/ν reaches the smallest normal
        grid = sorted({math.nextafter(boundary, 0.0), boundary, math.nextafter(boundary, 1.0)} |
                      {10.0 ** e for e in range(-323, -12)} | {5e-324, 1e-16, 5e-17, 1e-12, 1e-9, 1e-6})
        full = [-t for t in reversed(grid)] + [0.0] + grid
        vals = [TD.t_sf(t, nu) for t in full]
        assert all(a >= b for a, b in zip(vals, vals[1:]))
        assert TD.t_sf(boundary, nu) == TD.t_sf(math.nextafter(boundary, 0.0), nu) == 0.5


@pytest.mark.parametrize("sign", (1.0, -1.0))
def test_candidate_a_tiny_nonzero_statistic_is_central(sign):
    d = [sign * 1.0, -sign * 1.0, sign * 1e-200] + [0.0] * 21               # the reproduced counterexample
    r = _check_a_against_oracle(d)
    assert r.statistic != 0.0 and math.copysign(1.0, r.statistic) == sign and abs(r.statistic) < 1e-199
    assert r.p_raw == 0.5 and not r.degenerate
    assert TD.t_sf(r.statistic, 23) == 0.5


def test_t_quantile_near_one_half_and_stops_unchanged():
    for nu in (1, 23, 120):
        t = TD.t_upper_quantile(math.nextafter(0.5, 0.0), nu)
        assert 0.0 < t < 1e-15 and TD.t_sf(t, nu) < 0.5 and TD.t_sf(math.nextafter(t, 0.0), nu) == 0.5
    with pytest.raises(InferenceStop) as e:
        TD.t_sf(float("nan"), 5)
    assert e.value.code == "non_finite_value"
    with pytest.raises(InferenceStop) as e:
        TD.t_sf(1e-200, 0)
    assert e.value.code == "invalid_degrees_of_freedom"
    assert TD.t_sf(math.inf, 3) == 0.0 and TD.t_sf(-math.inf, 3) == 1.0


# --- J3. bootstrap endpoints: extended-real quantiles versus arithmetic overflow -------------------------------------
OVERFLOW_SMALL = [1e-14, 2e-14, 3e-14] * 4


def _overflow_case(X):
    d = OVERFLOW_SMALL + [X] * 12
    return d, np.zeros((1999, 8), dtype=np.int64)


def test_reproduced_bootstrap_overflow_counterexample_stops():
    """All 1,999 resamples repeat d[0:3]: every T*_b is the same finite value; the exact endpoint d̄ - q·s is about
    1.73e314, beyond binary64, so the result is a STOP (pre-correction: p = 0.0005 with three +∞ endpoints)."""
    d, starts = _overflow_case(1e150)
    count, tstars, _, s_ref = O.bootstrap_ref(d, starts)
    assert all(math.isfinite(t) for t in tstars) and len(set(tstars)) == 1
    with localcontext() as ctx:
        ctx.prec = 50
        mean = sum((Fraction(v) for v in d), Fraction(0)) / 24
        exact = Decimal(mean.numerator) / Decimal(mean.denominator) - Decimal(tstars[0]) * Decimal(s_ref)
    assert exact > Decimal(float.fromhex("0x1.fffffffffffffp+1023")) * Decimal("1.01")
    with pytest.raises(InferenceStop) as e:
        BS.candidate_b(d, ("synthetic", "B", "overflow"), starts=starts)
    assert e.value.code == "non_finite_value"


def test_bootstrap_endpoints_just_inside_binary64_are_finite_and_just_outside_stop():
    d, starts = _overflow_case(1e147)                                     # endpoints about 1.73e308 < 1.797e308
    r = BS.candidate_b(d, ("synthetic", "B", "edge"), starts=starts)
    _, tstars, _, s_ref = O.bootstrap_ref(d, starts)
    with localcontext() as ctx:
        ctx.prec = 50
        mean = sum((Fraction(v) for v in d), Fraction(0)) / 24
        exact = float(Decimal(mean.numerator) / Decimal(mean.denominator) - Decimal(tstars[0]) * Decimal(s_ref))
    for v in (r.interval_lo, r.interval_hi, r.lower_bound):
        assert math.isfinite(v) and v > 1.7e308 and rel_close(v, exact, 1e-9)
    assert r.interval_lo == float(O.endpoint_ref(r.d_bar, r.details["q_0.975"], r.details["s"]))
    with pytest.raises(InferenceStop) as e:                               # endpoints about 1.80e308 > 1.797e308
        BS.candidate_b(*_overflow_case(1.02e147)[:1], ("synthetic", "B", "edge"), starts=_overflow_case(1.02e147)[1])
    assert e.value.code == "non_finite_value"


@pytest.mark.parametrize("d_bar,q,s", [
    (7e306, 1.85e154, 1e154),                     # q·s overflows, d̄ - q·s = -1.78e308 is representable
    (-7e306, -1.85e154, 1e154),
    (5e-324, 1.7e154, 1.0000000000000002e154),    # subnormal d̄ with an overflowing product
    (1e300, -1e154, 1.79e154),                    # product overflows and the endpoint overflows: STOP
    (1.7e308, -1e8, 1e300),                       # finite product, overflowing difference: STOP
    (3.0, 2.5, 1.5e-3),                           # ordinary
    (-2e306, 3e153, 5e154),                       # product overflow, endpoint overflows: STOP
])
def test_endpoint_against_unbounded_exponent_reference(d_bar, q, s):
    ref = O.endpoint_ref(d_bar, q, s)
    if ref is None:
        with pytest.raises(InferenceStop) as e:
            BS._endpoint(d_bar, q, s)
        assert e.value.code == "non_finite_value"
    else:
        assert BS._endpoint(d_bar, q, s) == float(ref)


def test_endpoint_extended_real_quantiles_are_preserved():
    assert BS._endpoint(1e300, math.inf, 1e154) == -math.inf and BS._endpoint(-1e300, -math.inf, 1e-300) == math.inf
    assert BS._endpoint(0.0, math.inf, 5e-324) == -math.inf


def test_bootstrap_large_scale_finite_quantiles_scale_exactly_and_flip_sign():
    """c = 2^400: every quantity scales exactly (no overflow), so T*, p and the quantiles are unchanged and the
    endpoints are exactly c times the unscaled ones; negation maps [lo, hi] to [-hi, -lo]."""
    c = 2.0 ** 400
    d = series(41, 28, mean=3e-8)
    parts = ("synthetic", "B", "scale")
    base, big = BS.candidate_b(d, parts), BS.candidate_b([c * v for v in d], parts)
    neg = BS.candidate_b([-c * v for v in d], parts)
    assert big.p_raw == base.p_raw and big.details["exceedances"] == base.details["exceedances"]
    for key in ("q_0.025", "q_0.95", "q_0.975"):
        assert big.details[key] == base.details[key] and math.isfinite(big.details[key])
    assert big.details["q_0.025"] < 0 < big.details["q_0.975"]
    assert (big.interval_lo, big.interval_hi, big.lower_bound) == \
        (c * base.interval_lo, c * base.interval_hi, c * base.lower_bound)
    assert big.interval_hi > 1e110 and neg.details["q_0.025"] == -big.details["q_0.975"]
    assert (neg.interval_lo, neg.interval_hi) == (-big.interval_hi, -big.interval_lo)


@pytest.mark.parametrize("n_pos,n_neg,n_inf", [(60, 60, 2), (120, 0, 2), (0, 60, 1), (10, 10, 0)])
def test_bootstrap_infinite_and_finite_quantile_mix_at_large_scale(n_pos, n_neg, n_inf):
    """Binary plateau values (2, -1, one 2.5) so the plateau resamples have Ω̂* = 0 exactly at every power-of-two
    scale (the absolute 1e-30 tolerance is not scale-free otherwise): infinite endpoints stay the same signed infinity,
    finite ones scale exactly."""
    c = 2.0 ** 400
    d = [2.0] * 14 + [-1.0] * 14
    d[12] = 2.5
    starts = _plateau_starts(n_pos, n_neg)
    base = BS.candidate_b(d, ("synthetic", "B", "plateau"), starts=starts)
    big = BS.candidate_b([c * v for v in d], ("synthetic", "B", "plateau"), starts=starts)
    pairs = ((base.interval_lo, big.interval_lo), (base.interval_hi, big.interval_hi), (base.lower_bound, big.lower_bound))
    for a, b in pairs:
        assert (math.isinf(a) and b == a) or (math.isfinite(b) and b == c * a)
    assert sum(math.isinf(a) for a, _ in pairs) == n_inf
    assert all(math.isfinite(b) and abs(b) > 1e110 for a, b in pairs if math.isfinite(a))


def test_bootstrap_degenerate_original_sample_at_large_scale():
    r = BS.candidate_b([2.0 ** 1000] * 28, ("synthetic", "B", "deg-large"))        # exact mean: Ω̂ = 0
    assert r.degenerate and r.p_raw == 1.0 and r.interval_lo == r.interval_hi == r.d_bar == 2.0 ** 1000
    assert r.lower_bound is None and r.statistic is None


# --- J4. configuration domains ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("field,value", [
    ("degenerate_tol", math.inf), ("degenerate_tol", math.nan), ("degenerate_tol", -1e-30), ("degenerate_tol", -math.inf),
    ("degenerate_tol", 0), ("degenerate_tol", "1e-30"), ("degenerate_tol", Fraction(1, 10 ** 30)),
    ("n_bootstrap", 0), ("n_bootstrap", -1999), ("n_bootstrap", 1000), ("n_bootstrap", 1999.0), ("n_bootstrap", True),
    ("alpha", Fraction(0)), ("alpha", Fraction(1)), ("alpha", Fraction(-1, 20)), ("alpha", 0.05),
    ("two_sided_lo", Fraction(1, 20)), ("two_sided_hi", Fraction(1)), ("two_sided_hi", 0.975),
    ("one_sided", Fraction(1, 2)), ("one_sided", Fraction(1, 20)), ("one_sided", Fraction(19, 21)),
    ("bandwidth_scale", 0), ("bandwidth_scale", 4.0), ("bandwidth_base", True), ("bandwidth_exponent", 2 / 9),
    ("bandwidth_exponent", Fraction(1, 3)), ("c_max_blocks", 0), ("c_max_blocks", 16.0),
    ("min_n_confirmatory", 1), ("min_n_confirmatory", "24"), ("seed_prefix", ""), ("seed_prefix", b"m4|"),
])
def test_invalid_specifications_stop_at_construction(field, value):
    with pytest.raises(InferenceStop) as e:
        replace(F.PROTOCOL_SPEC, **{field: value})
    assert e.value.code == "invalid_inference_spec"


def test_reproduced_infinite_tolerance_counterexample_stops():
    with pytest.raises(InferenceStop) as e:
        HAC.candidate_a(list(range(24)), replace(F.PROTOCOL_SPEC, degenerate_tol=float("inf")))
    assert e.value.code == "invalid_inference_spec"


def test_protocol_spec_is_valid_and_unchanged():
    s = F.checked_spec(F.PROTOCOL_SPEC)
    assert s is F.PROTOCOL_SPEC and s == F.InferenceSpec()
    assert (s.n_bootstrap, s.degenerate_tol, s.alpha, s.two_sided_lo, s.two_sided_hi, s.one_sided, s.bandwidth_scale,
            s.bandwidth_base, s.bandwidth_exponent, s.c_max_blocks, s.min_n_confirmatory, s.seed_prefix) == \
        (1999, 1e-30, Fraction(1, 20), Fraction(1, 40), Fraction(39, 40), Fraction(19, 20), 4, 100, Fraction(2, 9),
         16, 24, "m4_predictive_value|v1|")
    assert replace(s, n_bootstrap=39).quantile_index(Fraction(39, 40)) == 39   # another integral design is admissible


def test_zero_tolerance_is_admissible():
    z = replace(F.PROTOCOL_SPEC, degenerate_tol=0.0)
    d = series(42, 28)
    assert HAC.candidate_a(d, z) == HAC.candidate_a(d)
    assert BS.candidate_b(d, ("synthetic", "B", "z"), z) == BS.candidate_b(d, ("synthetic", "B", "z"))
    assert SF.candidate_c(d, z) == SF.candidate_c(d)
    assert HAC.candidate_a([1.0] * 30, z).degenerate                      # Ω̂ = 0 exactly is degenerate (Ω̂ <= 0)
    with pytest.raises(InferenceStop) as e:                               # Ω̂ = 3.5e-323 > 0, but Ω̂/n underflows to 0
        HAC.candidate_a([1e-161 * (-1) ** i for i in range(24)], z)
    assert e.value.code == "non_finite_value"


def _malformed(**fields):
    """A spec altered after construction (bypassing __post_init__), as a deliberately malformed input."""
    spec = F.InferenceSpec()
    for k, v in fields.items():
        object.__setattr__(spec, k, v)
    return spec


MALFORMED = [dict(degenerate_tol=math.inf), dict(degenerate_tol=math.nan), dict(degenerate_tol=-1.0),
             dict(n_bootstrap=1000), dict(n_bootstrap=0), dict(alpha=0.05), dict(one_sided=Fraction(1, 2)),
             dict(c_max_blocks=16.5), dict(seed_prefix=None), dict(min_n_confirmatory=1)]


@pytest.mark.parametrize("fields", MALFORMED)
def test_malformed_spec_is_refused_by_every_entry_point(fields, monkeypatch):
    spec = _malformed(**fields)
    monkeypatch.setattr(BS, "rng_for", lambda *a, **k: (_ for _ in ()).throw(AssertionError("RNG used")))
    d = series(43, 28)
    calls = [
        lambda: HAC.candidate_a(d, spec),
        lambda: BS.candidate_b(d, ("synthetic", "B", "bad"), spec),
        lambda: SF.candidate_c(d, spec),
        lambda: HAC.bandwidth(28, spec),
        lambda: BS.studentized_resamples(np.asarray(d), 0.0, np.zeros((5, 7), dtype=np.int64), 3, spec),
        lambda: SD.seed_key(("a",), spec),
        lambda: SD.derive_seed(("a",), spec),
        lambda: SD.rng_for(("a",), spec),
        lambda: FAM.validate_family("SPY", fam(), spec),
        lambda: HOLM.holm("SPY", fam(), spec),
    ]
    for call in calls:
        with pytest.raises(InferenceStop) as e:
            call()
        assert e.value.code == "invalid_inference_spec"


def test_non_spec_objects_are_refused():
    from types import SimpleNamespace
    fake = SimpleNamespace(**{k: getattr(F.PROTOCOL_SPEC, k) for k in F.InferenceSpec.__dataclass_fields__})
    for call in (lambda: HAC.candidate_a(series(44, 24), fake), lambda: SF.candidate_c(series(44, 24), fake),
                 lambda: BS.candidate_b(series(44, 24), ("s",), fake), lambda: HOLM.holm("SPY", fam(), fake)):
        with pytest.raises(InferenceStop) as e:
            call()
        assert e.value.code == "invalid_inference_spec"
