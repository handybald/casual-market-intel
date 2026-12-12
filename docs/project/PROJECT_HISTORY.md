# Project History — Causal Market Intelligence

Navigation document. Dates come from Git tag creator dates (`git for-each-ref refs/tags`), commit
dates, the roadmap change history (`R/PROJECT_ROADMAP.md` §I, r23) and `R/MIGRATION_MANIFEST.md`
section headings. Where no source gives a date, none is stated. `R/` is defined in
[PROJECT_CHARTER.md](PROJECT_CHARTER.md). If this file disagrees with those sources, the sources win.

## 0. Origin: Macro Event Model proof of concept (September 2026)

- **`macro-event-model-v0`.** This was a separate repository (`github.com/handybald/macro-event-model-v0`)
  with two commits, both dated 2026-09-07 (`9708b39`, `536f9a3` "Build reproducible macro-event data
  pipeline"). It held a small Python package `src/macro_data` with Trading Economics, FRED, BLS and
  market-data adapters, normalization, quality checks and feature construction.
- It was **never merged** into the current repository. Current history starts with a fresh
  `initial commit` (`43a2525`, 2026-09-10), and no v0 file exists in the current tree. Its concepts
  carried forward: raw/interim/processed layering, provider-independent schemas and FRED/BLS
  validation. The implementation did not.
- Preserved, with full history, in [`legacy/macro-event-model-v0/`](../../legacy/macro-event-model-v0/README.md).
- A Codex project memory (2026-09-10) records the early provider decisions: Massive is the paid
  market-data API (not Forex Factory), Forex Factory is scraped from public historical pages, MQL5
  supplies event metadata with broker-time caveats, and FRED/ALFRED/BLS are for validation only.
  Location (local, not copied):
  `~/.codex/.chatgpt-projects/g-p-6a91ef93b3588191a8f6c740d65004ab/PROJECT_MEMORY.md`.

## 1. Data foundation — M1 (tag 2026-10-03)

- PR #1 (`e7caadb`, 2026-09-13): historical ingestion pipeline with fetch/normalize/validate adapters,
  MQL5 exporter integrity fixes and tests.
- PR #2: Forex Factory historical importer (branch `forex-factory-historical-import`; remote branch
  since deleted).
- MQL5 runner fixes (branch `fix/mql5-export-runner-review`, PR #3).
- Release-vintage macro event validation (`095041e`).
- Tag **`m1-validated-data-pipeline`** (`dffbfff`, 2026-10-03). *Discrepancy:* roadmap WBS 1.7
  reports "no M1 label found", but this tag exists and is on `origin`. This is recorded here and not
  "fixed" in the roadmap.
- **Timestamp decision.** MQL5 broker/server timezone could not be verified from Python, so MQL5
  values are quarantined and cannot upgrade any verification. Forex Factory historical pages supply
  `actual`/`forecast`/`previous` values. Their point-in-time status is explicitly labelled
  (`historical_page_unverified_point_in_time`; only 14 of 1,236 actuals match official ALFRED
  release vintages). Source: repository [`README.md`](../../README.md), "Research layer" and "The MQL5
  step is manual".

## 2. Canonical market data and macro event response — M2 (tag 2026-10-05)

- Provider-independent market data: **Alpaca SIP is the canonical 1-minute source**, Massive is a
  validation/reference provider and Alpaca IEX is a sanity check only (PR #4, `e7cad1a`; README
  "Data sources").
- Versioned core market dataset with a registered known-exception list (`b3adb1a`).
- Macro event-response research layer (`dd56e55`): surprise and response features, event × symbol
  and release × symbol × window datasets, and provenance records under `metadata/research/`.
- Tag **`m2-canonical-market-data-and-macro-response`** (→ `e7cad1a`, 2026-10-05).
- `main` stops here (`1cb3ccf` "Refresh macro response metadata after merge"). All later work is
  on `feat/information-decay-analysis`.

## 3. Information layer — M3 (2026-10-08 → 2026-10-09)

Frozen M3 methodology, synthetic calibration, then real-data information profiles.

| Tag | Date | Meaning (from tag message) |
|---|---|---|
| `m3-information-decay-calibration-freeze` | 2026-10-08 | Methodology and synthetic calibration frozen before real-data MI |
| `m3-primary-spy-information-profile-v1` | 2026-10-08 | Primary SPY profile results frozen |
| `m3-secondary-spy-residual-profile-v1` | 2026-10-09 | Residual SPY profile |
| `m3-qqq-replication-v1` | 2026-10-09 | QQQ cross-asset replication |
| `m3-ksg-sensitivity-v1` | 2026-10-09 | KSG estimator sensitivity, with D8 limitations |
| `m3-integrated-research-v1` | 2026-10-09 | Integrated report; experimental M3 closed |

**M3 results are restricted and are not restated anywhere in `docs/project/`.** The git-ignored
`docs/research/information_decay_v1_amendment_03_results.md` (never to be tracked) is checked by hash only
(`8afe2d8a…975c`, 5,753 bytes).

## 4. Predictive-value question — M4-v1 (2026-10-09 → 2026-10-17): NO GO

- M4 problem definition (`e4974be`, tag `m4-problem-definition-v1`) introduced the quantity ladder
  and H1. The M4 methodology protocol **P1** (`f7731b0`, tag `m4-methodology-protocol-v1`) followed.
- The M4-I1/I2-B outcome-free feasibility inventory (`6311f01`, `d1d76c0`) returned **NO GO** on
  sample sizes.
- Diagnostics followed: the timestamp-only coverage audit (tag `m4-timestamp-audit-v1`) found no
  duplicate, misaligned or DST defect, and the trade-eligibility pilot (tag `m4-trade-pilot-v1`)
  diagnosed missing pre-market minutes.
- **M4-v1: NO GO (permanent).** Source: M4-v2 problem definition §18, roadmap WBS 3.6.

## 5. M4-v2 (2026-10-18 → 2026-11-06)

- M4-v2 problem definition and methodology protocol **P2**: same H1, ridge F0/F1 and target, under
  an **endpoint-bar observation contract** (`39be98f`, 2026-10-18).
- Alternative C acquisition, Stage A v1–v3, recovery amendment 01, then the bound acq-v2
  Stage-B snapshot (alpaca-sip-m4v2-acq-v2; `1e7129b`).
- D14 outcome-free inventory: result bound as **GO-ELIGIBLE**, never rerun (`631eeab`).
- AE2 numerical clarification and descriptive surprise diagnostics: bound, never rerun (`6bffa88`).
- S1 synthetic predictive core (`63f15d4`) and S2 synthetic inference core (`b0d7b8c`), frozen as
  implementations on 2026-11-06.

## 6. M4-v2-S3, Gate A: CLAR-01 frozen (2026-11-07)

- Calibration amendment **CLAR-01**, "Informative Existence, Fixed-Design Conditioning and Selection
  Worlds", directions D01–D11. It conditions every synthetic world on the fixed observation design H,
  makes NS-b a mandatory Null and adds NS-a as an isolated diagnostic world with genuine conditional
  volatility.
- Owner-approved freeze: commit/tag **`m4-v2-s3-clar01-gate-a-v1` → `52d38e7a2113ac54293515c1e950baeec5d960f7`**.
  The file name still says `_DRAFT` and its banner reads "not frozen". By owner instruction, the tag
  is authoritative (roadmap §H, "Document-status ambiguity").
- **Gate A: FROZEN.** This commit is still the branch HEAD.

## 7. Workspace move outside Git (2026-11-08)

Scientific working files were moved from `/tmp`, `$HOME` and a Claude scratchpad into
`~/workspace/Research/causal-market-intel/`, using `mv -n` with SHA-256 checks before and after. This
created `MIGRATION_MANIFEST.md`, the append-only provenance ledger used ever since (manifest
"Moves" table).

## 8. Gate B1: owner-decision packages 1–4 (2026-11-15/16)

Packages 1–3 went through several versions (current: p1-v6, p2-v4, p3-v8), followed by Package 4
(p4-v1, R-1a–R-1e, 2026-11-16). They cover design and RNG ownership, the pre-release activity law
and the NS-b kernel, the NS-a volatility world, and RE completion. The roadmap was created on
2026-11-15 (r1). Detail is in [DECISION_REGISTER.md](DECISION_REGISTER.md).

## 9. Gate B closure: proof development and independent review (2026-11-17 → 2026-11-24)

| Date | Event (roadmap revision) |
|---|---|
| 2026-11-17 | Round 1 review (separate session, same model family): most R1–R10 verified; Lemma DB conditional; RE C2′ gap; synthetic-time source ambiguity (r9) |
| 2026-11-17 | Round 2 (cross-model, OpenAI Codex): PASS / PASS WITH CORRECTIONS / FAIL on two O6 domain assertions (r10) |
| 2026-11-17 | Symbolic parameter-domain specification v1 (r11) |
| 2026-11-18 | Cross-model parameter-domain review (15 findings; bounded-g necessity INCORRECT) (r12) |
| 2026-11-19 | WP-B-DR2: N4 maximizer adjudicated; O6 necessity, A-3, O7 multiset verified (scoped) (r13) |
| 2026-11-20 | WP-B-DR3: every-reading Theorem JF INCORRECT (reading R2 empties the system); reduced construction VERIFIED (r14) |
| 2026-11-21 | WP-O3S / WP-COST: O3 certification strategy and analytical cost drafted (r15); WP-B-DR4 (r16), DR5 (r17), DR6 (r18); WP-SRC independent source audit (Antigravity) |
| 2026-11-22/23 | WP-B-DR7 (r19), DR8 (r20), DR9 (r21); owner decision packets v1–v4 (PROPOSED) |
| 2026-11-24 | **WP-B-DR10: JR-1–JR-5 VERIFIED — local correction review complete** (`84066b6f…dd1a`). This is not Gate B completion. |

Reviewers caught and corrected, among others: incorrect universal feasibility readings, incomplete
O6 domain bounds, envelope and censoring misstatements, missing termination assumptions, a
cost-necessity overclaim, attempt-cap conditioning errors, an overstated RNG key-injectivity
requirement, a constant-hazard necessity error, and expected-attempt indexing (T = J+1). Each
correction is traceable through a findings → disposition → successor-version chain in `R/review-artifacts/`
(index: [SOURCE_INDEX.md](SOURCE_INDEX.md)).

## 10. Package 5 (2026-11-24T18:17:45Z)

The owner approved nine items, OD-01 to OD-09: SR-8, SC-1, D-κh, OD-IR, ER-1, RE-ALG = A2,
SR-1′ = Broad STOP, MASK-J = per-pair, SR-6. G-SEQ, A14, P4-U-3, NV-1 and Gate B exit stay OPEN.
Record: `R/review-artifacts/m4-v2-s3-gate-b1-owner-decisions-p5-v1.md` (`cb72e0d5…9913`). Roadmap r22.

## 11. WP-RE-A2 (2026-11-26): the latest scientific work on disk

These are author drafts and unreviewed: the A2 exact-generation specification and proofs, the CP-RE′
protocol, the RE obligation disposition (P4-U-3 interface, G-SEQ dependencies), O3 strategy v7 and
closure plan v18 §V. Cross-model review of claims RE-X1–RE-X16 is required under OD-04. Roadmap
**r23**.

**Nothing newer exists.** As of 2026-12-12, no research artifact is dated after 2026-11-26 (a
`find -newer` check on the research workspace found none). No OD-IR claim ledger artifact exists, and
closure plan v18 §V.1 item 6 says "not started". An assignment of the ledger to another agent in
late November produced no artifact on disk.

## 12. Consolidation (2026-12-12)

The repository was initialized and registered as a Project OS project (`causal-market-intel`, prefix
`CMI`), with this knowledge base and the legacy v0 archive. The research workspace was staged and
verified. The cutover move was deferred because an active Antigravity session is open in that
directory. See [MIGRATION_REPORT.md](MIGRATION_REPORT.md).
