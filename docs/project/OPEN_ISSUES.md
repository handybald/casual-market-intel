# Open Issues — Causal Market Intelligence

A deduplicated list of unresolved obligations as of **2026-12-12**. It is reconciled against the latest
authoritative planning record, closure plan **v18 §V.2** (`R/review-artifacts/m4-v2-s3-gate-b-consolidated-closure-plan-v18.md`,
`d2a60f6b…7353`), Package 5 §13/§15 and the RE obligation disposition v1 (`507d6643…d4d`).
Historical items that those records show as resolved are **not** listed. For example, OD-IR, SR-8,
SC-1, D-κh, ER-1, RE-ALG, SR-1′/P4-U-7, MASK-J and SR-6 were all resolved by Package 5, and
CP-RE′ was authored.

IDs are the scientific IDs used in the sources. The Project OS task IDs (CMI-nnn) are the management
mapping ([PROJECT_OS_OPERATIONS.md](PROJECT_OS_OPERATIONS.md) §7). `R/` is defined in [PROJECT_CHARTER.md](PROJECT_CHARTER.md).
Abbreviations: RA2 = RE-A2 exact generation v1; CPRE = CP-RE′ protocol v1; RED = RE obligation
disposition v1; S7 = O3 certification strategy v7.

## A. Gate B: review of existing author drafts

| ID | Description | Exact blocker | Dependencies | Evidence needed | Owner? | Stage | Completion criterion | Task |
|---|---|---|---|---|---|---|---|---|
| REV-REX | Cross-model review of RE-X1–RE-X16 (RA2, CPRE, RED, S7). **Stage A findings persisted 2026-12-13** (`m4-v2-s3-gate-b-wp-re-a2-review-findings-v1.md`; second audit `m4-v2-s3-gate-b-wp-re-a2-review-findings-agy-audit-v1.md`). Remaining: author disposition of 5 REJECTED and 4 VERIFIED WITH CORRECTIONS claims | Author corrections not yet assigned | — | Immutable findings file from a non-Claude reviewer, final-text and claim-specific; author disposition | No | Gate B | Findings persisted and hashed in the manifest; each RE-X claim has a verdict | CMI-001 |
| OD-IR-LEDGER | Final claim/hash/hypothesis/reviewer ledger (OD-04) | Not started (v18 §V.1 item 6). No ledger artifact on disk | — | New ledger artifact listing every Gate B claim, its exact final-text hash, its hypotheses, and its reviewer and verdict | No | Gate B | Ledger artifact persisted. Uncovered claims identified | CMI-002 |
| REV-UNCOV | Bounded cross-model review of ledger-identified uncovered claims, including Round-1-only claims (no waiver). Known so far: C2′-J repaired text (MATH-01 v6 §K4), O1-a, O2b, O5/G5-3, O4 full corollary, O12/B3-a/Lemma F′, E3, RE C1–C3, NS-b A8, O10/O11 ([GATE_B_CLAIM_INVENTORY.md](GATE_B_CLAIM_INVENTORY.md) §4) | Needs the ledger | OD-IR-LEDGER | Findings files | No | Gate B | Every uncovered claim reviewed or explicitly withdrawn | CMI-003 |

## B. Gate B: mathematical evidence still owed

| ID | Description | Exact blocker | Dependencies | Owner? | Stage | Completion criterion | Task |
|---|---|---|---|---|---|---|---|
| BL-RE-1 | O4/O5 at the parent level for fixed D1 designs. Blocks P4-U-6 integrability (shared with the D1 fixed-design worlds) | Proof not written | — | No | Gate B | Author proof, then cross-model review VERIFIED | CMI-004 |
| DGP-COMPLETE | DGP-law completeness for D1 and D2, plus a completeness review of DGP-SPEC-01 (v7; RE law now in RA2 §3). DGP-SPEC-01 v6/v7 predates Package 5 and needs a conformance update to OD-01–OD-09 | Completeness review not started | — | No | Gate B | Completeness argument and review findings | CMI-005 |
| H-SUPPORT | Joint H-support scope under approved design/parameter conditions | Not written | DGP-COMPLETE | No | Gate B | Author proof, then review | CMI-006 |
| O10-O12 | O10 complete NS-a law proof; O12; B3-a (e), (f) and final (d) written verification; NS-a conditional-volatility specification | Proofs open | — | No | Gate B | Author proof, then review | CMI-007 |
| O11 | NS-a conditional sampler, design-level evidence (certification strategy part) | Open | O10-O12 | No | Gate B (design); C1 and D later | Strategy text, then review | CMI-008 |
| O6-O7-DOM | O6/O7 domain-level conformance and final parameter-domain conformance under OD-01/OD-02/OD-03 (v18 §V.1 item 4), including the ρ_S ∈ (0,1) versus [0,1) notation (DREV-09) | Not started | — | No | Gate B | Conformance analysis, then review | CMI-009 |
| ENV-REAL | Real-arithmetic envelope proofs (E3 family) | Open | O11 | No | Gate B | Proofs, then review | CMI-010 |
| A8-APP | Application of the A8 certification strategy (NS-b) | Open | — | No | Gate B | Application text, then review | CMI-011 |
| OP3-NOISE | Package 3 lines 614–616 (observation materialization, noise tokens) versus the RNG ledger: resolve or delegate explicitly to C1. Reported by the agy audit (row A12-9.4); first confirm it against O3 strategy v7 | Not started | — | Possibly | Gate B | Reconciliation note, then review or a stated owner question | CMI-024 |
| SR-7 | Source reconciliation item SR-7 | Open (WP-SRC audited it; no disposition) | — | Possibly (source) | Gate B | Source-reconciliation record; owner disposition if the audit requires one | CMI-012 |
| O9-CALLMAP | O9 CON-1/CON-2 call-map specification under OD-01, excluding the A14 items (v18 §V.1 item 5) | Not started | (A14 for the full O9) | No | Gate B prospective certification text | Specification, then review | CMI-015 |
| COST-FINITE | Finite expected configuration work | **UNPROVED** (v18 §V.2). Not listed as a Gate B exit condition | — | — | Recorded risk | — | (risk only) |

## C. Owner and source decisions (BLOCKED on the owner)

| ID | Description | Blocker | Stage | Task |
|---|---|---|---|---|
| G-SEQ | (a) N_design freeze identity and production-draw authorization; (b) per-cap freeze points; (c) C2 certificate object | Owner/source decision. Invariant: RE cap frozen before the first RE attempt it governs. No universal freeze rule may be invented | Gate B | CMI-013 |
| A14 | Synthetic timestamp representation, epoch, timezone, interface (O9 CON-3). Mathematical order equivalence (verified scope) stays separate from timestamp implementation certification | Owner decision | Gate B | CMI-014 |
| P4-U-3 | RE key serialization and ownership: owner decision or explicit C1 delegation (RED §5, IF-1–IF-8) | Owner | Gate B / C1 | CMI-016 |

## D. Gate B closure

| ID | Description | Dependencies | Task |
|---|---|---|---|
| REV-FINAL | Cross-model review of every other final Gate B text (v18 §V.2 "then every other final text") | All of section B | CMI-017 |
| GATEB-EXIT | Assemble Gate B exit evidence; owner exit decision | REV-REX, REV-UNCOV, REV-FINAL, G-SEQ, A14, P4-U-3 | CMI-018 |

## E. Later stages (NOT Gate B exit conditions; stage-blocked)

| ID | Description | Stage | Task |
|---|---|---|---|
| NV-1 | Outcome-free M-1/M-2 numerical verification. **NOT AUTHORIZED.** | before B2 | CMI-019 (owner authorization decision only) |
| C1-IMPL | OR-1–OR-7, OB-23, OB-24 (MASK-J interface), OB-26, P4-U-3 serialization, U-13 seed uniqueness, P4-U-5 | C1 | CMI-020 |
| C2 | Stored representations, the A-3 check at C2 values (P4-U-2 condition), enclosures, N4 on E\* (C7) | C2 | (not tasked) |
| C3 | Test-only measurements; P4-U-4 cap | C3 | (not tasked) |
| Gate D | Limits, N^RE with C:746 coverage, N_cap | D | (not tasked) |

## F. Infrastructure and project issues

| ID | Description | Task |
|---|---|---|
| VERIFY-CMDS | Configure trusted Project OS verification commands (pytest), after confirming tests touch no restricted data | CMI-022 |
| G-1 | Project OS cannot protect frozen and research paths (see [SCIENTIFIC_GOVERNANCE.md](SCIENTIFIC_GOVERNANCE.md) §8) | framework gap (not tasked) |
| DOC-DISC | Roadmap WBS 1.7 says "no M1 label found", but tag `m1-validated-data-pipeline` exists. Report to the roadmap maintainer; do not edit the roadmap from here | (note) |
| WBS-0.5 | Strategic direction: academic / investment / both (owner) | CMI-023 |
