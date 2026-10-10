# M4 Methodology Protocol v1: Predictive Value of Macroeconomic Surprises (Initial Experiment)

| Field | Value |
|---|---|
| Status | **FROZEN methodology design** (`m4-methodology-protocol-v1`; revision 5 plus the final N4 correction, independently reviewed). The freeze fixes the methodology **design** only. It does **not** establish empirical validity. Nothing is implemented, generated, trained, calibrated or run. No real-data cohort count, feasibility result or predictive result exists. E* does not yet exist. |
| Governing design | `m4-problem-definition-v1` → `e4974bec8ab798dd4d79c11ebf100c2df86a8766` (`docs/research/m4_research_problem_definition.md`). Cited below as **PD §x**. |
| Prior evidence | `m3-integrated-research-v1` → `c1c42b623a51425d36c187b149a0360124082bbd`. Dependence with cumulative responses only; no M3 inference is evidence for or against any M4 hypothesis (PD §B). |
| Does not modify | Any frozen M2, M3 or M4 artifact |

**Status labels.**

| Label | Meaning |
|---|---|
| **FROZEN BY M4 PROBLEM DEFINITION** | Fixed by `m4-problem-definition-v1`. Restated here, not changed. |
| **PROPOSED** | An operational value introduced in this protocol. **Not finalized by this freeze.** Every PROPOSED numerical parameter must be finalized in a separate, committed and tagged **calibration configuration** before any calibration execution (deadlines in §22). It cannot be changed in response to real-data outcomes. |

No PROPOSED value was chosen using real-data predictive outcomes, and none
may be.

**Final correction before freeze** (fifth independent review):

- The §12.7(D) N4 variance-floor argument now uses rigorous,
  downward-rounded bounds, and the outward surprise support bound for the
  §6.3 guard comparison.
- The deterministic floor is restricted to the near-discrete **CPI and
  Core CPI** columns. **N4 NFP** (continuous truncated `t₃`) is covered by
  the §12.7(C) conditional-density and small-ball argument only, with no
  deterministic floor.

**Revision 5 changes** (fourth independent review; targeted closure):

- The ground-truth misclassification analysis now distinguishes both
  directions of error. The claim that label errors are only conservative
  is withdrawn (§11.5, §11.6).
- The coverage quantifier is corrected: "for every θ, at least 1,870
  intervals contain θ" (§13.4).
- The integrability conditions are stated explicitly; outer and inner
  training sets are separated (§12.7(C)).
- The scope of the abort-probability claim is limited to small-SD guard
  events (§12.0(E)).
- Numerical bounds are given as labelled approximations plus
  outward-rounded bounds; revision 4's downward-rounded entries are
  corrected (§12.7(A), §12.7(B)).
- Validation-feasibility language is corrected: every check runs at every
  outer step (§5.2, §5.3); RE is made contract-preserving (§12.2).
- The bootstrap block-count table is corrected, and the unsupported
  minimum-eight-block claim removed (§10, §10.C, §17.2 O).

**Revision 4 changes** (third independent review; targeted closure):

- **Unconditional estimand restored.** Revision 3's `E[· | no abort]` is
  withdrawn. A probability space, the exact procedure and a
  well-definedness argument are given (§12.0); failures STOP and are never
  conditioned out.
- A constructive DGP correction (per-cluster regularizers) and an
  integrability proposition (§12.4, §12.7(C)).
- All support bounds recomputed in one derivation. Revision 3's surprise
  bound error is corrected, and exact-arithmetic bounds are separated from
  float64 safety checks (§12.7).
- A new zero-variance and standardization guard (§6.3), and the exact
  procedure separated from its implementation (§6.7).
- D1 and D2 are labelled **HYPOTHETICAL**, on abstract synthetic time.
  Revision 3's synthetic dates (to 2027-02) are withdrawn (§12.1, §13.1).
- An executable inventory specification and a deterministic
  inventory → E* mapping (§17).
- Ground-truth labels defined as approximate (§11.4–§11.6).
- An exact coverage sweep (§13.4).
- Inner-validation edge cases (§5.3).
- Stream identities and world counts (§21).
- Candidate-level versus global STOP semantics (§15).

**Revision 3 changes** (second independent review):

- A bounded, finite-moment synthetic DGP, with proofs (§12.7).
- Unsupported analytic conditional-independence claims removed; only one
  fully specified example is retained (§11.3).
- The Monte Carlo ground-truth estimator, its moment conditions and its
  uncertainty procedure, with K fixed in advance (§11.4–§11.6).
- Coherent near-boundary worlds with deterministic grids and an
  empty-grid rule (§12.6).
- The missingness estimand reconciled: fixed calendar primary,
  random-eligibility sensitivity separate (§12.2).
- Global cluster integrity built on a scheduled global calendar (§4.3).
- Candidate C marked **NOT READY FOR PRIMARY INFERENCE** (§10.C).
- A single extended-real bootstrap quantile algorithm (§10.D).
- The calibrated domain restricted to explicitly calibrated
  configurations; no interpolation (§13.1).
- The selection algorithm completed (§14).
- Coverage under truth uncertainty (§13.4).
- Stop/go and MDE wording revised (§15).

---

## 1. Research objective

**Estimand** (PD §F.1):

`ΔL_{f,s,𝒜,MSE,𝒫}(a) = E_𝒫[(Y − ŷ₀)²] − E_𝒫[(Y − ŷ₁)²]`

This is the algorithm-specific out-of-sample MSE improvement from adding S
to the fully specified ridge procedure 𝒜. Positive values mean F1 has lower
expected squared error. It is not model-free information value, and not
trading profit.

**Primary scientific null** of every H1 test: `H0: ΔL ≤ 0`.

| Element | Specification | Status |
|---|---|---|
| F0 / F1 | Ridge on `(Q, U, M(a))` / on `(Q, U, M(a), S)`, each plus an intercept | FROZEN BY M4 PROBLEM DEFINITION |
| Assets | SPY primary; QQQ separate secondary replication | FROZEN BY M4 PROBLEM DEFINITION |
| Families | `CPI_MOM`, `CORE_CPI_MOM`, `NFP` | FROZEN BY M4 PROBLEM DEFINITION |
| Ages; target | a ∈ {1, 5, 15, 30}; future five-minute simple return | FROZEN BY M4 PROBLEM DEFINITION |
| Losses | Raw-return MSE primary; MAE secondary on the same predictions | FROZEN BY M4 PROBLEM DEFINITION |
| Confirmatory family | H1: 12 SPY family × age tests, Holm α = 0.05 | FROZEN BY M4 PROBLEM DEFINITION |
| H2 / H3 | H2 planned, not tested (no H2 p-values, intervals or conclusions); H3 deferred | FROZEN BY M4 PROBLEM DEFINITION |

---

## 2. Feature contract

### 2.1 Indexing (FROZEN, PD §D.2, §D.5)

- `b(k)` is the canonical SIP 1-minute bar starting at `τ + k`, covering
  `[τ + k, τ + k + 1)`.
- `C[k]` is its close.
- `b(k)` is complete at `τ + k + 1`.

### 2.2 Equations (FROZEN)

All computed in float64, exactly as written.

| Feature | Equation | Closes required |
|---|---|---|
| `Q` | `C[−1]/C[−31] − 1` | `C[−31] … C[−1]` |
| `U` | `sample_std(r[−30] … r[−1]; ddof = 1)`, with `r[j] = C[j]/C[j−1] − 1` | `C[−31] … C[−1]` (31 closes) |
| `M(a)` | `C[a−1]/C[−1] − 1` | Every bar `b(−1) … b(a−1)` |

**Excluded:** volume, technical indicators, post-release volatility and
nonlinear feature engineering. F0 has 3 regressors and F1 has 4, each plus
an intercept.

### 2.3 Eligibility (FROZEN, PD §D.6–§D.7; derived consequence)

The precedence is:

`provisional → provider_gap / temporary_fetch_failure → exchange_closed → market_wide_halt / legitimate_no_trade_interval → missing bar`.

Under common support across the four ages, a release is in the (f, s)
cohort if and only if all of the following hold:

- S is usable and there is no M2 event exclusion;
- all 66 bars `b(−31) … b(34)` exist;
- no listed registered exception intersects `[τ − 31, τ + 35)`;
- the window ends by the research end date.

### 2.4 Numerical edge cases (PROPOSED)

| Condition | Handling |
|---|---|
| Required close non-finite or ≤ 0 | **Abort.** A data-integrity failure, never an exclusion. |
| `U = 0` | **A valid value.** It occurs if and only if the 30 one-minute simple returns are all identical: either identical closes (all returns zero) or a constant nonzero return. It has probability zero under every continuous synthetic DGP of §12. |
| A feature column with (near-)zero training variance | **Abort** (§6.3) |
| Any non-finite Q, U, M, S or Y | **Abort** |

---

## 3. Target contract (FROZEN, PD §D.6)

`Y(a) = C[a+4]/C[a−1] − 1`: the full window, with every bar
`b(a−1) … b(a+4)` valid. The target is never shortened or filled.

**Observability at `t = τ + a`.**

| Item | Observable at t? |
|---|---|
| Q and U (last bar `b(−1)`) | Yes |
| `M(a)` and the anchor `C[a−1]` (bar `b(a−1)`, complete at `τ + a`) | Yes |
| Target bars | No: they complete strictly after t |
| S | Only under the idealized **A-avail** assumption |

**Distinct timing concepts.**

- Bar completion.
- Data arrival or delivery: zero latency is an idealization (PD N13).
- Actual publication time: assumed within the scheduled minute, **A-pub**.
- Source acquisition time.
- Forecast vintage.
- First published actual.

A-pub and A-avail are preserved. Verified real-time availability is not
claimed.

---

## 4. Release-level data organization

### 4.1 Units (PROPOSED identifiers)

| Unit | Definition | Identifier |
|---|---|---|
| Economic-release cluster | All observations sharing one scheduled UTC release instant (PD §D.8) | `cluster_id` = UTC ISO-8601 `YYYY-MM-DDTHH:MM:SSZ` |
| Family group | `CPI` group = {`CPI_MOM`, `CORE_CPI_MOM`}; `NFP` group = {`NFP`} | `group` |
| Macro-family panel / symbol panel | Eligible observations of family f / of family f and symbol s | `family`, `symbol` |
| Decision-age observation | (cluster, family, symbol, age) | `obs_id = cluster_id|family|symbol|a` |

**ID check.** The UTC normalization of the frozen M2 `release_id` must
equal `cluster_id`. Both CPI families of a release must map to one
cluster. The implementation fails closed otherwise.

**Supported structure.** Every cluster belongs to exactly one family group.
A real calendar with a cluster shared across groups is **unsupported**
(§15).

### 4.2 Ordering (PROPOSED)

Sort by cluster instant, then family (`CPI_MOM`, `CORE_CPI_MOM`, `NFP`),
then symbol (`SPY`, `QQQ`), then age (1, 5, 15, 30). Ages, symbols and the
two CPI families are never counted as independent releases.

### 4.3 Global release-cluster integrity (PROPOSED enforcement of the frozen rule)

1. **Single global scheduled calendar.**
   - `𝒦` is the chronologically ordered set of **all scheduled** in-scope
     release instants of all families. It is fixed from the event
     schedule, **independently of bar availability, symbol or S
     usability**.
   - Each instant carries one `cluster_id` and one group.
2. **Global outer boundaries.**
   - The evaluation boundary `T_E` is 2023-01-01 00:00 America/New_York,
     in UTC.
   - The **outer steps** are the scheduled cluster instants `c ∈ 𝒦` with
     `instant(c) ≥ T_E` and NY date ≤ 2026-09-30.
   - At step c the outer training cutoff is `instant(c)`.
3. **Global inner-fold boundaries.** For each outer step c and group G:
   - `n_G(c)` = the number of **scheduled** group-G clusters before
     `instant(c)`;
   - the validation region is the last `⌊n_G(c)/2⌋` of those scheduled
     clusters, split into K = 4 contiguous blocks by **scheduled** count
     (sizes differ by at most 1; earlier blocks take the extra);
   - the boundaries are stored as instants.
4. **Freeze before panel construction.**
   - All outer and inner boundary instants are computed from `𝒦` alone,
     written to a boundary table and hashed. This happens **before** any
     panel-specific training set is built.
   - Panels only read the table.
   - Panel eligibility changes the **number of observations** inside each
     region, never the boundary instants.
5. **Consequence.** All observations of one release instant (CPI and Core
   CPI, all four ages, SPY and QQQ) receive the **same role**, whether
   training, inner-validation block k, evaluation, or future, at every
   outer step and fold.
6. **Assertions** (any failure aborts):
   - (a) each `cluster_id` maps to exactly one instant and one group;
   - (b) at every outer step and fold, the role of every `cluster_id` is
     identical in every panel that contains it;
   - (c) every training row's instant is strictly before the outer cutoff,
     and every inner-training row strictly precedes its validation block;
   - (d) the hash of the boundary table read by every panel equals the
     frozen hash;
   - (e) a panel produces a prediction at step c if and only if it has an
     eligible observation at c;
   - (f) the boundary table is computed from scheduled, placeable events in
     `𝒦` only, never from bar or family eligibility, and **SPY and QQQ read
     the same boundary table** (same hash).

---

## 5. Training protocol

### 5.1 Specification

| Item | Specification | Status |
|---|---|---|
| Window | Expanding, chronological | FROZEN BY M4 PROBLEM DEFINITION |
| Training history | Same-panel eligible observations with instant < outer cutoff | FROZEN BY M4 PROBLEM DEFINITION |
| Target completion | Training observation j is usable only if `τ_j + a + 5 min ≤` cutoff. Asserted. | FROZEN |
| Embargo | None beyond "strictly earlier instant plus completed target" | PROPOSED |
| Refit / retune | Refit at every outer step (FROZEN); λ retuned at every refit (PROPOSED) | — |
| `N_min` | 24 eligible training observations per panel at every outer step | PROPOSED |
| Inner folds | K = 4, global scheduled boundaries (§4.3). Fold k trains on everything before block k. | Structure FROZEN; details PROPOSED |
| Inner objective | Squared error pooled over all inner-validation observations | Objective FROZEN; pooling PROPOSED |
| Minimum first-fold training count | 12 eligible observations per panel | PROPOSED |
| Minimum validation-block count | 2 eligible observations in **each** of the 4 inner-validation blocks, per panel and outer step | PROPOSED |

### 5.2 Pre-fit training-size contract (PROPOSED)

Before any fit:

1. determine the whole pre-declared evaluation population from
   eligibility alone;
2. verify, for every panel and every outer step with a prediction, that
   there are at least `N_min` = 24 training observations, at least 12 in
   the first inner fold, and at least 2 in every inner-validation block;
3. abort if any check fails.

Early evaluation releases are never discarded.

**Interactions.**

- **Every check is performed at every outer step**, for every panel and
  every fold. No step is skipped because an earlier step passed.
- `n_train` and `|T_1|` are non-decreasing across steps: the outer
  history expands, and the first validation block starts at scheduled
  index `⌈n_G/2⌉`, which grows. **Validation-block counts `|V_k|` are not
  monotone.** A later block may contain fewer eligible observations than
  an earlier one, because of where ineligible clusters fall. The first
  evaluation step is therefore **not** necessarily binding.
- Counts are per family panel.
- Counts are identical across ages, by common support.
- A shared cluster counts once in each panel containing it.

**Stability.** Ridge with 4 slopes and an intercept on 12 inner-training
observations is numerically feasible but statistically unstable. λ
selection is noisy, which is why configuration D2 (§13.1) calibrates at
this limit.

### 5.3 Inner-validation edge cases (PROPOSED)

These rules apply to every panel, every outer step at which the panel
predicts, and every fold k ∈ {1, 2, 3, 4}.

| Item | Rule |
|---|---|
| Boundaries | The global block instants of §4.3, computed from `𝒦` before any panel set is built. They are identical for CPI m/m, Core CPI m/m, all ages, SPY and QQQ. |
| Training set `T_k` | The panel's eligible observations with instant before the start of block k (and before the outer cutoff) |
| Validation set `V_k` | The panel's eligible observations inside block k |
| Target completion | Every row of `T_k` must have `τ_j + a + 5 min ≤` the start instant of block k, and every row of the outer training set must have it ≤ the outer cutoff. Asserted; a failure means abort → STOP. |
| Scope of checks | All rows of this table are checked at **every** outer step, for every panel and fold. There is no monotonicity shortcut (§5.2). |
| Minimum training | `\|T_1\| ≥ 12`. Because the sets expand, `\|T_k\| ≥ 12` for every k. |
| Minimum validation | `\|V_k\| ≥ 2` for **every** k, so the pooled validation set has at least 8 observations |
| Contract failure | Checked before any fit (§5.2, §17). **Real data:** abort before fitting → NO GO. **Synthetic:** masks are drawn to satisfy the contract (§12.2); a configuration that cannot satisfy it is invalid → STOP. **A fold is never omitted, merged, shortened or re-bounded.** |
| Empty validation | Impossible under the contract. If it occurs (an implementation defect): abort → STOP. |
| Pooled objective | `MSE_val(λ) = Σ_k Σ_{v∈V_k} (y_v − ŷ_v(λ))² / Σ_k \|V_k\|`, for every grid λ. A non-finite value means abort → STOP. |
| Zero variance | Any column of any `T_k`, or of the outer training set, that triggers the §6.3 guard means abort → STOP. The column is never dropped and the fold never skipped. |
| Symmetry | F0 and F1 use identical `T_k`, `V_k`, grid, objective, tie rule and budget. F1's S column is standardized within each `T_k` like every other column. |
| Ties (exact procedure 𝒜) | The largest λ among the exact minimizers of `MSE_val` |
| Ties (implementation 𝒜̂) | The largest λ whose objective is ≤ `(1 + 1e-12) × min`. This can differ from 𝒜 only on near-tie events (§12.0(E)). |
| Optimized versus naive reference (§16) | Selected λ must agree, **except** when the reference's objective values for the two λs differ by at most `1e-9` relative (the near-tie band). Then the oracle test accepts either λ, and compares the predictions of both codes at the optimized implementation's λ, with a relative tolerance of `1e-10`. **Bit-identity is not required between mathematically equivalent but differently ordered floating-point algorithms.** It is required only between reruns of the same implementation (G5). |

---

## 6. Ridge and preprocessing

### 6.1 Model (structure FROZEN; convention PROPOSED)

`(β̂₀, β̂) = argmin (1/n) Σ (y_j − β₀ − x̃_jᵀβ)² + λ‖β‖²`

- `x̃` is standardized.
- The intercept is unpenalized.
- `β̂ = (G + λI)⁻¹ g`, with `G = X̃ᵀX̃/n` and `g = X̃ᵀ(y − ȳ)/n`.
- λ is dimensionless.

### 6.2 Standardization

- **Training-only (FROZEN; ddof = 0 PROPOSED).** Each column, S included,
  is scaled by its training mean and population SD. Inner folds use their
  own training portion.
- **Penalty.** S carries the same L2 penalty as the other columns.

### 6.3 Zero variance and standardization safety (PROPOSED)

- **Exact procedure 𝒜** (defines the estimand, §12.0). Standardization is
  defined if and only if a training column's population SD is > 0. For
  `λ ≥ λ_min`, ridge is then always defined, because `G + λI` is positive
  definite.
- **Float64 guard (implementation 𝒜̂).** Abort if a training column has
  `SD ≤ max(τ_abs, τ_rel·|mean|)`, with `τ_abs = 1e-12` and
  `τ_rel = 1e-4`.
  - The relative term bounds cancellation. With a two-pass computation,
    the relative rounding error of the variance is of order
    `n·u·(mean/SD)²`. When the guard does not fire, that is at most about
    `200 × 1.1e-16 × 1e8 ≈ 2.2e-6`.
  - The absolute term covers zero-mean columns.
  - An abort is a STOP. A column is never dropped.
- Revision 3's guard `1e-12 × max(1, |mean|)` is **withdrawn.** It did not
  bound cancellation for small-scale columns whose mean is large relative
  to their spread, such as U.

### 6.4 λ grid (PROPOSED; exact values frozen before calibration execution)

`Λ = {10^(−3 + 6k/24) : k = 0, …, 24}`: 25 values, the same for F0 and F1.

- The endpoints are **proposed**, not guaranteed to bracket the optimal λ.
- Edge-selection rates are recorded as a diagnostic.
- `λ_min = 10⁻³` enters the moment proof of §12.7.

### 6.5 Ties and budget

- **Ties:** the largest λ within `1e-12 × min_objective` (rule FROZEN;
  tolerance PROPOSED).
- **Budget:** the full grid every time (FROZEN).

### 6.6 Abort rule (FROZEN; thresholds PROPOSED)

The run aborts on any of the following:

- a solver error;
- a condition number of `G + λI` above `1e12`;
- a non-finite coefficient or prediction;
- a failed check from §2.4, §4.3 or §5.2.

No pair is ever removed.

**Note.** G is positive semidefinite with unit diagonal, so its
eigenvalues lie in `[0, p]`. The condition number is therefore at most
`(p + λ)/λ ≤ 4.001/0.001 = 4001` for p ≤ 4. **The condition-number abort
cannot trigger in exact arithmetic.** It is kept as a floating-point guard.

**Positive λ is not sufficient for numerical safety.** It bounds the
condition number of the ridge system. It does **not** protect:

- the standardization step (cancellation; §6.3);
- price generation (overflow or underflow; §12.7(B));
- the optimized moment accumulation (§16);
- the size of standardized test-row values when a training SD is small
  (§12.7(C)).

These are covered by the §6.3 guard, the §12.7(B) exponent and
finite-value checks, and the oracle-equivalence tests of §16. Every
intermediate array is checked for finiteness, and a non-finite value means
abort → STOP.

### 6.7 Exact procedure and implementation (PROPOSED)

- **𝒜 (exact).** The real-arithmetic procedure of §5–§6, with the exact tie
  rule. **The estimand ΔL is defined for 𝒜** (§12.0). This matches the
  frozen definition of 𝒜 as the fully specified procedure, including its
  failure handling (PD §F.1).
- **𝒜̂ (implementation).** The single float64 code base used in **both**
  calibration and real data, including the guards and the §16
  optimizations.
- **How 𝒜̂ approximates 𝒜.**
  - The ridge system has condition number ≤ 4001, so with backward-stable
    linear algebra the rounding error of `β̂` is of order `u × 4001`.
  - λ choices can differ only on near-tie events (§5.3).
  - Standardization error is bounded by the §6.3 guard.
  - Any guard event aborts the run (STOP).
- No formal bound on the discrepancy between 𝒜̂ and 𝒜 is claimed beyond
  these statements. It is controlled empirically by the oracle-equivalence
  tests (§16; §12.0(E)).

---

## 7. Evaluation population

- **Population (FROZEN).** `𝒫_eval(f, s)` = the common-support
  observations, at all four ages, of outer steps inside the global
  evaluation boundary (§4.3).
- **Identical comparison (FROZEN).** F0 and F1 predict identical
  observations against identical targets.
- **Estimand (PROPOSED interpretation).** For an eligibility calendar
  fixed in advance:

  `ΔL(a) = (1/n) Σ_k E[d_{c_k}(a)]`,

  where the expectation is over the joint randomness of training histories
  and targets, with the **calendar and eligibility held fixed**.
- **Estimator.** `ΔL̂(a) = (1/n) Σ_k d_{c_k}(a)`.
- **Fixed population.** No outcome-dependent exclusion; a failure aborts
  the run.

---

## 8. Primary loss difference

`d_c(a) = (Y_c(a) − ŷ₀_c(a))² − (Y_c(a) − ŷ₁_c(a))²`

`ΔL̂_MSE(a) = mean_k d_{c_k}(a)`

- **Sign.** Positive means F1 has the lower MSE.
- **Units.** Squared simple return, also reported in bp² (`× 10⁸`)
  (PROPOSED).
- **MAE** (secondary, descriptive): `|Y − ŷ₀| − |Y − ŷ₁|` on the same
  predictions.
- **No claim** of model-free information value, freshness, decay or
  profit.

---

## 9. H1 test family (FROZEN)

| Item | Specification |
|---|---|
| Hypotheses | `H1₀^{f,a}: ΔL ≤ 0` versus `ΔL > 0`, for 3 families × 4 ages, SPY. IDs `H1-SPY-<family>-a<age>` in §4.2 order. |
| Holm | `p̃_(k) = max_{j≤k} min(1, (13 − j) p_(j))`. Reject iff `p̃ ≤ 0.05`. Exact p ties are ordered by test ID (PROPOSED). Holm is valid under any dependence, given valid marginal p-values. |
| Reported | Unadjusted p (valid for its own test only); Holm p (the only confirmatory basis); `ΔL̂` (exploratory); per-test intervals (not simultaneous; only if the coverage gate passes) |
| Clark–West | A labelled secondary diagnostic only, never an H1 p-value |

---

## 10. Inference candidates

The input for one test (f, a) is the chronological series `d_1 … d_n`
(one per evaluation step), with mean `d̄`.

**Common to every candidate.**

- **Estimand:** the calendar-conditional ΔL(a) of §7.
- **Test null:** `ΔL ≤ 0`.
- **No re-training.** Resampling and randomization operate on the
  **realized loss-difference series**. They **do not rerun the training
  algorithm**.

**Shared quantities (PROPOSED).**

| Quantity | Definition |
|---|---|
| HAC bandwidth | `L = ⌊4(n/100)^{2/9}⌋` |
| Long-run variance | `Ω̂ = γ̂_0 + 2 Σ_{l=1}^{L} (1 − l/(L+1)) γ̂_l`, with `γ̂_l = (1/n) Σ_{t>l} (d_t − d̄)(d_{t−l} − d̄)` |
| Block length | `ℓ = ⌈n^{1/3}⌉` |
| Block count | `m = ⌈n/ℓ⌉` |
| Exact integer form (implementation) | `ℓ(n)` = the smallest integer ℓ with `ℓ³ ≥ n`. This is an exact restatement of `⌈n^{1/3}⌉`. It avoids floating-point cube roots, which can land just below an integer at perfect cubes (for example, `64^{1/3}` evaluates to 3.9999999999999996 in float64). The rule itself is unchanged. |

**Exact block counts under this rule (verified arithmetic).**

| n | 24 | 25 | 26 | 27 | 28 | 29 | 30 | 36 | 40 | 45 |
|---|---|---|---|---|---|---|---|---|---|---|
| ℓ(n) | 3 | 3 | 3 | 3 | 4 | 4 | 4 | 4 | 4 | 4 |
| m(n) | 8 | 9 | 9 | 9 | **7** | 8 | 8 | 9 | 10 | 12 |
| HAC L(n) | 2 | 2 | 2 | 2 | 3 | 3 | 3 | 3 | 3 | 3 |

- Over `n ∈ [24, 200]`, the minimum block count is **7**, attained only at
  n = 28.
- **n ≥ 24 does not guarantee at least 8 blocks.**
| Standard error | `s = √(Ω̂/n)` |
| Degenerate sample | `Ω̂ ≤ 1e-30` |

**Eligibility status.**

| Candidate | Status |
|---|---|
| A (P1) HAC | **Eligible**, subject to calibration |
| B (P2) block bootstrap | **Eligible**, subject to calibration |
| C (P3) block sign-flip | **NOT READY FOR PRIMARY INFERENCE.** Cannot be selected (§10.C). |

### 10.A HAC t-test (P1), eligible

| Element | Specification |
|---|---|
| Statistic; one-sided p | `T = d̄/s`; `p = 1 − F_{t,n−1}(T)` |
| Two-sided 95% interval | `[d̄ − t_{0.975,n−1} s, d̄ + t_{0.975,n−1} s]` |
| One-sided lower bound | `d̄ − t_{0.95,n−1} s` |
| Degenerate sample | p = 1; interval `[d̄, d̄]`, flagged |
| Validity assumptions | Weak dependence and an adequate t approximation for the studentized mean of `d_t` |
| Nonstationarity | If `E[d_t]` varies, `d̄` estimates their average, but Ω̂ also absorbs the dispersion of the means. The direction of the distortion is not guaranteed. |
| Heavy tails | d is skewed and heavy-tailed because it scales with Y. One-sided t tests can be distorted at n ≈ 30–45. |
| Resolution | Continuous p |

### 10.B Studentized moving-block bootstrap (P2), eligible

| Element | Specification |
|---|---|
| Resampling | B = **1,999**, the same in calibration and real data. Each resample draws `⌈n/ℓ⌉` starts uniformly from `{1, …, n − ℓ + 1}`, concatenates the blocks and truncates to n. |
| Resample statistic | `T*_b = (d̄*_b − d̄)/s*_b`, with `s*_b = √(Ω̂*_b/n)` |
| Degenerate resample | If `Ω̂*_b ≤ 1e-30`: `T*_b = +∞` if `d̄*_b − d̄ ≥ 0`, otherwise `−∞` (§10.D) |
| One-sided p | `p = (1 + #{b : T*_b ≥ T})/(B + 1)`, compared in the extended reals. The minimum is 0.0005, below the smallest Holm threshold of 0.00417. p carries Monte-Carlo noise from B. |
| Two-sided 95% interval | `[d̄ − q*_{0.975} s, d̄ − q*_{0.025} s]`, with quantiles from §10.D |
| One-sided lower bound | `d̄ − q*_{0.95} s` |
| Degenerate sample | p = 1; interval `[d̄, d̄]`, flagged |
| Validity assumptions | Approximate stationarity within the evaluation period; dependence captured within blocks of length ℓ; resample means behaving like the sampling distribution of the studentized mean |
| Nonstationarity | Blocks mix regimes |
| Heavy tails | Bootstrap approximations of the studentized mean degrade when tails are heavy |
| Finite-sample limitation | Few effective blocks: 7–12 for n = 24–45 (exact table above), with 7 at n = 28; block end effects. The bootstrap p-value resolution is set by B (minimum 1/2000), not by m. |

### 10.C Block sign-flip (P3): NOT READY FOR PRIMARY INFERENCE

**Status.** Candidate C stays documented as a methodological candidate, but
it is **not eligible for selection** in this protocol version. Making it
eligible requires a separately reviewed amendment that specifies:

- its eligibility conditions;
- a complete algorithm for every branch;
- a validity argument for the target estimand.

That amendment must be followed by full recalibration on new random
streams. Calibration outcomes for C can never by themselves make it
eligible. C is not replaced by another test.

| Element | Specification |
|---|---|
| Construction | Contiguous blocks `B_1 … B_m`, with sums `D_b` and sizes `n_b`; block-constant signs |
| Exact branch (m ≤ 16) | `p = (1 + #{A ≠ ∅ : μ_A ≤ 0})/2^m`, where `μ_A = Σ_{b∈A} D_b / Σ_{b∈A} n_b` over non-empty subsets A of blocks. Two-sided interval `[μ_(k), μ_(2^m − k)]`, with `k = ⌊0.025 · 2^m⌋` and `μ_(j)` the j-th smallest of the `2^m − 1` subset means. If k = 0, the interval is `(−∞, +∞)`. |
| Monte-Carlo branch (m > 16) | **UNIMPLEMENTED / NOT ELIGIBLE** |
| Exact location-model coverage | The interval and p-value are exact **only** under a **joint block-sign-invariant location model**: `d_t = θ + ε_t`, where the block sums of ε have a distribution invariant under every block sign change. |
| Unrestricted mean inference | **Not established.** The algorithmic loss differences `d_t` are generally skewed, with heteroskedastic, non-symmetric deviations. Sign invariance is **not implied** by `ΔL ≤ 0`, and C is **not** distribution-free for this estimand. |
| Empirical synthetic coverage | If C is computed as a diagnostic, its synthetic coverage describes only the chosen DGPs. **Passing synthetic calibration would not prove sign symmetry for real data.** |
| p-value resolution under Holm | Under the exact branch, `p ∈ {j/2^m}`, with minimum `1/2^m`. Exact values: m = 8 (n = 24, 29, 30) gives 1/256 ≈ 0.0039; m = 9 (n = 25–27, 36) gives 1/512 ≈ 0.0020; **m = 7 (n = 28) gives 1/128 ≈ 0.0078, which is above the first Holm threshold of 0.05/12 ≈ 0.0042, so C could not reject at the first Holm step at n = 28**; m = 12 (n = 45) gives 1/4096. **Power at small n is structurally capped.** (C is NOT READY and is not selectable; this is documentation only.) |
| Calibration use | May be computed only as a **labelled, non-selectable diagnostic** on the exact branch. It is excluded from selection, scoring and gates. |

### 10.D Extended-real quantiles and interval semantics (PROPOSED; applies to A and B)

1. **Order.** `−∞ < every finite value < +∞`. NaN is impossible by
   construction. If one occurs, the run **aborts → STOP**.
2. **Sorting.** The `T*_b` are sorted ascending with a stable sort on
   `(value, b)`. Ties keep their multiplicity.
3. **Quantiles.** No interpolation:
   - `q*_α` is the `((B + 1)·α)`-th order statistic (1-based).
   - With B = 1,999, the indices are integers: `α = 0.025 → 50`,
     `0.05 → 100`, `0.95 → 1900`, `0.975 → 1950`.
   - Any change of B must keep these indices integral.
4. **Interval arithmetic.**
   - The interval is `[d̄ − q_hi·s, d̄ − q_lo·s]`, with `s > 0` finite and
     `d̄` finite in a non-degenerate sample.
   - If `q = +∞`, the corresponding endpoint is `−∞`; if `q = −∞`, it is
     `+∞`.
   - `∞ − ∞` cannot arise.
5. **Degenerate sample.** p = 1 and the interval is `[d̄, d̄]`, flagged
   `degenerate`.
6. **Coverage counting.** An interval covers a value θ if and only if
   `L ≤ θ ≤ U` in the extended reals. This is the same rule for A and B.
   Infinite and degenerate intervals are counted by this rule, but are
   **also** reported separately and limited (§13.4).

---

## 11. Ground truth for calibration

### 11.1 Distinct concepts

| Concept | Definition |
|---|---|
| (i) Structural direct effect | The coefficients of S in the DGP drift of the **target minutes** |
| (ii) Conditional dependence | `I(S; Y(a) \| Z(a))`, with `Z = (Q, U, M(a))` |
| (iii) Oracle predictive value | `ΔL* = E[(Y − E[Y\|Z])²] − E[(Y − E[Y\|Z,S])²] ≥ 0`. It is zero iff `E[Y\|Z,S] = E[Y\|Z]` almost surely. |
| (iv) Algorithmic predictive improvement | The fitted-procedure ΔL of §1 |

**Only (iv) determines H1 calibration null or alternative status.**
Concepts (i)–(iii) are structural descriptors.

### 11.2 Non-equivalences

- **(i) = 0 does not imply (ii) = 0.** Conditioning on `M(a)` can induce
  dependence, and so can **shared volatility.**
  - If the release minute carries an immediate response to S, `M(a)` is a
    common effect of S and of the cluster volatility state and
    innovations.
  - Conditioning on `M(a)` makes S informative about those other causes.
  - Both the variance **and the mean** of the simple return `Y` depend on
    volatility: `E[e^X − 1]` increases with the variance of X, by
    convexity.
  - So `I(S; Y | Z)` and even (iii) can be positive although the direct
    future-minute coefficient of S is zero.
  - Autocorrelated innovations create a further path: given `M(a)`, S
    reveals the past innovation that predicts the next minute.
- **(i) ≠ 0 does not imply (ii) > 0,** for example if Z revealed S exactly.
- **(ii) = 0 implies (iii) = 0,** but not conversely.
- **(iii) = 0 does not imply (iv) ≤ 0,** for example when linear F1 uses S
  to approximate a nonlinearity in `E[Y | Z]`.
- **(iii) > 0 does not imply (iv) > 0,** because of estimation noise.
- **(ii) = 0 does not determine the sign of (iv) analytically,** because
  of separate tuning and finite samples.

### 11.3 The one retained analytic conditional-independence example

**World N1 (§12.6).** Assumptions:

1. S is generated **jointly independently** of every other random element
   of the world: the calendar, masks, the volatility latent process, all
   innovations and the jumps.
2. S appears in **no** drift term (`κ = 0`, all multipliers 0).
3. The masks do not depend on S.

Then, for every cluster, S is independent of the joint vector
`(Z(a), Y(a))` and of every other cluster's data. Hence
`I(S; Y | Z) = 0` and `ΔL* = 0`.

**Justification:** Z and Y are measurable functions of random elements
independent of S, and independence of S from `(Z, Y)` implies conditional
independence given Z.

**The sign of (iv) is still not analytic,** and is classified by Monte
Carlo (§11.5). No other world type carries an analytic
conditional-independence claim. In particular, worlds with an immediate
response (N2–N4) do **not**, for the reasons in §11.2.

### 11.4 Monte Carlo estimand and estimator

**One world.** For world type W, configuration E and world index w, the
complete procedure runs on one shared synthetic world:

- the calendar and boundary table;
- expanding training;
- inner validation, with scaling inside each fold;
- λ tuning for both models;
- the refit;
- out-of-sample predictions;
- paired loss differences, for all panels.

It yields `D_w(f, a) = (1/n) Σ_k d_{w,k}(f, a)`.

**Estimand (frozen, unconditional).**

`ΔL_{W,E}(f, a) = E[D_w(f, a)]`

This is the expectation over the probability space of §12.0, for the exact
procedure 𝒜. It is well defined because 𝒜 is defined with probability one,
and `D_w` has finite moments up to order 5 (§12.0(C), §12.7(C)).
**Revision 3's conditioning "| no abort" is withdrawn.** No calibration
quantity conditions on successful fits.

**Estimator.** `ΔL̂ = (1/R) Σ_{w=1}^{R} D_w`, over **all** R worlds.

- No world is rejected, redrawn, replaced or skipped.
- If any world aborts, the stream is not summarized, and calibration
  STOPs (§15).
- The effect of this STOP rule on the estimator's distribution is bounded
  in §12.0(E).

**Uncertainty (batch means; approximate).**

- Split the worlds, in index order, into G = 50 batches of 400
  (R = 20,000).
- `B̄_g` are the batch means; `ΔL̂ = mean_g B̄_g`; `SE = sd(B̄_g)/√G`
  (ddof = 1).
- Reference distribution: Student-t with 49 df.

**What this procedure is, and is not.**

- Worlds are i.i.d. by construction (§21). **Finite variance is
  established by §12.7(C), not by independence.**
- Given finite variance, batch means are asymptotically normal. **This is
  an approximate inference procedure.**
- Its accuracy at the Bonferroni-adjusted tail probabilities used below
  (about `γ/K ≈ 2.3 × 10⁻⁶`) is **not established**. Normal and t
  approximations are least reliable far in the tails, and no
  Berry–Esseen-type bound is evaluated.
- The finite-moment results are existence results; they give no rate.

**Mandatory diagnostics** for every classified cell:

- skewness and excess kurtosis of the `D_w`;
- skewness of the `B̄_g`;
- split-half sign agreement (the means of batches 1–25 and 26–50).

### 11.5 Classification labels and their meaning

**K is fixed before any truth bound is computed.**
`K = 12 × (number of classified (W, E) pairs)`. For the proposed design
that is `12 × (12 × 3 + 1) = 444`. If the frozen calibration configuration
changes the list, K is recomputed and committed before any truth
computation.

**Critical value:** `t* = t_{1−γ/K, G−1}`, with γ = 0.001 (PROPOSED).

| Label | Rule | Meaning within the approximation |
|---|---|---|
| **VERIFIED NULL** | `ΔL̂ + t*·SE ≤ 0` **and** split-half agreement | Under the §11.4 batch-means t approximation, the one-sided upper bound at nominal family-wise level γ is ≤ 0. The simulated evidence is inconsistent with `ΔL > 0` at that **nominal** level. **It is not a proof that ΔL ≤ 0**, and its actual error rate is not established. |
| **VERIFIED ALTERNATIVE** | `ΔL̂ − t*·SE > 0` **and** split-half agreement | The symmetric statement for `ΔL > 0` |
| **INCONCLUSIVE** | Otherwise | The sign is not established, even approximately. **An uncertain mandatory null is never treated as a valid null.** |

"Verified" is a term of art in this protocol meaning "approximately
established at nominal level γ under §11.4". It never means exact
verification or certification.

**Consequences for qualification claims.**

**Misclassification acts in both directions.** Revision 4's claim that
label errors can only make qualification more conservative is
**withdrawn.**

| Error | Where it can occur | Effect |
|---|---|---|
| **A. True alternative (`ΔL > 0`) labelled VERIFIED NULL** | Any cell | Its correct rejections are counted as false rejections in G1 and G2. The measured size or FWER is **inflated**, so this direction is conservative. In a cell whose intended class is alternative, it contradicts the intended class → STOP. |
| **B. True null (`ΔL ≤ 0`) labelled VERIFIED ALTERNATIVE** | In the all-null worlds (N1–N4, NB-E, NB-L) this contradicts the intended class → STOP, so it is caught. **In PN1/PN2 intended-alternative tests, and in the PW worlds, it is consistent with the intended class and is not detectable.** | **Anti-conservative.** (i) In a partial-null FWER cell, the test is **excluded** from the true-null set, so its false rejections are **not counted**, and the FWER can be **understated**. (ii) Its false rejections are counted as power, inflating G3 and the §14 selection score. |

**Consequences.**

- Ground-truth classification is **approximate** (§11.4). Classification
  uncertainty **remains** after labelling, in both directions.
- **Independent confirmation does not remove label error.** The
  confirmation stages reuse the same truth labels; they re-estimate
  rejection rates, not ΔL.
- **An operational PASS is conditional on the approximate classification
  procedure.** It is **not** a universal finite-sample Type-I error
  guarantee, either marginally or family-wise.
- **Coverage (G4)** uses the approximate truth interval (§13.4).
- **Wording.** "Operationally qualified under the simulated DGPs,
  conditional on the §11.4–§11.5 approximate classification". Never
  "certified" or "guaranteed".
- The estimand ΔL is unchanged.

**Rules.**

- **Streams.** The tuning stages (`tune_nb`, `tune_pn`, `tune_pw`) only
  select multipliers. Stage `truth` only classifies. Qualification stages
  are separate (§21).
- **Mandatory cells:**
  - every cell of the size and FWER worlds (N1–N4, NB-E, NB-L, PN1, PN2;
    all 12 tests; all three configurations);
  - every coverage cell (NB-E, PW2, PW4).
- An INCONCLUSIVE mandatory cell makes calibration **INCONCLUSIVE.** It is
  never dropped.
- A label contradicting the pre-declared intended class in a mandatory cell
  means **STOP** (design defect). There is no post-hoc relabelling.
- **Non-mandatory cells** (PW1, PW3, RE): INCONCLUSIVE or contradicting
  cells are excluded from power scoring and reported.
- **One truth evaluation per (W, E).** There is no re-simulation to change
  an outcome.
- **No exact boundaries.** A near-zero estimate is never classified as an
  exact boundary null. Only the three labels exist.

### 11.6 Ground-truth limitations

- Labels are approximate, with nominal family-wise level γ under the §11.4
  approximation. There is no finite-sample guarantee.
- A VERIFIED NULL indicates that the approximate upper bound is ≤ 0. It
  says nothing about closeness to zero.
- Label errors of type B (§11.5) can make partial-null FWER and power
  anti-conservative. Their probability is controlled only at the nominal
  level γ, under the §11.4 approximation.
- Size at an exact boundary `ΔL = 0` is not addressed by any cell.

---

## 12. Synthetic data-generating process (specified only; nothing generated)

All numerical values are **PROPOSED**. Per PD §N12 they must be frozen
before calibration execution.

### 12.0 Probability space, algorithm and well-definedness

**(A) Probability space.**

- A configuration E fixes, **deterministically**, the cluster calendar
  `𝒦_E`, its ordering and both mask layers. The only exception is the
  random evaluation-period masks of the sensitivity world RE (§12.2).
- For each world type W, a world is a deterministic measurable function of
  a vector ω of **mutually independent primitive random elements**:
  - surprise bases (§12.3);
  - Gaussian volatility innovations (§12.4);
  - the per-cluster regularizers `μ_pre,c`, `log ψ_c` and `u_c` (§12.4);
  - per-minute common and asset-specific innovation bases, including the
    warm-up minutes;
  - jump Bernoulli and uniform variables;
  - for RE only, the selection noise.
- Ω is their product space, and P the product of their specified laws.
  Every synthetic price, feature, surprise and target is a deterministic
  function of ω.

**(B) Algorithm.** The exact procedure 𝒜 (§6.7) maps
`(ω, 𝒦_E, masks)` to all predictions and loss differences. It is defined
on

`Ω_def = {every outer and inner training column has SD > 0}`

(see §6.3).

**(C) Well-definedness** (Proposition, §12.7(C)). For every world type and
configuration of §12.6 and §13.1:

- `P(Ω_def) = 1`;
- `E|D_w|^k < ∞` for every `k ≤ 5`.

Hence `ΔL = E[D_w]` is well defined **without conditioning.** On the
P-null set `Ω \ Ω_def`, `D_w` may be assigned any value without changing
the expectation. That set is not "conditioned out"; it has probability
zero.

**(D) Implementation and failure handling.**

- 𝒜̂ (float64) adds the guards of §2.4, §6.3, §6.6 and §12.7(B). Let `G_w`
  be the event that some guard fires in world w.
- **Any guard firing in any world of any stream aborts that stream, and
  calibration STOPs** (§15). This preserves the frozen rule that an
  unexpected failure aborts the experiment.
- No world is rejected, redrawn or replaced after a failure, and no
  estimate conditions on success.

**(E) Deterministic guarantees, probabilistic bounds and empirical
observations.**

| Kind | Content |
|---|---|
| **Deterministic** (exact arithmetic) | Bounded log returns, prices, features, targets and S (§12.7(A)); ridge condition number ≤ 4001 (§6.6); `P(Ω_def) = 1` and finite moments of `D_w` up to order 5 (§12.7(C)) |
| **Probabilistic bound (small-SD guards only)** | The §12.7(C) small-ball bounds address **only small-SD guard events** (§6.3). For outer training sets the rate is `ε^{11.5}`. For inner folds, the m = 12 analogue gives a rate of `ε^{5.5}`, used only for the guard probability, not for moments. The constants are **not evaluated numerically**, so even these events are not certified to be numerically negligible. |
| **Other guard and failure types (not covered by the small-ball argument)** | (1) **Condition-number guard:** cannot fire in exact arithmetic (≤ 4001, §6.6). In float64 it could fire only through gross rounding error or a defect, and no probability bound is claimed. (2) **Overflow/underflow:** excluded for prices by the exponent guard (§12.7(B)). Other intermediates are covered only by finite-value checks, with no probability bound. (3) **Numerical solver failure** (eigendecomposition or LAPACK errors): no probability bound. (4) **Implementation defects:** not bounded at all; addressed by tests and review. |
| **Handling, for every type** | Unexpected abort → **STOP.** No redraws, no successful-world conditioning, no outcome-dependent exclusion. |
| **Empirical** | Zero guard firings across all streams is a calibration **requirement** (G7). Observing it is evidence, not proof, that `P(G_w)` is small. |
| **Effect of the STOP rule** | A completed stream reports the mean `D̄` of all R worlds. Let `A` = {no guard fires in any of the R worlds}. For exact-procedure values, Cauchy–Schwarz gives `\|E[D̄ \| A] − ΔL\| ≤ (\|ΔL\|·P(Aᶜ) + √(E[D̄²]·P(Aᶜ))) / (1 − P(Aᶜ))`, with `P(Aᶜ) ≤ R·P(G_w)`. The bias induced by summarizing only completed streams is therefore controlled by `P(Aᶜ)`. **Only the small-SD component of `P(Aᶜ)` is bounded,** symbolically, by §12.7(C). The other components are not bounded, and any occurrence STOPs. This is reported as a stated, not numerically evaluated, approximation. |
| **Implementation versus exact** | 𝒜̂ differs from 𝒜 through rounding (condition number ≤ 4001) and near-tie λ choices (§5.3). This is controlled by the oracle-equivalence tests (§16), not by a proof. |

**(F) Real data.** The frozen abort rule applies unchanged: the run either
completes or STOPs. That ΔL is well defined for the unknown real-data
process (failure being a null event) is an **assumption**, not something
calibration demonstrates (§22, open scientific issue 4).

### 12.1 Calendars: synthetic, frozen retrospective and E*

**(a) Synthetic design calendars D1 and D2: HYPOTHETICAL, abstract time.**

- Clusters are indexed by an integer slot p and a group order g (NFP = 0
  precedes CPI = 1 within the same p). The ordering key is `(p, g)`.
- The cluster ID is `SYN|<E>|<group>|<p>`.
- There are **no calendar dates, no UTC instants and no DST.** Synthetic
  instants are ordinal only.
- **Revision 3's synthetic date labels**, which for D1 ran from 2023-01 to
  2027-02, **are withdrawn.**

**Slot counts per group,** with `q = 0.10` and ceiling rounding:

| Configuration | Pre-evaluation slots `p = −P … −1` | Evaluation slots `p = 0 … V − 1` |
|---|---|---|
| D1 | `P = 72 + ⌈7.2⌉ = 80` | `V = 45 + ⌈4.5⌉ = 50` |
| D2 | `P = 24 + ⌈2.4⌉ = 27` | `V = 30 + ⌈3.0⌉ = 33` |

- **D1 is HYPOTHETICAL.** It needs 50 scheduled evaluation slots per
  family. The frozen retrospective period (2023-01-01 to 2026-09-30)
  contains at most 45 monthly releases per family. **D1 is therefore not a
  feasible real-data configuration.** It is used only as a large-n
  design-robustness stress test.
- **D2 is also HYPOTHETICAL** (the small-n end).
- Neither implies anything about real dates or the real cutoff.

**Regimes in abstract time:** r = 1 if `p < −34`; r = 2 if
`−34 ≤ p < −12`; r = 3 if `p ≥ −12`. These offsets mirror the real month
offsets of 2020-03 and 2022-01 from 2023-01. The N4 offset index is p.

**(b) Frozen real retrospective calendar.** Unchanged (PD): evaluation
clusters dated 2023-01-01 to 2026-09-30 (NY date); research end
2026-09-30.

**(c) E\*: the real eligibility calendar** from the future outcome-free
inventory (§17).

- Clusters, instants and masks are exactly the inventory's.
- **Regimes by the real NY month:** r = 1 before 2020-03; r = 2 from
  2020-03 to 2021-12; r = 3 from 2022-01.
- **N4 offset index:** `p = 12·(year − 2023) + (month − 1)` of the
  cluster's NY date.
- Synthetic random elements are generated on E*'s cluster list. RE is not
  run on E*.

### 12.2 Eligibility masks and missingness estimands

**Primary (option A): fixed calendar.** The estimand is conditional on the
fixed calendar (§7).

- **Mask layers.**
  - A **bar-availability mask** per (cluster, symbol). It applies to every
    family and every age in the cluster, so CPI and Core CPI, which share
    one price path, can never have contradictory bar availability.
  - A **family-eligibility mask** per (cluster, family). All-eligible in D1
    and D2; taken from the inventory in E*.
- **Exact counts (D1, D2).** Per (group, symbol), exactly `⌈q·n_train0⌉`
  pre-evaluation slots and `⌈q·n_eval⌉` evaluation slots are ineligible,
  each set drawn uniformly without replacement. The eligible counts equal
  `n_train0` and `n_eval` exactly.
- **Draw rule.** Mask stream `("mask", E, symbol, group, j)`, for
  j = 0, 1, …. The first j whose mask satisfies the §5.2 **and** §5.3
  contract for every panel is accepted, and j is recorded. If no j ≤ 999
  succeeds, the configuration is invalid: **STOP.** Masks are identical in
  every world of a configuration.
- **E\*.** Both layers are taken exactly from the inventory (§17).

**Sensitivity (option B): random informative eligibility (world type RE,
D1 only).**

- **Pre-evaluation masks:** D1's fixed masks.
- **Evaluation-period masks (contract-preserving greedy rule).** In each
  world, the 50 evaluation slots per (group, symbol) are processed in
  ascending order of the score `v_c + 0.5·ζ_c` (`ζ_c ~ N(0, 1)`; ties
  broken by p).
  - A slot is made ineligible **only if** the §5.2–§5.3 contract still
    holds, at **every** outer step, for every panel and fold.
  - Processing stops after 5 removals, or when the slots are exhausted.
  - The realized count (≤ 5) is recorded per world.
- **Correction.** Revision 4 claimed the contract held deterministically
  with 5 arbitrary removals. That claim was **wrong**: evaluation-period
  removals can fall in the same validation block as D1's fixed
  pre-evaluation removals. The greedy rule guarantees the contract in
  every RE world by construction. It depends only on `(v_c, ζ_c)` and the
  calendar, never on the §12.4 regularizers or on outcomes.
- **Estimand.** `ΔL^RE = E[D_w]`, including the random calendar. This is a
  **different target population.** It is reported only as a sensitivity,
  never pooled with or substituted for primary cells, and it is not a gate.

### 12.3 Surprises (bounded; generated directly on the standardized scale)

The algorithm 𝒜 consumes S as an input. The upstream M2 standardization is
not part of 𝒜. Synthetic S is therefore generated directly, which avoids
unbounded ratios and keeps eligibility fixed.

| Element | Specification |
|---|---|
| Base variables | `ζ₀, ζ₁, ζ₂` i.i.d. `TN(0, 1; [−4, 4])`, each divided by its exact SD `s₄ = 0.999465` |
| CPI group | `S_CPI = √ρ_S·ζ₀ + √(1−ρ_S)·ζ₁` and `S_CORE = √ρ_S·ζ₀ + √(1−ρ_S)·ζ₂`, with `ρ_S = 0.6` |
| NFP | Base: an independent standardized TN draw. Heavy-looking variant: `Tt₃` truncated to [−6, 6], standardized (`s = 1.4045`). |
| Near-discrete variant (N4) | `S = g·round(S_cont/g) + δ_p`, with `g = 0.4` and the **equidistributed** offset `δ_p = (g/8)·(2·frac(p·φ) − 1)`, `φ = (√5 − 1)/2` (p from §12.1). Revision 3's `sin(0.7p)` offsets are replaced: their values cluster near ±g/8, giving too small a variance floor for the §6.3 guard (§12.7(D)). |
| Bounds | §12.7(A). **Correction:** revision 3 applied the single-variable bound 4 to the combined CPI-family surprises. The correct bound is `(√ρ_S + √(1−ρ_S))·4/s₄ = 5.6312`. |
| Exogeneity | Independent of every volatility, innovation, jump, regularizer and mask variable |

### 12.4 Volatility, innovations, jumps and per-cluster regularizers (all bounded)

**Volatility.**

- **Latent:** `x_c = φ_v·x_{c−1} + √(1−φ_v²)·σ_x·ξ^v_c` along the global
  calendar order, with `ξ^v ~ N(0, 1)` and `x_first ~ N(0, σ_x²)` (exactly
  stationary).
- **Realized:** `v_c = V_max·tanh(x_c/V_max) + Δv_{r(c)}`.
- **Values:** `σ_x = 0.4`, `φ_v ∈ {0, 0.8}`, `V_max = 1.5`,
  `Δv = {0, +0.5, +0.2}`.
- **Minute profile:** `h(k) = 1` for k < 0; `h(k) = 1 + A_h·e^{−k/κ_h}`
  for k ≥ 0, with `A_h = 3` and `κ_h = 5`.

**Innovations.**

- **Base ξ:** either `TN(0, 1; [−6, 6])` (Gaussian-like), or `Tt₃`
  truncated to [−8, 8] and standardized (heavy-looking; `s = 1.4855`,
  excess kurtosis ≈ 3.35).
- **Factor structure:** `η_s = √ρ_a·ξ^com + √(1−ρ_a)·ξ^s`, with
  `ρ_a = 0.9`.
- **AR(1):** `e_k = ρ_m·e_{k−1} + √(1−ρ_m²)·η_k`, started at `e = 0` at
  minute −81 with 50 warm-up minutes. `ρ_m = 0`, except 0.1 in CD.
- **Sampling:** truncated draws by rejection, with a fixed refill order.

**Jumps.** `J(k) = J_max·Bern_k·Unif_k` for k ∈ {0, …, 10}. In
heavy-looking worlds `p_J = 0.02` and `J_max = 0.01`; otherwise 0.

**Per-cluster regularizers (constructive correction, revision 4).** In
every world type, each cluster c draws three variables, independent of
each other and of everything else:

| Variable | Law | Enters |
|---|---|---|
| `μ_pre,c` | `Uniform[−a_Q, a_Q]`, `a_Q = 1e-4` (log return per minute) | Added to every pre-release minute, k = −30 … −1 |
| `log ψ_c` | `Uniform[−b, b]`, `b = 0.25` | Multiplies the pre-release noise scale |
| `u_c` | `Uniform[−a_M, a_M]`, `a_M = 5e-4` | Added to the release-minute log return, k = 0 only |

- **Why they are needed.** They give Q, U and M(a) a per-cluster
  coordinate with a bounded density and a monotone effect. That is what
  makes the integrability proof of §12.7(C) possible. Without them,
  revision 3 had **not** established the moment conditions needed by the
  Monte Carlo estimator.
- **Consequences.**
  - Pre-release drift, pre-release noise level and the release-minute move
    vary slightly and idiosyncratically across clusters.
  - None enters a target window: `u_c` affects minute 0 only, and targets
    start at minute a ≥ 1.
  - None depends on S, so they add **no** structural surprise signal. The
    N1 analytic claim (§11.3) still holds.
  - They change feature distributions somewhat and are present in every
    world type. They are a calibration device, not a claim about real
    data.

**Bounded versus genuinely heavy-tailed.** All laws have bounded support.
They produce outliers and high kurtosis, but finite moments of every order.
Genuinely unbounded heavy-tailed laws (for example, infinite-variance laws)
are **not** covered, which is a stated limitation.

### 12.5 Mean dynamics and prices

**Minute log-return** for asset s, cluster c, minute k (−30 … 34):

- pre-release (k < 0): `ℓ_s(k) = μ_pre,c + ψ_c·σ_base,s·e^{v_c}·e_s(k)`;
- post-release (k ≥ 0):
  `ℓ_s(k) = μ_s(k) + σ_base,s·e^{v_c}·h(k)·e_s(k) + J_s(k) + 1[k = 0]·u_c`.

**Drift (k ≥ 0):**

`μ_s(k) = 1[k = 0]·κ·σ_base,s·S^rel_c + m_G·w(k)·σ_base,s·λ_s·ρ_{r(c)}·L_G(c)`

| Term | Meaning (proposed value) |
|---|---|
| `σ_base,s` | Log-return scale per minute: SPY 5e-4, QQQ 6e-4 |
| `S^rel_c` | CPI cluster: `(S_CPI + S_CORE)/√(2 + 2ρ_S)`. NFP cluster: `S_NFP`. |
| κ | Immediate response, dimensionless: 0 in N1, 2 elsewhere |
| `L_G(c)` | CPI group: `ω_CPI·S_CPI + ω_CORE·S_CORE`, with `(ω_CPI, ω_CORE) = (0.5, 0.5)` in every world. NFP group: `S_NFP`. |
| `m_G` | Dimensionless multiplier per group (`m_CPI`, `m_NFP`). Multiplying by `σ_base,s` gives log-return units. |
| `w(k)` | `1/√\|𝒲\|` on the declared minute set 𝒲 and 0 elsewhere, so `Σ w² = 1` |
| `λ_s` | Asset loading: SPY 1.0, QQQ 1.2 |
| `ρ_r` | Regime multiplier: 1 in base worlds; {1, 1.5, 0.75} in regime worlds |

**Prices.**

- `C[−31] = 100` and `C[k] = 100·exp(Σ_{j=−30}^{k} ℓ(j))`, computed as one
  exponential of the cumulative sum (§12.7(B)).
- Q, U, M(a) and Y(a) are computed from these closes by the **frozen
  simple-return equations**, using the production feature code.
- All ages and both CPI families read the same closes.

**Not scale-invariant.** The map `x ↦ e^x − 1` is nonlinear, so `σ_base`
is a substantive parameter. This correction is carried over from
revision 3.

### 12.6 World types and parameter mapping

| ID | Innovations / volatility | κ | Drift kernel 𝒲 and multipliers | S variant | Intended class (all 12 SPY tests unless stated) | Mandatory |
|---|---|---|---|---|---|---|
| N1 | Gaussian-like, `φ_v = 0`, no jumps, regimes off (`Δv = 0`, `ρ_r = 1`) | 0 | none | base | Null | Yes |
| N2 | As N1 | 2 | none | base | Null (MC-classified; no analytic claim) | Yes |
| N3 | Heavy-looking, `φ_v = 0.8`, jumps, regimes on | 2 | none | base | Null | Yes |
| N4 | As N1 | 2 | none | Near-discrete CPI; heavy-looking NFP | Null | Yes |
| NB-E | As N1 | 2 | 𝒲 = {1, …, 9}; `m_CPI` and `m_NFP` from the NB rule | base | Null (near-boundary) | Yes |
| NB-L | As N1 | 2 | 𝒲 = {15, …, 34}; NB rule | base | Null (near-boundary) | Yes |
| PN1 | As N1 | 2 | CPI 𝒲 = {1, …, 9}, `m_CPI` from the PN rule; `m_NFP = 0` | base | CPI families at a = 1, 5: Alternative. All other 8 tests: Null. | Yes |
| PN2 | As N1 | 2 | CPI 𝒲 = {1, …, 34}, PN rule; `m_NFP = 0` | base | CPI (8 tests): Alternative. NFP (4): Null. | Yes |
| PW1–PW4 | As N1 | 2 | 𝒲 = {1, …, 34} for both groups; ladder rule | base | Alternative | PW2 and PW4 yes (coverage); PW1 and PW3 no |
| RE | As N1, with random informative eligibility (§12.2) | 2 | none | base | Null (sensitivity estimand) | No |
| CD | As N1, with `ρ_m = 0.1` | 2 | none | base | Not declared. **Diagnostic only** (§11.2). | No |

Every world type includes the §12.4 regularizers.

**Multiplier grids** (dimensionless; deterministic and ascending in j):

- NB: `m_j = 0.05·2^{j/2}`, j = 0, …, 14;
- PN and PW: the same formula, j = 0, …, 20.

**Tuning.**

- Tuning runs per (world type, configuration) on stages `tune_nb`,
  `tune_pn` and `tune_pw`, with `R_tune = 5,000` worlds.
- **Common random numbers across grid points:** the DGP key excludes m and
  j (§21).
- **One PW tuning run serves all four ladder levels** (intentional reuse,
  §21.3).
- Tuning quantities use the §11.4 batch-means estimator at the unadjusted
  one-sided 99% level. **Tuning results are never used as truth.**

**Independence of the group multipliers.** CPI-group and NFP-group
multipliers are selected separately.

- The data of a CPI panel are functions of CPI clusters, of the exogenous
  volatility process and of S only.
- `m_NFP` enters only NFP-cluster drift.
- CPI tests therefore do not depend on `m_NFP`, and NFP tests do not
  depend on `m_CPI`.

**Selection rules.**

- **NB rule.**
  - Select the **largest** j such that **every** test of that group,
    targeted or not, has a tuning upper bound ≤ 0.
  - **Empty grid** (no j qualifies, including j = 0): the world is **NOT
    CONSTRUCTED**, its mandatory cells are **INCONCLUSIVE**, and so is
    calibration. A new grid needs a committed amendment.
  - **The NB rule does not guarantee closeness to zero.** It selects the
    largest grid value that tuning judged null. The true ΔL may be far
    below 0 if the grid is coarse.
- **PN rule.** Select the **smallest** j such that the tuning mean of the
  ratio `ΔL/E[(Y − ŷ₀)²]` over the intended-alternative tests is ≥ 1%. An
  empty grid means NOT CONSTRUCTED, and the world's mandatory cells are
  INCONCLUSIVE.
- **Ladder rule (PWℓ).** For `r_ℓ ∈ {0.5%, 1%, 2%, 4%}` (ℓ = 1, …, 4),
  select the smallest j with a tuning mean ratio ≥ `r_ℓ` over that group's
  tests. An empty grid means the level is **NOT CONSTRUCTED**:
  - PW2 or PW4 not constructed → INCONCLUSIVE (coverage);
  - PW1 or PW3 not constructed → reported, and excluded from power.
- **Verification.** **Every** test of every constructed world, targeted or
  not, is then classified independently on stage `truth` (§11.5). There is
  no post-hoc relabelling.

### 12.7 Bounds, numerical safety and integrability

#### (A) Exact-arithmetic support bounds (one derivation; proposed constants)

Every bound below is the worst case over all world types and
configurations. These are **existence** bounds: support limits, not
typical values. The numbers come from the formulas, not from any
simulation.

**Notation.** "≈ value" is a rounded approximation (12 significant
digits) and is **not** itself a rigorous bound. "Outward bound" is rounded
**away from the feasible region**: upper bounds upward, lower bounds
downward, to 6 significant digits. Only outward bounds, or the full
defining expressions, may be used as rigorous bounds or in implementation
guards (§12.7(B)).

The truncated-t SDs come from closed-form antiderivatives (ν = 3). They
agree with numerical quadrature.

**Units.** Log returns, drift, σ, `a_Q`, `a_M` and `J_max` are in
log-return per minute. Cumulative sums are in log-price. S, ζ, ξ, η, e, m,
w, λ_s, ρ_r and ω are dimensionless.

| Quantity | Defining expression | ≈ value | Outward bound |
|---|---|---|---|
| `s₄` (SD of TN[−4, 4]) | exact Gaussian formula | 0.999464501807 | (used inside ratios below) |
| ζ (standardized TN[−4, 4]) | `4/s₄` | 4.00214314042 | ≤ 4.00215 |
| **Individual** `S_CPI`, `S_CORE` (base) | `(√ρ_S + √(1−ρ_S))·4/s₄`; each is itself a combination of two TN draws | 5.63122431555 | ≤ 5.63123 |
| Individual `S_CPI`, `S_CORE` (N4) | individual base bound + `g/2` + `g/8` | 5.88122431555 | ≤ 5.88123 |
| `S_NFP` | `max(4/s₄, 6/s_{t,6})`, `s_{t,6}` ≈ 1.40450545812 | 4.27196631051 | ≤ 4.27197 |
| **CPI-cluster combined surprise** `S^rel` (base) | its **own** support: `(2√ρ_S·ζ₀ + √(1−ρ_S)(ζ₁+ζ₂))/√(2+2ρ_S)`, giving `(2√ρ_S + 2√(1−ρ_S))·(4/s₄)/√(2+2ρ_S)` | 6.29590018305 | ≤ 6.29591 |
| `S^rel` (N4) | triangle bound from the individual N4 bounds: `2 × 5.88122…/√3.2` (valid, not tight) | 6.57540868024 | ≤ 6.57541 |
| **Combined loading** `L_CPI` (base) | its own support, from ζ directly: `(ω_CPI + ω_CORE)·√ρ_S·ζ₀ + √(1−ρ_S)(ω_CPI ζ₁ + ω_CORE ζ₂)`, giving `(√ρ_S + √(1−ρ_S))·4/s₄` | 5.63122431555 | ≤ 5.63123 (N4: ≤ 5.88123) |
| ξ (Gaussian-like) | `6/s₆`, `s₆` ≈ 0.999999963545 | 6.00000021873 | ≤ 6.00001 |
| ξ (heavy-looking) | `8/s_{t,8}`, `s_{t,8}` ≈ 1.48553111012 | 5.38527934253 | ≤ 5.38528 |
| η (worst) | `(√ρ_a + √(1−ρ_a))·ξ_max` | 7.58946666108 | ≤ 7.58947 |
| e (AR(1), worst) | `√(1−ρ_m²)·η_max/(1 − \|ρ_m\|)`, `ρ_m = 0.1` | 8.39047109124 | ≤ 8.39048 |
| v | `V_max + max Δv` | 2 (exact) | ≤ 2 |
| ψ | `e^{b}` | 1.28402541669 | ≤ 1.28403 |
| Pre-release σ | `max σ_base·e^{v_max}·ψ_max` | 0.00569264150182 | ≤ 0.00569265 |
| Post-release σ | `max σ_base·e^{v_max}·(1 + A_h)` | 0.0177337346374 | ≤ 0.0177338 |
| Kernel drift (worst: PN1) | `m_max·max(σ_base λ_s)·ρ_r·w_max·L_max` = 51.2 × 7.2e-4 × 1 × (1/3) × L_max | 0.0691964843894 | ≤ 0.0691965 |
| Release-minute terms | `κ·max σ_base·S^rel_max + a_M` | 0.00839049041629 | ≤ 0.0083905 |
| Jump | `J_max` | 0.01 (exact) | ≤ 0.01 |
| `B_pre` (log-return per pre-release minute) | `a_Q + σ_pre·e_max` | 0.0478639439538 | ≤ 0.047864 |
| `B_post` (log-return per post-release minute) | release-minute terms + kernel drift + `J_max` + `σ_post·e_max` | 0.236381362621 | ≤ 0.236382 |
| Cumulative \|log(C[k]/C[−31])\|, k ≤ 34 (log-price) | `30·B_pre + 35·B_post` | 9.70926601034 | ≤ 9.70927 |
| `C[k]` | `100·e^{±cumulative}` | [0.00607182…, 1.64696…e6] | ≥ 0.00607182 and ≤ 1.64696e6 |
| Q | `[e^{−30 B_pre} − 1, e^{30 B_pre} − 1]` | [−0.7621039…, 3.2035047…] | ≥ −0.762104 and ≤ 3.20351 |
| Pre-release one-minute return | `\|r\| ≤ e^{B_pre} − 1` | 0.0490279… | ≤ 0.049028 |
| U | `(e^{B_pre} − e^{−B_pre})/2·√(30/29)` | 0.0487007… | ≤ 0.0487008 |
| M(30) | `[e^{−30 B_post} − 1, e^{30 B_post} − 1]` | [−0.9991679…, 1200.638…] | ≥ −0.999168 and ≤ 1200.64 |
| Y | `[e^{−5 B_post} − 1, e^{5 B_post} − 1]` | [−0.6933066…, 2.260586…] | ≥ −0.693307 and ≤ 2.26059 |
| Lemma U: `z_max` | `σ_pre·e_max` | 0.0477639439538 | ≤ 0.047764 |
| Lemma U: `c₀` (a lower bound) | `(1 − z_max)·e^{−4 z_max}` | 0.786629361395 | ≥ 0.7866 (rounded downward) |

**Revision 4 values corrected.** Several revision 4 entries were rounded
**downward** but presented as upper bounds:

- 4.0021 (ζ); 5.6312 and 5.8812 (individual surprises); 6.2959 and
  6.5754 (`S^rel`); 6.0000 (ξ); 6.8119 (heavy-looking η);
- 0.04786 (`B_pre`); 0.23638 (`B_post`); 9.709 (cumulative);
- 3.2035 (Q upper); 0.04870 (U); 0.04776 (`z_max`).

Revision 4 also gave the Q lower bound −0.7621, which is not outward of
−0.762104. All are replaced by the outward bounds above. No conclusion
changes: the margins (for example, the cumulative bound ≤ 9.70927 against
the guard of 50) are large.

**Revision 3 errors corrected.**

- The surprise bound: 4 → 5.6312 for the combined CPI-family variables.
- The single per-minute bound and the guard `65·B_ℓ` are replaced by the
  pre/post split and the cumulative bound `30·B_pre + 35·B_post`.

**Forecasts and paired losses (exact arithmetic).** For an outer training
set, with `R_Y` the target range, `R_j` the feature ranges and `SD_j` the
training SDs:

`|ŷ| ≤ Y_max + (√p · R_Y/2 / λ_min) · (Σ_j R_j²/SD_j²)^{1/2}`

and `|d| ≤ (|Y| + max(|ŷ₀|, |ŷ₁|))²`.

These are **not** deterministic constants, because `SD_j` is random. Their
integrability is established in (C). Revision 3's deterministic forecast
bound relied on the float guard threshold, so it did not bound the exact
procedure; it is withdrawn.

#### (B) Float64 implementation safety checks

| Check | Rule |
|---|---|
| Exponent guard (config validity) | `30·B_pre + 35·B_post ≤ 50`. At config freeze, the left side is computed from the **full defining expressions** of §12.7(A), in float64, then multiplied by an outward margin `(1 + 1e-9)`. That margin far exceeds the accumulated float64 rounding error, which is of order 1e-15 relative. The documented outward bound is ≤ 9.70927. Prices then lie in `[100·e^{−50}, 100·e^{50}]`, far inside the float64 range. A config that fails the check is invalid: STOP before execution. Rounded approximations (≈) are never used in guards. |
| Price computation | `C[k] = 100·exp(cumsum ℓ)`, one exponential of a float cumulative sum. The relative error is of order `(k + 1)·u·max\|cumsum\| + u ≲ 1e-13`. There is no repeated multiplication. |
| Simple returns | `C[j]/C[i] − 1`. The absolute error is about `2u(1 + \|r\|)` ≈ 1e-15, i.e. ≈ 1e-11 relative for a 1 bp return. |
| Standardization | Two-pass mean and SD, with the §6.3 guard |
| Gram matrix and eigen-solve | Entries of G must satisfy `\|G_ij\| ≤ 1 + 1e-12`. Eigenvalues of `G + λI` must be ≥ λ/2; otherwise abort. Symmetric eigendecomposition is backward stable, and the condition number is ≤ 4001. |
| Optimized moment accumulation | Shifted prefix sums, validated against the two-pass reference (§16) |
| Finite values | Every intermediate array is checked; any non-finite value means abort → STOP |
| λ near-ties | §5.3 |

Positive λ alone does not make these computations safe (§6.6).

#### (C) Proposition: well-definedness and integrability (proof sketch; independent mathematical review requested)

**Assumptions** (each is verified against the §12 specification; any
failure would be a blocker, not an assumption):

| ID | Assumption | Status in the specified DGP |
|---|---|---|
| C1 | **Finite maximum training length** `N_T,max` | Satisfied. Outer training sets have at most as many rows as the calendar: D1 ≤ 72 + 44 = 116; D2 ≤ 24 + 29 = 53; E* ≤ \|𝒦\| < ∞. |
| C2 | **Positive lower bounds on scale parameters** | Satisfied. `σ_base ≥ 5e-4 > 0`; `e^{v} ≥ e^{−V_max} = e^{−1.5}` (every `Δv ≥ 0`); `ψ ≥ e^{−b}`; `h ≥ 1`; `√(1−ρ_m²)`, `√(1−ρ_a)` and `√(1−ρ_S)` are all > 0 |
| C3 | **Valid conditional density bounds** | Satisfied. The uniform regularizers have densities `1/(2a)`; TN and truncated-`t₃` densities are bounded. Given the past and `ξ^com`, each innovation `e_j` has density ≤ `f_ξ,max/(√(1−ρ_a)·√(1−ρ_m²))`. |
| C4 | **Independence of the regularizer coordinates** `(μ_pre,c, log ψ_c, u_c)`: across clusters, from each other, and from all other primitives | Satisfied by construction (§12.0(A), §12.4) |
| C5 | **Eligibility masks independent of the regularizer coordinates** used in the proof | Satisfied. D1, D2 and E* masks are fixed. RE masks depend only on `(v_c, ζ_c)` and the calendar (§12.2). |
| C6 | **Sufficiently small ε, then extension** | The derivation needs `ε ≤ ε₀ = 1/(16·N_T,max)`, so that `r = 2ε√\|T\| ≤ t/2` with `t = ε^{1/2}`. For `ε ∈ (ε₀, 1]`, the bound holds after replacing K by `max(K, ε₀^{−11.5})`, since probabilities are ≤ 1. |
| C7 | **N4 CPI/Core CPI variance floor verified for E\*** | **Pending pre-calibration requirement.** Applied at config freeze to E*'s exact slot set, using the §12.7(D) finite check against the §6.3 guard. E* does not yet exist (no inventory has been executed), so this check has **not** been performed and is **not** claimed to pass. If it fails: STOP before execution, and amend. It does not apply to N4 NFP (see (D)). |
| C8 | **Exact arithmetic** | The proposition concerns 𝒜, not 𝒜̂ (§6.7, §12.0(E)) |

**Statement (under C1–C8).**

- **(i) Outer training sets** (`n ≥ N_min = 24`): for every column j and
  `ε ∈ (0, 1]`, `P(SD_j < ε) ≤ K_j·ε^{11.5}`. Hence `E[SD_j^{−q}] < ∞` for
  `q < 11.5`.
- **(ii) Inner-fold training sets** (`n ≥ 12`): every column has
  `SD > 0` almost surely. This is a **separate** argument; the n ≥ 24
  bound does **not** carry over unchanged to n ≥ 12.
- **(iii)** `E|D_w|^k < ∞` for `k ≤ 5`, and `P(Ω_def) = 1`.

**Step 1: outer small-ball bound through an independent coordinate.**

Take an outer training set T, and fix m = 24 of its rows `i₁ … i_m`. If
`SD_T < ε`, then `|x_i − x_{i₁}| < 2ε√|T|` for every row i.

Suppose each row's value depends on a per-cluster coordinate θ_i
(C4, C5) through a strictly monotone map with derivative ≥ `δ_j`, given
all other coordinates, and θ_i has density ≤ `h_j` (C3). Then
`P(x_i ∈ I | rest) ≤ h_j·|I|/δ_j`. Multiplying over the `m − 1` rows gives

`P(SD_T < ε) ≤ (4ε√N_T,max·h_j/δ_j)^{23}`

(using C1).

| Column | Coordinate | Derivative bound (uses C2, §12.7(A)) | Density bound |
|---|---|---|---|
| Q | `μ_pre` | `∂Q/∂μ_pre = 30(1 + Q) ≥ 30·e^{−30 B_pre}` | `1/(2a_Q)` |
| M(a) | `u_c` | `∂M(a)/∂u = 1 + M(a) ≥ e^{−a·B_post}` | `1/(2a_M)` |
| S, continuous variants: CPI and Core CPI outside N4; **NFP in every world type, including N4** (truncated `t₃`) | The idiosyncratic ζ (ζ₁ for `S_CPI`, ζ₂ for `S_CORE`, its own draw for NFP) | `√(1−ρ_S)/s₄`, or the NFP scale | The bounded TN / truncated-`t₃` density |
| S, N4 near-discrete **CPI and Core CPI only** | — | Deterministic floor (§12.7(D), C7) | — |
| U | Step 2 | Step 2 | Step 2 |

**Step 2: U (outer).**

- Pre-release, `U = e^{μ_pre}·SD_j(e^{z_j})`, with
  `z_j = ψ·σ_base·e^{v}·e_j` and `|z_j| ≤ z_max ≤ 0.047764`.
- **Lemma U.** `∂ log SD(e^{z}) / ∂ log ψ ≥ c₀ = (1 − z_max)·e^{−4 z_max} ≥ 0.7866`.

  *Proof.* Use the pairwise forms. With `g(z) = z e^z`,
  `g' ≥ (1 − z_max)e^{−z_max}`, and the factors
  `(e^{z_i} − e^{z_j})` and `(z_i − z_j)` have the same sign, so
  `(e^{z_i} − e^{z_j})(g(z_i) − g(z_j)) ≥ (1 − z_max)·e^{−2 z_max}·(z_i − z_j)²`.
  Also `(e^{z_i} − e^{z_j})² ≤ e^{2 z_max}·(z_i − z_j)²`. ∎

- So `log U_i` has a conditional density ≤ `1/(2b·c₀)` through `θ = log ψ_i`.
- **If `U_{i₁} ≥ t`:** for `r ≤ t/2` (C6),
  `P(|U_i − U_{i₁}| < r | rest) ≤ (4r/t)/(2b·c₀)`.
- **If `U_{i₁} < t`:**
  - `U ≥ e^{−a_Q}·e^{−z_max}·e^{−b}·σ_base,min·e^{−V_max}·SD(e)` (C2);
  - each `e_j` has a bounded conditional density (C3), so
    `P(U < t) ≤ (C₂·t)^{29}`.
- **Combine** with `t = ε^{1/2}` and `r = 2ε√|T|`:
  `P(SD(U) < ε) ≤ (C₃·ε^{1/2})^{23} + (C₂·ε^{1/2})^{29} ≤ K·ε^{11.5}` for
  `ε ≤ ε₀`. Extend to `(0, 1]` by C6.

**Step 3: inner folds; the separate almost-sure argument.**

- **Continuous columns.** Each row's value has a conditional density given
  all other rows, through its own coordinate (C3–C5): Q via `μ_pre`, M via
  `u`, S via its idiosyncratic ζ, and log U via `log ψ` (Lemma U). So
  `P(x_i = x_k) = 0` for i ≠ k, and any inner-training set with ≥ 2 rows
  has `SD > 0` almost surely.
- **N4 CPI and Core CPI S columns.** The deterministic floor applies to
  every subset with ≥ 12 slots (§12.7(D), C7).
- **N4 NFP S column.** This is continuous (truncated `t₃`), so it falls
  under the continuous-column argument above: SD > 0 **almost surely**,
  with **no** deterministic floor.
- **No inverse moments are needed for inner folds.** Inner folds only
  determine which λ is selected from the **finite** grid. The forecast
  bound of §12.7(A) holds for **every** grid λ ≥ λ_min, and it involves
  only the **outer** training SDs used in the final refit. Inner-fold
  inverse tenth moments, or any inverse moments, are therefore **not**
  required.
- **Guard probability.** The m = 12 analogue of Steps 1–2 bounds the
  probability of the inner-fold small-SD guard. Its rate is `ε^{11}` for
  Q, M and S, and `ε^{5.5}` for U. It is used only for §12.0(E), not for
  moments.

**Step 4: moments.**

- From §12.7(A), `|ŷ| ≤ A + B·(Σ_j SD_j^{−2})^{1/2}`, using outer SDs only.
  `D_w` averages finitely many d over steps (C1).
- So `E|D_w|^k ≤ C·(1 + Σ_{steps, j} E[SD_j^{−2k}])`, which is finite when
  `2k < 11.5`, that is, for k ≤ 5.
- `P(Ω_def) = 1` follows from (i) for outer sets and from Step 3 for inner
  sets.
- The estimand remains the unconditional `ΔL = E[L0 − L1]`. ∎

**Status.** This is a **proof sketch**, with the constants
`K_j, C₂, C₃` left symbolic. It establishes existence, not numerical
accuracy. **Independent mathematical review is requested** before
calibration.

- No assumption among C1–C6 and C8 is found to fail for the specified DGP.
- C7 is a **pending verification**, tied to E*.

#### (D) Near-discrete S: deterministic variance floor (CPI and Core CPI only; corrected)

**Scope by macro family in world type N4.**

| N4 column | Distribution | Applicable proof | Nature of the guarantee |
|---|---|---|---|
| `S_CPI`, `S_CORE` | Near-discrete: grid g = 0.4 plus golden-ratio slot offsets | This subsection: a deterministic finite check | A **deterministic positive SD floor**, which exceeds the §6.3 guard in exact arithmetic |
| `S_NFP` | Continuous truncated `t₃` on [−6, 6], standardized | §12.7(C): conditional density and small ball | SD > 0 **almost surely**. The outer small-ball rate is `ε^{11.5}`; the inner-fold analogue is used for the guard probability only. **No deterministic floor.** The §6.3 guard **can** fire with a positive, unquantified probability; if it does: STOP (§12.0(E)). |

For the CPI and Core CPI columns, write `S_p = g·k_p + δ_p`, with integer
`k_p` and `|δ_p| ≤ g/8`. Take any training set of n ≥ 12 slots. The SD
is the population SD (ddof = 0), as used in standardization (§6.2).

- **Case 1: all `k_p` equal.** Then `SD(S) = SD(δ_p)` over those slots.
  Its minimum over **all** subsets of size ≥ 12 of a slot range is attained
  by a contiguous block of the sorted `δ` values. That makes it a finite
  deterministic check. The values are recomputed, with safe
  **downward-rounded** lower bounds:

  | Slot range | Exact minimum (≈) | Safe lower bound |
  |---|---|---|
  | `p = −110 … 59` (superset of D1 `−80 … 49`, and of an E* calendar starting 2016-01, ≈ `−84 … 44`; the actual E* range is unknown, see C7) | 0.00187523187065… | ≥ 0.001875 |
  | `−84 … 49` | 0.00238869891912… | ≥ 0.002388 |
  | `−30 … 49` (superset of D2 `−27 … 32`) | 0.00387651009045… | ≥ 0.003876 |

  - These are computed from the formula, not from simulation. The minimum
    is attained at subset size 12 in each case.
  - A superset bound holds for every subset.
  - The revision 5 values `2.389 × 10⁻³` and `3.877 × 10⁻³` were rounded
    **upward** and are replaced.
- **Case 2: some `k_p ≠ k_q`.** Then `|S_p − S_q| ≥ g − 2·(g/8) = 3g/4 = 0.3`.
  Population variance is at least `range²/(2n)`, so

  `SD ≥ 0.3/√(2n) ≥ 0.3/√340 ≈ 0.0162697843… ≥ 0.01626` for n ≤ 170.

  The revision 5 claim "≥ 0.0163" was numerically **false** and is
  replaced.
- **Against the §6.3 guard.** For these columns, `|mean| ≤ max|S|`. The
  outward support bound is ≤ 5.88123 (§12.7(A); exact ≈ 5.88122431555).
  So the guard is

  `max(1e-12, 1e-4·|mean|) ≤ 1e-4 × 5.88123 = 0.000588123`.

  The revision 5 figure `1e-4 × 5.8812 = 5.88 × 10⁻⁴` used a
  downward-rounded support and is replaced.
- **Comparison.**
  - Smallest Case-1 floor, ≥ 0.001875: about 3.188 times the guard.
  - Case-2 floor, ≥ 0.01626: about 27.6 times the guard.
  - **In exact arithmetic, the §6.3 small-SD guard therefore cannot fire
    on the N4 CPI or Core CPI S column** for slot sets inside the verified
    ranges.
  - **No such statement is made for N4 NFP**, nor for any other column.
- **Repeat at freeze.** The check is repeated on each frozen
  configuration's exact slot set at config freeze. For E*, that is
  condition C7, which is **pending**. A failure means STOP before
  execution, and the offsets must be amended.

---

## 13. Calibration configurations, domain, cells and gates

### 13.1 Configurations and calibrated domain (PROPOSED)

| ID | Per-family `(n_eval, n_train0)` | Calendar | Status | Role |
|---|---|---|---|---|
| D1 | (45, 72) | Synthetic abstract time (§12.1(a)) | **HYPOTHETICAL.** Not a feasible real-data configuration: it needs 50 scheduled evaluation slots, and the frozen period has at most 45. | Design robustness, large-n end |
| D2 | (30, 24) | Synthetic abstract time | **HYPOTHETICAL** | Design robustness, small-n end at `N_min` |
| E* | Exact real values | **The exact real eligibility calendar** from the §17 inventory (outcome-free) | The only real-data configuration | **Required for GO** |

**The calibrated domain is exactly the set of explicitly calibrated
configurations.**

- **Interpolation and extrapolation are prohibited** in the initial
  experiment. There is no separately justified interpolation rule.
- D1 and D2 do **not** validate any other configuration. No continuous
  validity region is inferred from them.
- **GO requires** that the real-data inventory rerun reproduces E*
  byte for byte (§17.4), and that the full mandatory calibration was run
  and passed on E*.
- Otherwise: **OUTSIDE CALIBRATED DOMAIN → NO GO.**
- Without the inventory, E* does not exist, so the result is NO GO.

### 13.2 Mandatory cells (fixed before any simulation)

Each replication generates **one shared world**: the full calendar, both
CPI families, NFP, SPY and QQQ, and all ages. From it the complete
12-dimensional SPY p-value vector is computed for every computed
candidate. Marginal size, Holm decisions and FWER all come from the same
worlds, so the dependence between CPI and Core CPI and across ages is
preserved.

| Cell type | Definition | Count per eligible candidate | Replications |
|---|---|---|---|
| Marginal size | {N1, N2, N3, N4, NB-E, NB-L} × {D1, D2, E*} × 12 tests, plus the intended-null tests of PN1 (8) and PN2 (4) × 3 configurations | 6·3·12 + 12·3 = **252** | 10,000 per (world, configuration), stage `select` |
| Global-null FWER | {N1–N4, NB-E, NB-L} × 3 configurations | **18** | Same worlds |
| Partial-null FWER | {PN1, PN2} × 3 configurations; any Holm rejection among that world's verified-null tests | **6** | 10,000 |
| Coverage | {NB-E, PW2, PW4} × 3 configurations × 12 tests | **108** | 2,000 (stage `cov_select`) |
| Power (not a gate) | PW1–PW4 and the PN intended-alternative tests × 3 configurations | Reported | 2,000 (stage `power`) |
| Stress | D2 inside every type above | Included | — |
| Sensitivity (not a gate) | RE × D1 | Reported | 10,000 |

### 13.3 Gates and the meaning of the Wilson rule (PROPOSED thresholds)

| Gate | Rule |
|---|---|
| G1 marginal size | PASS iff the false-rejection count `k ≤ 558` of 10,000; else FAIL |
| G2 FWER (global and partial) | Same rule, on the count of worlds with at least one Holm rejection among verified-null tests |
| G3 power and MDE | Reported, not a gate (PD §K.6). See §15 for the MDE wording. |
| G4 coverage | §13.4 |
| G5 reproducibility | 100 worlds per world type and configuration, rerun with different worker counts and chunking; PASS iff bit-identical |
| G6 numerical reliability | No §6.6 threshold crossed; grid-edge rates and degenerate counts reported |
| G7 no aborts | Zero aborts in every stream and stage (§21.1) |
| G8 confirmation | §14 |

**Operational tolerance, not a 5% certificate.**

- The rule `k ≤ 558/10,000` is the M3 Amendment 03 rule (one-sided 95%
  Wilson upper bound `< 0.059746794344808965`). It is an **operational
  tolerance near 6%.** It does **not** certify nominal 5% size control.
- A PASS means only that, in the simulated worlds, the rate is not shown
  to exceed about 6% at this replication count. It is **conditional on the
  approximate truth labels** (§11.5). It is not a universal finite-sample
  Type-I error guarantee.
- Single-cell acceptance probabilities: 0.9959 at a true rate of 0.050;
  0.647 at 0.055; 0.039 at 0.060.

**Reported separately for every cell:**

- the nominal level α = 0.05;
- the empirical rejection rate;
- the two-sided 95% Wilson interval;
- the one-sided 95% upper bound;
- the operational PASS/FAIL decision.

A flag **"size above nominal detected"** is raised when the two-sided
interval lies entirely above 0.05, even when the cell passes.

**Changing the tolerance.** The tolerance is proposed for M3 consistency.
It may only be **tightened**, and only before calibration, with its count
cutoff and OC computed and committed first. It is never relaxed, and never
changed after outcomes are seen.

**Three properties, kept distinct.**

| Property | Meaning |
|---|---|
| Statistically valid qualification | Not achievable by simulation. Calibration is evidence under the chosen DGPs only. |
| Operational tolerance | The G1/G2 rule |
| Adequate practical power | G3; reported, not gated |

**Intersection-union strictness versus selection multiplicity.**

- Every mandatory cell must pass. Per-cell OC values (above) are valid for
  a single cell.
- Cells **share worlds**: the 12 tests in one world, and the candidates in
  one world. Joint pass probabilities are therefore **not** products of
  per-cell values. Products such as `0.9959^K` hold only under independent
  cells and are not claimed.
- Selection among candidates is a separate multiplicity, handled in §14.

**Test dependence.** The tests are dependent, and **not necessarily
positively.** CPI and Core CPI tests share Y but use different `ŷ₁`. Holm
is valid under any dependence, and its conservativeness is not assumed.

### 13.4 Coverage qualification under truth uncertainty (PROPOSED)

**Three quantities, not interchangeable:**

1. coverage of the **true** ΔL, which is unobservable and never claimed;
2. coverage relative to the **estimated truth**, measured against the
   approximate truth interval below;
3. one-sided lower-bound coverage, which is reported and not gated.

**Truth interval.** `CI_truth = [θ_lo, θ_hi] = [ΔL̂_truth − t*·SE, ΔL̂_truth + t*·SE]`,
with t* and SE from §11.4–§11.5. It is finite, with `θ_lo ≤ θ_hi`.

**Count function.** For the `R_cov = 2,000` intervals `[L_r, U_r]` (extended
reals, §10.D): `c(θ) = #{r : L_r ≤ θ ≤ U_r}`.

**Exact deterministic sweep** for `N_rob = min_{θ ∈ [θ_lo, θ_hi]} c(θ)`:

1. **Candidate points.**
   `V = {θ_lo, θ_hi} ∪ {x ∈ {L_r, U_r} finite : θ_lo ≤ x ≤ θ_hi}`. Sort and
   deduplicate: `v_1 < … < v_q`, with `v_1 = θ_lo` and `v_q = θ_hi`.
2. **Point counts.** `c(v_i)` for every i, with closed-interval inclusion.
3. **Open-gap counts.** For each i < q, no endpoint lies in `(v_i, v_{i+1})`,
   so c is constant there and equals
   `c_gap(i) = #{r : L_r ≤ v_i and U_r ≥ v_{i+1}}`.
   For θ in the gap, `L_r ≤ θ ⇔ L_r ≤ v_i` and `U_r ≥ θ ⇔ U_r ≥ v_{i+1}`.
4. **Result.** `N_rob = min(min_i c(v_i), min_{i<q} c_gap(i))`. This is the
   exact minimum over the **entire** closed truth interval, including its
   endpoints and every open gap. If q = 1 (`θ_lo = θ_hi`), only the point
   count applies.

**Edge cases.**

- **Infinite endpoints.** `L_r = −∞` satisfies `L_r ≤ v` for every v, and
  `U_r = +∞` satisfies `U_r ≥ v`. An interval lying entirely outside
  `[θ_lo, θ_hi]` never counts.
- **Degenerate intervals** `[d, d]` count only at the point `v = d`, which
  belongs to V when `θ_lo ≤ d ≤ θ_hi`.
- **Exactness.** Only comparisons are used, with no arithmetic on endpoints
  (no midpoints), so the sweep is exact in floating point. Complexity is
  `O(R log R)`.

**Cell rule (operational).** A cell **PASSES** if and only if both of the
following hold:

- `N_rob ≥ 1,870`. That is, **for every θ in `CI_truth`, at least 1,870
  intervals contain θ.** This does **not** require the same 1,870
  intervals to contain every θ; the covering set may differ from one θ to
  another. Equivalently, the one-sided 95% Wilson lower bound on the
  inclusion rate is ≥ 0.925 at every θ in `CI_truth`.
- At most 20 of the 2,000 intervals (1%) have an infinite endpoint or are
  degenerate.

Otherwise the cell **FAILS**. If the underlying truth cell is INCONCLUSIVE,
the coverage cell is **INCONCLUSIVE.**

**What passing means.** An operational tolerance relative to an
approximate truth interval. It **does not prove** nominal 95% coverage of
the true ΔL.

**Reported alongside:**

- the point inclusion count at `ΔL̂_truth`;
- `N_rob` and the θ (or gap) that attains it;
- the counts of infinite and degenerate intervals;
- `SE_truth/median half-width`, as a precision heuristic only; it is not a
  coverage theorem and not a gate.

---

## 14. Candidate-selection algorithm (PROPOSED; deterministic)

**Selectable set and order.** The selectable set is {A, B}, in that fixed
order. **C is NOT READY and cannot be selected** (§10.C).

1. **Eligibility.**
   - Global gates (§15.1) must pass and every mandatory truth cell must be
     labelled. Otherwise the result is a global STOP or INCONCLUSIVE, and
     there is no selection.
   - A candidate is **ELIGIBLE** if and only if it PASSES its
     candidate-specific gates: G1 and G2 on stage `select`, G4 on stage
     `cov_select`, and its own inference-computation checks.
   - A candidate that fails any of them is **FAILED** and eliminated. The
     other candidate is unaffected.
2. **World bundle.**
   - For a power world index `w ∈ {1, …, 2000}`, the bundle `ℬ_w` is the
     set of worlds with index w in **every** power (world type,
     configuration).
   - Bundles with different w are independent: the DGP keys differ in w,
     and worlds within a bundle are independent of other bundles.
3. **Power cells and weights.**
   - `𝒞_pow` = every (power world type, configuration, test) cell whose
     truth class is **verified alternative**.
   - **Equal weights:** `P_X = (1/|𝒞_pow|) Σ_{cell} power_X(cell)`, where
     `power_X(cell)` is the fraction of the 2,000 worlds in which test X
     is **rejected by Holm**.
4. **Paired statistic.**
   - For each bundle,
     `Δ_w = (1/|𝒞_pow|) Σ_{cell} (R_{B,cell,w} − R_{A,cell,w})`, with
     `R` the Holm-rejection indicators.
   - `P_B − P_A = mean_w Δ_w`, and `SE_Δ = sd(Δ_w)/√2000` (ddof = 1).
   - Each `Δ_w ∈ [−1, 1]`, so all moments are finite.
5. **Lower bound.** `LB = (P_B − P_A) − t_{0.95, 1999}·SE_Δ` (Student-t).
   - **Zero SE:** if `SE_Δ = 0`, then `LB = P_B − P_A`.
   - **Non-finite values** are impossible by construction (bounded
     indicators). If one occurs: abort → **STOP**.
6. **Ordered challenger rule.**
   - If neither A nor B is eligible: **STOP**.
   - If exactly one is eligible, it is selected.
   - If both are eligible, the incumbent is A. **B replaces A iff
     `P_B − P_A ≥ 0.02` and `LB > 0`.** Equality at exactly 0.02 counts as
     meeting the margin; `LB = 0` exactly does **not** qualify, and A is
     kept.
   - If `𝒞_pow` is empty (no verified-alternative power cells), the score
     is undefined and A is kept by simplicity.
   - The **ranking** is the selected candidate, then the other eligible
     candidate. It is unique.
7. **Confirmation, single attempt.**
   - The selected candidate is rerun for every G1 and G2 cell on stage
     `confirm_size`, and every G4 cell on stage `confirm_cov`. These stages
     are disjoint from `select` and `cov_select` (§21).
   - It must PASS all of them, with zero aborts (G7).
   - **There is no fallback.** If confirmation fails: **STOP**. Any
     further attempt requires a committed amendment and full recalibration
     on new streams.
8. **Multiplicity accounting.**
   - Selection among (at most) two eligible candidates affects only the
     selection score.
   - Confirmation is one independent evaluation of a pre-identified
     candidate, so its pass/fail outcome carries no selection bias.
   - There is no repeated confirmation.
9. **Freeze.** The selected, confirmed candidate and all its parameters
   are committed before any real-data predictive computation.

---

## 15. Stop / go / inconclusive semantics and MDE (PROPOSED)

### 15.1 Definitions

| Term | Definition |
|---|---|
| Candidate-specific gates | G1 (size) and G2 (FWER) on stage `select`; G4 (coverage, including the 1% infinite/degenerate cap) on stage `cov_select`; and the candidate's own inference-computation checks (degenerate-statistic handling, quantile validity, NaN-freedom) |
| Global gates | G5 reproducibility; G6 numerical reliability of the shared forecasting pipeline; G7 no aborts; labelling of every mandatory truth cell; configuration validity (§12.7(B), mask draw rule, §12.7(D) check) |
| **Candidate FAIL** | The candidate fails any candidate-specific cell. It is **eliminated.** Other candidates are **not** affected. |
| **Candidate ELIGIBLE** | Passes every candidate-specific gate, while all global gates pass |
| **Global STOP** | Calibration or the experiment terminates. No selection, no results; an amendment is required. |
| **Mandatory INCONCLUSIVE** | A mandatory truth cell or coverage-truth cell is INCONCLUSIVE, or a mandatory world is NOT CONSTRUCTED. No selection and no GO; resolved only by a committed amendment and new streams. |
| **NO GO** | Real-data predictive evaluation is not permitted |
| **Exact E\* calibration requirement** | GO requires that every mandatory cell (§13.2) was run and passed on E* (as well as on D1 and D2), with E* byte-identical to the real-data inventory rerun (§17.4) |

### 15.2 Rules

| Situation | Outcome |
|---|---|
| Unexpected abort (any guard) in any stream | **Global STOP** |
| Abort in the real-data run | **Global STOP** (no results; failure log) |
| G5 or G6 failure | **Global STOP** |
| A mandatory label contradicts its intended class | **Global STOP** (design defect) |
| Configuration validity fails (cumulative log bound > 50; no valid mask within 1,000 draws; §12.7(D) floor check) | **Global STOP** before execution |
| A mandatory truth or coverage-truth cell INCONCLUSIVE; a mandatory world NOT CONSTRUCTED | **Mandatory INCONCLUSIVE** → no GO |
| A candidate fails a candidate-specific cell | **Candidate FAIL** (eliminated) |
| All selectable candidates (A and B) FAIL | **Global STOP** |
| The selected candidate fails its single independent confirmation | **Global STOP**, no fallback |
| Inventory not executed, or E* unavailable | **NO GO** |
| Inventory verdict NO GO (E* unsupported) | **NO GO** |
| Inventory verdict STOP-INTEGRITY | **Global STOP** (data review required) |
| Real-data inventory rerun not byte-identical to the calibrated E* | **NO GO** |
| Any real-data configuration not explicitly calibrated | **NO GO** (no interpolation) |
| Insufficient training history at real-data runtime (§5.2) | Abort before fitting → **Global STOP**. It should already have been a NO GO at inventory time. |
| QQQ panel QQQ-INFEASIBLE (§17.2(O)) | That QQQ replication panel is not run; SPY is unaffected |
| Power below target | GO permitted; report using the MDE wording below |
| Otherwise: all global gates pass, a selected candidate is confirmed and frozen, and the real configuration equals E* | **GO**: the retrospective SPY H1 evaluation on E* |

### 15.3 MDE and power reporting

- The MDE is defined only at **tested** ladder points: the smallest tested
  `r_ℓ`, among constructed levels labelled VERIFIED ALTERNATIVE, at which
  the mean Holm power reaches 0.80.
- **No interpolation, and no numerical lower or upper bound on the MDE,**
  is reported unless monotonicity of power along the ladder is
  demonstrated. Even then, only the bracketing tested points are reported.
- If 0.80 is not reached at any tested point, the report states exactly:

  **"80% power was not reached on the tested ladder; MDE is unresolved."**

**Three properties, kept distinct.**

| Property | Meaning |
|---|---|
| Statistically valid qualification | **Not achievable by simulation.** Calibration is evidence under the simulated DGPs and the §11.4 approximation. |
| Operational tolerance | The G1, G2 and G4 rules |
| Adequate practical power | G3; reported, not gated |

---

## 16. Computational feasibility (PROPOSED optimizations; same frozen procedure)

**Naive cost.** 12 panels × 45 steps × 2 models × (25 λ × 4 folds + 1)
= **109,080 ridge solves per nominal world**. Replication counts are
**not** reduced. Planned and unique world counts are in §21.2.

**Scientifically equivalent optimizations.** None changes the exact
procedure 𝒜.

1. **One shared world per replication** for all panels, ages and both
   assets.
2. **Forecasts computed once per world.** The `ŷ₀`, `ŷ₁` and d series are
   reused by every candidate, including the non-selectable C diagnostic.
3. **Common folds.** The global boundary table (§4.3) is shared by all
   panels and ages, and the Q, U and S columns by all ages.
4. **Cached sufficient statistics.** Prefix sums of `(1, x, y, xxᵀ, xy)`
   per panel, accumulated after subtracting a fixed per-panel shift (the
   first training row), give each Gram matrix in `O(p²)`. They are guarded
   by §6.3 and validated against two-pass computation.
5. **λ path.** One symmetric eigendecomposition per training set (p ≤ 4)
   gives all 25 λ at once: 5,400 batched p × p decompositions per nominal
   world instead of 109,080 solves.
6. **Batched inference.** Block prefix sums for the bootstrap; one fixed
   sign matrix per m for the C diagnostic.
7. **Deterministic parallelism.** Key-derived seeds; work units keyed by
   world index; integer counts, and float reductions in world-index order.
   Results are independent of worker count (G5).
8. **Common random numbers across tuning grid points** (§21.3).

**Equivalence testing.** The optimized implementation 𝒜̂ is the frozen
code (§6.7). A naive reference implementation (direct solves, two-pass
standardization) serves only as a test oracle, under the near-tie band and
tolerances of §5.3. No benchmarking is done yet.

---

## 17. Outcome-free feasibility inventory (PROPOSED specification; approved in principle; NOT executed)

**Status.** The project owner has granted **approval in principle** for a
future outcome-free inventory. This is **not** authorization to execute it
in this task.

**Execution requires all of:**

1. this protocol frozen and tagged;
2. the inventory code and its tests committed and reviewed;
3. an explicit execution instruction.

**Purpose.** Construct the exact real eligibility calendar E* (§13.1)
deterministically, without any outcome information. Because interpolation
is prohibited, GO is impossible without E*.

### 17.1 A. Input allowlist (exact)

| Input | Path | Allowed content | Integrity |
|---|---|---|---|
| Event table | `data/processed/event_response/event_response_v2.parquet` | **Column projection only:** `event_id`, `event_family`, `family_group`, `release_id`, `release_timestamp_utc`, `release_date_et`, `release_timestamp_minute_aligned`, `event_status`, `event_status_reason`, `surprise_std_status`, `symbol`. Plus **only the validity (null) bitmap** of `surprise_std`, via `pyarrow.compute.is_valid`. Its values are never converted to Python or NumPy objects, inspected, logged, aggregated or written. | File-byte SHA-256 recorded. The binding to the frozen content hash `a6f83a05be0699032dba64e1d712d8d5d6f132dcdf154db8e890fd571c049986` is verified at real-data time (§17.4). The inventory does not run content hashing over outcome columns. |
| Canonical bars | `data/interim/alpaca/sip/{SPY,QQQ}/1min/raw/{YEAR}.parquet`, years 2016–2026 | Columns `timestamp_utc` and `symbol` only | File-byte SHA-256 recorded; bound to the frozen market fingerprint `sha256:b4c6573e873774053183ecbe9a8a981431926795b8bcaaa9b6c440e7b654b1d7` at real-data time (§17.4) |
| Exception registry | `config/market_exceptions.yaml` | All entries (interval metadata only) | Content SHA-256 must equal `12ec83cfca55cf5ea9558d3db2fb903edb2e837e5c6a05207f508c415458df01`, as recorded in the frozen dataset metadata |
| Research configuration | `config/event_research.yaml` | `split.research_end` only | Must equal `2026-09-30`; file-byte SHA-256 recorded |
| M4 configuration | `config/m4_predictive_value_v1.yaml` (proposed path) | `N_min`, fold parameters, §17.2(O) thresholds | Committed at the protocol tag |

### 17.1 B. Forbidden inputs

- Bar columns `open`, `high`, `low`, `close`, `volume`, `vwap`,
  `transactions`, and anything derived from them.
- Every event-table column not listed in §17.1 A. This explicitly includes:
  - `actual`, `forecast`, `previous`, `revised_previous` and all
    `official_*`;
  - `surprise_raw`, `surprise_sign`, `numeric_surprise_direction` and
    `surprise_relative*`;
  - the **values** of `surprise_std`, `surprise_std_hist_*` and
    `surprise_std_n_history`;
  - every `*_ret`, every window `*_status` and every `*_coverage`;
  - every volume field;
  - every `baseline_*`, `expected_*` and `resid_*` field.
- `event_response_windows` and any other processed table.
- Any M3 or M4 output, prediction, loss, test statistic, p-value, effect
  size or power figure.

**Enforcement.**

- A reader-level allowlist: every parquet read passes an explicit column
  list, and a request for any other column raises, which means
  STOP-INTEGRITY.
- An M3-style isolation guard blocks every other data path.
- Both are tested before execution.

### 17.2 Executable specification

**C. Economic-release grouping.**

- In-scope families: `F = {CPI_MOM, CORE_CPI_MOM, NFP}`.
- Groups: `CPI = {CPI_MOM, CORE_CPI_MOM}`; `NFP = {NFP}`.
- Event rows (event × symbol) are reduced to events by `event_id`.
  Event-level fields must be identical across symbol rows; otherwise
  STOP-INTEGRITY.
- **Cluster key:** `release_timestamp_utc`, as a UTC instant;
  `cluster_id` is its ISO-8601 form. The UTC normalization of `release_id`
  must equal the cluster key; otherwise STOP-INTEGRITY.

**D. Complete 66-bar check.** For cluster instant τ and symbol s, the
required bar starts are `{τ + k min : k = −31, …, 34}` (66 timestamps). The
bar window is complete if and only if every required timestamp occurs
exactly once among the symbol's `timestamp_utc`.

**E. Precedence (identical to PD §D.6).** For the window
`[τ − 31 min, τ + 35 min)`, the first failure wins:

1. `provisional`: the NY date of `τ + 34 min` is after `2026-09-30`;
2. `provider_gap_in_window`: a registry entry of class `provider_gap` or
   `temporary_fetch_failure`, applicable to s, intersects the window;
3. `exchange_closed`: an `exchange_closed` entry intersects;
4. `halt_or_no_trade_in_window`: a `market_wide_halt` or
   `legitimate_no_trade_interval` entry intersects;
5. `insufficient_market_window`: any of the 66 bars is missing;
6. otherwise `valid`.

"Intersects" means a non-empty overlap of half-open intervals.

**F. Duplicates and invalid timestamps.**

| Condition | Outcome |
|---|---|
| Duplicate `timestamp_utc` within a symbol | STOP-INTEGRITY |
| Timezone-naive or non-minute-aligned bar timestamp | STOP-INTEGRITY |
| In-scope event with null `release_timestamp_utc`, or `release_timestamp_minute_aligned` false | **UNPLACEABLE**: recorded with its reason, excluded from `𝒦`, never eligible |
| Two in-scope events with the same family and the same instant | STOP-INTEGRITY |
| One instant carrying both a CPI-group and an NFP event | Unsupported structure → **NO GO** |

**G. Shared CPI/Core CPI handling.**

- Both families' events at one instant form one cluster.
- One bar-window status per (cluster, symbol) is shared by both families
  and all ages.
- **Family eligibility per (cluster, family):**
  `family_ok = (event_status == "usable") ∧ (surprise_std_status == "ok") ∧ is_valid(surprise_std)`.
  This is the frozen `filters.usable_std_surprise` rule, with the third
  conjunct evaluated on the validity bitmap only.
- If a cluster lacks one CPI family, that family has no observation there.

**H. SPY/QQQ masks.** Bar status is computed separately per symbol.

`panel_ok(c, f, s) = family_ok(c, f) ∧ (bar_status(c, s) == valid)`.

**I. Common support across ages.** The 66-bar window contains every feature
and target window of every age (§2.3). `panel_ok` is therefore the
common-support membership for all four ages simultaneously.

**J. Calendar rules.**

- `𝒦` = the clusters of all placeable in-scope events with NY date
  ≤ 2026-09-30, ordered by instant. The start is the earliest placeable
  event; no other lower bound is imposed.
- **Evaluation steps:** clusters in `𝒦` with instant
  ≥ `T_E = 2023-01-01T05:00:00Z` (= 2023-01-01 00:00 America/New_York).
- **Training rows** for panel (f, s) at step c: clusters with `panel_ok`
  and instant < instant(c).
- The panel predicts at c if and only if `panel_ok(c, f, s)`.

**K. Inner-validation feasibility.**

- Boundaries: as in §4.3, computed from `𝒦` restricted to each group.
  Scheduled means placeable.
- For every panel, at every step where it predicts:
  - `n_train ≥ 24`;
  - `|T_1| ≥ 12`;
  - `|V_k| ≥ 2` for k = 1, …, 4 (§5.2–§5.3).

**L. Canonical output schema.** Outputs contain only identifiers,
timestamps, dates, integers, booleans and reason codes. **There are no
floating-point values.**

| File | Columns (in order) | Row order |
|---|---|---|
| `calendar.csv` | `cluster_id`, `instant_utc`, `group`, `ny_date`, `families_present`, `is_eval_step` | instant |
| `unplaceable.csv` | `event_id`, `event_family`, `reason` | family order, then `event_id` |
| `bar_status.csv` | `cluster_id`, `symbol`, `status` | instant, symbol order |
| `family_status.csv` | `cluster_id`, `event_family`, `event_id`, `family_ok`, `reason` | instant, family order |
| `panel_eligibility.csv` | `cluster_id`, `event_family`, `symbol`, `panel_ok` | instant, family order, symbol order |
| `boundaries.csv` | `step_cluster_id`, `group`, `block`, `block_start_utc`, `block_end_utc` | instant, group order, block |
| `counts.csv` | `event_family`, `symbol`, `step_cluster_id`, `n_train`, `n_fold1_train`, `n_val_1`, `n_val_2`, `n_val_3`, `n_val_4`, `contract_ok` | family order, symbol order, instant |
| `panel_summary.csv` | `event_family`, `symbol`, `n_eval`, `n_train_first_step`, `min_n_train`, `min_fold1_train`, `min_val_block`, `contract_ok`, `n_eval_ok`, `panel_verdict` | family order, symbol order |
| `manifest.json` | Inputs (path, byte SHA-256, verified content hashes), code fingerprint, protocol tag and commit, parameters, per-output SHA-256, `estar_fingerprint`, `estar_id`, `verdict`, `verdict_reasons` | Keys sorted |

**Reason codes.**

- Family: `usable`, `event_status:<value>`, `surprise_std_status:<value>`,
  `surprise_std_null`.
- Bar: the §17.2 E codes.
- `families_present`: the families in family order, joined with `;`.

**M. Deterministic sorting and serialization.**

- **CSV:**
  - UTF-8 without BOM; LF line endings; comma separator; one header row.
  - No quoting: identifiers contain no comma, quote or newline, which is
    asserted.
  - Booleans `true`/`false`; base-10 integers without padding.
  - Timestamps `YYYY-MM-DDTHH:MM:SSZ`; dates `YYYY-MM-DD`.
- **Orders:**
  - family: `CPI_MOM` < `CORE_CPI_MOM` < `NFP`;
  - symbol: `SPY` < `QQQ`;
  - group: `CPI` < `NFP`;
  - remaining ties broken by `cluster_id` string.
- **JSON:** UTF-8, keys sorted, 2-space indentation, LF, trailing newline,
  no NaN or Infinity.
- **Purity.** Outputs are a pure function of the allowlisted inputs, the
  code and the frozen configuration. A rerun is byte-identical.

**N. SHA-256 fingerprints.**

- **Inputs:** file-byte SHA-256 of every file read; the registry content
  SHA-256 is verified.
- **Outputs:** SHA-256 of each file's exact bytes.
- `estar_fingerprint` = SHA-256 of the UTF-8 text made of lines
  `<file>\t<sha256>\n`, for `bar_status.csv`, `boundaries.csv`,
  `calendar.csv`, `counts.csv`, `family_status.csv`,
  `panel_eligibility.csv`, `panel_summary.csv` and `unplaceable.csv`,
  sorted by file name.
- `estar_id` = `Estar-v1-` + the first 16 hex characters of
  `estar_fingerprint`.
- Code fingerprint: pattern-based, as M3 `provenance.py`.

**O. Verdicts (explicit numerical criteria).**

| Verdict | Criterion | Consequence |
|---|---|---|
| **STOP-INTEGRITY** | Any §17.2 F integrity condition; a registry content hash mismatch; `research_end ≠ 2026-09-30`; a forbidden-column request; a `release_id`/cluster mismatch; inconsistent event-level fields | Inventory invalid. Nothing proceeds; separate data review. |
| **NO GO** | A cluster with both groups; **or**, for any **SPY** panel: `n_eval < 24`, or, at any step it predicts, `n_train < 24`, `\|T_1\| < 12` or any `\|V_k\| < 2` | E* unsupported. The primary experiment cannot proceed without a documented amendment. |
| **QQQ-INFEASIBLE** (per QQQ panel) | The same numerical criteria, applied to a QQQ panel | That QQQ replication panel is not run; SPY is unaffected |
| **GO-ELIGIBLE** | None of the above | E* is constructed (§17.3) |

**Threshold provenance (all PROPOSED).**

- 24 = `N_min` (§5.1).
- 12 = the first-fold minimum (§5.1).
- 2 = the validation-block minimum (§5.3).
- `n_eval ≥ 24` ties the evaluation minimum to `N_min`. It gives HAC t
  references with at least 23 df.
- It does **not** guarantee at least 8 bootstrap blocks: the minimum over
  n ≥ 24 is 7, at n = 28 (§10 exact table). Revision 4's
  "at least 8 blocks" statement is withdrawn.
- The threshold itself is unchanged.

No threshold depends on a reviewer's judgement.

### 17.3 Deterministic mapping: inventory → E*

`E* = Φ(inventory outputs, frozen M4 configuration)`. Φ has no free
parameters and leaves no researcher discretion.

| E* component | Source |
|---|---|
| Sorted global economic-release calendar; exact UTC instants; groups; shared clusters | `calendar.csv` |
| Panel eligibility flags | `panel_eligibility.csv` |
| Configuration masks | Bar mask = `bar_status.csv` (`status == valid`); family mask = `family_status.csv` (`family_ok`) |
| Common-support evaluation membership | `panel_ok ∧ is_eval_step` |
| Per-panel training histories | For panel (f, s) and step c: `{c' : panel_ok(c', f, s) ∧ instant(c') < instant(c)}`; counts in `counts.csv` |
| Shared outer boundaries | The evaluation-step instants in `calendar.csv` |
| Shared inner-validation boundaries | `boundaries.csv` |
| Training and evaluation counts | `counts.csv`, `panel_summary.csv` |
| Regimes and N4 offsets for calibration | Each cluster's NY month (§12.1(c)) |
| Calendar fingerprint; configuration identifier | `estar_fingerprint`; `estar_id` |

- **Excluded dependencies.** E* does not depend on returns, surprise
  magnitudes, future price movements, prediction performance, statistical
  significance or real-data power. None of these is an input (§17.1).
- **Prohibited uses.** The inventory and E* are never used to choose or
  change features, decision ages, the prediction horizon, the loss, the
  models, families, assets, thresholds or any other frozen design element.
  Any such change requires a separately documented amendment.
- **Unsupported E\*** (verdict NO GO) → **NO GO.**

### 17.4 GO binding at real-data time

Before any predictive computation, the real-data runner:

1. reruns the frozen inventory code on the same inputs. All outputs must
   be byte-identical to the stored inventory, and `estar_fingerprint` must
   equal the calibrated E*'s;
2. verifies the input file-byte hashes recorded by the inventory;
3. verifies the frozen content hashes (event table `a6f83a05…`, market
   dataset `b4c6573e…`) with the existing M2 routines. The real-data
   runner, unlike the inventory, is permitted to read the data.

Any mismatch → **NO GO.**

---

## 18. Holdout integrity (FROZEN, PD §K.1)

| Kind | Status |
|---|---|
| A. Retrospective walk-forward evaluation | The initial experiment; out-of-sample only with respect to model fitting |
| B. Scientific holdout | **Not available.** M3 examined the whole period, so results are labelled "not an untouched holdout". |
| C. Prospective validation | **Obligatory future work.** Starts after the design freeze, the capture-protocol freeze and the start of capture. Requires a pre-release forecast snapshot, the initial actual, acquisition timestamps, publication timestamps where available, bar arrival timestamps and the bar correction history. Releases after 2026-09-30 are not automatically prospective. **Not implemented.** |

---

## 19. Multiplicity and secondary analyses (FROZEN)

- **H1** is the only confirmatory family: Holm over the 12 SPY tests.
- **QQQ** is a separate secondary replication with its own Holm, never
  pooled. QQQ calibration diagnostics from the shared worlds are reported
  descriptively and are not gates.
- **MAE** is a secondary descriptive analysis on the same predictions.
- **G1 versus F0** is descriptive.
- **H2** is not tested; **H3** is deferred.
- **No additional** model, feature, λ, loss or inference search.
- **Correlated hypotheses.** Rejections for CPI and Core CPI at the same
  age largely reflect the same price paths and are not independent
  confirmations. Patterns across ages are not age effects. Dependence is
  not assumed to be positive.

---

## 20. P2 backlog

**M4-P2: Temporal Dependence Analysis.** Priority **P2**, outside the
initial experiment, not implemented. Its scope is unchanged (PD §M):

- observation length;
- time since release;
- observation lag;
- Pearson and Spearman correlation;
- autocorrelation;
- cross-correlation;
- mutual information;
- overlapping versus non-overlapping windows;
- release-level dependence;
- market-state effects.

---

## 21. Randomness and reproducibility (PROPOSED)

**Seed derivation.** Following the M3 convention:

`seed = first 8 bytes (big-endian) of SHA-256("m4_predictive_value|v1|" + "|".join(parts))`

- The generator is `PCG64(SeedSequence(seed))`.
- Every part is converted with `str()` and must not contain `|` (asserted).
- There is no global RNG.
- Each DGP **component** (`surprise`, `vol`, `regularizer`, `innov`,
  `jump`, `re_select`) has its own generator. Draws of one component are
  therefore invariant to changes in another.

### 21.1 Stream identities

| Stage | Task | DGP key | Inference key |
|---|---|---|---|
| `tune_nb` | NB multiplier tuning | `("dgp", "tune_nb", W, E, w, component)` | none |
| `tune_pn` | PN multiplier tuning | `("dgp", "tune_pn", W, E, w, component)` | none |
| `tune_pw` | PW ladder tuning; **one run serves all four levels** | `("dgp", "tune_pw", "PW", E, w, component)` | none |
| `truth` | Ground-truth classification of every classified (W, E) | `("dgp", "truth", W, E, w, component)` | none |
| `select` | Selection-phase size and FWER (G1, G2) | `("dgp", "select", W, E, w, component)` | `("inf", "select", W, E, w, candidate, test_id)` |
| `cov_select` | Selection-phase coverage (G4) | `("dgp", "cov_select", W, E, w, component)` | `("inf", "cov_select", …)` |
| `power` | Power scoring and MDE (G3) | `("dgp", "power", W, E, w, component)` | `("inf", "power", …)` |
| `confirm_size` | Single confirmation of G1 and G2 | `("dgp", "confirm_size", W, E, w, component)` | `("inf", "confirm_size", …)` |
| `confirm_cov` | Single confirmation of G4 | `("dgp", "confirm_cov", W, E, w, component)` | `("inf", "confirm_cov", …)` |
| `re` | Sensitivity world RE | `("dgp", "re", "RE", "D1", w, component)` | `("inf", "re", …)` |
| `diag` | CD diagnostic | `("dgp", "diag", "CD", E, w, component)` | `("inf", "diag", …)` |
| `mask` | Mask draws | `("mask", E, symbol, group, j)` | none |
| `repro` | **Not a stream.** Exact reruns of `select` keys | Identical to `select` | Identical to `select` |
| Real data | Bootstrap randomness | none | `("realdata", candidate, test_id)` |

**Key rules.**

- DGP keys never contain the candidate, test ID, multiplier m or grid
  index.
- Distinct stage labels give distinct SHA-256 inputs. **Every pair of
  stages is therefore independent**, up to negligible hash collision.
- The C diagnostic uses exact enumeration and needs no randomness.

### 21.2 Planned versus unique world counts (arithmetic, not a benchmark)

| Stage | Unique primitive worlds | Pipeline runs |
|---|---|---|
| `tune_nb` | 5,000 × 2 world types × 3 configurations = 30,000 | × 15 grid points = 450,000 |
| `tune_pn` | 5,000 × 2 × 3 = 30,000 | × 21 = 630,000 |
| `tune_pw` | 5,000 × 1 × 3 = 15,000 | × 21 = 315,000 |
| `truth` | 20,000 × 37 (W, E) pairs = 740,000 | 740,000 |
| `select` | 10,000 × 8 world types × 3 = 240,000 | 240,000 |
| `cov_select` | 2,000 × 3 × 3 = 18,000 | 18,000 |
| `power` | 2,000 × 6 × 3 = 36,000 | 36,000 |
| `confirm_size` | 240,000 | 240,000 |
| `confirm_cov` | 18,000 | 18,000 |
| `re` | 10,000 | 10,000 |
| `diag` | 2,000 × 3 = 6,000 | 6,000 |
| `repro` | 0 (reruns of `select`) | 100 × 24 (W, E) = 2,400 |
| **Total** | **1,383,000** | **2,705,400** |

### 21.3 Intentional reuse (documented; never described as independent)

1. **Within a stage,** every candidate, all 12 SPY tests and the QQQ tests
   share each world (common random numbers). This is required for joint
   FWER, and for paired candidate comparison.
2. **Tuning** uses common random numbers across grid points. The four PW
   ladder levels are selected from **one** `tune_pw` run.
3. **`repro`** reruns `select` worlds exactly. It checks determinism; it
   provides no independent evidence.
4. **Coverage** compares `cov_select` intervals with the `truth` estimate.
   These come from different, independent stages.
5. **Masks** are fixed across the worlds of a configuration, which is the
   fixed-calendar estimand (§12.2).

**Independence that is required, and provided by distinct stage labels:**

- `truth` ⟂ every `tune_*`;
- `confirm_size` ⟂ `select`;
- `confirm_cov` ⟂ `cov_select`;
- `power` ⟂ `select`;
- every qualification stage ⟂ `truth`.

### 21.4 Other reproducibility items

| Item | Specification |
|---|---|
| Code | New package `src/research/predictive_value/`. The frozen `src/research/information_decay/` is untouched. |
| Isolation | Calibration and inventory run under isolation guards. Real-data runners verify the frozen tags, configs and library before running. |
| Configs | `config/m4_predictive_value_v1.yaml` and `config/m4_predictive_value_calibration_v1.yaml`, committed before use. They contain every §22 parameter, the computed K, the §12.7 bounds, the §12.7(D) floor check and the boundary-table hash. |
| Data fingerprints (existing, frozen) | Market dataset `sha256:b4c6573e873774053183ecbe9a8a981431926795b8bcaaa9b6c440e7b654b1d7`; `event_response_v2` content `a6f83a05be0699032dba64e1d712d8d5d6f132dcdf154db8e890fd571c049986`; exception registry content `12ec83cfca55cf5ea9558d3db2fb903edb2e837e5c6a05207f508c415458df01`. All future file hashes are computed at run time; none is stated here. |
| Model versions | `m4-ridge-F0-v1` and `m4-ridge-F1-v1`, plus a pattern-based implementation fingerprint |
| Outputs | Observation table, test table, inventory (§17.2 L), boundary table, metadata with per-file SHA-256, calibration cell tables (§13.3 fields), truth table (§11.4–§11.5 with diagnostics) and coverage table (§13.4 fields) |
| Logs | An audit log, and a failure log of every abort with diagnostics. An aborted run produces no result tables. |
| Independent review | Required at each step: (1) this protocol, including the §12.7(C) proof sketch; (2) the inventory code and its execution instruction; (3) the inventory results and E*; (4) the calibration configuration with K, bounds and floor checks, before execution; (5) truth, calibration, selection and confirmation results, before the real-data freeze; (6) the real-data results. Reviewers reproduce outputs byte for byte. |

---

## 22. Decision table

| Parameter | Proposed value | Rationale | Freeze deadline | Calibration requirement | Status |
|---|---|---|---|---|---|
| Families, assets, ages, Δ, target, features, losses, ridge F0/F1, S penalized, intercept, same grid and budget, largest-λ tie, forward-chaining folds, abort rule, H1 and Holm, H2 and H3 status, evaluation period, retrospective availability assumptions, prospective obligation, M4-P2 | — | — | — | — | FROZEN BY M4 PROBLEM DEFINITION |
| Estimand `ΔL = E[L0 − L1]` (unconditional) | — | §1, §11.4, §12.0 | — | — | FROZEN BY M4 PROBLEM DEFINITION |
| Candidate set {P1, P2, P3} | A and B eligible; C NOT READY | — | — | — | FROZEN BY M4 PROBLEM DEFINITION (set); status PROPOSED |
| Global calendar and boundary table | §4.3, assertions (a)–(f) | Cluster integrity | Protocol freeze | G7 | PROPOSED |
| `N_min`; first-fold minimum; validation-block minimum; K = 4 folds | 24; 12; 2; 4 | §5.1–§5.3 | Before calibration | D2, E* | PROPOSED |
| Near-tie handling and oracle band | Implementation tie tolerance `1e-12`; oracle near-tie band `1e-9`; prediction tolerance `1e-10` | §5.3 | Before calibration | Oracle tests | PROPOSED |
| λ convention and grid | §6.1, §6.4 | — | Before calibration execution | G6 | PROPOSED |
| Standardization guard | `SD ≤ max(1e-12, 1e-4·\|mean\|)` → abort; ddof = 0 | §6.3 | Before calibration | G7 | PROPOSED |
| Condition-number guard; eigenvalue check | `1e12`; eigenvalues ≥ λ/2 | §6.6, §12.7(B) | Before calibration | G6, G7 | PROPOSED |
| HAC L rule; ℓ rule; B = 1,999; extended-real quantiles | §10 | — | Before calibration | G1, G2, G4 | PROPOSED |
| Ground truth | `R_truth` = 20,000; G = 50; γ = 0.001; K = 444; split-half rule; approximate labels | §11.4–§11.5 | Before truth computation | — | PROPOSED |
| Synthetic calendars | D1 and D2 HYPOTHETICAL on abstract time; `q = 0.10`; ceiling; mask cap j ≤ 999; regime offsets −34/−12 | §12.1–§12.2 | Before calibration | — | PROPOSED |
| RE sensitivity | D1; evaluation-period informative masks; 5 slots | §12.2 | Before calibration | Reported only | PROPOSED |
| Surprise generators | TN[−4, 4], `ρ_S = 0.6`, `Tt₃` on [−6, 6]; N4 `g = 0.4` with golden-ratio offsets (amplitude g/8) | §12.3 | Before calibration execution | §12.7(D) floor check | PROPOSED |
| Volatility | `σ_x = 0.4`, `φ_v ∈ {0, 0.8}`, `V_max = 1.5`, `Δv`, `A_h = 3`, `κ_h = 5` | §12.4 | Before calibration execution | §12.7(A) | PROPOSED |
| Innovations and jumps | TN[−6, 6] / `Tt₃` on [−8, 8]; `ρ_a = 0.9`; `ρ_m ∈ {0, 0.1}`; 50 warm-up minutes; `p_J = 0.02`; `J_max = 0.01` | §12.4 | Before calibration execution | §12.7(A) | PROPOSED |
| Per-cluster regularizers | `a_Q = 1e-4`, `b = 0.25`, `a_M = 5e-4` | §12.4; integrability §12.7(C) | Before calibration execution | §12.7(C) review | PROPOSED |
| Drift | `σ_base` 5e-4 / 6e-4; κ ∈ {0, 2}; ω = (0.5, 0.5); `λ_s` 1.0 / 1.2; `ρ_r` | §12.5 | Before calibration execution | — | PROPOSED |
| Exponent guard | `30·B_pre + 35·B_post ≤ 50` (currently 9.709) | §12.7(B) | Before calibration execution | Config validity | PROPOSED |
| World types and kernels; grids; R_tune; NB / PN / ladder rules; empty-grid rule | §12.6 | — | Before calibration | Truth labelling | PROPOSED |
| Configurations and domain | D1, D2 (hypothetical) and E* (exact); no interpolation | §13.1 | Before calibration | All gates | PROPOSED |
| Size and FWER rule | 558/10,000 (≈ 6% operational tolerance, not a 5% certificate) | M3 consistency; may only be tightened, before calibration | Before calibration | G1, G2 | PROPOSED |
| Coverage rule | `N_rob ≥ 1,870/2,000` by exact sweep (§13.4); ≤ 20 infinite or degenerate | — | Before calibration | G4 | PROPOSED |
| Power ladder and MDE | r ∈ {0.5, 1, 2, 4}%; 0.80; tested points only | §12.6, §15.3 | Before calibration | G3 | PROPOSED |
| Selection | §14: equal weights, world bundles, Student-t bound, margin 0.02, single confirmation | — | Before calibration | G8 | PROPOSED |
| Stop/go semantics | §15 | — | Protocol freeze | — | PROPOSED |
| Optimizations and equivalence | §16, §5.3 | — | Before calibration | G5, oracle tests | PROPOSED |
| Inventory specification and Φ | §17 (approved in principle; not executed) | — | Before any inventory run | E* | PROPOSED |
| Inventory thresholds | `n_eval ≥ 24`; `n_train ≥ 24`; `\|T_1\| ≥ 12`; `\|V_k\| ≥ 2` | §17.2 O | Before any inventory run | — | PROPOSED |
| Seeds, stages, IDs, paths, reporting units, Holm tie order | §4, §8, §9, §21 | — | Protocol freeze | G5 | PROPOSED |

**Open scientific issues (non-blocking; disclosed).** None requires
changing the frozen design.

1. **Proof-sketch status.** The integrability proposition (§12.7(C)) is a
   proof sketch, with constants left symbolic. It needs independent
   mathematical review before calibration. Condition C7 (the N4 CPI/Core CPI
   floor on E*) can only be verified after the inventory. It is pending,
   not passed.
2. **Approximate ground truth.** The labels are approximate (§11.4–§11.5),
   with no finite-sample guarantee at Bonferroni tails.
   - Error type A (alternative labelled null) is conservative.
   - Error type B (null labelled alternative) can make partial-null FWER,
     power and selection **anti-conservative** (§11.5).
   - An operational PASS is conditional on the classification procedure.
3. **Implementation versus exact procedure.** Rounding and near-tie λ
   choices are controlled by oracle tests, not by a proof (§12.0(E)). The
   probability of a guard firing is bounded only symbolically, and any
   firing STOPs.
4. **Real-data well-definedness.** The frozen estimand includes failure
   handling (PD §F.1). In synthetic DGPs, failure is a null event (§12.0).
   For the unknown real-data process, the same is an assumption. The abort
   rule ensures that no conditioned estimate is ever reported.
5. **The regularizers** (§12.4) are a calibration device. Their effect on
   the realism of the feature distributions is a design judgement subject
   to review.

**Proposed sequence.**

1. Targeted review of this revision, including independent review of the
   §12.7(C) proof sketch.
2. Protocol freeze: commit and tag.
3. Implement the inventory and the pipeline under isolation.
4. Review of the inventory code, then an execution instruction.
5. Run the inventory, giving E*, or a NO GO.
6. Calibration configuration review (K, bounds, floor checks).
7. Tuning.
8. Truth labelling.
9. `select` and `cov_select`.
10. Selection.
11. `confirm_size` and `confirm_cov`.
12. Stop/go.
13. Freeze the selected procedure.
14. Retrospective real-data H1 evaluation on E*.
15. Independent review.
