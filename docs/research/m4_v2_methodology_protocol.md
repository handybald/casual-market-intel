# M4-v2 Methodology Protocol

| Field | Value |
|---|---|
| Status | **READY TO FREEZE.** Frozen by the annotated tag `m4-v2-methodology-protocol` (§AH) on the commit that contains this text. Implements `docs/research/m4_v2_research_problem_definition.md` (READY TO FREEZE; tag `m4-v2-problem-definition`). Nothing is implemented, run or estimated. |
| Governing design | M4-v2 Problem Definition; M4-I2-D8-R1; M4-I2-D8-R2; approved corrections R2-C1, R2-C2 and R2-C3; owner decisions on designs A′ and B |
| Inherits | M4-v1 methodology (`m4-methodology-protocol-v1` → `f7731b0f4453a01ca67b5f243de4cd07ae69a94e`) §4–§16 and §18–§21, unchanged except where stated |
| Status labels | **INHERITED**: identical to M4-v1, including its FROZEN or PROPOSED status. **V2**: introduced by this protocol, to be frozen with it. |
| Provenance status | Historical acquisition assumptions P-1 and P-2 are **SUPPORTED BUT NOT PROVEN** (Appendix P1). The provenance acceptance policy is decided: **Alternative C, a new versioned snapshot (Appendix P4), is APPROVED** (Appendix P3). Alternatives A and B are not adopted. |
| Acquisition contract | The D10-R1 contract in Appendix P4: 250 NYSE-session clusters × {SPY, QQQ} = 500 logical intervals, the request and operational parameters, the transport-error policy, strict all-500 snapshot verification, and the identifier `alpaca-sip-m4v2-acq-v1`. **APPROVED** (project owner, 2026-10-18). |
| Approval and freeze status | Alternative C: **APPROVED**. D10 operational policy: **APPROVED**. Scientific methodology (milestone 1): **READY TO FREEZE**. Acquisition implementation: **NOT AUTHORIZED**. Real API execution: **NOT AUTHORIZED**. Stage-A code/config fingerprints (milestone 2): **PENDING IMPLEMENTATION**. Stage-B dataset fingerprint (milestone 3): **NOT YET AVAILABLE**. See Appendix P4.0. |

**Notation.**

- All times are UTC instants.
- Minute offsets are integers.
- A bar region written `[a, b]` (inclusive offsets) denotes the half-open
  time interval `[τ + a min, τ + (b + 1) min)`.

---

## A. Frozen M4-v1 dependencies

**INHERITED without change:**

- the event table and S;
- the unplaceable-event rules;
- the global calendar 𝒦 and the boundary algorithm (v1 §4.3);
- the training protocol (v1 §5);
- ridge and preprocessing (v1 §6);
- the evaluation-population structure (v1 §7);
- the loss (v1 §8);
- the H1 family (v1 §9);
- the inference candidates (v1 §10);
- the calibration machinery (v1 §11–§16), extended only as in AF;
- holdout integrity (v1 §18), multiplicity (v1 §19) and reproducibility
  (v1 §21).

**Replaced:**

- v1 §2 (feature contract);
- the eligibility parts of v1 §3 (the target formula is kept);
- v1 §17.2 D, E and I (the 66-bar check, its precedence and common
  support).

**Read-only M4-v1 references.** These are never modified.

| Artifact | SHA-256 |
|---|---|
| run-01 `calendar.csv` | `9456d03e436348d3a7d222dce28e8e0466904884e4ec8404ae3ce45aa65da2b1` |
| run-01 `unplaceable.csv` | `32cd00c6b66560ca8050234df0cc0f89da1e91e672bcc0396a9d975a3473ffd5` |
| run-01 `family_status.csv` | `38f8b9f1e8ec1ed9a8741f9af9449c68a97643b5f095f518dab9cf01b202144e` |
| run-01 `boundaries.csv` | `00fea2286b648ea442817ee47645fe2d21028b7acbda4592f578fddd500a63a8` |
| run-01 `bar_status.csv` | `cea9be0bf29ab186c41af3950d0211d946aaf4c3f1eb0b16e5511eb992e40b8b` |
| run-01 `manifest.json` | `bf1f3b0bf8cf90a36d031fe818a968b9d635655d2a5539cebdc700f1f7aa4f71` |

## B. Input data identities and provenance (V2)

| Input | Allowed content | Identity binding |
|---|---|---|
| Event table (v1 §17.1 A) | v1 column projection and the validity bitmap only | Byte SHA-256; content hash `a6f83a05be0699032dba64e1d712d8d5d6f132dcdf154db8e890fd571c049986` at real-data time |
| Canonical bars: the **bound data snapshot** designated by the approved provenance policy (Alternative C, APPROVED; Appendix P3). Policy B: the historical `data/interim/alpaca/sip/{SPY,QQQ}/1min/raw/{2016..2026}.parquet`. Policy C: the new versioned snapshot `alpaca-sip-m4v2-acq-v1` of Appendix P4, under `data/interim/alpaca-sip-m4v2-acq-v1/`, eligible only with the verdict VERIFIED (Appendix P4.6). | `timestamp_utc` and `symbol` only. `raw_artifact_checksum` only if the provenance chain of §M (policy B) or Appendix P4 (policy C) requires it. | Policy B: the 22 file SHA-256 values bound in the M4-I2-C3 timestamp-audit authorization; dataset fingerprint `sha256:b4c6573e873774053183ecbe9a8a981431926795b8bcaaa9b6c440e7b654b1d7`. Policy C: the Stage B snapshot identities of Appendix P4.8 (the manifest and the final dataset fingerprint bound to `alpaca-sip-m4v2-acq-v1`), generated after acquisition. |
| Exception registry, `config/market_exceptions.yaml` | All entries | Content SHA-256 `12ec83cfca55cf5ea9558d3db2fb903edb2e837e5c6a05207f508c415458df01`. Unchanged; never edited for M4-v2. |
| NYSE calendar | `pandas_market_calendars` NYSE calendar | Library version 4.6.1, bound |
| Policy B only. Fetch-provenance snapshot: `data/manifests/fetch_manifest.json` and the validation reports it references. | Entry metadata only: key, start, end, status, rows, checksum, error text, known exception ids | Byte SHA-256 frozen at implementation freeze (implementation-time item) |
| Policy C only. The snapshot's Stage B records: the HTTP attempt log, the logical-interval verification record and the immutable snapshot manifest (Appendix P4.7, P4.8) | Interval, attempt and page metadata only; no price-bearing content | The Stage B identities, generated after acquisition from the actual artifacts and bound once verified (Appendix P4) |
| Research configuration | `split.research_end` = 2026-09-30 | As v1 |
| M4-v1 run-01 artifacts (§A) | Read-only, for reconciliation | The §A hashes |

**Inventory input allowlist.** From the event table, the inventory reads
only the v1 projection and the **validity bitmap** of `surprise_std`.
Numerical S values are not an inventory input (§AE). They are used only by
the separately authorized post-inventory diagnostics of §AE2.

**Forbidden:**

- every input forbidden by v1 §17.1 B;
- any bar price, volume, VWAP or trade-count column;
- any trade-pilot trade metadata;
- any model output.

## C. Release-cluster calendar (INHERITED)

- 𝒦 is the chronologically ordered set of placeable in-scope release
  instants with NY date ≤ 2026-09-30 (v1 §17.2 J).
- The cluster key, and the sharing of clusters between CPI and Core CPI,
  follow v1 §17.2 C and G.
- **Assertion.** The M4-v2 `calendar.csv` and `unplaceable.csv` must be
  byte-identical to the run-01 files. Otherwise STOP-INTEGRITY.

## D. NYSE calendar and session definition (V2, R2-C2)

- `d(τ)` is the America/New_York calendar date of τ.
- `session(d)` is true if and only if d is a trading date of the frozen
  NYSE calendar (version 4.6.1).
- Session start: `σ(τ)` = 04:00 America/New_York on `d(τ)`.
- Non-session release dates (Good Friday) are outside the population (§X).
- **The exception registry is not modified to record them.**

## E. Exact minute-index convention (V2)

- Bar start: `s(k) = τ + 60·k` seconds.
- Bar `b(k)` covers `[s(k), s(k) + 60 s)` and is complete at `s(k + 1)`.
- "The price at instant k" means the price available at `τ + k` minutes. It
  may use only bars `j ≤ k − 1`.
- Window offsets: `k ∈ K_ext = {−35, …, 34}`.

## F. Observed bar existence and validity (V2)

- **Existence.** `E(k) = 1` if and only if exactly one row with
  `symbol = s` and `timestamp_utc = s(k)` exists in the bound file for the
  year of `s(k)`.
- **STOP-INTEGRITY** on any of:
  - more than one such row;
  - a timezone-naive or non-minute-aligned timestamp;
  - a `symbol` mismatch;
  - a bar whose NY date differs from its file's expected year or date.
- `C(k)` is the close of an existing bar. It is read only by the real-data
  runner, never by the inventory.
- A missing bar is never filled, interpolated, or treated as a zero return
  or zero volume.

## G. Extended observation window [−35, +34] (V2)

- Offsets −35 … −32 (07:55–07:58 ET) are examined **only** as lookback for
  `R₋₃₀` (§H) and the start of the U* chain (§Q), and only down to the bar
  actually used.
- These four minutes must satisfy §F and the provenance conditions of §M
  like every other minute.
- The existence of a source file is never taken as proof of coverage.

## H. As-of price reference (V2)

For instant k and bound G ∈ {0, 4}:

- `j*_G(k) = max { j : k − 1 − G ≤ j ≤ k − 1, E(j) = 1, s(j) ≥ σ(τ) }`.
- `P^G(k) = C(j*_G(k))` if `j*_G(k)` exists. Otherwise `P^G(k)` is
  undefined.

The two references used are:

- `R₀^G = P^G(0)`, which uses bars in `[−1 − G, −1]`;
- `R₋₃₀^G = P^G(−30)`, which uses bars in `[−31 − G, −31]`.

No reference may cross a registered exception. This is enforced by §L over
the region `F ∪ L_G`.

## I. Observation age (V2)

- Bar age: `g_G(k) = (k − 1) − j*_G(k) ∈ {0, …, G}`.
- Clock age: within `(g, g + 1]` minutes.
- Age is recorded for every observation as a provenance and diagnostic
  variable. It is **never a model input**.

## J. Primary G = 4 rule (V2)

- Design **C** uses G = 4. **Design C is the sole confirmatory design.**
- Rationale: an age of at most 4 minutes is strictly shorter than the
  prediction horizon Δ = 5 minutes. References are within the same session
  and before the release.

## K. Predefined G = 0 sensitivity (V2)

- Design **B** uses G = 0: references at age 0 and a complete pre-release
  chain with n = 30.
- B is **not** M4-v1: it does not require the post-release intermediate
  bars.
- **B is a descriptive sensitivity only** (§AG).

## L. Exception categories and precedence (V2)

**Regions.**

- `F = [−31, 34]`.
- `L_G = [j*_G(−30), −32]` if `j*_G(−30) < −31`.
- `L_G = ∅` if `j*_G(−30) = −31`, or if G = 0.
- `L_G = [−31 − G, −32]` if `j*_G(−30)` is undefined. This case is used for
  reason labelling only.

**Applicability.** These are the exact semantics of the frozen M4-v1
registry: `MarketException.applies_to(symbol, provider, feed)` in
`src/data/market_exceptions.py`, evaluated with provider `alpaca` and feed
`sip`. A registry entry applies to symbol s if and only if all of the
following hold:

- it is active: its status is not `retired`;
- its `symbols` contains `*`, or contains s;
- its `provider` is `*` or `alpaca`;
- its `feed` is `*` or `sip`.

Consequences of these semantics:

- Market-wide halt entries with provider `*` and feed `*` remain
  applicable to SPY and QQQ.
- The frozen loader rejects a `provider_gap` with a wildcard provider or
  feed. That rule is unchanged.
- No other wildcard interpretation is introduced.
- An ordinary missing bar is never an exception. Only a registered entry
  is.

**Intersection.** An entry intersects the region `[a, b]` if and only if
`entry.start_utc < s(b + 1)` and `entry.end_utc > s(a)`.

**Precedence.** For each (cluster c, symbol s, design D), the first failure
is recorded:

- **P0.** `session(d(τ))` is false → `exchange_closed_session`, for both
  symbols. Nothing further is evaluated (§X).
- **P1.** The NY date of `s(34)` is after 2026-09-30 → `provisional`.
- **P2.** Either:
  - an applicable `provider_gap` or `temporary_fetch_failure` entry
    intersects `F ∪ L_G` → `provider_gap_in_window`; or
  - the retrieval status of (c, s) is INCOMPLETE (§M) →
    `retrieval_incomplete`.
- **P3.** An applicable registry `exchange_closed` entry intersects
  `F ∪ L_G` → `exchange_closed`.
- **P4.** An applicable `market_wide_halt` or
  `legitimate_no_trade_interval` entry intersects `F ∪ L_G` →
  `halt_or_no_trade_in_window`.
- **P5.** The design-specific bar rule:
  - **A′**: `E(k) = 0` for any `k ∈ [−31, 34]` →
    `insufficient_market_window`;
  - **B and C**: `E(k) = 0` for any `k ∈ K_end` (§V) →
    `insufficient_endpoint`.
- **P6 (B and C).** `R₀^G` or `R₋₃₀^G` is undefined → `stale_reference`.
- **P7 (B and C).** The U* coverage conditions of §R fail →
  `insufficient_volatility_coverage`.
- Otherwise: `valid`.

For A′, L is always ∅, so the examined region is F only.

**Integrity stops (STOP-INTEGRITY):**

- an existing bar inside an applicable `provider_gap`, `exchange_closed`,
  `market_wide_halt` or `legitimate_no_trade_interval` interval that
  intersects an examined region `F ∪ L_G`;
- an unknown exception class;
- a registry content-hash mismatch.

Entries outside every examined region are never evaluated.

## M. Transport-level retrieval completeness (V2, R2-C3)

**Scope by policy.** Alternative C is the approved policy (Appendix P3). The policy B rules below are retained as the documented alternative. They are not applied under the approved policy.

- **Under policy B (historical snapshot)**, the retrieval status of (c, s)
  is the status of (s, d(τ)) defined by the legacy fetch-manifest rules
  below.
- **Under policy C (new snapshot)**, those legacy rules are **not** used as
  proof of completeness. The retrieval status of (c, s) is instead given by
  the snapshot's own logical-interval verification contract (Appendix P4):
  - **Precondition.** The bound data snapshot is one whose Stage B verdict
    is VERIFIED (Appendix P4.6), with identities equal to those bound at
    the Stage-B snapshot freeze. A NOT VERIFIED snapshot is never bound,
    and the confirmatory inventory never runs on it. An identity mismatch
    is STOP-INTEGRITY (§AG);
  - **COMPLETE** if the single planned **logical collection interval** for
    (c, s) is COMPLETE in the verified interval record (Appendix P4.5).
    That interval may have needed several HTTP page requests and retries;
  - **INCOMPLETE cannot arise.** A VERIFIED snapshot contains no FAILED
    interval (Appendix P4.6). The precedence outcome
    `retrieval_incomplete` (§L, P2) is therefore reachable under policy B
    only. A missing bar inside a COMPLETE interval is not a retrieval
    failure (§N);
  - **UNDETERMINABLE** if the interval for a session cluster is missing,
    duplicated or has contradictory evidence, which leads to
    STOP-INTEGRITY. In a genuinely VERIFIED snapshot this indicates an
    identity or integrity defect;
  - non-session clusters have no collection interval. They are classified
    at P0 (§X) before any retrieval status is needed.
- **In either policy**, a completed acquisition proves completion of the
  specified collection intervals only. It does not prove the universal
  completeness of the provider's archive.

**Legacy rules (policy B).**

**Covering entries.** For symbol s and NY date d, `𝓔(s, d)` is the set of
fetch-manifest entries with provider `alpaca`, key `"{s}:1min:raw:sip"`,
and `start ≤ d ≤ end` (NY dates).

**Entry classification.** Deterministic, from the entry's fields only.

| Class | Condition | Meaning |
|---|---|---|
| **TC** (transport complete) | `rows` is an integer ≥ 0 and `checksum` is present, **and** either status ∈ {`complete`, `complete_with_known_gaps`, `empty`, `provisional`}, or status = `failed` with an error beginning `validation hard failure:` | The request completed and its bars were written, under assumptions P-1 and P-2 |
| **TF** (transport failure) | status = `failed` with any other error, including a zero-bar response for a window with sessions | No usable retrieval |
| **UNKNOWN** | Any other status, or a missing or ill-typed field | Undeterminable |

**Retrieval status of (s, d).**

1. If no entry covers d, or any covering entry is UNKNOWN, the status is
   **UNDETERMINABLE**.
2. Otherwise, if no TC entry covers d, the status is **INCOMPLETE**
   (precedence P2, `retrieval_incomplete`).
3. Otherwise, if a covering TC entry carries a validation flag (status
   `failed` with validation text, or `complete_with_known_gaps`), enumerate
   the flagged sessions from the bound validation report:
   - if d is not flagged, the status is **COMPLETE**;
   - if d is flagged and every flagged condition on d lies inside
     registered exceptions applicable to s, the status is **COMPLETE**.
     Those exceptions still apply wherever they intersect `F ∪ L_G`;
   - if d is flagged and not fully explained, or the report is missing,
     unparseable, or cannot localize the flag, the status is
     **UNDETERMINABLE**.
4. Otherwise, the status is **COMPLETE**.

**Interpretation of validation flags:**

- a validation flag alone is never a retrieval failure;
- an unexplained flag is never proof of completeness;
- `empty` on a session date is UNDETERMINABLE.

**Stop rule.** If the status is UNDETERMINABLE for any (s, d(τ)) that
reaches P2, the whole inventory ends with **STOP-INTEGRITY**.

**Provenance chain.** Each bound normalized year file must be traceable,
through recorded checksums, to the TC entries for its dates (via the
descriptor, the manifest and, if required, `raw_artifact_checksum`). If the
chain cannot be established, the result is STOP-INTEGRITY. The exact
field-level chain is an implementation-time item. Appendix P1 records six
failed entries whose checksums do not match and therefore require
reconciliation.

**Provenance assumptions.** Their status is recorded in Appendix P1.
Acceptance is governed by the policy fixed at freeze (Appendix P3).

- **P-1.** A manifest entry `[start, end]` denotes requests covering
  `[start 00:00, end + 1 day 00:00)` America/New_York.
- **P-2.** Bars were written only after complete pagination of a request.

Both are **SUPPORTED BUT NOT PROVEN.** Neither is presented as historically
verified.

## N. Ordinary no-trade versus provider defects (V2)

- **Ordinary no-trade.** A minute with `E(k) = 0`, whose retrieval is
  COMPLETE, and which lies outside every applicable exception.
  - It records only that the bound snapshot contains no bar for that minute.
  - In the 110 sampled pilot minutes, Alpaca's returned SIP trade history
    provided no unambiguous price-setting-trade evidence: 98 minutes were
    conclusively consistent with Alpaca's bar rules and 12 were
    inconclusive.
  - It is **not** proof that no trade occurred in the consolidated market,
    and not proof that every missing bar has this cause.
- Ordinary no-trade is **permitted.** It affects only:
  - the endpoint rule;
  - the reference ages;
  - U* coverage.

  It is never treated as a defect, never filled, and never an exclusion by
  itself.
- **Defects and suspensions.** Provider defects (`provider_gap`), retrieval
  failures, closures, halts and registered no-trade intervals are handled by
  precedence P2–P4.
- Ordinary sparse minutes are never registered as exceptions.

## O. Strict decision-time anchor (V2)

- `A(a) = C(a − 1)`, requiring `E(a − 1) = 1`.
- The anchor offsets are `a − 1 ∈ {0, 4, 14, 29}`.
- The anchor is never an as-of price.

## P. Strict target endpoint (V2)

- `B(a) = C(a + 4)`, requiring `E(a + 4) = 1`.
- The endpoint offsets are `a + 4 ∈ {5, 9, 19, 34}`.
- The endpoint is never an as-of, imputed or forward-filled price.

## Q. Complete U* estimator (V2, R2-C1)

**Chain (R2-C1).** The chain starts at the bar that defines `R₋₃₀`:

`J_G = { j*_G(−30) } ∪ { j ∈ {−30, …, −1} : E(j) = 1 }`

ordered as `j₀ = j*_G(−30) < j₁ < … < jₙ`.

**Definitions.**

| Quantity | Definition |
|---|---|
| Gaps | `Δ_m = j_m − j_{m−1}` minutes, for m = 1, …, n |
| Simple returns | `r_m = C(j_m) / C(j_{m−1}) − 1` |
| Elapsed time | `T = Σ_{m=1}^{n} Δ_m = jₙ − j₀` |
| Drift estimate | `μ̂ = (Σ_{m=1}^{n} r_m) / T` |
| Numerator | `SSR = Σ_{m=1}^{n} (r_m − μ̂·Δ_m)²` |
| Denominator | `D = T − (Σ_{m=1}^{n} Δ_m²) / T` (D > 0 when n ≥ 2) |
| Estimator | `U* = sqrt(SSR / D)` |
| Units | Simple-return standard deviation per √minute |

**Rules.**

- No return is formed before `j₀`, from an as-of price, or across
  sessions.
- A missing bar only lengthens a gap.
- `U* = 0` is a valid value.
- The v1 §2.4 numerical rules apply: a close ≤ 0 or non-finite → abort; the
  §6.3 guard applies.

**Proof that U* = U on complete windows.** Suppose `E(j) = 1` for every
`j ∈ [−31, −1]`.

1. Then `j*_G(−30) = −31`, `J = {−31, …, −1}`, `n = 30`, every
   `Δ_m = 1`, and `T = 30`.
2. `r_m = C(−31 + m) / C(−32 + m) − 1`, which is M4-v1's `r_j` with
   `j = −31 + m`.
3. Therefore `μ̂ = r̄` and `SSR = Σ (r_m − r̄)²`.
4. `D = 30 − 30/30 = 29`.
5. Hence `U* = sqrt( Σ (r_m − r̄)² / 29 ) = sample_std(r₋₃₀ … r₋₁; ddof = 1) = U`. ∎

**Idealized model M-ideal (the only setting in which an exact moment
statement is made).** Let `Δ = (Δ_1, …, Δ_n)` be the realized gaps. Assume
that, conditional on Δ, the simple returns satisfy exactly:

- `E[r_m | Δ] = μ·Δ_m`;
- `Var(r_m | Δ) = σ²·Δ_m`;
- `Cov(r_m, r_l | Δ) = 0` for `m ≠ l`;

for constants μ and σ² > 0.

**Exact property under M-ideal.**

1. Write `e_m = r_m − μ̂·Δ_m = r_m − (Δ_m / T)·Σ_l r_l`.
2. Then `E[e_m | Δ] = 0`.
3. And `Var(e_m | Δ) = σ²·Δ_m − 2·(Δ_m / T)·σ²·Δ_m + (Δ_m² / T²)·σ²·T = σ²·(Δ_m − Δ_m² / T)`.
4. Summing over m gives `E[SSR | Δ] = σ²·D`.
5. Hence `E[U*² | Δ] = σ²`. U* itself is not unbiased for σ. By Jensen's
   inequality, `E[U* | Δ] ≤ σ`.

**Status of M-ideal.**

- M-ideal is an assumed idealization. It is not derived from a diffusion
  model.
- For simple returns of a continuous-time price process, the M-ideal
  moments hold at most approximately.
- Outside M-ideal, no exact moment statement is made.

**Limitations.** No unbiasedness is claimed outside M-ideal.

- **Endogenous sampling.** Bars exist only when price-setting trades occur,
  so the gaps can depend on the price path and its volatility. The
  conditional moments of M-ideal then need not hold, and U* can be biased.
  The direction and magnitude of that bias are not established.
- **Microstructure noise.** Under an additive i.i.d. noise model with
  variance η² per observed price, noise adds approximately `2·n·η² / T` to
  `E[U*²]`. This grows with activity, so it is a further, activity-dependent
  source of bias.
- **Precision.** Under M-ideal with Gaussian returns, a
  moment-matching approximation gives effective degrees of freedom of about
  `T² / Σ Δ_m²` before centering:
  - 30 for a complete window;
  - about 8.4 in the least favorable admissible G = 4 configuration
    (n = 15, T = 27: three gaps of 5 and twelve of 1).

  These figures are approximations under M-ideal only.
- **Under endogenous sampling, no bias or precision property is claimed.**
  Both are quantified only by calibration (§AF).
- These effects are identical for F0 and F1. They change what U* measures,
  not the fairness of the comparison.

**Example 1: complete, equally spaced window (synthetic; G = 0 or G = 4).**

- `J = {−31, …, −1}`; n = 30; every `Δ_m = 1`.
- Returns alternate `+0.003, −0.001, +0.003, …` (15 of each).

| Quantity | Value |
|---|---|
| Σ r | 15·0.003 − 15·0.001 = 0.030 |
| T | 30 |
| μ̂ | 0.030 / 30 = 0.001 |
| Residuals | +0.002 (×15), −0.002 (×15) |
| SSR | 30 · (0.002)² = 1.2×10⁻⁴ |
| Σ Δ² | 30 |
| D | 30 − 30/30 = 29 |
| U*² | 1.2×10⁻⁴ / 29 = 4.137931×10⁻⁶ |
| **U*** | **0.0020342** |
| M4-v1 U | r̄ = 0.001; Σ (r − r̄)² = 1.2×10⁻⁴; ÷ 29 → **0.0020342** (identical) |

**Example 2: irregular window satisfying G = 4 (synthetic; the accepted
example).**

- `b(−31)` and `b(−32)` are missing, so `j₀ = j*_4(−30) = −33` and
  `g(−30) = 2`.
- `J = {−33, −30, −29, −26, −25, −22, −21, −18, −17, −14, −13, −10, −9, −6, −5, −2, −1}`.
- n = 16; gaps alternate 3, 1 (eight of each); `jₙ = −1`, so `g(0) = 0`.
- Returns: `+0.003` on each 3-minute gap, `−0.001` on each 1-minute gap.

| Quantity | Value |
|---|---|
| Σ r | 8·0.003 − 8·0.001 = 0.016 |
| T | −1 − (−33) = 32 |
| μ̂ | 0.016 / 32 = 0.0005 |
| Residuals | 0.003 − 3·0.0005 = +0.0015 (×8); −0.001 − 0.0005 = −0.0015 (×8) |
| SSR | 16 · (0.0015)² = 3.6×10⁻⁵ |
| Σ Δ² | 8·9 + 8·1 = 80 |
| D | 32 − 80/32 = 29.5 |
| U*² | 3.6×10⁻⁵ / 29.5 = 1.220339×10⁻⁶ |
| **U*** | **0.0011047** |

For comparison:

- the rejected equal-weight estimator (the standard deviation of
  `r_m / sqrt(Δ_m)`) gives 0.0014108;
- ignoring the gaps (the plain standard deviation of r) gives 0.0020656.

## R. Required U* coverage conditions (V2)

Designs B and C require all of the following:

1. `R₋₃₀^G` is defined, so `g_G(−30) ≤ G`. This makes `j₀` well defined.
2. `R₀^G` is defined, so `g_G(0) ≤ G`. Consequently `jₙ = j*_G(0)`.
3. Maximum internal gap: `Δ_m ≤ G + 1` for every m.
4. Minimum count: `n ≥ n_min(G)`, with `n_min(4) = 15` and `n_min(0) = 30`.
   G = 0 forces n = 30.
5. No registered exception intersects `F ∪ L_G` (§L).

**Coverage property.** Conditions 1–3 together are equivalent to the
following statement: every instant `k ∈ [−30, 0]` has an as-of price at
most G minutes old.

- Between chain bars: if `j_m ≤ k − 1 < j_{m+1}`, then the age
  `(k − 1) − j_m < Δ_{m+1} ≤ G + 1`, so the age is at most G.
- After the last chain bar: if `k − 1 ≥ jₙ`, the age is at most
  `g(0) ≤ G`.

## S. Predictor definitions (V2)

- `Q* = R₀^G / R₋₃₀^G − 1`.
- `U*` as defined in §Q.
- `M*(a) = A(a) / R₀^G − 1 = C(a − 1) / R₀^G − 1`.

**Properties.**

- No artificial zeros: each ratio uses distinct bars, and U* never forms a
  return from a filled price.
- No look-ahead: every input is complete by `t = τ + a`.
- On complete windows, Q*, U* and M*(a) equal M4-v1's Q, U and M(a).

## T. Surprise S (INHERITED)

- S is the frozen M2 `surprise_std`, standardized by μ and σ over at least
  12 strictly earlier usable releases of the same family.
- It is unchanged and is not recomputed.
- NYSE-closed releases keep their existing role in that standardization
  history.

## U. Target (INHERITED formula)

`Y(a) = C(a + 4) / C(a − 1) − 1`

- **Unchanged return measurement.** The same function of the same two
  closes, with the same sub-minute timing.
- **Changed evaluation population.** See §V.

## V. Endpoint-only eligibility (V2)

- `K_end = {0, 4, 5, 9, 14, 19, 29, 34}`: the union of anchors and
  endpoints over all four ages.
- Intermediate bars are not required.
- **Remaining selection.** The population depends on post-release trading
  activity in these eight minutes. That activity can depend on S and on the
  price move. A common population for F0 and F1 does not remove this
  selection.

## W. Common support across four ages (V2)

- `bar_status_D(c, s)` (§L) is shared by every family and age of the
  cluster.
- `panel_ok_D(c, f, s) = family_ok(c, f) ∧ (bar_status_D(c, s) = valid)`,
  with `family_ok` as in v1 §17.2 G.

## X. Good Friday exclusion (V2)

- Clusters with `session(d(τ))` false receive status
  `exchange_closed_session` for both symbols, in every design.
- They remain in 𝒦, `calendar.csv`, the boundary table and the macro
  history.
- They are never `panel_ok`.
- An outer step on such a date produces no prediction (v1 assertion (e)).

## Y. Exact global fold algorithm (INHERITED)

- v1 §4.3 is applied unchanged to the original 𝒦.
- **Assertion.** The M4-v2 `boundaries.csv` must be byte-identical to
  run-01 `boundaries.csv` (`00fea228…`). Otherwise STOP-INTEGRITY.
- Panels only read the boundary table.

## Z. Holdout, chronological grouping and target completion (INHERITED)

- `T_E = 2023-01-01T05:00:00Z` (2023-01-01 00:00 America/New_York).
- Outer steps: instant ≥ `T_E` and NY date ≤ 2026-09-30.
- All observations of a cluster take an identical role in every panel,
  fold and step. CPI and Core CPI are therefore never split.
- Training rows require `τ_j + a + 5 min ≤` the cutoff, and `≤` the block
  start.
- There is no untouched holdout (v1 §18).

## AA. Nested ridge configuration (INHERITED)

- Expanding window. Refit and λ retune at every outer step.
- K = 4 inner folds on the global boundaries, with a pooled inner MSE
  objective.
- Training-only standardization (ddof = 0). S is penalized like the other
  columns. The intercept is unpenalized.
- λ grid: `Λ = {10^(−3 + 6k/24) : k = 0, …, 24}`. The largest λ wins ties.
  The full grid is used every time.
- The v1 §6.3 and §6.6 guards apply; an abort is a STOP.
- F0 has 3 regressors and F1 has 4, each with an intercept. Everything else
  is identical.

## AB. Minimum training and evaluation requirements (INHERITED values)

- `n_train ≥ 24`, first inner-fold training count ≥ 12, and every
  validation block ≥ 2. Checked at every outer step, panel and fold.
- `n_eval ≥ 24`.
- These are applied to design C for verdicts.

## AC. Holm correction (INHERITED)

- The 12 SPY tests are ordered as in v1 §4.2.
- `p̃_(k) = max_{j ≤ k} min(1, (13 − j)·p_(j))`. Reject if and only if
  `p̃ ≤ 0.05`.
- The inference candidate is selected by calibration (v1 §10, §13–§14).

## AD. QQQ secondary inference (INHERITED)

- QQQ has its own 12-test Holm family, on design C. It is never pooled with
  SPY.
- A QQQ panel that fails §AB is `QQQ-INFEASIBLE` and is not run. SPY is
  unaffected.

## AE. Inventory-stage, outcome-free diagnostics (V2; metadata only)

These are produced by the outcome-free inventory.

**Allowed inputs:** timestamps, symbols, the registry, provenance records,
the calendar, and the S **validity bitmap** only. Numerical S values, |S|,
the sign of S, prices, features, targets and model outputs are **not**
inputs. The inventory input allowlist is unchanged (§B), and inventory
output is metadata only.

1. Status and exclusion reasons, by precedence, for A′, B and C, by panel,
   year, age and symbol.
2. **Same-snapshot nesting.** For every (c, s): status `valid` under A′
   implies `valid` under B, and `valid` under B implies `valid` under C.
   Any violation is STOP-INTEGRITY.
3. Distributions of `g(0)`, `g(−30)`, n, T and the largest gap, and of
   pre- versus post-release missingness.
4. The §AB contract for every panel and step, design C.
5. The Good Friday listing and the boundary-table roles of those clusters.
6. Provenance coverage per (c, s): under policy B, the covering TC entries,
   the flags and their interpretation (§M); under policy C, the
   logical-interval verification status (Appendix P4, P4.1).
7. The M4-v1 run-01 comparison (§AH): a same-data reconciliation under
   policy B, or a cross-version diagnostic under policy C.

## AE2. Post-inventory, pre-fit surprise diagnostics (V2; separately authorized)

**Timing and authorization.** Run only after an inventory result of
GO-ELIGIBLE with E*-v2 frozen, before any model fitting, and only under a
separate, explicit project-owner authorization. They are predefined here and
are not part of the inventory.

**Data permissions.**

- Allowed:
  - the frozen E*-v2 eligibility metadata: `bar_status_{A′,B,C}`,
    `observation_detail.csv`, the design-C `panel_eligibility`;
  - the numerical `surprise_std` values of in-scope events, read from the
    bound event table by an explicit column projection.
- Not allowed: Y, bar prices, features, predictions, losses or any model
  output.

**Diagnostics**, per family f, symbol s and design D:

1. Eligibility counts by sign of S: S < 0, S = 0 and S > 0.
2. Eligibility counts by |S| quartile. Quartiles are formed by rank of |S|
   among all in-scope clusters of family f that have a usable S. Ties are
   broken by `cluster_id`. Quartile sizes differ by at most 1, with earlier
   quartiles taking the extra element.
3. The Spearman rank correlation between |S| and the eligibility indicator.

**Output schema.**

| File | Columns |
|---|---|
| `s_sign_eligibility.csv` | `event_family`, `symbol`, `design`, `sign`, `n_clusters`, `n_eligible` |
| `s_abs_quartile_eligibility.csv` | `event_family`, `symbol`, `design`, `quartile`, `n_clusters`, `n_eligible` |
| `s_spearman.csv` | `event_family`, `symbol`, `design`, `n`, `rho_e6` (Spearman ρ × 10⁶, rounded half to even to an integer) |

Format: integers and identifiers only, with v1 serialization.

**Constraints.**

- These diagnostics are descriptive. They are not gates.
- They must not modify eligibility, G, thresholds or any part of the
  methodology.

## AF. Updated synthetic calibration requirements (V2)

v1 §11–§16 apply, extended as follows:

1. **Minute-level observation.** Synthetic worlds generate minute prices
   **and** minute-level bar existence. Features are built by the same
   implementation as for real data, under design C.
2. **Activity-dependent existence.**
   - Pre-release regimes include sparse minutes and minutes with odd-lot
     trades only.
   - Post-release existence increases with the volatility of the move and
     with |S|.
   - Selection on |S| appears in at least one mandatory world type.
3. **Real observation design.** E*-v2 calibration uses the exact real
   minute-level existence pattern on `[−35, 34]` of every eligible
   cluster-symbol pair as a fixed design, derived from timestamps only.
4. **Noise and U\* diagnostics.** Noise is included so that the
   observation-count-dependent bias of U* is exercised. U* bias and
   dispersion under the synthetic process are reported; they are not a
   gate.
5. **Gates.** G1–G8 and the size/FWER tolerance of 558/10,000 are
   unchanged. They may only be tightened, and only before calibration. They
   are never recalibrated on real outcomes.
6. **New parameters.** Data-generating parameters are PROPOSED values,
   fixed in the calibration configuration before execution.
7. **Scope.** Calibration covers design C only. No inferential calibration
   is performed for A′ or B (owner decision).

## AG. Stop conditions and GO/NO GO (V2 additions to v1 §15)

**STOP-INTEGRITY.** Every v1 condition, plus:

- an UNDETERMINABLE retrieval status, or a broken provenance chain (§M;
  Appendix P4 under policy C);
- an invalid artifact identity, or an internal snapshot inconsistency;
- an integrity violation under §L;
- non-identity of the shared tables (§C, §Y);
- a violation of same-snapshot nesting (§AE item 2);
- under policy B only, a same-data reconciliation failure (§AH).

Under policy C, cross-version differences against run-01 are diagnostic
only (§AH). They are not STOP conditions in themselves.

**NO GO.** Any of:

- any SPY panel under design C fails §AB;
- a both-group cluster;
- E*-v2 is missing or not reproducible byte for byte;
- calibration fails, or a real-data configuration is uncalibrated.

**No monotonicity claim.**

- Population nesting `A′ ⊆ B ⊆ C` does **not** imply any relation between
  the GO/NO GO statuses of the three designs.
- Training requirements are checked at each chronological evaluation step.
  Extra early evaluation observations in a larger population can create
  additional failing steps.
- Calibration outcomes are not monotone under set inclusion either.

**Research policy.**

- Design C (G = 4) is the sole confirmatory design.
- If C fails its frozen GO requirements, M4-v2 remains NO GO.
- B and A′ cannot rescue a failed C.
- B and A′ remain descriptive only.
- Their hypothetical GO/NO GO status is not inferred from the status of C.

**Designs A′ and B (owner decision).**

- A′ is a descriptive benchmark only. B is a descriptive sensitivity only.
- Both report point estimates `ΔL̂` per panel and age.
- For A′ and B there are **no** p-values, intervals, Holm correction or
  inferential calibration.
- They never enter the confirmatory family.

**GO.** As v1 §15.2, on E*-v2.

## AH. Versioning, reconciliation and audit trail (V2)

**Identifiers (proposed).**

- `docs/research/m4_v2_research_problem_definition.md`, with tag
  `m4-v2-problem-definition`.
- `docs/research/m4_v2_methodology_protocol.md`, with tag
  `m4-v2-methodology-protocol`.
- `estar_id = "Estar-v2-"` + the first 16 hex characters of the
  fingerprint.

**Outputs.** All integer, boolean or identifier valued, using v1
serialization.

- The shared tables, identical to run-01.
- `bar_status_A_prime.csv`, `bar_status_B.csv`, `bar_status_C.csv`.
- `observation_detail.csv`: per (c, s, design), the fields `j*(0)`,
  `j*(−30)`, the ages, n, T, the largest gap, the status and the reason.
- `existence_C.csv`: a 70-character 0/1 existence pattern per eligible
  pair.
- `provenance_coverage.csv`, plus either `reconciliation.csv` (policy B,
  same data) or `cross_version_reconciliation.csv` (policy C).
- The §AE2 files are not inventory outputs. They are produced only by the
  separately authorized post-inventory diagnostics.
- For design C: `panel_eligibility`, `counts` and `panel_summary`.
- Descriptive summaries for B and A′.
- `manifest.json`.

**Population nesting `A′ ⊆ B ⊆ C` (proof).**

*Assumptions.* All three designs are evaluated on the **same bound data
snapshot**, with the same provenance record. The proof uses only the
following properties:

- the as-of reference is the most recent existing bar in its admissible
  range;
- examined regions depend only on the bars used;
- the coverage limits are monotone in G: the maximum gap is `G + 1`, and
  `n_min(4) = 15 ≤ n_min(0) = 30`;
- the provenance, exception, S, session and common-support rules are
  identical across designs;
- the boundary table is the same for all designs.

*A′ ⊆ B.* Take (c, s) ∈ A′.

1. All 66 bars exist, no exception intersects F, and the date is COMPLETE
   and a session.
2. Under G = 0: `j*(0) = −1` and `j*(−30) = −31`, both with age 0, and
   `L = ∅`.
3. The chain is `{−31, …, −1}`, with every gap equal to 1 and n = 30.
4. `K_end` exists. Hence P5, P6 and P7 pass, and (c, s) ∈ B.
5. By §Q and §S, its feature and target values are identical.

*B ⊆ C.* Take (c, s) ∈ B.

1. G = 0 forces a complete pre-release chain.
2. Taking the most recent bar gives the same bars −1 and −31, with age
   0 ≤ 4, and `L = ∅`.
3. Every gap is 1 ≤ 5, and n = 30 ≥ 15.
4. P2–P4 examine the same region F.
5. Hence (c, s) ∈ C, with identical values. ∎

*Interpretation.* The return measurement is unchanged in every design. What
differs is the evaluation population.

*Status of the invariant.* Same-snapshot nesting is a hard mathematical and
implementation invariant. Any violation is STOP-INTEGRITY (§AE item 2,
§AG).

**Comparison with M4-v1 run-01.** A′ is **not** assumed to be identical to
the run-01 eligible set. Historical outputs are never altered. Which rule
applies depends on the bound snapshot.

*Comparison A′ — same data (policy B: the bound snapshot is the historical
dataset used by run-01).*

- For every (c, s) with run-01 status `valid`, A′ must be `valid`, or
  `retrieval_incomplete` with recorded TF-only evidence.
- Any other loss → STOP-INTEGRITY.
- Any (c, s) that is A′-`valid` but not run-01-`valid` → STOP-INTEGRITY.

*Comparison B — cross-version (policy C: the bound snapshot is the new
versioned snapshot).*

- This comparison is a **diagnostic**. Identical membership is not
  required.
- A historical eligible observation that is absent in the new data, or the
  reverse, does not by itself cause a STOP.
- `cross_version_reconciliation.csv` records, for every (c, s) whose status
  differs:
  - `cluster_id` and `symbol`;
  - `old_dataset_id` and `new_dataset_id`;
  - `old_status` and `new_status`;
  - the existence pattern of each version over `[−35, 34]` (70-character
    0/1 strings);
  - the provenance evidence known for each version;
  - `explanation`: either a specific supported explanation code or
    `unknown`.
- A difference of unknown cause is not, by itself, evidence of an
  ingestion defect.

STOP-INTEGRITY remains mandatory, in both policies, for:

- invalid artifact identities;
- broken request completeness;
- provenance-chain contradictions;
- internal snapshot inconsistency;
- exception-rule violations;
- broken same-snapshot nesting;
- a shared-calendar identity mismatch (§C, §Y).

**Audit trail.**

- Record the input hashes, the code and test fingerprints, the protocol tag
  and commit, and the per-output SHA-256 values.
- An inventory rerun must be byte-identical.

---

## Appendix P1 — Provenance review findings (independent review, recorded verbatim in substance)

**Review verdict.** M4-v2 PROVENANCE NOT VERIFIABLE (as a historical fact).

**Assumption status.**

| Assumption | Status |
|---|---|
| **P-1.** Request window `[start 00:00, end + 1 day 00:00)` New York time | **SUPPORTED BUT NOT PROVEN** |
| **P-2.** Bars written only after complete pagination | **SUPPORTED BUT NOT PROVEN** |

Neither assumption is presented as historically verified.

**Recorded evidence.**

| Item | Finding |
|---|---|
| Relevant fetch-manifest entries (SPY and QQQ, 1-minute, raw, SIP) | 266 |
| Entries whose recorded raw checksum matches | 260 |
| Failed entries with checksum discrepancies requiring reconciliation | 6 |
| Normalized files with verified frozen identities | 22 |
| Validation reports present | For all 266 entries |
| Historical UTC request boundaries | Not independently recorded |
| Historical pagination completion | Not independently recorded |
| Localization of failure categories by validation reports | Not possible for every failure category |

**What the findings do not establish.**

- They do **not** establish data corruption.
- They do **not** establish complete historical acquisition.
- The six checksum discrepancies are recorded as requiring reconciliation.
  No cause is asserted.

**Effect under the drafted rules.** This is a description of how the
drafted rules apply. No rule is relaxed.

- A release date whose retrieval status cannot be determined — because of
  an unreconciled checksum chain, or a validation flag that cannot be
  localized — and which is reached at P2 produces **STOP-INTEGRITY** (§M).
- Whether any such date is reached is a data-readiness question. It has not
  been evaluated.

## Appendix P2 — Scientific design versus data readiness

The rules of §A–§AH are **deterministic scientific rules**. They can be
frozen without knowing whether the current dataset satisfies them. Data
readiness is determined only when the frozen inventory runs, and it can
produce a STOP-INTEGRITY or NO GO without changing any rule.

| Category | Definition | Current status |
|---|---|---|
| **A. Verified artifact identity** | Byte identities of inputs, checked against frozen hashes | Verified: 22 normalized files, the registry, the event table and the run-01 artifacts |
| **B. Supported acquisition behavior** | Behavior consistent with the code and with recorded counts, but not independently recorded | P-1 and P-2 |
| **C. Proven request-level completeness** | Independently recorded request boundaries and pagination completion | Not available for the historical dataset. Under policy C it would be established for the new snapshot's specified requests only (Appendix P4). That would not prove the completeness of the provider archive, nor of the old requests. |
| **D. Unresolved historical provenance** | Facts that cannot currently be established | The six checksum discrepancies; failure categories that cannot be localized |
| **E. Known transport or provider defects** | Registered `provider_gap` entries, recorded transport failures (TF) and halts | Handled by precedence P2–P4 |

**Rules.**

- **D is never classified as C.**
- STOP-INTEGRITY is never relaxed to improve feasibility.
- Any change to the provenance acceptance policy requires explicit
  project-owner approval (Appendix P3).

## Appendix P3 — Provenance policy decision (DECIDED: ALTERNATIVE C APPROVED)

| Criterion | **A. Require independently verified request-level completeness** | **B. Historical dataset under an explicit, limited acquisition assumption** | **C. Separately versioned, narrowly scoped replacement dataset with complete request provenance** |
|---|---|---|---|
| Scientific validity | Highest standard; currently unsatisfiable for the historical data | Conditional on P-1 and P-2. The unresolved items (D) must still be reconciled or must stop the run. | Highest attainable. Request completeness is proven for exactly the examined minutes. |
| Reproducibility | High, but there is nothing to reproduce | Artifact identities are reproducible. The acquisition behavior is assumed. | High: request logs, boundaries and pagination are recorded. |
| Feasibility risk | Deterministic STOP for the historical dataset | Depends on the reconciliation of the six entries. Undeterminable dates still stop. | Provider history may differ from the 2026-10-03 acquisition. New engineering and review are required. |
| Residual uncertainty | None, but no result | Undetected acquisition loss would make missing bars look like ordinary no-trade minutes. Bars would be removed, never fabricated. This mainly affects eligibility and feature references, not the shared F0/F1 fairness. | Same-vendor limitation only. Retrieval completeness is proven. Provider archive completeness is not proven. |
| Comparability with M4-v1 | Unchanged (same data) | Maximal: the same dataset as run-01, so the A′ reconciliation is exact | Reduced: a new data version, so reconciliation with run-01 becomes a cross-version diagnostic |
| Separate authorization | No | Yes: explicit owner acceptance of the assumption | Yes: a dataset-acquisition design, review and authenticated API authorization (all outcome-blind) |

**Approved policy: Alternative C**, chosen on scientific validity rather
than expected GO counts. The project owner approved it, together with its
acquisition contract (D10-R1, Appendix P4), on 2026-10-18
(M4-v2-D11-FREEZE). **Status: APPROVED.** The approval covers policy
finalization and the scientific-document freeze only. It does not authorize
implementation, API access or data access. Alternatives A and B are not
adopted; their descriptions are retained for the record.

- **Scope.** A separately versioned Alpaca SIP 1-minute-bar snapshot,
  limited to exactly the windows M4-v2 examines: offsets `[−35, 34]` for
  each NYSE-session release cluster of 𝒦, for SPY and QQQ (250 clusters ×
  2 symbols = 500 logical intervals). Selection is by the fixed calendar
  only. The prospective acquisition contract is in Appendix P4.
- **Why C.** It provides proven request-level completeness (category C) for
  exactly the specified requests that cover every minute the protocol
  uses.
- **What C does not do.**
  - It does **not** retroactively prove the completeness of the historical
    requests. P-1 and P-2 remain SUPPORTED BUT NOT PROVEN as historical
    limitations.
  - The old-versus-new comparison (§AH, comparison B) is a diagnostic only.
    Agreement is consistent with the historical acquisition, but does not
    prove it. A difference of unknown cause is not evidence of a defect.
  - It does not prove that the provider's archive is universally complete.
- **Not implied by this recommendation:** any implementation, authorization
  or data access.
- **Alternative B** remains scientifically admissible only with an explicit,
  documented owner acceptance of P-1 and P-2, limited to entries whose
  checksum chains reconcile. STOP-INTEGRITY still applies to any
  undeterminable date.
- **Alternative A** is the strictest. It leads to a deterministic STOP for
  the historical dataset.

## Appendix P4 — Alternative C prospective acquisition contract (D10-R1; APPROVED; IMPLEMENTATION AND EXECUTION NOT AUTHORIZED)

**Status.**

- This appendix is the M4-v2-D10-R1 acquisition contract, which passed
  scientific and technical review. The project owner approved it on
  2026-10-18, with the transport-error policy of P4.4 (M4-v2-D11-FREEZE).
- Its values are the **approved parameter set**, frozen with this protocol
  (milestone 1). They are not an authorization of any kind.
- Nothing in this appendix authorizes implementation, credential use, an
  API request or data access.

### P4.0 Approval layers and freeze milestones

**Five separate decisions.** Each requires its own explicit project-owner
record. None is implied by another. None is granted by this document.

| Layer | Content | Status |
|---|---|---|
| 1. Alternative C policy | Adopt a separately versioned, request-level-verified Alpaca SIP snapshot as the bound data snapshot of §B (Appendix P3) | APPROVED (2026-10-18) |
| 2. D10 operational policy | The values and rules of P4.1–P4.8, including the transport-error policy of P4.4 | APPROVED (2026-10-18) |
| 3. Scientific methodology freeze | Freeze milestone 1 (below) | READY TO FREEZE |
| 4. Implementation authorization, then the Stage-A implementation freeze | Build and synthetically test the acquisition tool; then freeze milestone 2 | NOT AUTHORIZED. Stage-A code/config fingerprints: PENDING IMPLEMENTATION. |
| 5. API execution authorization | One real acquisition run, bound to the milestone-2 identities | NOT AUTHORIZED. Stage-B dataset fingerprint: NOT YET AVAILABLE. |

**Three freeze milestones.** They are distinct and occur in this order. A
later milestone never changes an earlier one.

| Milestone | When | What is frozen | What is **not** required |
|---|---|---|---|
| **1. Scientific methodology freeze** | After owner approval of layers 1 and 2 (recorded 2026-10-18): commit and tag of the two M4-v2 documents (§AH) | The scientific rules (§A–§AH) and the acquisition-contract requirements of this appendix, including the approved parameter values and the preassigned `acquisition_id` | Any code, configuration, fingerprint or data hash |
| **2. Stage-A implementation freeze** | After the authorized implementation has passed its synthetic tests and independent review, and **before any real API execution** | The Stage A items of P4.8: acquisition code fingerprint, test fingerprint, configuration, operational parameters, validation rules, writer settings, dependency versions, and the planned-interval table | Any hash of a future response or data artifact |
| **3. Stage-B snapshot freeze** | After the single authorized acquisition | The Stage B items of P4.8: bound request logs, raw and normalized artifact hashes, provenance verification, the manifest, the final dataset fingerprint and its binding to the `acquisition_id` | — |

- Stage A items are independent of retrieval outcomes. No Stage A item may
  change after any response has been observed.
- Stage B identities are generated from the artifacts actually acquired.
  Expected hashes never substitute for observed artifact hashes.
- The milestone-2 configuration must equal the milestone-1 values. A
  deviation requires a documented, owner-approved amendment before
  milestone 2. It is never made after a response has been observed.
- The execution authorization binds milestone-2 identities only. It never
  requires a Stage B value.
- After milestone 3, designating the VERIFIED snapshot as the §B input and
  running the inventory require their own later authorization.

### P4.1 Logical collection intervals

**Universe.**

- 𝒦_session is the set of distinct release clusters of the frozen 𝒦 (§C;
  byte-identical to run-01 `calendar.csv`, SHA-256 in §A) whose `d(τ)` is
  an NYSE session (§D; calendar version 4.6.1).
- A cluster is identified by its `cluster_id`, the UTC release instant.
- **CPI/Core CPI deduplication.** CPI and Core CPI releases sharing a
  release timestamp form **one** cluster, so they produce no duplicate
  collection.
- **Calendar-derived counts** (D10; calendar metadata only):
  - the frozen calendar has 255 unique clusters: 127 CPI clusters, each
    shared by CPI and Core CPI, and 128 NFP clusters, all released at
    08:30 America/New_York;
  - 5 clusters fall on non-session dates: 2017-04-14, 2020-04-10,
    2021-04-02, 2023-04-07 and 2026-04-03. They are outside the
    population (§X; precedence P0) and are **not** collected;
  - **|𝒦_session| = 250**, with cluster instants from
    `2016-01-08T13:30:00Z` to `2026-09-11T12:30:00Z`.
- These counts are recomputed from the frozen calendar and asserted at
  milestone 2. A mismatch stops the Stage-A freeze.

**Intervals.**

- **One interval per pair.** There is exactly one logical collection
  interval per unique (cluster c, symbol s), with s ∈ {SPY, QQQ}:
  **2 × 250 = 500 unique logical intervals**.
- Identifier: `interval_id = cluster_id + "|" + symbol`.
- **Logical interval.** Bars whose start time lies in
  `[τ − 35 min, τ + 35 min)`, upper bound exclusive. This covers offsets
  −35 … 34, so at most 70 bars. There is no full-day acquisition.
- **HTTP encoding.** Alpaca's `start` and `end` are both inclusive
  (P4.10). The interval is encoded as:
  - `start = τ − 35 min`;
  - `end = τ + 34 min`;
  - both formatted `YYYY-MM-DDTHH:MM:SSZ` (UTC).
- **Why `end = τ + 34 min`.**
  - The bar at offset 34 is included.
  - The bar at offset 35, whose timestamp is after `end`, is excluded.
  - This holds whether `end` is compared with a bar's start time or with
    the minute the bar covers.
  - The bar at offset −36, covering `[τ − 36 min, τ − 35 min)`, cannot
    match under either reading.
- **Examples.**
  - τ = `2017-05-05T12:30:00Z` gives `start = 2017-05-05T11:55:00Z` and
    `end = 2017-05-05T13:04:00Z`: 07:55–09:04 New York, daylight time.
  - τ = `2016-01-08T13:30:00Z` gives `start = 2016-01-08T12:55:00Z` and
    `end = 2016-01-08T14:04:00Z`: 07:55–09:04 New York, standard time.
- **Client-side check.** Every returned bar timestamp must be one of the
  70 planned bar starts of its interval. Anything else aborts the
  acquisition (P4.4).
- **No truncation.**
  - No applied cap may truncate a planned interval.
  - Every planned `end` is on or before 2026-09-30, far older than the
    provider's 15-minute recency restriction, so that restriction cannot
    truncate any interval.
  - An interval that would be truncated is not executed, and the
    acquisition aborts.

**A logical interval is not one HTTP request.** Completing an interval may
require:

- one or more HTTP page requests;
- pagination continuation using `page_token`;
- retries of failed attempts.

"Exactly once" applies to the **planned logical interval identity**. It does
not limit the physical HTTP requests needed to complete that interval.

**Planned-interval table.**

- It lists every `interval_id` once, with its `cluster_id`, `symbol`,
  logical UTC bounds and exact `start`/`end` query values.
- It is derived deterministically from the frozen calendar and the NYSE
  calendar.
- Its SHA-256 is recorded at milestone 2 and bound to the execution
  authorization.

**Verification status.** Each planned interval has exactly one
classification in the interval record:

- `COMPLETE`, or `FAILED` with a reason code (P4.5);
- an interval that is missing from the record, duplicated, or contradicted
  by the attempt log or the raw store is `UNDETERMINABLE` (P4.6).

**Duplicate prevention.** Within the authorized acquisition, each planned
`interval_id` is collected at most once. A second collection of an
already-classified `interval_id` aborts the acquisition.

**Unplanned intervals.** Any HTTP request whose symbol and `start`/`end`
do not equal those of a planned interval aborts the acquisition. So does
any interval that is not in the planned-interval table.

### P4.2 Endpoint and request parameters

| Parameter | Value | Reason |
|---|---|---|
| Endpoint | `GET https://data.alpaca.markets/v2/stocks/bars` only | Documented historical-bars endpoint |
| `symbols` | One symbol per request: `SPY` or `QQQ` | As in the historical acquisition |
| `timeframe` | `1Min` | Documented |
| `start`, `end` | The P4.1 encoding | Inclusive bounds |
| `feed` | `sip`, always sent explicitly | Guards against account-dependent defaults. No fallback feed, no IEX, no other provider. |
| `adjustment` | `raw` | Matches the M2 dataset identity |
| `sort` | `asc` | Needed for page-order checks |
| `limit` | 1000 | An interval has at most 70 bars. The documented default is 1000 and the maximum 10000; "the API may return less", so pagination is still checked. |
| `currency` | `USD` | Documented default; explicit for provenance |
| `asof` | Not sent | As in the historical acquisition, for cross-version comparability |
| `page_token` | Sent only on a continuation: the previous page's `next_page_token` | Pagination |

### P4.3 Operational limits, rate and timeout semantics

| Parameter | Value |
|---|---|
| Concurrency | 1: at most one HTTP attempt in flight at any time |
| Attempt rate | At most 60 HTTP attempts per minute, enforced as below |
| Minimum start spacing | 1,000 ms between consecutive attempt start times |
| Rolling-window cap | At most 60 attempt starts in any rolling 60-second window |
| Attempt timeout | 30 s total per attempt |
| Retries | At most 2 additional attempts per page, so at most 3 attempts per page |
| Pages | At most 3 per logical interval |
| Response size | At most 2 MiB (2,097,152 bytes) per HTTP response body |
| Global budget | 1,500 HTTP attempts (3 × 500) |

**Basis.** None of these values was chosen with eligibility in mind. They
depend only on window size and provider limits:

- 60 attempts per minute is 30% of the documented Basic-plan limit of 200
  historical calls per minute (P4.10);
- one interval has at most 70 bars (about 7 KB), far below `limit` and the
  size cap;
- the budget is the minimum of 500 attempts plus 1,000 for pagination and
  retries.

**Rate semantics.**

- Attempt start times are measured on a monotonic clock.
- The 1,000 ms spacing implies the rolling cap. Both are enforced, the
  rolling cap as an explicit check before every attempt.
- If a response carries `X-RateLimit-Remaining = 0`, the next attempt waits
  until `X-RateLimit-Reset + 1 s` (UNIX epoch, wall clock).
- On HTTP 429, the backoff of P4.4 applies.
- Every wait also satisfies the spacing and rolling-window rules.
- If a required wait exceeds 60 s, the pending attempt is not sent. It is
  recorded as failed with reason `rate_wait_exceeded`, and counts against
  the page's retry allowance and the global budget.

**Timeout semantics.**

- The 30 s limit covers the whole attempt: from connection establishment
  (DNS resolution, TCP connection, TLS handshake) to the last byte of the
  body.
- Exceeding it is a retryable attempt failure.

**Duration.** No wall-clock maximum is specified.

- 500 attempts spaced 1 s apart need at least about 8.3 minutes.
- 1,500 attempts at 60 per minute is 25 minutes. That figure is **only a
  spacing calculation** for using the whole budget. It is **not** an upper
  bound on the run's duration.
- The actual duration also includes latency, timeouts of up to 30 s,
  pagination, backoff waits and rate-limit resets.
- A wall-clock ceiling would be a new Stage A parameter requiring owner
  approval.

**Attempt accounting and budget.**

- Every HTTP attempt counts toward the global budget: first attempts,
  pagination continuations and retries.
- The budget is never exceeded.
- When it is exhausted, no further attempts are made, and every interval
  not yet COMPLETE is FAILED with reason `budget_exhausted`.

### P4.4 Retry, failure and abort rules (deterministic)

**Backoff before retry k** (k = 1, 2):
`wait_k = min(60 s, max(2 s × 4^(k−1), R))`, that is, at least 2 s and then
8 s. R is derived from the failed response:

| Response | R |
|---|---|
| 429 with `X-RateLimit-Reset` | `reset − now + 1 s` |
| A numeric `Retry-After` header (undocumented; honored only if present) | Its value in seconds |
| Anything else | 0 |

If `max(2 s × 4^(k−1), R)` exceeds 60 s, the retry is not sent and is
recorded as `rate_wait_exceeded` (P4.3).

**Condition map.**

| Condition | Action |
|---|---|
| HTTP 200 with a valid schema | Page accepted |
| HTTP 400 | **Abort** (contract or parameter defect) |
| HTTP 401 or 403 | **Abort.** No feed fallback, no IEX, no other provider. |
| HTTP 408, 429, 500, 502, 503 or 504; an attempt or connection timeout; an incomplete or truncated body; invalid JSON | Retry under the backoff above. When the page's retries are exhausted, the **interval is FAILED**, with the last failure as its reason. |
| Transport: a transient DNS resolution failure; connection refused; connection reset | Retry under the backoff above. When the page's retries are exhausted, the **interval is FAILED**, with the last failure as its reason. |
| Transport: a DNS error not identified as transient (a permanent DNS error is never classified as transient by default) | **Abort** |
| Transport: a TLS certificate verification failure | **Abort** immediately |
| Transport: any other, unknown or unclassified transport error | **Abort** immediately |
| Any other HTTP status (3xx, 404, 422, …) | **Abort** |
| A repeated page token | **Abort** |
| Page cap reached with a non-null `next_page_token` | Interval **FAILED** (`page_cap_exceeded`) |
| An unexpected symbol key; schema-valid JSON with wrong types, or a missing or unknown field | **Abort** |
| A bar timestamp outside the 70 planned bar starts; a duplicate or misaligned timestamp | **Abort** |
| A response body over 2 MiB | **Abort**; reading stops at the cap |
| Global budget exhausted | No further attempts; every interval not COMPLETE is FAILED (`budget_exhausted`) |

- **Empty results.** Only shapes valid under the documented schema are
  accepted: `"bars": {}` or `"bars": {"<SYM>": []}`. `null` or any other
  type aborts.
- **No partial success.** An interval is never COMPLETE without full
  pagination.
- **Failed connection attempts.** An attempt that fails before any HTTP
  response (a timeout or a transport failure) is an HTTP attempt. It counts
  against the page's retry allowance and the global budget, and obeys the
  spacing and rolling-window rules (P4.3).
- **Client mapping.** The exact mapping of HTTP-client exceptions to the
  transport classes above is bound at milestone 2 (P4.9). An exception that
  the bound mapping does not classify aborts.
- **Effect of an abort.**
  - No further HTTP attempts are made.
  - The snapshot verdict is NOT VERIFIED (P4.6).
  - Every artifact written so far is retained read-only for audit.
  - In the interval record, intervals already COMPLETE keep that
    classification. Every other planned interval is recorded as FAILED with
    reason `aborted`. The abort cause is recorded in the manifest.

### P4.5 Pagination completion and interval classification

An interval is **COMPLETE** only if all of the following hold:

- every page in its sequence was obtained with HTTP 200 and a valid
  schema;
- each continuation carried the previous page's `next_page_token`;
- no token repeated;
- the final page had a null `next_page_token`, so the chain terminated;
- the page count is at most 3;
- every failed attempt for a page was resolved by an accepted retry of the
  same `(interval_id, page_index)` within the retry allowance;
- the union of its bars consists of unique timestamps drawn from the 70
  planned bar starts, all for the requested symbol.

Otherwise the interval is **FAILED**, with a reason code. Pagination
completion is **mandatory**. Partial pagination is never COMPLETE.

**What COMPLETE means.**

- A COMPLETE interval may contain anywhere from 0 to 70 bars.
- A minute without a bar inside a COMPLETE interval is **not** an
  acquisition failure. It is handled by the ordinary no-trade and exception
  rules (§N, §L), as for any bound snapshot.
- COMPLETE proves that the specified request completed its pagination. It
  does **not** prove that every minute had a price-setting trade, nor that
  the provider's archive is universally complete.

**Retry attribution.** A retry belongs to the same
`(interval_id, page_index)` as the attempt it repeats.

### P4.6 Strict snapshot verification

The snapshot verdict is **VERIFIED** if and only if all of the following
hold:

1. **All 500 planned intervals are COMPLETE**, each appearing exactly once
   in the interval record.
2. **Every pagination chain terminated** with a null `next_page_token`.
3. **No unresolved request failure.** Every failed attempt was followed by
   an accepted retry of the same page, and no interval is FAILED.
4. **No abort occurred.**
5. **Valid artifact identities:**
   - the milestone-2 identities recorded in the manifest equal those bound
     to the execution authorization;
   - each stored raw body's SHA-256 equals its `response_sha256` in the
     attempt log;
   - each normalized file's SHA-256 equals its manifest entry.
6. **Valid raw-to-normalized provenance** (P4.7).
7. **Successful integrity verification:**
   - the attempt log, interval record, raw store and normalized files are
     mutually consistent;
   - every Stage A rule held, including the budget, rate, page and size
     limits.

Otherwise the verdict is **NOT VERIFIED**. This includes any FAILED,
missing, duplicated, incomplete or UNDETERMINABLE interval, any abort, and
any failed check.

**Consequences.**

- **Retention.** Every raw response, log, interval record and intermediate
  artifact, including the successful partial artifacts of a NOT VERIFIED
  acquisition, is retained read-only for audit. None is deleted or
  overwritten.
- **Exclusion.** A NOT VERIFIED snapshot can never be the bound data
  snapshot of §B. It therefore cannot enter the confirmatory M4-v2
  inventory.
- **No automatic re-acquisition.** Neither the acquisition tool nor any
  later step re-requests a FAILED interval.
- **Completion operations.**
  - A completion operation, which collects intervals that are not COMPLETE,
    is outside this contract.
  - It requires a new, explicit owner authorization and must keep the
    frozen Stage A rules unchanged.
  - That authorization must define how its results relate to
    `alpaca-sip-m4v2-acq-v1`, including whether they form a new acquisition
    identifier and snapshot version. This is not decided here.
- **Effect on precedence.** A VERIFIED snapshot contains no FAILED
  interval. So under policy C, the precedence outcome `retrieval_incomplete`
  (§L, P2) cannot arise (§M).

### P4.7 Request-level provenance schema and raw-to-normalized chain

**`attempt_log.csv`**, one row per HTTP attempt, including attempts recorded
as `rate_wait_exceeded`:

- identifiers: `interval_id`, `cluster_id`, `symbol`, `page_index`,
  `attempt_index` (within the page);
- request: `requested_start_utc`, `requested_end_utc`, the canonical
  parameter string (without credentials or headers),
  `request_started_utc`, `elapsed_ms`;
- response: `http_status`, `response_bytes`, `response_sha256`,
  `next_token_present`, `next_token_sha256`;
- outcome: `retry_reason`, `attempt_outcome`.

**`interval_record.csv`**, one row per planned interval:

- identifiers and window: `interval_id`, `cluster_id`, `symbol`, `start`,
  `end`;
- counts: `n_pages`, `n_attempts`, `n_bars`;
- `terminal_page_index`, with the terminal evidence that the final token
  was null;
- `final_status` (`COMPLETE` or `FAILED`) and `failure_reason`.

**Never persisted:** credentials and authorization header values.

**Raw store.**

- Every response body received by every attempt, error bodies included, is
  kept as exact bytes under the new namespace
  `data/raw/alpaca-sip-m4v2-acq-v1/{symbol}/{cluster_key}/p{page_index}_a{attempt_index}.json`.
  `cluster_key` is a path-safe encoding of `cluster_id`, fixed at
  milestone 2 (P4.9).
- Each stored body's SHA-256 equals the `response_sha256` in the attempt
  log.
- The raw store contains prices. It is read-only after milestone 3.

**Normalization.**

- Only the accepted pages of COMPLETE intervals are normalized.
- **Columns:**
  - `timestamp_utc` (UTC, nanoseconds), `symbol`, `open`, `high`, `low`,
    `close`, `volume`, `vwap`, `transactions`;
  - provenance: `source`, `feed`, `adjustment`, `timeframe`, `interval_id`,
    `raw_page_sha256`, `acquisition_id`.
- `acquisition_id` holds the preassigned identifier (P4.8), never a
  content-derived fingerprint.
- **Order:** rows sorted by (`symbol`, `timestamp_utc`).
- **Output:** one file per symbol under the new namespace
  `data/interim/alpaca-sip-m4v2-acq-v1/`, written with the writer settings
  fixed at milestone 2 (P4.9).

**Raw-to-normalized chain.**

- Every normalized row cites, in `raw_page_sha256`, exactly one raw page.
- For every interval, the set and count of normalized timestamps equal
  those of the raw bars of its accepted pages.
- Each normalized file's SHA-256 is recorded in the manifest.

**Separation of price-bearing data.**

- The outcome-free inventory reads only `timestamp_utc` and `symbol` from
  the normalized snapshot, plus the interval, attempt and page metadata.
- It never reads raw page bodies or price columns.
- Closes are read only by the later, separately authorized real-data
  runner.

**Credentials.** Read from environment variables only. Never logged,
persisted or transmitted anywhere except to the Alpaca endpoint.

### P4.8 Identity lifecycle

**Preassigned acquisition identifier.**

- `acquisition_id = "alpaca-sip-m4v2-acq-v1"`.
- It is fixed at milestone 1, before any acquisition, and is independent of
  every data hash.
- It names the storage namespaces (P4.7) and the dataset descriptor.
- It is written into normalized rows as the `acquisition_id` column.
- In the §AH cross-version diagnostic, `new_dataset_id` is this
  identifier.

**Stage A identities (milestone 2; before any real API execution).**

| Item | Specification |
|---|---|
| Release-cluster universe | 𝒦_session (P4.1): the 250 `cluster_id` values and their SHA-256 |
| Symbol universe | {SPY, QQQ} |
| Planned-interval table | The 500 rows of P4.1 and their SHA-256 |
| Endpoint and query parameters | P4.2 |
| Operational parameters | P4.3, equal to the milestone-1 values |
| Retry, failure and abort rules | P4.4 |
| Validation rules | P4.5 classification, P4.6 verification and P4.7 chain rules |
| Output schemas | P4.7: attempt log, interval record, raw store, normalized files, manifest and dataset descriptor; all column sets and serialization rules fixed |
| Normalization and writer settings | The items of P4.9, fixed |
| Hashing and serialization | SHA-256 over exact bytes; v1 serialization for CSV; canonical JSON bytes for the manifest (P4.9) |
| Acquisition code fingerprint | SHA-256 aggregate of the acquisition code, by the repository's established aggregation algorithm |
| Test fingerprint | SHA-256 aggregate of the acquisition tests, by the same algorithm |
| Configuration | SHA-256 of the acquisition configuration, which holds every P4.2–P4.4 value and the `acquisition_id` |
| Dependency versions | Every third-party library used, with exact versions, including `pandas_market_calendars` 4.6.1 |
| Documentation evidence | The documentation of P4.10, re-fetched and re-hashed immediately before milestone 2. Any change to the semantics relied on here requires review and, if a rule is affected, an owner-approved amendment before milestone 2. |

None of these items depends on any response or data artifact.

**Stage B identities (milestone 3; after the authorized acquisition).** They
are generated in this order. Each step uses only the outputs of earlier
steps.

1. Close the attempt log and the interval record (write-once). Compute the
   SHA-256 of every stored raw body and check it against the attempt log.
2. Normalize (P4.7), then compute the SHA-256 of every normalized file.
3. Compute the SHA-256 of the attempt log and of the interval record.
4. Verify the raw-to-normalized chain and every P4.6 condition, and
   determine the verdict.
5. Build the snapshot manifest. It contains:
   - the `acquisition_id`;
   - the milestone-2 identities;
   - every artifact path and SHA-256;
   - the per-interval classification;
   - the verdict and, if any, the abort cause.

   It is written once, as canonical JSON bytes.
6. Compute the **final dataset fingerprint** as the SHA-256 of the canonical
   manifest bytes.
7. If the verdict is VERIFIED, write:
   - the binding record `acquisition_id → final dataset fingerprint`;
   - the new dataset descriptor `metadata/datasets/alpaca-sip-m4v2-acq-v1.json`,
     which carries the fingerprint.

   If the verdict is NOT VERIFIED, the manifest and its SHA-256 are
   retained only as audit evidence. No binding record or descriptor is
   written.

**Non-circularity.**

- The `acquisition_id` never depends on any hash.
- No artifact contains its own hash, or a fingerprint derived from it:
  - normalized files carry the `acquisition_id`, not the fingerprint;
  - the manifest carries artifact hashes, not the fingerprint;
  - the fingerprint appears only in the binding record and the
    descriptor, which are not inputs to it.
- Milestone 2 requires no Stage B value. No future artifact hash is
  required before acquisition.

**Immutability.**

- Once the Stage B identities are generated and the verdict is VERIFIED,
  the snapshot, manifest, binding record and descriptor are immutable.
- The snapshot becomes the bound data snapshot of §B only under the
  approved policy and the later inventory authorization.
- Stage A identities are never altered after acquisition.
- The historical descriptor and the historical M4-v1 data are never
  overwritten.

### P4.9 Stage-A items not yet fixed (to be fixed at milestone 2)

These are implementation settings. They are not scientific rules and do not
change any value of P4.1–P4.8. Each must be fixed, reviewed and recorded in
the configuration or the frozen code before milestone 2. No value is
assumed here.

1. **Parquet writer.** The writer library and exact version; the Parquet
   format version; the data-page version; the compression codec and level;
   the row-group size; dictionary encoding per column; statistics; and the
   handling of embedded metadata (`created_by`, pandas or Arrow schema
   metadata): either excluded or fixed byte for byte.
2. **Normalized schema.** The exact physical type of every column, in a
   fixed column order. This includes the integer or floating type of
   `volume` and `transactions`, and the rule for a non-integral JSON value
   in an integer-typed field (it must abort or be preserved exactly, never
   rounded).
3. **Numeric parsing.** The rule converting JSON numbers to stored values,
   with no rounding or reformatting beyond the declared type.
4. **Required bar fields.** The required set (from `t`, `o`, `h`, `l`,
   `c`, `v`, `n`, `vw`), taken from the re-verified documentation. A
   missing required field aborts (P4.4).
5. **Provenance column values.** The exact strings for `source`, `feed`,
   `adjustment` and `timeframe`.
6. **File names.** The normalized file name per symbol. The locations of the
   attempt log, interval record, manifest and binding record inside the
   acquisition namespace.
7. **Path-safe `cluster_key`.** The encoding of `cluster_id` for raw-store
   paths, which must be injective and reversible.
8. **Canonical serializations.** The canonical request-parameter string,
   the CSV serialization (v1 rules), and canonical JSON for the manifest
   and binding record: key order, separators, encoding and final newline.
9. **Determinism test.** Normalizing and writing the same synthetic raw
   pages twice must produce byte-identical files.
10. **Clocks.** Monotonic clock for spacing and the rolling window. UTC
    wall clock for `request_started_utc` and `X-RateLimit-Reset`.
11. **HTTP client.** The library and version, and how it enforces the 30 s
    total attempt timeout, including connection establishment.
12. **Transport-exception mapping.** The exact mapping of the HTTP
    client's exceptions to the approved transport classes of P4.4,
    including how a DNS failure is identified as transient. The classes
    themselves are approved and are not changed by the mapping.
13. **Fingerprint algorithm.** Confirmation that the code and test
    fingerprints use the repository's established aggregation algorithm,
    and over which file set.

### P4.10 Documentation evidence (D10, retrieved 2026-10-18)

These snapshots are not stored in the repository. They are re-fetched and
re-hashed at milestone 2 (P4.8).

| Page | Retrieved (UTC) | SHA-256 |
|---|---|---|
| `https://docs.alpaca.markets/us/reference/stockbars` | 13:45:50 | `336443bcf78c966fc00d9811260aad5cf9520eb3153ef6ee2eeae30c713bce52` |
| `https://docs.alpaca.markets/us/docs/about-market-data-api` | 13:45:51 | `9f792c0aa33fff438f2b29ea8950b48c03d1532080855370bb684da928b7fc47` |
| `https://docs.alpaca.markets/us/docs/market-data-faq` | 13:45:52 | `8905c274d7f172c680518d6ac44c1180fd741dca786c2926f50678264be32c08` |

**Semantics relied on.**

- `start` and `end` are both inclusive.
- `limit` defaults to 1000 (minimum 1, maximum 10000), and the API may
  return fewer data points than are available.
- `next_page_token` is a string or null. `bars` and `next_page_token` are
  required.
- `bars` is an object keyed by symbol. Each bar's `t` is the left edge of
  its minute.
- Documented statuses: 200, 400, 401, 403, 429 and 500. Rate-limit headers:
  `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset` (UNIX
  epoch). `Retry-After` is not documented.
- Basic plan: historical data since 2016, the latest 15 minutes restricted,
  200 historical API calls per minute.

**Residual risks.**

- The documentation does not establish this account's entitlements. A 403
  aborts the acquisition.
- Other users of the same key can trigger 429 responses. These are
  mitigated by the rate cap and the reset-header waits.
- The provider may have rebuilt or revised history since the 2026-10-03
  acquisition. Such differences go only to the cross-version diagnostic
  (§AH).
- An API or schema change aborts the acquisition.

### P4.11 Relationship to existing data

- The M4-v1 historical data and their descriptor remain frozen and
  immutable.
- The new snapshot uses a new dataset version and new storage paths
  (P4.7). It never writes over existing Alpaca files.
- It does not retroactively prove the completeness of the old requests.
- Same-snapshot nesting `A′ ⊆ B ⊆ C` (§AH) remains a hard invariant within
  the bound snapshot.
- Old-versus-new differences are handled only as the cross-version
  diagnostic of §AH (comparison B). They are not an identity requirement.
- Genuine integrity stops (§AG, §AH) are unchanged.

---

## Appendix C — Checklist

**Scientific invariants preserved:**

- H1, with SPY primary and QQQ secondary;
- release families, and ages 1, 5, 15 and 30;
- the five-minute target formula;
- ridge F0/F1, with S as the only F1 addition;
- the S standardization;
- chronological folds, with a byte-identical boundary table;
- the 2023 holdout boundary;
- all thresholds and the Holm correction;
- the M4-v1 NO GO.

**Prohibitions preserved:** no forward-filled targets, no interpolation, no
look-ahead, no outcome access, no data repair, and no new provider.

**Accepted corrections present:** R2-C1 (§Q), R2-C2 (§D, §X) and R2-C3
(§M).

**Owner decisions present:** design C is the sole confirmatory design;
designs B and A′ are descriptive only, with no p-values and no inferential
calibration (§J, §K, §AF, §AG).

**D9-R1 corrections present:**

- U* exact moments stated only under the idealized model M-ideal; no
  quadratic-variation claim (§Q);
- no GO/NO GO monotonicity claim, replaced by research policy (§AG);
- frozen wildcard registry semantics (§L);
- numerical-S diagnostics moved to post-inventory §AE2;
- missing-trade claims limited to the pilot evidence (§N; PD §1, §5, §6);
- Alternative C acquisition contract (Appendix P4);
- same-snapshot nesting separated from the cross-version diagnostic (§AH).

**D11-PREP integration present (acquisition and provenance only):**

- the D10-R1 contract: universe, intervals, encoding, request and
  operational parameters, retry and abort rules (Appendix P4.1–P4.4);
- strict all-500 snapshot verification and its consequences (Appendix
  P4.5, P4.6; §M);
- the preassigned `acquisition_id`, the three freeze milestones and the
  non-circular fingerprint (Appendix P4.0, P4.8);
- the remaining Stage-A implementation settings (Appendix P4.9).

**Implementation-time provenance items.** These are not scientific rules.

1. Policy B only: the SHA-256 of the fetch-manifest and validation-report
   snapshot.
2. Policy B only: the field-level checksum chain from manifest entries to
   the bound normalized files.
3. Policy B only: confirmation of how the validation reports localize flags.
4. The NYSE calendar identifier and version 4.6.1.
5. The run-01 shared-table identity assertions.
6. Policy C only: the Stage-A implementation settings of Appendix P4.9,
   fixed at milestone 2.

**Decisions recorded before freeze (project owner, 2026-10-18,
M4-v2-D11-FREEZE):**

1. Provenance acceptance policy (Appendix P3): **Alternative C APPROVED**.
   Alternatives A and B are not adopted, so the reconciliation of the six
   checksum discrepancies of Appendix P1 is not required.
2. The acquisition parameters and rules of Appendix P4.1–P4.8, including
   the strict all-500 verification rule and the identifier
   `alpaca-sip-m4v2-acq-v1`: **APPROVED**.
3. The transport-error policy (Appendix P4.4): **APPROVED**. The exact
   client exception mapping is a milestone-2 item (Appendix P4.9,
   item 12).

**Later, separate authorizations (not part of the methodology freeze):**
the implementation authorization, the Stage-A implementation freeze, the
API execution authorization, the Stage-B snapshot freeze and verification,
and the inventory authorization (Appendix P4.0).
