# Current State — snapshot 2026-12-16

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
| Project OS | Registered `causal-market-intel` / `CMI`; 24 tasks (16 backlog, 7 blocked, 1 done); no runs |
| Research workspace | `research/` in the repo (git-ignored), moved 2026-12-12 (CUT-1). The old path is a symlink. Project OS base branch: `main` |

## 3. Scientific position

| Item | Value |
|---|---|
| Milestone | M4-v2-S3: calibration amendment CLAR-01 |
| Roadmap | **r23**, 2026-11-26 (`abdf4048…4848`) |
| Planning record | Closure plan **v18 §V** (2026-11-26) |
| Latest owner approvals | **Package 5**, OD-01–OD-09, 2026-11-24T18:17:45Z ([DECISION_REGISTER.md](DECISION_REGISTER.md) §4) |
| Latest review | **2026-12-18:** OpenAI (Codex) — Round-1-only batches A12-1.2, 2.1, 3.2, 3.3, 5.3, 10.1 VERIFIED; NS-b A8 application v2 A8-X1–X3 VERIFIED; ledger v2–v5 ACCEPT; MATH-01 v8 inner fold VERIFIED; domain v5 DOM-X1 VERIFIED, DOM-X2–X5 VERIFIED WITH CORRECTIONS (adopted v6). Gemini — domain v6 and v7 CORRECT WITH CORRECTIONS (adopted v7, v8); ledger v6 ACCEPT WITH CORRECTIONS (adopted v7). Earlier: **2026-12-16, OpenAI `gpt-6-astra` via Codex (cross-model):** CMI-025 corrections — 17 VERIFIED + 6 VERIFIED WITH CORRECTIONS, then the six "VERIFIED" in the round-3 bounded check; Round-1-only O5 items — 7 VERIFIED, inner-fold step VERIFIED WITH CORRECTIONS (adopted, MATH-01 v8); OD-IR ledger v2 REJECT, v3 ACCEPT WITH CORRECTIONS. Gemini-family assessments persisted alongside. Previous: WP-RE-A2 Stage A (2026-12-13) |
| Latest author work | **CMI-025 / CMI-004 (2026-12-16, Claude as author; Claude as architect/curator):** WP-RE-A2 correction addenda RA2 v2–v4, CPRE v2–v3, RED v2–v3 (complete disposition register in RED v2 §0; no finding contested); O3 strategy v8 (draw-level categorical convention, CP-DS1″); BL-RE-1Γ mask-generality reduction v1–v2. All AUTHOR DRAFT, unreviewed by a primary cross-model reviewer |
| Work since 2026-11-26 | WP-RE-A2 Stage A review and its second audit (2026-12-13). OD-IR ledger v2 (Gemini-compiled, unreviewed) persisted 2026-12-16. Two unreviewed Gemini-family assessments of the new author work persisted 2026-12-16 (`m4-v2-s3-gate-b-wp-re-a2-corrections-review-agy-v1.md`, `m4-v2-s3-gate-b-bl-re-1-gamma-review-agy-v1.md`); their points were addressed in the later addenda. Primary (OpenAI-family) review of the addenda and a cross-model check of ledger v2 are scheduled |

## 4. Evidence status, summarized

The per-claim truth is in the review findings files, starting from closure plan v18 and roadmap §D
WBS 4.7.B.C.2/.6. This table does not upgrade anything.

| Category | Examples | Status |
|---|---|---|
| Verified by cross-model review, within scope | Round 2 PASS (Lemma DB′, Γ₆ criterion, C2′-X/R, witnesses); WP-B-DR2 (N4 characterization, A-3, (D2\*) witness, O7 multiset, O9 order embedding, scoped); WP-B-DR3 (reduced Theorem J construction); DR5–DR10 items (main O3 lemmas, NS-b/DS-1 STOP consequences, mask witness, RNG stream/key/draw separation, hazard calculus H-0–H-4b, INV-RE, JR-1–JR-5) | VERIFIED **within the exact reviewed text and hypotheses** |
| Verified only by same-model-family Round 1 | O1-a, O2b (D1/D2), O4, B3-a (a)–(f), O12, Lemma FB, G5-3, RE C1–C3, E3 | **Not accepted under OD-04 (no waiver).** Needs cross-model review (CMI-002/003) |
| Conditional | P4-U-2 (on A-3 at C2 values); source-complete D1/D2 nonemptiness (on SR-8 ∈ 𝓡, now approved as all-true) | CONDITIONAL |
| Reviewer verdict VERIFIED (Stage A, within scope) | RE-X1, RE-X2, RE-X3, RE-X4, RE-X5, RE-X8, RE-X16 | Per findings file; second audit qualifies RE-X1, RE-X16 |
| Reviewer verdict VERIFIED WITH CORRECTIONS | RE-X6, RE-X7, RE-X12, RE-X15 | Corrections needed in a new author version, then bounded re-review |
| Reviewer verdict REJECTED | RE-X9 (BL-RE-1 reduction step), RE-X10, RE-X11, RE-X13, RE-X14 (CPRE) | New author versions needed, then cross-model re-review |
| PASS WITH CORRECTIONS, repaired text not re-reviewed | C2′-J (MATH-01 v6 §K4.1–K4.3) | Uncovered under OD-04 (CMI-003) |
| Blocked | P4-U-6 integrability (on BL-RE-1) | BLOCKED |
| Incorrect or withdrawn (historical) | Every-reading Theorem JF; bounded-g necessity; float64 guard threshold; censoring formula; random-majorant cost claim; late-RE option | Withdrawn or corrected through dispositions |
| Unproved | Finite expected configuration work | UNPROVED |
| Owner approved, not verified | All Packages 1–5 decisions | OWNER APPROVED; approval proves nothing |
| Executed or certified | Nothing for M4-v2-S3 | — |

## 5. Blockers

1. WP-RE-A2 author corrections are written (CMI-025, 2026-12-16); the corrected claims await primary cross-model re-review.
2. OD-IR ledger v2 exists but is unreviewed (CMI-002); a cross-model check is needed before it can route the uncovered and Round-1-only claims.
3. BL-RE-1, widened to BL-RE-1Γ, blocks P4-U-6 integrability (CMI-004). An author reduction to the parent-level O5 argument exists; it still needs review, the Round-1-only O5 items need cross-model review, and the parameter-domain table is not started.
4. Owner decisions are open: G-SEQ (CMI-013), A14 (CMI-014), P4-U-3 (CMI-016), NV-1 (CMI-019).
5. Infrastructure: Project OS gaps G-1/G-2 are open. CUT-1 is done.

## 6. Authorized versus not authorized

| Authorized (within the governance rules) | Not authorized |
|---|---|
| Author drafts and proofs for Gate B obligations; cross-model reviews; source audits; ledger work; documentation; data-pipeline maintenance tasks | NV-1; parameter selection; calibration; simulation; design draws; seed enumeration; E\* inspection; restricted M3 results; frozen-file edits; Gate B exit; agent commits or pushes |

## 7. Next actions, in dependency order

See [AGENT_HANDOFF.md](AGENT_HANDOFF.md) §3 and [PROJECT_OS_OPERATIONS.md](PROJECT_OS_OPERATIONS.md) §7.
None of these starts without owner or supervisor assignment.
