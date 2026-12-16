# Gate B A12 Claim Inventory (agy audit, 2026-11-25): summary and reconciliation

**Navigation only. This page upgrades nothing.** It summarizes an **unreviewed agent audit** and
reconciles it with the records. The per-claim truth stays in the review findings files and, once it
exists, the OD-IR ledger (CMI-002). `R/` is defined in [PROJECT_CHARTER.md](PROJECT_CHARTER.md).

## 1. The source

| Field | Value |
|---|---|
| Artifact | `R/review-artifacts/m4-v2-s3-gate-b-a12-claim-inventory-agy-v1.md` (mode 0444) |
| SHA-256 | `64541158f14a963ed5b04f18d4e9a872a8433b0603eea4df3598d4c168f53e49` (56,365 bytes, 192 lines); manifest entry appended 2026-12-12 |
| Author | Antigravity CLI, model `gemini-4-neon-high` (Gemini family), read-only session |
| Written | 2026-11-25T23:44:26Z. Persisted verbatim from the session transcript on 2026-12-12, with a provenance header |
| Status | **AGENT AUDIT, UNREVIEWED.** Not a review verdict, owner record or the OD-IR ledger. Best used as the starting draft for CMI-002, re-checking every row against the final-text hashes |
| Staleness | **It predates WP-RE-A2 (2026-11-26).** It lists O3 strategy only up to v6 and does not know RE-A2 exact generation v1, CP-RE′ protocol v1, the RE obligation disposition v1 or O3 strategy v7 |

Its method matches OD-04: verdicts are pinned to exact final-text hashes, nothing is inferred from
predecessors, and Round 1 (same model family) does not count.

## 2. Status counts as the audit reported them (43 rows, CLAR-01 §A12 items 1–12)

| Audit status | Count | Rows |
|---|---|---|
| VERIFIED (hash-matched cross-model verdict) | 17 | 1.3, 2.2, 4.1, 5.2, 6.1–6.3, 7.1, 9.1–9.3, 11.1, 11.2, 12.1–12.4 |
| CONDITIONAL | 6 | 2.3 (A14/O9 timing), 4.4 (P4-U-1, CP-RE′), 8.1 (O9 call map, A14), 9.4 (P4-U-3, OP3:614–616), 11.3 (post-Package-5 domain conformance), 12.5 (G-SEQ) |
| AUTHOR DRAFT (no qualifying cross-model verdict) | 13 | 1.1, 1.2, 1.4, 2.1, 3.1, 3.2, 3.3, 4.2 (partial), 4.3, 5.1, 5.3, 10.1, 10.2 |
| MISSING EVIDENCE | 7 | 1.5 (SR-7), 2.4 (P4-U-2), 4.5 (P4-U-1), 5.4 (P4-U-6), 8.2 (O9 call map / A14), 9.5 (CP-RE′), 11.4 (final domain conformance) |

## 3. Reconciliation with records written after the audit

| Audit row | Audit said | Records now say | Net status |
|---|---|---|---|
| 4.5 P4-U-1 | No final text | RA2 §5, Theorem 5.3; RED §1 | AUTHOR PROOF DRAFT. Review in RE-X claims (CMI-001) |
| 2.4 P4-U-2 | No final text | RA2 §6; RED §2 | AUTHOR PROOF DRAFT, CONDITIONAL on A-3 at the C2 values (CMI-001) |
| 5.4 P4-U-6 | No final text | RA2 §7; RED §3 | E.4/E.5/C5 AUTHOR DRAFT; integrability **BLOCKED on BL-RE-1** (CMI-004) |
| 9.5 CP-RE′ | Not written | CP-RE′ protocol v1; O3 strategy v7 | AUTHOR DRAFT (CMI-001). Whether it closes "O3 STRATEGY INCOMPLETE" is for the review to decide |

**Update 2026-12-13:** the RE-X review (CMI-001) is now persisted: `R/review-artifacts/m4-v2-s3-gate-b-wp-re-a2-review-findings-v1.md` (Stage A, OpenAI `gpt-6-astra`; 7 VERIFIED, 4 VERIFIED WITH CORRECTIONS, 5 REJECTED) and its unreviewed second audit `…-agy-audit-v1.md` (Gemini). The rows above that point to CMI-001 take their status from those per-claim verdicts; this page does not restate them.

Every other row is consistent with [CURRENT_STATE.md](CURRENT_STATE.md) §4 and
[OPEN_ISSUES.md](OPEN_ISSUES.md).

## 4. What the audit added to the trackers

| Audit item | Was it tracked before? | Now tracked as |
|---|---|---|
| **A12-1.4 C2′-J** repaired normalization (MATH-01 v6 §K4.1–K4.3). Round 2 gave PASS WITH CORRECTIONS; the repaired text was never re-reviewed cross-model | **No** (only Round-1-only claims were listed) | REV-UNCOV scope (CMI-003) |
| A12-5.3 O4 full corollary (O5 rates and moments via T1-transfer) | Only as "O4" in the Round-1-only list | Named in REV-UNCOV scope (CMI-003) |
| A12-1.1 DGP-SPEC-01 v6/v7 predates Package 5 and needs a conformance update to OD-01–OD-09 | Partly (completeness review only) | DGP-COMPLETE scope (CMI-005) |
| A12-11.3/11.4 domain conformance, including the ρ_S ∈ (0,1) versus [0,1) notation (DREV-09) | Partly (no ρ_S item) | O6-O7-DOM scope (CMI-009) |
| A12-9.4 residual: **OP3:614–616** observation materialization and noise tokens, to be resolved or delegated to C1 | **No** | New issue OP3-NOISE, **CMI-024** |

The audit's §4 Group A (ten uncovered final-text drafts) is effectively a first draft of the list
that CMI-002 must produce. The ledger still has to be built and hashed on its own.
