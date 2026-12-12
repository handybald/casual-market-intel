# Scientific Architecture — Causal Market Intelligence

Every component is labelled by status:
- **IMPLEMENTED**: code exists in this repository. A frozen tag is named where one exists.
- **SPECIFIED**: written in frozen protocols, owner records or author drafts, but not implemented.
- **CONCEPTUAL**: long-term vision only. Not approved, not scheduled.

`R/` is defined in [PROJECT_CHARTER.md](PROJECT_CHARTER.md). For engineering detail, the repository
[`README.md`](../../README.md) governs.

## 1. Layered view

```text
CONCEPTUAL   Product / decision support / API ........................ WBS 7B, 8.3
CONCEPTUAL   Supervisor / probabilistic fusion over domain agents ...... WBS 8.3
CONCEPTUAL   Domain agents (macro, event, geopolitical, narrative, technical, microstructure)
---------------------------------------------------------------------------------------
SPECIFIED    M4-v2-S3 synthetic calibration (CLAR-01; Gate B)  -> real-data H1 (not authorized)
IMPLEMENTED  M4-v2 S1 predictive core + S2 inference core (frozen tags)
IMPLEMENTED  M3 information-decay layer (frozen; results restricted)
IMPLEMENTED  M2 macro event -> surprise -> market response research layer
IMPLEMENTED  M1 ingestion: raw -> interim -> processed, provenance, validation
```

## 2. Data ingestion and canonical data (IMPLEMENTED; M1/M2)

- **Layers:** immutable raw provider responses (`data/raw`), interim normalization, processed
  canonical datasets and manifests. All of `data/` is git-ignored. Large datasets and credentials
  stay out of Git.
- **Sources** (README "Data sources"):
  - MQL5 calendar: metadata, actual/previous; forecast is diagnostic only. Values are **quarantined**
    because the broker timezone is unverified.
  - Forex Factory: canonical pre-release `provider_forecast`, never called a consensus.
  - **Alpaca SIP: canonical 1-minute bars.** Massive: validation/reference. Alpaca IEX: sanity check.
  - FRED/ALFRED: official observations, revisions and as-of vintages; never a forecast.
  - BLS: adapter exists, configured with 0 series.
  - Trading Economics appears only in the v0 legacy prototype.
- **Engineering properties:** provider-independent schemas; timezone-aware UTC timestamps with
  America/New_York session logic (NYSE calendar via `pandas_market_calendars`); chunked, paginated,
  retried and resumable ingestion; incremental updates; known-exception registry; dataset
  fingerprints; credential redaction.
- **Point-in-time honesty:** Forex Factory values come from retrospectively saved pages. Forecast
  point-in-time status is unverified everywhere. Only 14 of 1,236 actuals are verified against ALFRED
  release vintages. Do not describe any of this as a universal timestamp guarantee.

## 3. Canonical event model, surprise and market response (IMPLEMENTED; M2)

`scripts/build_event_response_dataset.py` with `config/event_research.yaml` produces event × symbol
and release × symbol × window datasets, plus quality reports and a provenance record
(`metadata/research/event_response_v2.json`). The build refuses to run when local market data does
not match the committed dataset fingerprint. Families: CPI, Core CPI, NFP (FOMC and others appear in
ingestion; unscheduled FOMC is excluded from research events). Symbols: SPY (primary), QQQ.

## 4. Information decay (IMPLEMENTED and FROZEN; M3)

MI/decay methodology frozen before real data; synthetic calibration; SPY primary and residual
profiles; QQQ replication; KSG estimator sensitivity; integrated report (tags `m3-*`). **Results are
restricted and not summarized here.**

## 5. Probabilistic world models for calibration (SPECIFIED; M4-v2-S3, Gate B)

Purpose: test whether the frozen procedure (ridge F0 vs F1 with S, CV, inference, Holm) controls error
rates and has power when the truth is known. The test must use the **same fixed observation design H**
that real data impose (CLAR-01, Route B).

| World | Role | Status |
|---|---|---|
| Inherited worlds (P1 Null and Alternative, D1/D2 designs) | Size and power | Specified (DGP-SPEC-01 v7); completeness review open |
| **NS-b** | Mandatory Null: bar existence depends on \|S\| only; signed-S linear predictive value stays zero (Theorems B1/B3) | Specified; A8 application open |
| **NS-a** | Isolated diagnostic: existence depends on \|S\| and a genuine conditional volatility V that also drives prices; κ = 0 | Owner-approved architecture (Package 3); O10/O11/envelopes open |
| **RE** (random eligibility) | Sensitivity world for informative eligibility | Owner-approved (Package 4, A2, Broad STOP); RE-A2 author draft under review |

Key mechanisms:
- **Observation and selection.** Endpoint-bar existence patterns are generated conditional on the
  design: J1-A joint post-release existence product, three-state Markov pre-release activity, the
  NS-b bounded-logistic kernel, and the NS-a selection kernel θ = β_M·|S| + β_V·log(σ/g_s(L)).
- **Exact conditional sampling.** Rejection samplers with certified envelopes (O11-S3 / E3) and
  FFBS-based exact RE generation (A2). Attempt caps carry failure semantics: ND-1/ND-2/ND-3,
  STOP-INTEGRITY, and Broad STOP for RE.
- **Randomness.** A keyed RNG architecture keeps streams, keys and draws separate. Seed uniqueness
  (U-13) is a C1 obligation.
- **Materiality.** M-1 (NS-b) and M-2 (NS-a) quantitative thresholds have been approved, but
  numerical satisfaction needs NV-1, which is not authorized.

Evidence status: see [CURRENT_STATE.md](CURRENT_STATE.md) §4 and [OPEN_ISSUES.md](OPEN_ISSUES.md).
Practical feasibility is **open**. Theorem J gives symbolic nonemptiness in a reduced domain, and
the limiting witness is not a practical candidate (cost assessment W-1–W-4).

## 6. Calibration methodology and certification (SPECIFIED, prospective)

- Calibration procedure: frozen in P2 and CLAR-01. Execution is WBS 5.1, and is planned but not
  authorized.
- O3 certification strategy (v7): a seven-layer separation of law, algorithm, domination, finite
  precision, RNG, oracle and runtime. Comparison protocols CP-NSb′, CP-DS1′, CP-RE′. Failure map,
  obligation register, exposure theorems. **Nothing has been certified or executed.**
- Gate sequence: C1 implementation and oracles → C2 value freeze → C3 feasibility → Gate D readiness
  → execution → GO/NO GO → real-data H1.

## 7. Implemented M4 machinery

- `src/research/`: M4-v2 acquisition and normalization, D14 inventory, AE2 diagnostics, S1 predictive
  core, S2 inference core. These are frozen implementations, with result bindings in
  `metadata/research/`.
- The S3 synthetic generators (worlds, samplers, envelopes) are **not implemented**. That is Gate C1.

## 8. Potential future agent system (CONCEPTUAL; not approved)

The original vision layers LLM agents *above* the statistical core:

1. Domain information acquisition by a Macro, Company/Event, Geopolitical, Narrative/Dominance,
   Technical or Market Microstructure agent.
2. Canonical, timestamped evidence.
3. Probabilistic feature extraction.
4. Regime and latent-state estimation.
5. Information freshness and relevance weighting.
6. Bayesian fusion in a Supervisor layer.
7. Causal structure and temporal dependencies.
8. Uncertainty-aware inference.
9. Supervisor synthesis.
10. Decision-support output.
11. Feedback, evaluation and adaptation.

Broader coverage (for example US semiconductor and AI equities) was discussed for the product. It is
**not** part of the frozen M4 experiment, which covers CPI, Core CPI and NFP on SPY/QQQ only.

Status: roadmap WBS 8.3 "Multi-agent / causal modeling: PROPOSED / NOT AUTHORIZED". No milestone,
task or date is assigned. Precondition: a validated scientific core (WBS 6) and an owner strategy
decision (WBS 0.5).

| Category | Content |
|---|---|
| Original vision | §8 above; README's "later causal-inference / information-theoretic / multi-agent modeling" |
| Approved scientific work | Gate B of M4-v2-S3 (§5–§6) |
| Active engineering scope | Maintenance of M1/M2 pipelines only when a task authorizes it; no S3 implementation before C1 authorization |
| Future ideas | Domain agents, fusion, product, H2/H3, AoI extension, microstructure data (Databento) |
