# Agent Handoff — Causal Market Intelligence

## 1. Read this first

1. **Where you are.** `~/workspace/Repos/causal-market-intel/` is the single canonical repository of
   a frozen-protocol scientific research programme. It is registered in Project OS as
   `causal-market-intel` (task prefix `CMI`). The scientific research workspace **`R/`** is
   `research/` in this repo (git-ignored). The old path `~/workspace/Research/causal-market-intel/`
   is a compatibility symlink to it.
2. **Active gate.** M4-v2-S3, **Gate B OPEN** (DGP specification, proofs, independent review,
   owner/source decisions). Gate A FROZEN. M4-v1 NO GO. **NV-1 NOT AUTHORIZED.**
3. **Authoritative records**, in order: frozen files in `docs/research/` (P1 =
   `m4_methodology_protocol_v1.md`, P2 = `m4_v2_methodology_protocol.md`, CLAR-01 =
   `m4_v2_s3_clar01_amendment_DRAFT.md`, frozen by tag despite its name); owner records
   `R/review-artifacts/m4-v2-s3-gate-b1-owner-decisions-p{1..5}-*.md`; review findings files;
   `R/MIGRATION_MANIFEST.md` (hashes); `R/PROJECT_ROADMAP.md` r23 and closure plan v18 §V (planning).
   Everything in `docs/project/` and `.projectos/management/` is navigation only.
4. **Prohibited.** Editing frozen files, owner records, review artifacts or earlier manifest bytes.
   Reading M3 results, E\* data or `data/`. Running NV-1, calibration, simulation, design draws,
   parameter selection or seed enumeration. Declaring anything VERIFIED, CERTIFIED or owner-approved,
   or Gate B complete. Committing or pushing.
5. **Current tasks.** `pos tasks causal-market-intel`. The mapping to WBS and sources is in
   [PROJECT_OS_OPERATIONS.md](PROJECT_OS_OPERATIONS.md) §7 and [OPEN_ISSUES.md](OPEN_ISSUES.md).
   Do not start a task that is `blocked`, and do not start one that has no owner/supervisor
   assignment.
6. **What needs independent review.** Every mathematical or protocol claim used for Gate B exit needs
   **final-text, claim-specific, cross-model review** (OD-04). That includes Round-1-only claims (no
   waiver) and any text edited after its review. Never review your own claim. The reviewer must be
   a different model family from the author.
7. **Preserving evidence.** Write new versioned files only (`-vN+1`), no-overwrite, then `chmod 0444`.
   Append a manifest entry with SHA-256, bytes, lines and status, and record the SHA-256 of the
   previous manifest bytes as an exact prefix. Never rewrite historical paths.
8. **When owner authorization is mandatory.** Any scientific choice, any gate exit, NV-1, any
   execution or data access, any amendment, P4-U-3, G-SEQ, A14, strategic direction, and pushing to
   the remote. Agents may *prepare* briefs. They may never *record* an approval without a verbatim,
   timestamped owner instruction.

## 2. Orientation map

| Question | Go to |
|---|---|
| Why does this exist? | [PROJECT_CHARTER.md](PROJECT_CHARTER.md) |
| What happened before? | [PROJECT_HISTORY.md](PROJECT_HISTORY.md) |
| Where are we now? | [CURRENT_STATE.md](CURRENT_STATE.md) |
| What are the models and the data system? | [SCIENTIFIC_ARCHITECTURE.md](SCIENTIFIC_ARCHITECTURE.md) |
| What are the rules? | [SCIENTIFIC_GOVERNANCE.md](SCIENTIFIC_GOVERNANCE.md) |
| What has the owner decided? | [DECISION_REGISTER.md](DECISION_REGISTER.md) |
| What is open? | [OPEN_ISSUES.md](OPEN_ISSUES.md) |
| Where is file X? | [SOURCE_INDEX.md](SOURCE_INDEX.md) |
| Which Gate B claims are verified? (draft) | [GATE_B_CLAIM_INVENTORY.md](GATE_B_CLAIM_INVENTORY.md) |
| How do I use Project OS? | [PROJECT_OS_OPERATIONS.md](PROJECT_OS_OPERATIONS.md) |
| How did consolidation happen, and how is it undone? | [MIGRATION_REPORT.md](MIGRATION_REPORT.md) |

## 3. Next ten priorities (scientific dependency order)

| # | Task | WBS / issue | Role | Prerequisites | Deliverable | Verification | Gate |
|---|---|---|---|---|---|---|---|
| 1 | CMI-001 → corrections | 4.7.B.C.6 REV-REX | Proof Author, then non-Claude Reviewer | Assignment | Stage A findings persisted 2026-12-13; new author versions for RE-X6/7/9–15 | Cross-model re-review of the corrected text | B |
| 2 | CMI-002 | 4.7.B.C.6 OD-IR-LEDGER | Knowledge Curator + Source Auditor | Assignment | Claim/hash/hypothesis/reviewer ledger | Ledger hashed; covers every Gate B claim | B |
| 3 | CMI-004 | 4.7.B.C.2 BL-RE-1 | Proof Author | Assignment | Parent-level O5 proof for fixed D1 | Author draft, then cross-model review | B |
| 4 | CMI-005 | 4.7.B.C.1 DGP-COMPLETE | Proof Author, then Reviewer | Assignment | D1/D2 completeness argument | Review findings | B |
| 5 | CMI-007 | 4.7.B1.3.2 O10-O12 | Proof Author | Assignment | O10/O12/B3-a proofs | Review | B |
| 6 | CMI-009 | 4.7.B.C.3 O6-O7-DOM | Proof Author | Assignment | Symbolic domain conformance (no numerics) | Review | B |
| 7 | CMI-003 | REV-UNCOV | Independent Reviewer | CMI-002 | Reviews of uncovered and Round-1-only claims | Findings | B |
| 8 | CMI-006 | H-SUPPORT | Proof Author | CMI-005 | Joint H-support proof | Review | B |
| 9 | CMI-008 | 4.7.B1.3.3 O11 | Proof Author | CMI-007 | O11 design-level evidence | Review | B |
| 10 | CMI-013 / 014 / 016 | G-SEQ, A14, P4-U-3 | **Research owner** | Owner availability | Owner-decision records | Persisted owner record | B (owner-blocked) |

Each task is complete when its acceptance criteria hold **and** the scientific record exists.
Completing a task never closes Gate B.

## 4. Practical notes

- Project OS runs execute in git worktrees and **cannot see `R/`** (gap G-2). Do research-workspace
  authoring and review in supervised sessions directly in `R/`, and track them in Project OS.
- Project OS does not protect frozen paths (gap G-1). The protection is your discipline plus
  `0444` file modes.
- Run base branch: `main` (fast-forwarded to the active branch on 2026-12-12).
- Gate B claim status draft: [GATE_B_CLAIM_INVENTORY.md](GATE_B_CLAIM_INVENTORY.md) (unreviewed agent audit; input to CMI-002).
- The repository remote is spelled `casual-market-intel`. That is not a typo to fix.
