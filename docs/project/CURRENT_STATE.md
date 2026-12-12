# Current State — snapshot 2026-12-12

This is a **navigation snapshot, not a source of scientific authority.** If it disagrees with
`R/PROJECT_ROADMAP.md` or the owner and review records, they govern. `R/` is defined in
[PROJECT_CHARTER.md](PROJECT_CHARTER.md). Refresh this file whenever the roadmap revision changes.

## 1. Programme boundaries

**Gate A FROZEN · Gate B OPEN · M4-v1 NO GO · NV-1 NOT AUTHORIZED.**

No newer authorized record changes any of these. The roadmap r23 header, closure plan v18 and the
last manifest entry (2026-11-26) all state them.

## 2. Repository and project

| Item | Value |
|---|---|
| Canonical root | `~/workspace/Repos/causal-market-intel/` |
| Active branch / HEAD | `feat/information-decay-analysis`; Gate A freeze `52d38e7` (tag `m4-v2-s3-clar01-gate-a-v1`) plus the consolidation commit and tracker tidy-up |
| `main` | Fast-forwarded to the active branch on 2026-12-12 (all finished branches merged; merged side branches deleted) |
| Remote | `origin git@github.com:handybald/casual-market-intel.git` (the "casual" spelling is historical and real) |
| Push state | `main`, the active branch and all 25 tags are on `origin` (owner-authorized push, 2026-12-12) |
| Working tree | Clean. Restricted `docs/research/information_decay_v1_amendment_03_results.md` stays on disk, git-ignored and hash-only (purged from history 2026-12-12, MIGRATION_REPORT §11) |
| Project OS | Registered `causal-market-intel` / `CMI`; 23 tasks (15 backlog, 8 blocked); no runs |
| Research workspace | Still at `~/workspace/Research/causal-market-intel/`. Cutover CUT-1 is blocked by an active Antigravity session. A verified staging copy exists |

## 3. Scientific position

| Item | Value |
|---|---|
| Milestone | M4-v2-S3: calibration amendment CLAR-01 |
| Roadmap | **r23**, 2026-11-26 (`abdf4048…4848`) |
| Planning record | Closure plan **v18 §V** (2026-11-26) |
| Latest owner approvals | **Package 5**, OD-01–OD-09, 2026-11-24T18:17:45Z ([DECISION_REGISTER.md](DECISION_REGISTER.md) §4) |
| Latest review | **WP-B-DR10** (2026-11-24): JR-1–JR-5 VERIFIED; local correction review complete |
| Latest author work | **WP-RE-A2** (2026-11-26): RA2, CPRE, RED, O3 strategy v7. **Unreviewed author drafts** |
| Work since 2026-11-26 | **None found on disk.** No OD-IR ledger artifact exists |

## 4. Evidence status, summarized

The per-claim truth is in the review findings files, starting from closure plan v18 and roadmap §D
WBS 4.7.B.C.2/.6. This table does not upgrade anything.

| Category | Examples | Status |
|---|---|---|
| Verified by cross-model review, within scope | Round 2 PASS (Lemma DB′, Γ₆ criterion, C2′-X/R, witnesses); WP-B-DR2 (N4 characterization, A-3, (D2\*) witness, O7 multiset, O9 order embedding, scoped); WP-B-DR3 (reduced Theorem J construction); DR5–DR10 items (main O3 lemmas, NS-b/DS-1 STOP consequences, mask witness, RNG stream/key/draw separation, hazard calculus H-0–H-4b, INV-RE, JR-1–JR-5) | VERIFIED **within the exact reviewed text and hypotheses** |
| Verified only by same-model-family Round 1 | O1-a, O2b (D1/D2), O4, B3-a (a)–(f), O12, Lemma FB, G5-3, RE C1–C3, E3 | **Not accepted under OD-04 (no waiver).** Needs cross-model review (CMI-002/003) |
| Conditional | P4-U-2 (on A-3 at C2 values); source-complete D1/D2 nonemptiness (on SR-8 ∈ 𝓡, now approved as all-true) | CONDITIONAL |
| Author drafts, unreviewed | RE-X1–RE-X16 (RA2, CPRE, RED, S7) | Review open (CMI-001) |
| Blocked | P4-U-6 integrability (on BL-RE-1) | BLOCKED |
| Incorrect or withdrawn (historical) | Every-reading Theorem JF; bounded-g necessity; float64 guard threshold; censoring formula; random-majorant cost claim; late-RE option | Withdrawn or corrected through dispositions |
| Unproved | Finite expected configuration work | UNPROVED |
| Owner approved, not verified | All Packages 1–5 decisions | OWNER APPROVED; approval proves nothing |
| Executed or certified | Nothing for M4-v2-S3 | — |

## 5. Blockers

1. Cross-model review of RE-X1–RE-X16 has not started (CMI-001).
2. The OD-IR ledger has not started (CMI-002). It gates the review of uncovered and Round-1-only claims.
3. BL-RE-1 blocks P4-U-6 integrability (CMI-004).
4. Owner decisions are open: G-SEQ (CMI-013), A14 (CMI-014), P4-U-3 (CMI-016), NV-1 (CMI-019).
5. Infrastructure: CUT-1 is blocked by the active session (CMI-021). Project OS gaps G-1/G-2 are open.

## 6. Authorized versus not authorized

| Authorized (within the governance rules) | Not authorized |
|---|---|
| Author drafts and proofs for Gate B obligations; cross-model reviews; source audits; ledger work; documentation; data-pipeline maintenance tasks | NV-1; parameter selection; calibration; simulation; design draws; seed enumeration; E\* inspection; restricted M3 results; frozen-file edits; Gate B exit; agent commits or pushes |

## 7. Next actions, in dependency order

See [AGENT_HANDOFF.md](AGENT_HANDOFF.md) §3 and [PROJECT_OS_OPERATIONS.md](PROJECT_OS_OPERATIONS.md) §7.
None of these starts without owner or supervisor assignment.
