# Project Charter — Causal Market Intelligence

| Field | Value |
|---|---|
| Document type | Navigation / orientation document. **Not** a scientific protocol, owner-decision record or review finding. |
| Created | 2026-12-12, during workspace consolidation (see [MIGRATION_REPORT.md](MIGRATION_REPORT.md)) |
| Precedence | Frozen protocols and persisted owner-decision records always govern. If this charter disagrees with them, they win. See [SCIENTIFIC_GOVERNANCE.md](SCIENTIFIC_GOVERNANCE.md) §2. |
| Authorization | This document authorizes no scientific work, implementation, execution or data access. |

Path notation used in all `docs/project/` files: **`R/`** is the scientific research workspace. Its
canonical target is `research/` in this repository. Until cutover CUT-1 is done (see
[MIGRATION_REPORT.md](MIGRATION_REPORT.md) §6), it lives at `~/workspace/Research/causal-market-intel/`.
That path stays valid after cutover through a compatibility symlink.

---

## 1. Mission

Causal Market Intelligence studies how financial markets respond to scheduled macroeconomic information.
It asks whether, and for how long, that information is useful for prediction. The intended answer
must be rigorous, probabilistic and information-aware. Statistical validity comes first. Narrative,
LLM-generated or backtest-driven claims are not accepted as substitutes.

The current confirmatory question (milestone M4-v2) is narrow and falsifiable. For CPI m/m, Core
CPI m/m and NFP releases, at decision ages a ∈ {1, 5, 15, 30} minutes on SPY: does a ridge forecaster
gain out-of-sample accuracy for the next five-minute return when it is also given the standardized
surprise S? Source: `R/PROJECT_ROADMAP.md` §B.2 (r23), citing the frozen M4-v2 problem definition
[`docs/research/m4_v2_research_problem_definition.md`](../research/m4_v2_research_problem_definition.md) §2, §11–§12.

## 2. The four quantities that must not be conflated

These come from the frozen M4 problem definition, as summarized in roadmap §B.1.

| # | Quantity | Question | Status |
|---|---|---|---|
| 1 | Dependence with cumulative responses I(S; R_h) | Is the surprise associated with the total move to horizon h? | Studied in M3 (frozen; results restricted, not restated here) |
| 2 | Predictive information about future returns (ΔL) | Given what the market already shows at age a, does S improve a forecast of the *next* return? | M4 / M4-v2 confirmatory endpoint; **no result exists** |
| 3 | Statistical information freshness | How does quantity 2 vary with age a? | Planned secondary question H2; **not tested** |
| 4 | Economic value of information | Would a decision-maker be better off, net of costs? | H3; **deferred** |

## 3. Two downstream objectives (owner-stated vision; no commitment selected)

The research owner stated both on 2026-11-15 (roadmap §B.1, §C). Whether to prioritize either, or
both, is **OPEN** (WBS 0.5).

### 3.1 Academic research direction
- Historical working theme: **Value-Aware Information Freshness for Dynamic State Inference**. The
  goal is to connect information-theoretic quantities, observation timeliness (age of information and
  remote inference) and decision-relevant information value in a dynamic financial environment.
- M4-v2 §19 distinguishes two ages: the age of the macro information (decision age a) and the age of
  the market observation. It names the AoI / remote-inference question as a possible **future
  exploratory line, outside H1**.
- Status: question documented. The contribution claim is `INFERRED`. No literature review exists
  (WBS 7A.1). The paper or doctoral direction is `PROPOSED / NOT AUTHORIZED` (WBS 7A.2). **No PhD topic,
  supervisor, publication or theorem has been formally approved.** None is documented.
- Academic value does **not** require a positive real-data H1 result (roadmap §C.4).

### 3.2 Investment / product direction
- Working name: **Causal Market Intelligence Engine**. It would provide probabilistic market
  intelligence, explainable market-state inference and decision support.
- Status: `PROPOSED / NOT AUTHORIZED` (WBS 7B). Trading and execution are downstream possibilities, not
  current activities.
- Investment use needs separate evidence: out-of-sample robustness, then economic value net of
  costs, spreads, slippage and latency (H3), then risk management, paper trading and operational
  validation (roadmap §C.3). **A positive ΔL result alone does not establish an investable strategy.**

## 4. Research philosophy

1. **Probability and statistics are the core.** The scientific core draws on probability theory,
   statistical inference, Bayesian reasoning, causal inference, information theory, stochastic
   processes, time-series modelling, market-microstructure concepts and regime-dependent response.
2. **LLM agents are an orchestration and interpretation layer.** They never substitute for the
   statistical validity of the model. This project is not an LLM stock-picking application.
3. **Frozen, outcome-blind protocols.** Methodology is frozen before data are touched, and amendments
   are explicit and versioned (WBS 0.2).
4. **Synthetic worlds before real data.** The procedure is calibrated on worlds whose truth is known,
   including worlds where *which prices are observed* depends on the surprise or on volatility
   (informative existence; CLAR-01). This happens before any real-data H1 evaluation.
5. **Evidence levels are kept apart.** The levels are an approved design, a conditional mathematical
   result and an empirical result. An approval of how the experiment will be built is not a result
   (roadmap §B.4).
6. **Negative results are results.** The hypothesis may fail even when the methods work.

## 5. Scope boundaries

| In scope now | Not in scope now (needs explicit owner authorization) |
|---|---|
| Gate B mathematical design for M4-v2-S3 (specification, proofs, independent review, owner/source decisions) | NV-1 numerical verification; parameter selection; calibration; simulation; design draws; seed enumeration |
| Project infrastructure, provenance and documentation | E\* scientific-data inspection; restricted M3 result inspection |
| Maintenance of the existing data pipeline (M1/M2 layers) as authorized tasks | Real-data H1 evaluation; any trading, backtesting or deployment |
| | Broader domain agents, supervisor/fusion layer, product interfaces (long-term concepts only) |

## 6. Long-term success criteria

- **Scientific.** A frozen, calibrated, outcome-blind H1 evaluation with error rates that can be
  interpreted. Calibration GO or NO GO is reported honestly, and so is the real-data result,
  whatever it is.
- **Academic.** A defensible methodological or empirical contribution, such as
  informative-existence-robust predictive evaluation or freshness / value-of-information results,
  positioned against the literature.
- **Product.** Only after the scientific criterion is met: independent evidence of economic value
  under a separate frozen H3 protocol, then operational validation.

## 7. Empirical validity versus investment utility

Scientific validity and trading profitability are separate questions, and the project keeps them
separate:

- A verified Gate B design shows only that the experiment is mathematically sound.
- A theoretical witness (for example the Theorem J limiting construction) is not a practical candidate.
  It is not evidence of feasibility at realistic values.
- A synthetic calibration result shows that the *procedure* behaves correctly when the truth is known.
  It says nothing about real markets.
- A positive H1 result is algorithm-specific predictive improvement. It is not model-free information
  and not economic value.
- A positive backtest is not proof of a profitable strategy without costs, latency, risk and
  out-of-sample validation.

## 8. Where to go next

| Need | Document |
|---|---|
| What has happened so far | [PROJECT_HISTORY.md](PROJECT_HISTORY.md) |
| Where things stand now | [CURRENT_STATE.md](CURRENT_STATE.md) |
| How the system and models fit together | [SCIENTIFIC_ARCHITECTURE.md](SCIENTIFIC_ARCHITECTURE.md) |
| Rules for changing anything | [SCIENTIFIC_GOVERNANCE.md](SCIENTIFIC_GOVERNANCE.md) |
| Agent onboarding | [AGENT_HANDOFF.md](AGENT_HANDOFF.md) |
