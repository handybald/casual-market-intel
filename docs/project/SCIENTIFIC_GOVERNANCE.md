# Scientific Governance — Causal Market Intelligence

Navigation and policy summary. It restates rules that exist in frozen and owner records and adds
infrastructure rules for agents. **It creates no new scientific authority.** `R/` is defined in
[PROJECT_CHARTER.md](PROJECT_CHARTER.md).

## 1. The frozen scientific contract

| Item | File | SHA-256 (verified 2026-12-12) | Freeze evidence |
|---|---|---|---|
| P1 — M4 methodology protocol v1 | `docs/research/m4_methodology_protocol_v1.md` | `26840f928ea89ca7523a5278d8e594ac6f36e9a6d08d2eedc73a3298490b5697` | tag `m4-methodology-protocol-v1` |
| P2 — M4-v2 methodology protocol | `docs/research/m4_v2_methodology_protocol.md` | `e35bd6be7a1848346416ae13ee0173c46ca2366b0af6d0c1da9d7f2abb997617` | tag `m4-v2-methodology-protocol` |
| CLAR-01 — Gate A amendment | `docs/research/m4_v2_s3_clar01_amendment_DRAFT.md` | `79e5e61e778eb26237a3d949b5683be96eacf9e0b88bc45f487c31a6335860be` | tag `m4-v2-s3-clar01-gate-a-v1` → `52d38e7a2113ac54293515c1e950baeec5d960f7` |
| M4-v2 problem definition | `docs/research/m4_v2_research_problem_definition.md` | `46d80841a0635a42eb46c82be0640c93a9bfe20ed36de79128a48fa0f7b0c329` | tag `m4-v2-problem-definition` |

Each hash was computed on the working tree **and** on the blob at the Gate A tag, and the two were
identical. "P1" is the M4-v1 methodology protocol: the manifest maps `26840f92…` to
`m4_methodology_protocol_v1.md`. The CLAR-01 file name and banner still say DRAFT. By owner
instruction the tag is authoritative, and the file is **never edited** to fix that.

**Frozen means:** no edit, rename, reformat or "clarifying" change, ever. Changes happen only through
a new, explicitly owner-approved amendment in a new file with a new freeze tag.

## 2. Source precedence

1. Frozen scientific requirements (§1).
2. Persisted, explicitly approved owner-decision records (Packages 1–5), within their scoped
   clarifications ([DECISION_REGISTER.md](DECISION_REGISTER.md)).
3. Independently verified exact claims, within their stated hypotheses and for the exact reviewed
   final text (OD-04).
4. Unreviewed author drafts (specifications, proofs, protocols).
5. Planning artifacts (closure plans), the living roadmap, owner decision *packets* (PROPOSED), and
   everything in `docs/project/` and `.projectos/management/`.

More rules:
- A newer file timestamp is **not** authority.
- A review of version *n* does not verify version *n+1*. Substantive edits need bounded re-review
  (OD-04).
- A file's location is not part of its scientific identity. Moving a file is not an amendment.
  Historical path references inside immutable records stay as written.

## 3. Status vocabulary: distinct states

| State | Meaning | Who can set it |
|---|---|---|
| PROPOSED | Suggested wording or option; not approved | Anyone |
| AUTHOR DRAFT | Written by an author session; unreviewed | Proof author |
| OWNER APPROVED | Research owner selected it, recorded in a persisted owner-decision record | **Research owner only** |
| INDEPENDENTLY VERIFIED | Exact final text checked by an independent cross-model reviewer within stated hypotheses (OD-04) | Independent reviewer (a different model family from the author), recorded in an immutable findings file |
| CONDITIONAL | True under an explicitly stated, not-yet-discharged hypothesis | Reviewer or author, with the hypothesis named |
| BLOCKED | Cannot progress until a named dependency or decision resolves | Manager or author |
| CERTIFICATION PLANNED | A prospective certification strategy exists; nothing executed | Author; reviewed under OD-04 |
| CERTIFIED | A certificate was executed and passed at the relevant gate | QA/Certification, with owner-authorized execution |
| EXECUTED | An authorized run happened, with bound logs and hashes | Only under explicit owner authorization |
| FAILED | Executed or reviewed and did not pass | Reviewer or QA |
| FROZEN | Bytes fixed by an owner-approved freeze tag | Research owner, through a tag |

Non-implications, which hold always:
- OWNER APPROVED ⇏ INDEPENDENTLY VERIFIED.
- INDEPENDENTLY VERIFIED mathematics ⇏ numerical certification ⇏ implementation correctness.
- A passing test does not approve a scientific assumption.
- A Project OS task reaching `done` does not mean Gate B exit or any scientific state change.
- An agent's approval (including a Project OS `approve` or `merge`) does not substitute for research-owner approval.
- A symbolic witness does not show practical feasibility. One failed extreme witness does not show the domain is unusable.

### 3.1 Mapping to Project OS task statuses

Project OS task statuses (`backlog, ready, in_progress, blocked, awaiting_decision, in_review,
awaiting_approval, done, cancelled`) track **work management only**. They do not represent the
scientific states above, and must not be overloaded to do so.

| Project OS status | Use in this project | Not to be read as |
|---|---|---|
| `backlog` | Unresolved obligation, not yet assigned or authorized | — |
| `ready` | Owner or supervisor has authorized the work to start | Approval of any claim |
| `blocked` | Waiting for an owner decision, a stage gate or a named dependency | — |
| `awaiting_decision` | Project OS decision gate (product, architecture, dependency) | A scientific owner decision |
| `in_review` / `awaiting_approval` | Project OS code/run review and human integration approval | INDEPENDENTLY VERIFIED, OWNER APPROVED |
| `done` | The task's deliverable (for example a new author-draft file) exists | VERIFIED, CERTIFIED, Gate exit |

The scientific state of each claim is recorded only in immutable review artifacts and owner records
in `R/`, with hashes in `R/MIGRATION_MANIFEST.md`. A task's acceptance criteria must name the
artifact and the scientific state it is expected to produce. That state is reached only when the
corresponding record exists.

## 4. Review independence (OD-04 / OD-IR, owner approved 2026-11-24)

- Acceptance requires **final-text, claim-specific, cross-model** verification.
- Substantive edits after a review need a bounded re-review.
- **No waiver** for claims reviewed only in Round 1 (same model family).
- A final claim/hash/hypothesis/reviewer ledger is required before Gate B exit.
- A proof author never certifies its own claim. With Project OS role routing, the reviewer provider
  must be a different model family from the author provider for that claim. This is enforced by
  people, not by Project OS (see [PROJECT_OS_OPERATIONS.md](PROJECT_OS_OPERATIONS.md) §6).

## 5. Stage gates

Gate A (FROZEN) → **Gate B (OPEN: DGP specification, mathematical design, independent review,
owner/source decisions)** → NV-1 (owner-authorized; before B2) → Gate C1 (implementation and oracles) →
C2 (calibration-configuration freeze) → C3 (feasibility benchmark) → Gate D (execution readiness) →
calibration execution → GO/NO GO → real-data H1. Source: roadmap WBS 4.7, CLAR-01 A12.

Code milestones (M1, M2, M3, M4, M4-v2) and scientific gates (A/B/C/D) are different axes. Do not
mix them.

## 6. Provenance rules (research workspace)

- New scientific artifacts are **new files** with a version suffix (`-vN`), created with no-overwrite
  semantics and set read-only (`0444`). Existing artifacts are never edited. 63 files in `R/` are
  currently read-only.
- Every new artifact gets an entry **appended** to `R/MIGRATION_MANIFEST.md` with SHA-256, bytes,
  lines and status. The entry records the SHA-256 of the previous manifest bytes, and the previous
  manifest must be an exact byte prefix of the new one.
- `R/PROJECT_ROADMAP.md` is a living document, updated in place, but only after verifying its
  previous hash and recording old and new hashes in the manifest.
- Owner-decision records are written only on an explicit, verbatim, timestamped owner instruction.

## 7. Restricted data and operations

Restricted, so no agent reads it:
- M3 result bodies (`docs/research/*_results.md`, `m3_integrated_research_report.md`), including the
  git-ignored `information_decay_v1_amendment_03_results.md`, which is checked by hash only and must
  never be tracked (it was purged from history on 2026-12-12 after an accidental commit).
- E\* scientific data.
- Contents of `data/` (licensed market data; git-ignored).
- `.env` (credentials; git-ignored).

Not authorized unless the owner explicitly authorizes it in a persisted record: NV-1; parameter
selection or optimization; calibration; simulation; production design draws; seed enumeration; key
allocation; D14/AE2 replay; real-data API execution; editing frozen files; rewriting owner decisions;
declaring Gate B complete; promoting drafts to VERIFIED; Git commit or push by agents.

## 8. Enforcement: what is actually enforced

| Restriction | Mechanism | Status |
|---|---|---|
| Agents never push/merge; no local commits | Project OS `allow_push: false`, `allow_local_commits: false`, `auto_merge: false` | **Enforced by Project OS** (policy table) |
| Human authorization before any implementation | `autonomy_level: 1` | **Enforced by Project OS** |
| Writes confined by provider sandbox | `agent_access: sandboxed` | Delegated to providers |
| Credential files (`.env`) not agent-writable | Project OS credential policy | **Enforced by Project OS** |
| Frozen protocols, owner records, review artifacts, manifest history | Project OS classifies `docs/research/**` and `research/**` as ordinary "code" (writable). There is **no project-configurable protected-path list** (`PROTECTED_PATTERNS` is hard-coded to `.github/workflows/*`) | **NOT enforced by Project OS. Integration gap G-1.** Partial mitigation: 63 research files are `0444` on disk (filesystem permissions only; does not stop a deliberate `chmod`); Git history detects tracked-file changes |
| Restricted-file reads | No mechanism | **NOT enforced.** Prose instruction only |
| Scientific claim approval | No mechanism | **NOT enforced.** Project OS approvals are integration approvals only |

Gap G-1 can only be closed by a change to the Project OS framework (configurable protected paths) or
by an external hook. Neither was made during the migration.
