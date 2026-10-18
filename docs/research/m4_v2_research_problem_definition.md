# M4-v2 Research Problem Definition

| Field | Value |
|---|---|
| Milestone | M4-v2 research problem definition, **final** (M4-v2-D11-FREEZE) |
| Status | **READY TO FREEZE.** Frozen by the annotated tag `m4-v2-problem-definition` (methodology §AH) on the commit that contains this text. Nothing is implemented, run or estimated. No M4-v2 eligibility count exists. |
| Classification | **Feasibility-informed, outcome-blind protocol revision** of M4-v1 |
| Supersedes | Nothing. M4-v1 (`m4-problem-definition-v1` → `e4974bec8ab798dd4d79c11ebf100c2df86a8766`; `m4-methodology-protocol-v1` → `f7731b0f4453a01ca67b5f243de4cd07ae69a94e`) and its NO GO remain frozen and unchanged. |
| Accepted design inputs | M4-I2-D8-R1 (design), M4-I2-D8-R2 (clarifications), approved corrections R2-C1, R2-C2 and R2-C3 |
| Companion document | `docs/research/m4_v2_methodology_protocol.md` (READY TO FREEZE; tag `m4-v2-methodology-protocol`) |
| Data policy status | Alternative C (a new versioned Alpaca SIP snapshot, `alpaca-sip-m4v2-acq-v1`) is the **APPROVED** provenance policy (project-owner approval, 2026-10-18). Its acquisition contract, methodology Appendix P4, is **APPROVED**. Acquisition implementation: **NOT AUTHORIZED**. Real API execution: **NOT AUTHORIZED**. No data access is authorized. |

## 1. Research motivation

Scheduled US macroeconomic releases (CPI m/m, Core CPI m/m, NFP) move
equity index prices within minutes. M4 asks a narrower, falsifiable
question: does a specified forecasting procedure gain out-of-sample
accuracy for the subsequent five-minute return when it is explicitly given
the standardized surprise, in addition to price-history features?

M4-v1 could not be evaluated: its outcome-free feasibility inventory
returned NO GO. A verified diagnostic pilot then examined 110 sampled
missing pre-market minutes. In those minutes, Alpaca's returned SIP trade
history provided no unambiguous price-setting-trade evidence. This does
not establish that no trade occurred in the consolidated market, or that
all M4-v1 missing bars share one cause (§5).

M4-v2 asks the same question under an observation contract that does not
require a bar in every minute, while preserving the return measurement.

## 2. Original H1 hypothesis (unchanged)

For each family f ∈ {CPI_MOM, CORE_CPI_MOM, NFP} and age
a ∈ {1, 5, 15, 30} minutes, on SPY:

- `H1₀^{f,a}: ΔL(a) ≤ 0` versus `H1_A^{f,a}: ΔL(a) > 0`.
- `ΔL(a)` is the expected squared-error loss difference between ridge F0
  and ridge F1 over the M4-v2 evaluation population. A positive value
  favors F1.

Rejecting `H1₀^{f,a}` supports an algorithm-specific predictive
improvement for that panel and population. It does not show model-free
information or economic value. Failing to reject does not show that S
carries no information.

## 3. Relationship between M4-v1 and M4-v2

| Element | M4-v1 | M4-v2 |
|---|---|---|
| Question, H1, families, symbols, ages, horizon, loss | Frozen | Identical |
| Target formula `Y(a) = C(a+4)/C(a−1) − 1` | Frozen | Identical |
| Models, ridge procedure, S and its standardization | Frozen | Identical |
| Folds, holdout boundary, thresholds, Holm | Frozen | Identical |
| Bars required | All 66 bars `b(−31) … b(34)` | Endpoint bars `b(0), b(4), b(5), b(9), b(14), b(19), b(29), b(34)` plus a covered pre-release window |
| Pre-release reference prices | `C(−1)`, `C(−31)` | As-of closes at most G = 4 minutes old |
| Pre-release volatility | U (30 one-minute returns) | U* (equal to U on complete windows) |
| NYSE-closed release dates | Classified as missing bars | Outside the population |
| Evaluation population | Complete-bar releases | Endpoint-eligible releases. On the same bound data snapshot, a superset of the complete-bar set A′. It is not required to contain the historical run-01 population (methodology §AH). |
| Bar data snapshot | The historical Alpaca SIP dataset (frozen, unchanged) | The bound data snapshot designated by the approved provenance policy. Under the approved Alternative C: a new dataset version with new storage paths, usable only if VERIFIED (methodology Appendix P4). Old-versus-new differences are a descriptive diagnostic, not an identity requirement. |

M4-v2 is a separately versioned protocol. It does not reinterpret, rerun
or alter M4-v1.

## 4. Verified M4-v1 NO GO evidence

- **Inventory.** `m4-inventory-v1` (commit `6311f015507093c1c5da1ebdf4fcff4d2221be02`),
  run-01 manifest SHA-256 `bf1f3b0bf8cf90a36d031fe818a968b9d635655d2a5539cebdc700f1f7aa4f71`.
  Verdict **NO GO**; `estar_id` null.
  - All six panels failed the training-size contract (first-fold
    training and validation-block minima). None failed `n_eval`.
- **Timestamp audit.** `m4-timestamp-audit-v1` (commit `a4fc6bfc254f8770dccf3e988333a75e64b251ff`),
  run-01 manifest SHA-256 `2cfb44f4b3a63ee0b9374626bd34d41581c3a8c2c6acab0bf1191b333205c1fa`.
  - 267 of 510 cluster-symbol windows complete.
  - Missingness is concentrated before the release: SPY 3.19% and QQQ
    10.44% of pre-release window minutes, against SPY 0.49% and QQQ 4.09%
    of post-release minutes.
  - 07:59 ET is the most frequently missing minute.
  - No duplicate, misaligned or DST timestamp defect was found. The regular
    session is essentially complete.
- **Good Friday.** Five release clusters fall on NYSE non-session dates
  and have no bars.
- **D1 counterfactual (hypothetical only).** If every non-Good-Friday
  window were complete, all six panels would meet the frozen thresholds.
  This is not a result. It is disclosed in §6.

## 5. Verified trade-eligibility pilot findings

- **Pilot.** `m4-trade-pilot-v1` (commit `43babb7b6b5fa2624d8655f9d79d530b17bf990b`),
  authorization commit `027bc3a84b50b7819ac828c3f709b10a996a7ad5`,
  run-01 manifest SHA-256 `ad056295e7e58f1cdd95fc970040685d97a016b57fc4c12902253e07a1ca39e7`.
  Independently verified (M4-I2-D7).
- **Scope.** 16 deterministically selected windows, 110 missing minutes,
  129 positive controls, 6,891 Alpaca SIP trade records.
- **Results.**

  | Outcome | Count |
  |---|---|
  | NO_REPORTED_TRADES | 65 |
  | NON_PRICE_SETTING_TRADES_ONLY | 33 |
  | APPARENTLY_ELIGIBLE_NO_BAR | 0 |
  | INCONCLUSIVE | 12 |

  - Every trade in a missing minute carried an odd-lot (`I`) or an
    average-price (`W`) condition.
  - The control gate passed (129/129). Frozen decision: C-INDICATED.
- **Interpretation.** In the sampled missing minutes, Alpaca's returned SIP
  trade history provided no unambiguous price-setting-trade evidence.
  - 98 minutes were conclusively consistent with Alpaca's documented
    bar-generation rules.
  - 12 minutes remained inconclusive.
- **Not established:**
  - that no trade occurred in the entire consolidated market;
  - that Alpaca's historical archive is universally complete;
  - that all M4-v1 missing bars have the same cause;
  - that the historical acquisition requests were complete;
  - anything about the 07:59 minutes (all inconclusive in the pilot).
- **What absence means.** Absence from Alpaca's response is not proof of
  market-wide absence.

## 6. Design-dependence disclosure

M4-v2 is a **feasibility-informed, outcome-blind protocol revision**. It
is not an independent original preregistration.

**Its design was informed by:**

- the M4-v1 NO GO;
- the timestamp audit, including the frequent absence of the 07:59 bar,
  which motivated allowing pre-release references;
- the hypothetical D1 ceiling, so it was known that relaxing eligibility
  could make GO reachable;
- the trade pilot. In 110 sampled missing minutes it found no unambiguous
  price-setting-trade evidence in Alpaca's returned SIP trade history (§5).
  This is a sampled, single-provider finding, not a market-wide mechanism.

**Its design was not informed by** any return, price level, feature value,
target, model output or prediction. No eligibility count under any M4-v2
rule has been computed.

**Safeguards:**

- every rule is fixed before the M4-v2 inventory;
- the inventory runs exactly once, and a NO GO is accepted;
- the G = 0 sensitivity is reported whatever its result;
- this disclosure accompanies every M4-v2 result.

## 7. Primary research instrument

SPY (Alpaca SIP, raw adjustment).

## 8. Secondary research instrument

QQQ. A separate replication with its own multiplicity family.

## 9. Release families

CPI m/m (`CPI_MOM`), Core CPI m/m (`CORE_CPI_MOM`) and NFP. CPI and Core
CPI share release clusters.

## 10. Decision ages

a ∈ {1, 5, 15, 30} minutes after the scheduled release minute.

## 11. Prediction target

`Y(a) = C(a+4)/C(a−1) − 1`: the M4-v1 five-minute simple return between
two strictly observed bar closes.

## 12. Model comparison

- Ridge **F0**: features `(Q*, U*, M*(a))`.
- Ridge **F1**: features `(Q*, U*, M*(a), S)`.
- F1 differs from F0 only by the frozen standardized surprise S. Everything
  else is identical: observations, preprocessing, tuning and failure
  handling.

## 13. Statistical population

For each (family f, symbol s), the population is the set of release
clusters such that all of the following hold:

- the NY release date is an NYSE trading session in the frozen exchange
  calendar;
- S is usable for f and there is no M2 event exclusion;
- the cluster-symbol pair satisfies the M4-v2 observation contract (design
  C, G = 4) at all four ages (common support), evaluated on the bound data
  snapshot designated by the approved provenance policy (methodology
  Appendix P3: Alternative C, APPROVED);
- the windows end by 2026-09-30.

Evaluation uses the outer steps at or after 2023-01-01 00:00
America/New_York.

## 14. Population-selection limitations

- **Activity dependence.** Eligibility requires price-setting trades in
  specific post-release minutes (the anchor and endpoint bars). These can
  depend on |S| and on the size of the price move.
- **Shared population.** F0 and F1 share the population, so the comparison
  is fair conditional on eligibility. It does not remove selection bias.
- **Scope of claims.** Results apply to the eligible population only. They
  are not population-wide statements about all releases.
- **Pre-release activity** is predetermined relative to the realized S. It
  may still depend on how important the release was expected to be.
- **Estimand.** The return measurement is identical to M4-v1. The
  evaluation population, and therefore the estimand ΔL, differs.
- **Provenance.** Historical acquisition assumptions P-1 and P-2 are
  SUPPORTED BUT NOT PROVEN (methodology Appendix P1). Any M4-v2 result is
  conditional on the provenance policy fixed at freeze (methodology
  Appendix P3: Alternative C, APPROVED).
- **Scope of acquisition evidence.** A completed acquisition proves
  completion of the specified collection intervals and their HTTP
  requests. It does not prove that the provider's historical archive is
  universally complete.
- **Strict snapshot verification (Alternative C).** The new snapshot is
  VERIFIED only if all 500 logical intervals (250 NYSE-session clusters ×
  SPY and QQQ) are COMPLETE and every identity, provenance and integrity
  check passes (methodology Appendix P4.6).
  - A NOT VERIFIED snapshot cannot enter the confirmatory M4-v2 inventory.
    Its artifacts are retained for audit only, and there is no automatic
    re-acquisition.
  - A missing bar inside a COMPLETE interval is not an acquisition
    failure. COMPLETE does not prove that every minute had a
    price-setting trade.

## 15. Confirmatory hypothesis family

The 12 SPY tests `H1-SPY-<family>-a<age>`, with Holm correction at FWER
α = 0.05. This is the only confirmatory family. Design C (G = 4) is the
sole confirmatory design.

## 16. Secondary and sensitivity analyses

| Analysis | Status |
|---|---|
| QQQ | The same 12 hypotheses, as a separate family with its own Holm correction. Never pooled with SPY. Design C only. |
| MAE difference | On the same design-C predictions; descriptive |
| G1 versus F0 | Descriptive, as in M4-v1 |
| Design B (G = 0) | **Descriptive sensitivity only.** Point estimates `ΔL̂`; no p-values, intervals, Holm correction or inferential calibration (owner decision). |
| Design A′ (complete-bar benchmark) | **Descriptive benchmark only.** Same restrictions as design B (owner decision). |
| Inventory-stage eligibility diagnostics | Metadata only. They do not use numerical S. Part of the outcome-free inventory (methodology §AE). |
| Post-inventory, pre-fit surprise diagnostics | Eligibility against numerical S (for example by \|S\| and sign). Run only after inventory GO, and only under a separate explicit authorization. No Y or model outcomes. They cannot alter eligibility, G, thresholds or the methodology (methodology §AE2). |

## 17. Scope exclusions

- H2 (age variation) is not tested. H3 (economic value) is deferred.
- No new features, volume, quotes or alternative providers. No new
  data-provider authorization. Alternative C uses the existing provider
  and feed (Alpaca SIP). Its acquisition needs separate implementation and
  API execution authorizations (methodology Appendix P4.0), which are not
  granted.
- No interpolation or forward filling of bars or targets. No automatic data
  repair.
- No change to any M4-v1 artifact.
- No Age-of-Information content in H1 (§19).

## 18. Conditions under which the research remains NO GO

M4-v2 remains NO GO if any of the following holds:

- the M4-v2 inventory returns NO GO for any SPY panel under design C;
- an unresolved STOP-INTEGRITY, including an unresolved historical
  provenance condition under the policy fixed at freeze;
- E*-v2 cannot be constructed or reproduced byte for byte;
- calibration fails its gates, or a real-data configuration is
  uncalibrated;
- any frozen invariant is violated.

The M4-v1 NO GO is permanent. No further revision toward GO may iterate
without a new, independently justified rationale.

Design C (G = 4) is the sole confirmatory design. If C fails its frozen GO
requirements, M4-v2 remains NO GO. Designs B and A′ cannot rescue a failed
C. They remain descriptive only, and their hypothetical GO/NO GO status is
not inferred from the status of C.

## 19. Relationship to later information-freshness research

M4 distinguishes two ages:

- the age of the macroeconomic information, which is the decision age a;
- the age of the market observation, which is the age of an as-of price.

Whether the predictive value of S depends on market-observation freshness
is an Age-of-Information or remote-inference question. It is a possible
**future exploratory** line, **outside H1**, and adds no hypothesis family
to M4-v2. Observation ages are recorded only as provenance and diagnostic
variables.
