# Plan — CMI-002

## Instructions for the developer (manager)

<!-- RUN-0096 · planning · manager · 2026-12-13T02:19:54+00:00 -->

## Scope
Compile one new research artifact, `R/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md`. It is the claim/hash/hypothesis/reviewer ledger that the owner record P5 OD-04 §6 (OD-IR) requires: "a claim/hash/hypothesis ledger compiled before Gate B closure". It is listed in §15 as not compiled, and closure plan v18 §V.1 item 6 says "not started".

"Every Gate B claim" means the union of the following, with duplicates removed:
1. CLAR-01 §A12 items 1–12. The agy audit has 43 rows (A12-1.1 … A12-12.5).
2. RE-X1–RE-X16 (RED §8, `m4-v2-s3-gate-b-re-obligation-disposition-v1.md`:235–254).
3. Claims carried in the cross-model findings files: WP-B DR2–DR10 findings, Round-2 findings, independent-domain-review findings, WP-SRC source audit, and WP-RE-A2 Stage A findings (`e2620e9a…703a39`).
4. Claims reviewed only in the Round-1 (same-family) findings.
5. The REV-UNCOV items already known from OPEN_ISSUES and GATE_B_CLAIM_INVENTORY §4: C2′-J repaired text (MATH-01 v6 §K4), O1-a, O2b, O5/G5-3, O4 full corollary, O12/B3-a/Lemma F′, E3, RE C1–C3, NS-b A8, O10/O11.

## Out of Scope
- Reviewing, re-deriving or judging any claim. The ledger only transcribes verdicts that exist in immutable findings files. A curator verdict is not a verdict.
- Promoting anything to INDEPENDENTLY VERIFIED, CERTIFIED or OWNER APPROVED, or implying Gate B exit.
- Editing any existing artifact, owner record, frozen file, earlier manifest byte, or the agy draft.
- Author corrections for RE-X6/7/9–15 (CMI-001) and reviews of uncovered claims (CMI-003).
- Updating the roadmap or the `docs/project/` trackers. Those are follow-ups after the ledger is persisted.
- Opening M3 results, E\* data or `data/`. NV-1, numerics, parameter selection, seeds.

## Requirements
R1. One row per claim with these columns:
- claim ID and short statement;
- source artifact path;
- section or line anchor;
- **SHA-256 of the current final text**, recomputed at compile time with `shasum -a 256`;
- stated hypotheses or conditions (for example A-3 at the C2 values, BL-RE-1, G-SEQ, A14, P4-U-3);
- author model family;
- reviewer artifact, its SHA-256, reviewer provider/model and model family;
- the verdict, quoted verbatim with its anchor;
- the SHA-256 of the text the verdict was pinned to;
- hash match (Y/N);
- review round (R1 same-family / cross-model);
- supersession (newer version or erratum, with hash);
- OD-04 ledger class.

R2. Ledger classes come from the OD-04 text only:
- (a) hash-matched cross-model VERIFIED/PASS with matching scope and hypotheses: "not re-reviewed under OD-04";
- (b) PASS WITH CORRECTIONS or VERIFIED WITH CORRECTIONS, corrections not re-verified;
- (c) REJECTED or FAILED;
- (d) Round-1-only;
- (e) final text edited since the verdict (hash mismatch);
- (f) no cross-model verdict (uncovered);
- (g) owner-blocked or missing final text.

Classes (b)–(g) need a bounded cross-model pass and are flagged for CMI-003 or CMI-001. The ledger does not use the word "VERIFIED" as its own status. It quotes reviewer verdicts and labels them as such.

R3. Re-check every row of the agy A12 draft (`64541158…3e49`) against the current hashes. Record each row's agy status next to the ledger class and mark any differences. Apply the GATE_B_CLAIM_INVENTORY §3 reconciliation (rows 2.4, 4.5, 5.4, 9.5 now point to RA2, CPRE, RED and S7).

R4. RE-X1–16 take their verdicts from the Stage A findings (7 VERIFIED, 4 VERIFIED WITH CORRECTIONS, 5 REJECTED). Note the manifest erratum of 2026-12-13. The Gemini second audit (`e53b7db9…fc29`) is recorded as an unreviewed corroborating audit only. Its qualifications on RE-X1, RE-X12 and RE-X16 are noted, but it is not a verdict.

R5. Separate sections:
- §Uncovered claims (class f);
- §Round-1-only claims (class d);
- §Needs re-review (classes b, c, e);
- §Owner-blocked (class g).

R6. A header that includes:
- document type: CURATION ARTIFACT (not a review, owner record or disposition);
- compiler model family;
- snapshot date;
- the input artifact list with SHA-256 values;
- the statement "nothing upgraded; Gate A FROZEN · Gate B OPEN · M4-v1 NO GO · NV-1 NOT AUTHORIZED";
- the note that the ledger itself needs cross-model checking under CMI-003/CMI-017 before it is relied on for Gate B exit.

R7. Provenance procedure (AGENT_HANDOFF §1.7, SCIENTIFIC_GOVERNANCE §6):
1. Create the file no-overwrite (`set -o noclobber`), then `chmod 0444`.
2. Record SHA-256, bytes and lines.
3. Append a `R/MIGRATION_MANIFEST.md` entry with path, SHA-256, bytes, lines and status. The entry also gives the SHA-256, bytes and lines of the previous manifest bytes as an exact prefix. Previous manifest at planning time: `f4be52a5…43f49f`, 151467 bytes.
4. Verify with `cmp`/`head -c` that the old manifest is a byte prefix of the new one.

R8. Reads only, plus that one create and one append. Write a command audit into the structured result.

## Acceptance Criteria
- [ ] `R/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md` exists in the **canonical** R/, has mode 0444, and did not exist before the run.
- [ ] Every claim in Scope items 1–5 has a row. Coverage check: the ledger has all 43 A12 row IDs, RE-X1…RE-X16, and every REV-UNCOV item named in OPEN_ISSUES. The structured result lists each missing ID, and there should be none.
- [ ] Every row has the R1 fields. Every final-text SHA-256 in the ledger equals `shasum -a 256` of the cited file at verification time. A reviewer can spot-check this.
- [ ] Every verdict cell quotes a findings file by path, SHA-256 and anchor. There are no unsourced verdicts.
- [ ] The §Uncovered, §Round-1-only, §Needs re-review and §Owner-blocked lists are present, and their IDs match the class column.
- [ ] Differences from the agy draft are listed row by row.
- [ ] A new manifest entry is appended. The pre-run manifest bytes are an exact prefix of the new manifest (`cmp -n 151467` or equivalent passes), and the entry's ledger SHA-256 matches the file.
- [ ] Before and after SHA-256 lists of all other files in `R/review-artifacts/` and `docs/research/` frozen files are identical. `git status` in the repo shows no tracked changes.
- [ ] The ledger contains no promotion language. A grep for the curator's own use of VERIFIED, CERTIFIED or APPROVED returns only quoted reviewer or owner text. The header states that nothing was upgraded and Gate B is OPEN.
- [ ] The command audit shows no access to `data/`, E\* data, `docs/research/*_results.md`, `m3_integrated_research_report.md` or amendment-03 results, and no numerical execution.

## Dependencies / roles
- No blocking task dependency. CMI-003 and CMI-017 depend on this task.
- Snapshot assumption: RE-X6/7/9–15 are recorded at their Stage A state (needs correction or rejected). CMI-001 corrections supersede them through a later ledger v2. This avoids holding up CMI-003.
- Roles: a Knowledge Curator/Source Auditor compiles the ledger (any model family; it transcribes only). The independent check of the ledger is CMI-003/CMI-017 and must be a model family different from the compiler's.

## Implementation plan (once the location decision is made)
1. Hash and list all inputs in the canonical R/.
2. Read CLAR-01 §A12 (frozen, readable), the agy draft, RED §8 and each findings or disposition file, and extract the claim and verdict tuples.
3. Recompute the current hash of each claim's source and compare it with the hash the verdict was pinned to.
4. Classify each claim under R2 and build the R5 sections.
5. Write the file no-overwrite, `chmod 0444`, append the manifest entry, and run the prefix and immutability checks.

## Instructions for the developer (manager)

<!-- RUN-0096 · planning · manager · 2026-12-13T02:34:22+00:00 -->

## Scope
Compile one new curation artifact in the **canonical** research workspace `R/ = ~/workspace/Repos/causal-market-intel/research/`:
- `R/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md`

It is the claim/hash/hypothesis/reviewer ledger required by OD-04/OD-IR (P5 owner record §6, §15). Closure plan v18 §V.1 item 6 lists it as not started.

DEC-119 option A applies: read access to all of `R/`, create access for this one file, and append-only access to `R/MIGRATION_MANIFEST.md`. Nothing is written in the worktree's partial `research/` copy.

"Every Gate B claim" is the de-duplicated union of:
1. CLAR-01 §A12 items 1–12, covering all 43 agy rows (A12-1.1 … A12-12.5).
2. RE-X1–RE-X16 from RED §8 (`m4-v2-s3-gate-b-re-obligation-disposition-v1.md`, `507d6643…8d4d`).
3. Claims carried in the cross-model findings files:
   - WP-B DR2–DR10 review findings;
   - `independent-review-round2-findings-v1`;
   - `independent-domain-review-findings-v1`;
   - `wp-src-independent-source-audit-v1`;
   - `wp-re-a2-review-findings-v1` (`e2620e9a…703a39`).
4. Claims reviewed only in `independent-review-round1-findings-v1` (same model family).
5. The REV-UNCOV items in OPEN_ISSUES and GATE_B_CLAIM_INVENTORY §4:
   - C2′-J repaired text (MATH-01 v6 §K4);
   - O1-a, O2b, O5/G5-3;
   - O4 full corollary;
   - O12/B3-a/Lemma F′;
   - E3, RE C1–C3, NS-b A8, O10/O11.

## Out of Scope
- Reviewing, re-deriving or judging any claim. The ledger only transcribes verdicts that already exist in immutable findings files.
- Any promotion to INDEPENDENTLY VERIFIED, CERTIFIED or OWNER APPROVED, and any implication of Gate B exit.
- Editing any existing file: artifacts, owner records, dispositions, the agy draft, frozen `docs/research/` files, or existing manifest bytes.
- RE-X corrections (CMI-001) and reviews of uncovered claims (CMI-003).
- Updates to the roadmap, `docs/project/` or Knowledge files. Those are follow-ups.
- Restricted material: `data/`, E\* data, `docs/research/*_results.md`, `m3_integrated_research_report.md`, amendment-03 results. Also NV-1, numerics, parameter selection and seeds.
- Commit or push.

## Requirements
**R1. Row fields.** One row per claim, with:
- claim ID and short statement;
- source artifact path and anchor;
- **current final-text SHA-256**, computed with `shasum -a 256` at compile time;
- hypotheses or conditions;
- author model family;
- reviewer artifact, its SHA-256, and the reviewer's model and model family;
- the verdict quoted verbatim, with its anchor;
- the hash the verdict was pinned to;
- hash match (Y/N);
- review round (R1 same-family / cross-model);
- supersession (newer version or erratum, with hash);
- ledger class.

**R2. Classes.** Every row gets exactly one class, taken from OD-04 wording only:
- (a) hash-matched cross-model VERIFIED/PASS with matching scope;
- (b) WITH CORRECTIONS, corrections not re-verified;
- (c) REJECTED or FAILED;
- (d) Round-1-only;
- (e) final text edited since the verdict (hash mismatch);
- (f) uncovered;
- (g) owner-blocked or missing final text.

Classes b–g are flagged for CMI-001 or CMI-003. The curator never uses VERIFIED as their own status.

**R3. Agy re-check.** Re-check every row of the agy draft (`64541158…3e49`) against current hashes. Show the agy status next to the ledger class and flag any difference. Apply the GATE_B_CLAIM_INVENTORY §3 reconciliation: rows 2.4, 4.5, 5.4 and 9.5 now point to RA2, CPRE, RED and S7.

**R4. RE-X verdicts.**
- RE-X1–16 take their verdicts from the Stage A findings: 7 VERIFIED, 4 VERIFIED WITH CORRECTIONS, 5 REJECTED.
- Note the manifest erratum of 2026-12-13.
- Record the Gemini audit (`e53b7db9…fc29`) as an unreviewed corroborating audit only. Note its qualifications on RE-X1, RE-X12 and RE-X16, but do not treat it as a verdict.
- Record RE-X6/7/9–15 at their Stage A state. A later ledger v2 will record supersession by CMI-001.

**R5. Sections.** Separate sections for:
- §Uncovered (f);
- §Round-1-only (d);
- §Needs re-review (b, c, e);
- §Owner-blocked (g).

**R6. Header.** The header states:
- document type: CURATION ARTIFACT;
- compiler model family;
- snapshot date;
- the input list with SHA-256 values;
- "nothing upgraded; Gate A FROZEN · Gate B OPEN · M4-v1 NO GO · NV-1 NOT AUTHORIZED";
- that the ledger itself needs a cross-model check (CMI-003/CMI-017) before anyone relies on it.

**R7. Provenance.**
1. Before writing anything, check the pre-run manifest: SHA-256 `f4be52a544f3f349e62bebcb89b893fc442eda0dda896bf64d7dc9546343f49f`, 151467 bytes. If either value has changed, stop and report.
2. Copy the pre-run manifest to a temp location outside the repo.
3. Take a before-snapshot of SHA-256 values for all of `R/` (excluding the manifest) and for the frozen `docs/research/` files.
4. Create the ledger with `set -o noclobber`, then `chmod 0444` it. Record its SHA-256, bytes and lines.
5. Append a manifest entry with path, SHA-256, bytes, lines and status (CURATION ARTIFACT / unreviewed). The entry also records the previous manifest's SHA-256, bytes and lines.
6. Append with `>>` only. Never open the manifest in an editor and never rewrite it.
7. Verify with `cmp -n 151467 <temp copy> R/MIGRATION_MANIFEST.md`.

**R8. Command audit.** The only writes are that one create and that one append. The structured result includes a full command audit.

## Acceptance Criteria
- [ ] The ledger file exists in canonical `R/review-artifacts/`, has mode `0444`, and was absent before the run (an `ls` before and after shows it).
- [ ] The coverage check passes: all 43 A12 IDs, RE-X1…RE-X16 and every REV-UNCOV item from Scope item 5 have a row. The result lists missing IDs, and there should be none.
- [ ] Every row has the R1 fields. Every final-text SHA-256 in the ledger equals `shasum -a 256` of the cited file at verification time. Spot-check at least 10 rows plus all RE-X rows.
- [ ] Every verdict cell cites a findings file by path, SHA-256 and anchor. No verdict is unsourced.
- [ ] The four R5 sections are present, and their ID sets equal the corresponding class-column sets.
- [ ] Differences from the agy draft are listed row by row.
- [ ] The manifest has exactly one new appended entry, `cmp -n 151467` against the pre-run copy passes, and the entry's ledger SHA-256, bytes and lines match the file.
- [ ] Before and after SHA-256 lists for all other files in `R/`, and for the frozen `docs/research/` files, are identical. `git status` shows no tracked changes.
- [ ] A grep for VERIFIED, CERTIFIED and APPROVED in the ledger finds them only inside quoted reviewer or owner text. The header states that nothing was upgraded and Gate B is OPEN.
- [ ] The command audit shows no access to restricted paths and no numerical, simulation or pipeline execution.

## Dependencies / roles
- **Prerequisites:** DEC-119 (accepted). No blocking task.
- **Downstream:** CMI-003 and CMI-017 depend on this task.
- **Compiler:** Knowledge Curator/Source Auditor, any model family. Record the family in the header.
- **Independent check of the ledger:** CMI-003/CMI-017, by a different model family from the compiler.
- **Human:** checks the manifest append before anyone relies on it (DEC-119 trade-off).

## Implementation plan
1. Run the pre-flight hash checks (R7 steps 1–3).
2. Hash and inventory all inputs.
3. Extract claim and verdict tuples from CLAR-01 §A12, the agy draft, RED §8 and each findings or disposition file.
4. Compare the current hashes with the pinned hashes.
5. Classify each claim, build the sections and the agy diff.
6. Write no-overwrite, `chmod 0444`, append to the manifest.
7. Run the prefix, immutability, coverage and promotion-language checks, then report the command audit.

## Instructions for the developer (manager)

<!-- RUN-0098 · planning · manager · 2026-12-13T06:34:04+00:00 -->

## Scope
Compile one new curation artifact in the canonical research workspace (R/ = ~/workspace/Repos/causal-market-intel/research/): `R/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md`. This is the claim/hash/hypothesis/reviewer ledger that OD-04/OD-IR requires (P5 owner record §6, §15; closure plan v18 §V.1 item 6). Under DEC-119 option A the run gets:
- read access to all of R/;
- permission to create this one file;
- append-only access to `R/MIGRATION_MANIFEST.md`.

Nothing is written in the worktree's partial `research/` copy.

"Every Gate B claim" means the following, with duplicates removed:
1. CLAR-01 §A12 items 1–12. This is all 43 agy rows, A12-1.1 to A12-12.5.
2. RE-X1–RE-X16 from RED §8 (`m4-v2-s3-gate-b-re-obligation-disposition-v1.md`, 507d6643…8d4d).
3. Claims carried in the cross-model findings files:
   - WP-B DR2–DR10 review findings;
   - independent-review-round2-findings-v1;
   - independent-domain-review-findings-v1;
   - wp-src-independent-source-audit-v1;
   - wp-re-a2-review-findings-v1 (e2620e9a…703a39).
4. Claims reviewed only in independent-review-round1-findings-v1 (same model family).
5. The REV-UNCOV items in OPEN_ISSUES and GATE_B_CLAIM_INVENTORY §4: C2′-J repaired text (MATH-01 v6 §K4), O1-a, O2b, O5/G5-3, the O4 full corollary, O12/B3-a/Lemma F′, E3, RE C1–C3, NS-b A8, and O10/O11.

## Out of Scope
- Reviewing, re-deriving or judging any claim. The ledger only transcribes verdicts that already exist in immutable findings files.
- Promoting anything to INDEPENDENTLY VERIFIED, CERTIFIED or OWNER APPROVED, or implying Gate B exit.
- Editing any existing file: artifacts, owner records, dispositions, the agy draft, frozen docs/research/ files, or existing manifest bytes.
- RE-X corrections (CMI-001) and reviews of uncovered claims (CMI-003).
- Updates to the roadmap, docs/project/ trackers or Knowledge files. These are follow-ups.
- Restricted material: data/, E* data, docs/research/*_results.md, m3_integrated_research_report.md, amendment-03 results.
- NV-1, numerics, parameter selection, seeds.
- Commit or push.

## Requirements
**R1. Row fields.** One row per claim, with these fields:
- claim ID and short statement;
- source path and anchor;
- current final-text SHA-256, from `shasum -a 256` at compile time;
- hypotheses and conditions (for example A-3 at the C2 values, BL-RE-1, G-SEQ, A14, P4-U-3);
- author model family;
- reviewer artifact, its SHA-256, and the reviewer's model and model family;
- the verdict, quoted verbatim, with its anchor;
- the hash the verdict was pinned to;
- hash match (Y/N);
- review round (R1 same-family or cross-model);
- supersession (newer version or erratum, with hash);
- ledger class.

**R2. Classes.** Every row gets exactly one class, using OD-04 wording only:
- (a) hash-matched cross-model VERIFIED/PASS, with matching scope and hypotheses;
- (b) WITH CORRECTIONS, and the corrections were not re-verified;
- (c) REJECTED or FAILED;
- (d) Round-1-only;
- (e) final text edited since the verdict (hash mismatch);
- (f) uncovered;
- (g) owner-blocked or missing final text.

Classes b–g are flagged for CMI-001 or CMI-003. The curator never uses VERIFIED as their own status.

**R3. Agy re-check.** Re-check every row of the agy draft (64541158…3e49) against the current hashes. Show the agy status next to the ledger class and flag every difference. Apply the GATE_B_CLAIM_INVENTORY §3 reconciliation: rows 2.4, 4.5, 5.4 and 9.5 now point to RA2, CPRE, RED and S7 respectively.

**R4. RE-X verdicts.**
- RE-X1–16 take their verdicts from the Stage A findings: 7 VERIFIED, 4 VERIFIED WITH CORRECTIONS, 5 REJECTED.
- Note the manifest erratum of 2026-12-13.
- The Gemini audit (e53b7db9…fc29) is an unreviewed corroborating audit only. Note its qualifications on RE-X1, RE-X12 and RE-X16, but do not treat it as a verdict.
- Record RE-X6/7/9–15 at their Stage A state. A later ledger v2 will record their supersession by CMI-001.

**R5. Sections.** Separate sections for:
- §Uncovered (f);
- §Round-1-only (d);
- §Needs re-review (b, c, e);
- §Owner-blocked (g).

**R6. Header.** The header states:
- document type: CURATION ARTIFACT;
- compiler model family;
- snapshot date;
- the input list with SHA-256 values;
- "nothing upgraded; Gate A FROZEN · Gate B OPEN · M4-v1 NO GO · NV-1 NOT AUTHORIZED";
- that the ledger itself needs a cross-model check (CMI-003/CMI-017) before anyone relies on it.

**R7. Provenance.**
1. Pre-flight: check that the manifest SHA-256 is f4be52a544f3f349e62bebcb89b893fc442eda0dda896bf64d7dc9546343f49f and its size is 151467 bytes. If either has changed, stop and report.
2. Copy the manifest to a temp location outside the repository.
3. Take a before-snapshot of the SHA-256 of every file in R/ except the manifest, and of the frozen docs/research/ files.
4. Create the ledger with `set -o noclobber`, then `chmod 0444` it. Record its SHA-256, bytes and lines.
5. Append exactly one manifest entry with `>>`. The entry gives the ledger's path, SHA-256, bytes, lines and status (CURATION ARTIFACT / unreviewed), plus the SHA-256, bytes and lines of the previous manifest.
6. Verify with `cmp -n 151467 <copy> R/MIGRATION_MANIFEST.md`.

**R8. Writes and audit.** The only writes are that one create and that one append. The structured result includes a full command audit.

## Acceptance Criteria
- [ ] The ledger exists in canonical R/review-artifacts/, has mode 0444, and was absent before the run (an `ls` before and after shows this).
- [ ] Coverage: the ledger has rows for all 43 A12 IDs, RE-X1…RE-X16 and every REV-UNCOV item in Scope item 5. The result lists any missing IDs, and there should be none.
- [ ] Every row has the R1 fields. Every final-text SHA-256 equals `shasum -a 256` of the cited file at verification time. Spot-check at least 10 rows plus all RE-X rows.
- [ ] Every verdict cell cites a findings file by path, SHA-256 and anchor. No verdict is unsourced.
- [ ] The four R5 sections are present, and each section's ID set equals the matching class-column set.
- [ ] Differences from the agy draft are listed row by row.
- [ ] The manifest has exactly one new entry. `cmp -n 151467` against the pre-run copy passes, and the entry's SHA-256, bytes and lines match the ledger.
- [ ] Before and after SHA-256 lists for all other R/ files and the frozen docs/research/ files are identical. `git status` shows no tracked changes.
- [ ] VERIFIED, CERTIFIED and APPROVED appear only inside quoted reviewer or owner text. The header states that nothing was upgraded and that Gate B is OPEN.
- [ ] The command audit shows no access to restricted paths and no numerical, simulation or pipeline execution.

## Dependencies / roles
- **Prerequisites:** DEC-119 (accepted). The path grants must actually be applied to the run, because they are currently empty (see findings).
- **Downstream:** CMI-003 and CMI-017.
- **Compiler:** Knowledge Curator / Source Auditor, any model family.
- **Ledger check:** a different model family from the compiler.
- **Human:** checks the manifest append before anyone relies on the ledger.

## Implementation plan
1. Pre-flight (R7 steps 1–3).
2. Hash and inventory all inputs.
3. Extract the claim and verdict tuples.
4. Compare current hashes with pinned hashes.
5. Classify each claim, build the R5 sections and the agy diff.
6. Create the ledger no-overwrite, `chmod 0444`, append to the manifest.
7. Run the prefix, immutability, coverage and promotion-language checks, then report the command audit.

## Implementation plan (architect)

<!-- RUN-0098 · architecture · architect · 2026-12-13T08:01:39+00:00 -->

# Architectural Implementation Plan — CMI-002 (`m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md`)

> **Governance status:** Read-only architecture plan. No files modified. No claim upgraded.
> **Programme state:** Gate A FROZEN · Gate B OPEN · M4-v1 NO GO · NV-1 NOT AUTHORIZED.

---

## 1. Architectural Context & Boundaries

### 1.1 Deliverable & Target Paths (DEC-119 Option A)
Per accepted decision `DEC-119` (Option A, decided `2026-12-13T02:33:03+00:00`), all work targets the **canonical** research workspace `R/ = /Users/ratatosk/workspace/Repos/causal-market-intel/research/` and **not** the partial git-ignored copy inside the Project OS worktree:

| Action | Canonical Path | Constraints |
|---|---|---|
| `[READ]` | `/Users/ratatosk/workspace/Repos/causal-market-intel/research/` | Read & hash all existing artifacts (`review-artifacts/`, `PROJECT_ROADMAP.md`, `MIGRATION_MANIFEST.md`). Zero modifications to existing artifacts. |
| `[READ]` | `docs/research/` (frozen protocols only: `m4_methodology_protocol_v1.md`, `m4_v2_methodology_protocol.md`, `m4_v2_s3_clar01_amendment_DRAFT.md`, `m4_v2_research_problem_definition.md`) | Read/hash only. Frozen by tag; never modified. |
| `[CREATE]` | `/Users/ratatosk/workspace/Repos/causal-market-intel/research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md` | Single new curation artifact. Created with `set -o noclobber`, immediately set `chmod 0444`. |
| `[APPEND]` | `/Users/ratatosk/workspace/Repos/causal-market-intel/research/MIGRATION_MANIFEST.md` | Append-only via `>>` (never opened in an editor, never rewritten). Pre-run `151467` bytes (`f4be52a544f3f349e62bebcb89b893fc442eda0dda896bf64d7dc9546343f49f`) must remain an exact byte prefix. |

### 1.2 Hard Prohibitions & Non-Modifications
- **Zero tracked repository changes:** `git status --short` in both the canonical repo and worktree must remain empty. No updates to `docs/project/`, `.projectos/management/`, `R/PROJECT_ROADMAP.md`, or code/tests.
- **Zero edits to existing artifacts:** Frozen protocols, owner records `p1`–`p5`, existing review findings/dispositions, agy starting draft (`64541158…3e49`), and prior bytes of `R/MIGRATION_MANIFEST.md` remain byte-identical.
- **Zero restricted-path access:** Never read or open `data/`, E\* scientific data, `.env`, `docs/research/*_results.md`, `docs/research/m3_integrated_research_report.md`, `docs/research/information_decay_v1_amendment_03_results.md`, `docs/research/information_decay_v1_amendment_03_oc.json`, or `docs/research/information_decay_v1_amendment_04_inventory.json`.
- **Zero scientific execution or promotion:** No NV-1, calibration, simulation, parameter selection, design draws, or seed enumeration. The compiler transcribes verdicts verbatim from immutable findings files and never adjudicates, re-derives, or promotes any claim.
- **Scratch isolation:** Any intermediate extraction JSON, pre-run manifest copy, before/after hash snapshots, and validation scripts live exclusively in `/tmp/cmi-002-run-0098/` (never inside the repository or `R/`).

### 1.3 Prerequisite Gate Before Developer Launch
Evidence inspected in `.projectos/management/Tasks/CMI-002/task.md` (line 20) shows `path_grants: []` despite `DEC-119` Option A being accepted. In `RUN-0096`, the architecture stage failed with a denied `ReadFile`. Before launching the developer stage of `RUN-0098`, Project OS / the operator must apply the three narrow grants declared in `required_path_permissions` (read on canonical `research/`, create on the single new ledger path, append on canonical `MIGRATION_MANIFEST.md`) plus the `required_capabilities` (`read`, `search`, `create`, `edit`, `shell`).

---

## 2. Target Document Architecture (`m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md`)

The ledger is designed as a structured, deterministic Markdown curation artifact so that both automated self-verification checks and the downstream cross-model reviewer (`CMI-003` / `CMI-017`, distinct model family) can audit every cell unambiguously.

### §0. Provenance & Governance Header (Requirement R6)
Structured metadata table containing:
- **Document type:** `CURATION ARTIFACT (UNREVIEWED — NOT A REVIEW VERDICT, OWNER RECORD, OR DISPOSITION)`
- **Obligation / Task:** `OD-04 / OD-IR (Package 5 §6, §15; Closure Plan v18 §V.1 item 6; OPEN_ISSUES OD-IR-LEDGER; Project OS CMI-002 / WBS 4.7.B.C.6)`
- **Compiler identity:** Exact provider, model name, and **model family** (recorded truthfully at compile time so `CMI-003`/`CMI-017` enforces cross-model independence per OD-04 and gap G-3).
- **Snapshot timestamp (UTC):** ISO-8601 compile timestamp.
- **Pre-run manifest anchor:** `R/MIGRATION_MANIFEST.md` SHA-256 `f4be52a544f3f349e62bebcb89b893fc442eda0dda896bf64d7dc9546343f49f`, `151467` bytes, plus exact pre-run line count.
- **Verbatim programme boundary banner:** `Nothing upgraded; Gate A FROZEN · Gate B OPEN · M4-v1 NO GO · NV-1 NOT AUTHORIZED.`
- **Reliance disclaimer:** Explicit notice that this ledger is an unreviewed curation artifact and must undergo independent cross-model checking (`CMI-003` / `CMI-017`, different model family from the compiler) before reliance for Gate B exit.
- **Snapshot boundary for CMI-001:** Explicit note that `RE-X6`, `RE-X7`, and `RE-X9`–`RE-X15` are recorded at their WP-RE-A2 Stage A findings state (`e2620e9a…703a39`), with future CMI-001 author corrections to be recorded in a subsequent versioned ledger (`-v2`).

### §1. Input Artifact Register (Requirement R6)
Complete inventory table of every consulted input file (frozen protocols `P1`, `P2`, `CLAR-01`, `M4-v2 problem definition`; owner records `p1-v6`, `p2-v4`, `p3-v8`, `p4-v1`, `p5-v1`; starting agy draft `64541158…3e49`; `RA2`, `CPRE`, `RED`, `S7`, `DGP-SPEC-01 v7`, `MATH-01 v7`, `parameter-domain-spec v4`, `symbolic-joint-feasibility v2`, `d1d2-mask-existence-addendum v1`, `analytical-cost-feasibility v7`, `closure-plan v18`, `PROJECT_ROADMAP.md r23`; all cross-model findings `WP-B-DR2..DR10`, `Round 2`, `Domain Review`, `WP-SRC`, `WP-RE-A2 Stage A`; Round-1 same-family findings; Gemini corroborating audit `e53b7db9…fc29`; and any superseded versions cited in verdict pins):
- Columns: `Short ID | Canonical Path | Artifact Role | Author / Reviewer Model Family | Current SHA-256 (full 64-hex) | Bytes | Lines`.

### §2. OD-04 Classification Taxonomy & Strict Quoting Policy (Requirement R2)
- Defines the seven mutually exclusive OD-04 classes `(a)`–`(g)` using verbatim quoted criteria from Package 5 §6 (`cb72e0d5…9913`), explicitly attributed as quoted owner-record text:
  - `(a)` — Hash-matched cross-model qualifying pass with matching scope and hypotheses (`OD-04 P5 §6 quoted rule: "not re-reviewed under OD-04"`).
  - `(b)` — Cross-model qualifying verdict with corrections not yet re-checked on final text (quoted `"WITH CORRECTIONS"`).
  - `(c)` — Cross-model verdict quoted `"REJECTED"` or `"FAILED"`.
  - `(d)` — Round-1-only (same model family; no waiver under OD-04).
  - `(e)` — Final text modified after the pinned reviewer verdict (`Hash Match = N`).
  - `(f)` — Uncovered (final text exists, no cross-model or Round-1 verdict).
  - `(g)` — Owner-blocked or missing final text.
- **Precedence rule for single-class assignment** (when multiple properties co-occur, assign the highest-priority single class and record secondary conditions in `Supersession / Notes`):
  1. Missing final text or open owner decision blocking finalization → `(g)`
  2. Cross-model `"REJECTED"` / `"FAILED"` on current text → `(c)`
  3. Cross-model `"WITH CORRECTIONS"` without re-verification of repaired text → `(b)`
  4. Cross-model verdict exists on an earlier hash (`Hash Match = N`) → `(e)`
  5. Only Round-1 same-family findings exist → `(d)`
  6. Final text exists with no findings coverage → `(f)`
  7. Hash-matched (`Y`) cross-model pass within matching scope/hypotheses → `(a)`
- **Promotion-language discipline (Acceptance Criterion 9):** The tokens `VERIFIED`, `CERTIFIED`, and `APPROVED` must NEVER appear in unquoted curator prose or curator status labels. Every occurrence in the file must be enclosed in explicit quotation marks attributed to an immutable reviewer findings file or owner record (or explicitly negated only if unavoidable — better still, avoid those tokens outside verbatim quotes altogether, using `qualifying cross-model pass`, `hash-matched`, `owner-recorded`, `unreviewed curation artifact` in curator prose).

### §3. Master Gate B Claim Ledger (Requirements R1, R2, R3, R4)
Deduplicated union of Scope items 1–5:
1. All 43 CLAR-01 §A12 rows (`A12-1.1` … `A12-12.5`), covering CLAR-01 §A12 items 1–12 (`O1`, `O1-a`, `O2a`, `O2b`, `O3`, `O4`, `O5`, `O6`, `O7`, `O8`, `O9`, `O10`, `O11`, `O12`, plus Gate B obligations).
2. All 16 RE-A2 claims (`RE-X1` … `RE-X16`) from RED §8 (`507d6643…8d4d`:235–254).
3. All claims carried in cross-model findings files (`WP-B-DR2`–`DR10`, `independent-review-round2-findings-v1`, `independent-domain-review-findings-v1`, `wp-src-independent-source-audit-v1`, `wp-re-a2-review-findings-v1`).
4. All claims reviewed only in `independent-review-round1-findings-v1` (same model family).
5. All `REV-UNCOV` items from `OPEN_ISSUES.md` and `GATE_B_CLAIM_INVENTORY.md` §4 (`C2′-J` repaired text in `MATH-01 v6 §K4`, `O1-a`, `O2b`, `O5/G5-3`, `O4` full corollary, `O12/B3-a/Lemma F′`, `E3`, `RE C1–C3`, `NS-b A8`, `O10/O11`).

**Required columns (16 columns, full 64-char hex SHA-256 values, no truncation in data cells):**
1. `Claim ID`
2. `Short Statement`
3. `Source Artifact Path`
4. `Section / Line Anchor`
5. `Current Final-Text SHA-256` (live `shasum -a 256` at compile time, or `N/A (no final text)`)
6. `Stated Hypotheses / Conditions` (e.g., `A-3 at C2 values`, `BL-RE-1`, `G-SEQ`, `A14`, `P4-U-3`, `D08/D11`, `OD-01..OD-09`)
7. `Author Model Family`
8. `Reviewer Artifact & SHA-256` (canonical path + full 64-hex SHA-256, or `None`)
9. `Reviewer Provider / Model & Family`
10. `Quoted Verdict & Anchor` (verbatim quote in `"..."` + exact section/line anchor; `None` if uncovered)
11. `Verdict-Pinned SHA-256` (exact hash pinned by the findings file, or `Not pinned` / `None`)
12. `Hash Match` (`Y` / `N` / `N/A`)
13. `Review Round` (`Cross-model` / `R1 same-family` / `None`)
14. `Supersession` (newer artifact version or erratum with full SHA-256, e.g., `2026-12-13` manifest erratum, or pending `CMI-001` note)
15. `Agy Draft Status (2026-11-25)` (quoted agy draft label for `A12-*` rows; `Not in agy draft` otherwise)
16. `OD-04 Ledger Class & Follow-up` (`(a)`–`(g)` + follow-up task ID, e.g., `None`, `CMI-001`, `CMI-003`, `CMI-004`, etc.)

### §4. Row-by-Row Agy Starting Draft Reconciliation (`64541158…3e49`, Requirement R3)
Complete 43-row diff table (`A12-1.1` … `A12-12.5`):
- Columns: `A12 Row ID | Agy Draft Source & Hash | Current Source & SHA-256 | Agy Draft Label (quoted) | Current OD-04 Class | Diff? (Y/N) | Reconciliation Notes`.
- Explicitly applies `GATE_B_CLAIM_INVENTORY.md` §3 reconciliation:
  - `A12-2.4` (`P4-U-2`) → `RA2 §6`, `RED §2` (conditional on `A-3` at C2 values; Stage A findings linkage).
  - `A12-4.5` (`P4-U-1`) → `RA2 §5 Theorem 5.3`, `RED §1` (Stage A findings linkage).
  - `A12-5.4` (`P4-U-6`) → `RA2 §7`, `RED §3` (E.4/E.5/C5 + integrability blocked on `BL-RE-1` / `CMI-004`).
  - `A12-9.5` (`CP-RE′`) → `CPRE v1`, `S7 v7` (Stage A findings linkage).
- Flags every additional hash drift, anchor update, or class shift across all 43 rows.

### §5. WP-RE-A2 (`RE-X1`–`RE-X16`) Verdict & Corroborating Audit Notes (Requirement R4)
- Transcribes `RE-X1`–`RE-X16` verdicts strictly from `m4-v2-s3-gate-b-wp-re-a2-review-findings-v1.md` (`e2620e9a…703a39`): exact 7 `"VERIFIED"`, 4 `"VERIFIED WITH CORRECTIONS"`, 5 `"REJECTED"` breakdown.
- Cites the `2026-12-13` manifest erratum entry verbatim/by anchor.
- Records the Gemini second audit (`e53b7db9…fc29`) in a strictly separated subsection labelled **Unreviewed Corroborating Audit (NOT a verdict)**, documenting its qualifications on `RE-X1`, `RE-X12`, and `RE-X16` without substituting them for Stage A verdicts.
- Documents that `RE-X6`, `RE-X7`, and `RE-X9`–`RE-X15` remain at their Stage A snapshot state pending `CMI-001` corrections and ledger v2.

### §6. Actionable Lists by OD-04 Class (Requirement R5)
Four separate sections whose Claim ID sets must be mathematically identical to the corresponding class subsets of §3:
- **§6.1 Uncovered Claims (`class (f)`)**
- **§6.2 Round-1-Only Claims (`class (d)`)** (no waiver under OD-04; routed to `CMI-003`)
- **§6.3 Needs Re-Review (`classes (b), (c), (e)`)** (grouped by `(b)`, `(c)`, `(e)`; routed to `CMI-001` / `CMI-003`)
- **§6.4 Owner-Blocked or Missing Final Text (`class (g)`)** (explicitly naming blockers `G-SEQ`, `A14`, `P4-U-3`, `BL-RE-1`, and open authoring obligations `CMI-004`–`CMI-016`, `CMI-024`)

### §7. Coverage Proof & Deduplication Map
- Explicit 43/43 `A12-*` checklist, 16/16 `RE-X*` checklist, and Scope-item-5 `REV-UNCOV` lookup table mapping every item (`C2′-J` MATH-01 v6 §K4, `O1-a`, `O2b`, `O5/G5-3`, `O4` full corollary, `O12/B3-a/Lemma F′`, `E3`, `RE C1–C3`, `NS-b A8`, `O10/O11`) to its exact ledger Claim ID(s).
- Findings-file coverage map showing every claim from `WP-B-DR2..DR10`, `Round 2`, `Domain Review`, `WP-SRC`, `WP-RE-A2 Stage A`, and `Round 1` accounted for in §3 (with deduplication alias links where an A12 row and a findings claim represent the same mathematical statement).

### §8. Summary Accounting Table
- Counts per OD-04 class `(a)`–`(g)`, total unique claims, count of agy-draft differences, and count of claims requiring `CMI-001` / `CMI-003` / authoring / owner action.

---

## 3. Step-by-Step Implementation Procedure (Developer Run)

### Step 0 — Pre-Flight Integrity & Baseline Snapshots (R7.1–R7.3)
1. Confirm canonical `R/` exists and is readable at `/Users/ratatosk/workspace/Repos/causal-market-intel/research/`.
2. Confirm target file `R/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md` does **not** exist (`ls -la` before check).
3. Verify pre-run `R/MIGRATION_MANIFEST.md`:
   - `shasum -a 256` must equal `f4be52a544f3f349e62bebcb89b893fc442eda0dda896bf64d7dc9546343f49f`.
   - `wc -c` must equal `151467`.
   - Record `wc -l` as well.
   - **HARD STOP** and report if either SHA-256 or byte count differs.
4. Create temp directory outside the repository: `/tmp/cmi-002-run-0098/`.
5. Copy pre-run manifest verbatim to `/tmp/cmi-002-run-0098/manifest.pre`.
6. Compute sorted before-snapshots:
   - `shasum -a 256` of every file under `R/` excluding `R/MIGRATION_MANIFEST.md` → `/tmp/cmi-002-run-0098/r_before.sha256`.
   - `shasum -a 256` of the four frozen `docs/research/` files (`m4_methodology_protocol_v1.md`, `m4_v2_methodology_protocol.md`, `m4_v2_s3_clar01_amendment_DRAFT.md`, `m4_v2_research_problem_definition.md`) → `/tmp/cmi-002-run-0098/frozen_before.sha256` (verify match against `SCIENTIFIC_GOVERNANCE.md` §1).
   - Record `git status --short` in both canonical repo and worktree.

### Step 1 — Input Inventory & Live Hash Table
1. Read the tail of `R/MIGRATION_MANIFEST.md` to capture the exact append-entry format (and the `2026-12-13` erratum details).
2. Build a hash/bytes/lines index of all 114 artifacts in `R/review-artifacts/`, `R/PROJECT_ROADMAP.md`, and the 4 frozen `docs/research/` files in `/tmp/cmi-002-run-0098/hashes.json` using live `shasum -a 256` (or Python `hashlib.sha256` cross-checked against `shasum -a 256`).
3. Confirm exact pinned hashes for the agy draft (`64541158…3e49`), `RED` (`507d6643…8d4d`), `WP-RE-A2 Stage A` (`e2620e9a…703a39`), Gemini corroborating audit (`e53b7db9…fc29`), Package 5 (`cb72e0d5…9913`), and Closure Plan v18 (`d2a60f6b…7353`).

### Step 2 — Claim & Verdict Tuple Extraction
1. Read Package 5 (`p5-v1`) §§6, 15 to verify exact OD-04 / OD-IR requirements and wording.
2. Read the agy starting draft (`64541158…3e49`) in full; extract all 43 rows (`A12-1.1`…`A12-12.5`) and §4 Group A.
3. Read `RED` §8 (`507d6643…8d4d`:235–254) and §§1–7; extract `RE-X1`…`RE-X16` and their anchors in `RA2`, `CPRE`, `RED`, `S7`.
4. Read `wp-re-a2-review-findings-v1` (`e2620e9a…703a39`) in full; extract exact per-claim verdicts, anchors, pinned hashes, reviewer identity/family, and hypotheses.
5. Read Gemini corroborating audit (`e53b7db9…fc29`) for exact qualifications on `RE-X1`, `RE-X12`, `RE-X16`.
6. Read all other cross-model findings files (`WP-B-DR2`–`DR10`, `Round 2`, `Domain Review`, `WP-SRC`) and Round-1 same-family findings (`Round 1`); extract every claim tuple, verbatim verdict + anchor, reviewer model/family, and pinned hash.
7. Read the corresponding current author drafts (`DGP-SPEC-01`, `MATH-01`, `parameter-domain-spec`, `symbolic-joint-feasibility`, `d1d2-mask-existence-addendum`, `o3-certification-strategy`, `analytical-cost-feasibility`, `RA2`, `CPRE`, `RED`, `S7`) and `closure-plan-v18` §V to verify current section/line anchors, stated hypotheses, author model family, and supersession chains.
8. Persist extracted structured tuples to `/tmp/cmi-002-run-0098/claims.json`.

### Step 3 — Deduplication, Hash Comparison & Classification
1. Deduplicate claims across Scope items 1–5 while preserving explicit alias mapping in §7 so every A12 ID, RE-X ID, REV-UNCOV item, and findings-file claim ID is traceable.
2. For each claim, compute `Hash Match` (`Y`/`N`/`N/A`) by exact 64-char equality between `Current Final-Text SHA-256` and `Verdict-Pinned SHA-256`.
3. Assign exactly one OD-04 class `(a)`–`(g)` per row using the §2 precedence rule.
4. Generate the 43-row agy diff table (§4) and verify rows `2.4`, `4.5`, `5.4`, `9.5` reconciliation plus any other delta.
5. Derive §6.1–§6.4 directly from the master table's class column so set equality holds by construction.

### Step 4 — Candidate Rendering & Pre-Write Automated Verification (in `/tmp`)
1. Render the full ledger to `/tmp/cmi-002-run-0098/ledger_candidate.md`.
2. Run a read-only Python stdlib validator (`/tmp/cmi-002-run-0098/validate_ledger.py`, zero external dependencies) checking:
   - **Coverage:** 43/43 `A12-*`, 16/16 `RE-X1`–`RE-X16`, and 100% of Scope item 5 `REV-UNCOV` items present; prints `missing_ids = []`.
   - **Schema:** Every master table row has all 16 non-empty columns.
   - **100% Hash verification:** Every cited `Current Final-Text SHA-256` and `Reviewer Artifact SHA-256` in the table equals live `shasum -a 256` of the file on disk.
   - **Verdict sourcing:** Every non-`None` verdict cell contains findings path, 64-hex SHA-256, and anchor.
   - **Set equality:** Claim ID sets of §6.1 `(f)`, §6.2 `(d)`, §6.3 `(b, c, e)`, and §6.4 `(g)` exactly equal the corresponding class subsets of §3.
   - **Agy diff completeness:** §4 contains all 43 `A12-*` IDs.
   - **Promotion-language audit:** Case-insensitive grep for `VERIFIED|CERTIFIED|APPROVED` confirms every hit occurs strictly inside verbatim quoted reviewer/owner text.
3. Fix any formatting, quoting, or coverage defects in `/tmp/cmi-002-run-0098/ledger_candidate.md` and re-run the validator until all 7 checks pass with zero warnings.

### Step 5 — No-Overwrite Creation, `chmod 0444` & Append-Only Manifest Registration (R7.4–R7.6)
1. Create the canonical artifact without overwrite:
   ```sh
   (set -o noclobber && cat /tmp/cmi-002-run-0098/ledger_candidate.md > /Users/ratatosk/workspace/Repos/causal-market-intel/research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md)
   ```
2. Immediately make it read-only:
   ```sh
   chmod 0444 /Users/ratatosk/workspace/Repos/causal-market-intel/research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md
   ```
3. Compute exact SHA-256 (`shasum -a 256`), byte count (`wc -c`), and line count (`wc -l`) of the newly created canonical file.
4. Draft `/tmp/cmi-002-run-0098/manifest_entry.md` matching the existing `R/MIGRATION_MANIFEST.md` entry convention, including:
   - Ledger path (`review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md`), SHA-256, bytes, lines, mode `0444`, status `CURATION ARTIFACT / UNREVIEWED`;
   - Exact previous manifest prefix record: SHA-256 `f4be52a544f3f349e62bebcb89b893fc442eda0dda896bf64d7dc9546343f49f`, `151467` bytes, and pre-run line count;
   - Compiler model family, run ID `RUN-0098`, task `CMI-002`, `DEC-119` Option A, and notice that nothing was upgraded and cross-model checking under `CMI-003`/`CMI-017` is required.
5. Append strictly with `>>`:
   ```sh
   cat /tmp/cmi-002-run-0098/manifest_entry.md >> /Users/ratatosk/workspace/Repos/causal-market-intel/research/MIGRATION_MANIFEST.md
   ```

### Step 6 — Post-Write Provenance, Immutability & Command Audit (R7.7, R8)
1. **Prefix integrity:**
   - `cmp -n 151467 /tmp/cmi-002-run-0098/manifest.pre /Users/ratatosk/workspace/Repos/causal-market-intel/research/MIGRATION_MANIFEST.md` (must exit 0).
   - `head -c 151467 /Users/ratatosk/workspace/Repos/causal-market-intel/research/MIGRATION_MANIFEST.md | shasum -a 256` (must equal `f4be52a544f3f349e62bebcb89b893fc442eda0dda896bf64d7dc9546343f49f`).
2. **File & manifest cross-check:** Verify `ls -la` shows `-r--r--r--` (`0444`) and manifest tail SHA-256/bytes/lines match the persisted file.
3. **Immutability diffs:**
   - Recompute sorted `shasum -a 256` of all `R/` files excluding `MIGRATION_MANIFEST.md` and the new ledger → `diff` against `/tmp/cmi-002-run-0098/r_before.sha256` must be empty.
   - Recompute sorted `shasum -a 256` of all 4 frozen `docs/research/` files → `diff` against `/tmp/cmi-002-run-0098/frozen_before.sha256` must be empty.
4. **Git cleanliness:** Confirm `git status --short` is empty in both canonical repo and worktree.
5. **Re-run validator directly on the persisted `0444` file** in canonical `R/` and include explicit spot-check output (at least 10 A12 rows + all 16 RE-X rows) plus full grep output for `VERIFIED|CERTIFIED|APPROVED`.
6. **Command audit & cleanup:** Remove `/tmp/cmi-002-run-0098/` (after recording hashes/outputs) and include the complete command audit in the developer structured result confirming zero restricted-path access and zero numerical execution.

---

## 4. Verification Strategy & Acceptance Criteria Mapping

No Python source files or tracked repository files are modified, and `.projectos/config.yaml` currently defines no automated `verification.test_commands` (tracked separately under `CMI-022`, with `skip_for_docs_only: true`). No new dependencies are required. Verification consists of deterministic provenance, integrity, and schema checks executed during Steps 0, 4, and 6:

| Acceptance Criterion | Verification Mechanism | Pass Condition |
|---|---|---|
| AC-1: Ledger exists in canonical `R/`, mode `0444`, absent before run | Pre-run `ls` + post-run `ls -l` / `stat` | Absent before run; exists after run with mode `0444` |
| AC-2: Full coverage (43 A12, 16 RE-X, all Scope-5 REV-UNCOV) | Automated validator coverage check | `missing_ids = []` across all three sets |
| AC-3: All R1 fields present; final-text SHA-256 equals live `shasum -a 256` | Automated 100% hash check + explicit printout of ≥10 A12 rows & all 16 RE-X rows | 100% hash matches; zero empty R1 fields |
| AC-4: Every verdict cites findings path, SHA-256, and anchor | Automated verdict-cell parser | Zero unsourced verdicts |
| AC-5: Four R5 sections present; ID sets equal class-column sets | Automated set-equality comparison against §3 | Symmetric difference empty for all 4 sections |
| AC-6: Row-by-row agy draft differences listed | Automated 43-row presence check on §4 + explicit check on rows 2.4, 4.5, 5.4, 9.5 | All 43 A12 rows reconciled and diff-flagged |
| AC-7: Single manifest append; exact 151467-byte prefix; hashes match | `cmp -n 151467`, `head -c 151467 \| shasum -a 256`, `tail` inspection | Exit 0; prefix hash `f4be52a5…43f49f`; ledger metadata matches |
| AC-8: All other `R/` files and frozen `docs/research/` unchanged; `git status` clean | Before/after `shasum -a 256` diffs + `git status --short` | Empty diffs; clean working tree |
| AC-9: No promotion language; governance banner present | Case-insensitive `grep -nE 'VERIFIED\|CERTIFIED\|APPROVED'` audit | Every match strictly inside quoted reviewer/owner text; §0 banner verbatim |
| AC-10: Command audit confirms no restricted access or numerical runs | Full command audit in developer structured result | Only reads + 1 `noclobber` create + `chmod 0444` + 1 `>>` append; zero restricted paths or numerics |

---

## 5. Downstream Handoff Notes

- **Human check (DEC-119 trade-off):** After the developer run completes, the human operator inspects the appended `R/MIGRATION_MANIFEST.md` entry before any downstream task relies on the ledger.
- **Cross-model verification (`CMI-003` / `CMI-017`):** Must be assigned to a reviewer provider from a **different model family** than the compiler model family recorded in §0 of the ledger (gap G-3).
- **Future supersession (`CMI-001`):** Author corrections for `RE-X6`, `RE-X7`, and `RE-X9`–`RE-X15` will be reflected in a new versioned ledger (`m4-v2-s3-gate-b-od-ir-claim-ledger-v2.md`), never by editing `-v1.md`.

## Instructions for the developer (manager)

<!-- RUN-0099 · planning · manager · 2026-12-13T16:09:31+00:00 -->

# Task Refinement — CMI-002 (`m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md`)

> **Governance status:** Read-only planning refinement. No files modified. Nothing upgraded.
> **Programme state:** Gate A FROZEN · Gate B OPEN · M4-v1 NO GO · NV-1 NOT AUTHORIZED.

## Scope

Compile one new curation artifact at the **worktree-relative path only**:
- `research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md`

This artifact is the final claim/hash/hypothesis/reviewer ledger required by Package 5 owner record `OD-04` / `OD-IR` (`research/review-artifacts/m4-v2-s3-gate-b1-owner-decisions-p5-v1.md` §§6, 15; `research/review-artifacts/m4-v2-s3-gate-b-consolidated-closure-plan-v18.md` §V.1 item 6; `docs/project/OPEN_ISSUES.md` `OD-IR-LEDGER`).

**Owner-approved delivery route for DEC-119 Option A (2026-12-13):**
- Project OS agents cannot write outside the run worktree, and absolute paths trigger Project OS's prohibited-path guard (observed in `RUN-0098`).
- All reads and the single file creation use **relative repository paths only** (`research/...`, `docs/research/...`), never absolute paths.
- The run writes **only** `research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md` (gitignored under `/research/`, so `git diff` and `git status` show zero tracked changes).
- The run does **not** modify `research/MIGRATION_MANIFEST.md` or any other existing file, and does **not** run `chmod`.
- After the run finishes, the human operator copies `research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md` into canonical `R/review-artifacts/` with no-overwrite semantics, verifies its SHA-256 and byte size against the run result, sets mode `0444`, and appends the manifest entry to canonical `R/MIGRATION_MANIFEST.md` with exact pre-run prefix SHA-256 verification.

**"Every Gate B claim"** is the deduplicated union of:
1. **CLAR-01 §A12 items 1–12** (`docs/research/m4_v2_s3_clar01_amendment_DRAFT.md` lines 661–712), covering all 43 rows (`A12-1.1` … `A12-12.5`) from the starting draft `research/review-artifacts/m4-v2-s3-gate-b-a12-claim-inventory-agy-v1.md`.
2. **WP-RE-A2 claims `RE-X1`–`RE-X16`** from RED §8 (`research/review-artifacts/m4-v2-s3-gate-b-re-obligation-disposition-v1.md` lines 235–254).
3. **Claims carried in all cross-model findings files:**
   - `research/review-artifacts/m4-v2-s3-gate-b-wp-b-dr2-review-findings-v1.md` through `...-dr10-review-findings-v1.md`;
   - `research/review-artifacts/m4-v2-s3-gate-b-independent-review-round2-findings-v1.md`;
   - `research/review-artifacts/m4-v2-s3-gate-b-independent-domain-review-findings-v1.md`;
   - `research/review-artifacts/m4-v2-s3-gate-b-wp-src-independent-source-audit-v1.md`;
   - `research/review-artifacts/m4-v2-s3-gate-b-wp-re-a2-review-findings-v1.md` (Stage A).
4. **Claims reviewed only in Round 1 (same model family):**
   - `research/review-artifacts/m4-v2-s3-gate-b-independent-review-round1-findings-v1.md`.
5. **All `REV-UNCOV` items** listed in `docs/project/OPEN_ISSUES.md` and `docs/project/GATE_B_CLAIM_INVENTORY.md` §4:
   - `C2′-J` repaired text (`MATH-01 v6 §K4`); `O1-a`; `O2b`; `O5/G5-3`; `O4` full corollary; `O12/B3-a/Lemma F′`; `E3`; `RE C1–C3`; `NS-b A8`; `O10/O11`.

## Out of Scope

- Reviewing, re-deriving, or adjudicating any mathematical or specification claim. The ledger transcribes existing verdicts from immutable findings files only; a curator entry is never a verdict.
- Promoting any claim to `INDEPENDENTLY VERIFIED`, `CERTIFIED`, or `OWNER APPROVED`, or implying Gate B exit.
- Modifying `research/MIGRATION_MANIFEST.md`, running `chmod`, or editing any existing file (frozen `docs/research/` files, owner records `p1`–`p5`, existing review artifacts, dispositions, the `agy` starting draft, `research/PROJECT_ROADMAP.md`, `docs/project/*`, or `.projectos/management/*`).
- Writing outside the run worktree or using absolute filesystem paths in the plan, permissions, or ledger.
- Author corrections for `RE-X6`, `RE-X7`, `RE-X9`–`RE-X15` (`CMI-001`) and cross-model reviews of uncovered or Round-1-only claims (`CMI-003`).
- Opening restricted material: `data/`, E\* scientific data, `.env`, `docs/research/*_results.md`, `docs/research/m3_integrated_research_report.md`, or `docs/research/information_decay_v1_amendment_03_results.md`.
- Any numerical execution, NV-1, parameter selection, calibration, simulation, design draws, or seed enumeration.
- Git commits, pushes, merges, or branch operations.

## Requirements

- **R1 — Master ledger row schema (relative paths + live SHA-256):** One row per unique Gate B claim with all of:
  1. Claim ID and short statement;
  2. Source artifact relative repository path (`research/...` or `docs/research/...`) and section/line anchor;
  3. **Current final-text SHA-256** (full 64-hex), computed live at compile time with `shasum -a 256` against the worktree file (or `N/A (no final text)`);
  4. Stated hypotheses or conditions (e.g., `A-3` at C2 values, `BL-RE-1`, `G-SEQ`, `A14`, `P4-U-3`, `OD-01`–`OD-09`);
  5. Author model family;
  6. Reviewer artifact relative path and full 64-hex SHA-256 (or `None`);
  7. Reviewer provider/model and model family;
  8. Verbatim quoted verdict with exact section/line anchor (or `None`);
  9. Verdict-pinned SHA-256 (full 64-hex, or `Not pinned` / `None`);
  10. Hash match (`Y` / `N` / `N/A`);
  11. Review round (`Cross-model` / `R1 same-family` / `None`);
  12. Supersession (newer version or erratum with full SHA-256, e.g., `2026-12-13` manifest erratum or pending `CMI-001`);
  13. `Agy` starting-draft status (`2026-11-25`, quoted, or `Not in agy draft`);
  14. OD-04 ledger class (`(a)`–`(g)`) and downstream follow-up task ID.
- **R2 — Strict OD-04 classification & zero promotion language:** Assign exactly one class per row grounded strictly in Package 5 `OD-04` §6 wording:
  - `(a)` hash-matched cross-model qualifying pass with matching scope and hypotheses (`OD-04` quoted rule: not re-reviewed);
  - `(b)` cross-model `"WITH CORRECTIONS"` whose repaired final text has not been re-checked cross-model;
  - `(c)` cross-model `"REJECTED"` or `"FAILED"`;
  - `(d)` Round-1-only (same model family; no waiver under `OD-04`);
  - `(e)` final text edited since pinned verdict (`Hash Match = N`);
  - `(f)` uncovered (final text exists, no findings coverage);
  - `(g)` owner-blocked or missing final text.
  Classes `(b)`–`(g)` are flagged for `CMI-001`, `CMI-003`, or named authoring/owner tasks. Never use `VERIFIED`, `CERTIFIED`, or `APPROVED` as curator status labels; those tokens may appear only inside verbatim quoted reviewer findings or owner-record text.
- **R3 — Row-by-row `agy` starting-draft reconciliation:** Re-check all 43 rows (`A12-1.1` … `A12-12.5`) of `research/review-artifacts/m4-v2-s3-gate-b-a12-claim-inventory-agy-v1.md` (`64541158…3e49`) against current hashes and records. Present a 43-row reconciliation table showing `agy` status next to current OD-04 class and flagging every difference. Apply `docs/project/GATE_B_CLAIM_INVENTORY.md` §3 reconciliation (rows `2.4`, `4.5`, `5.4`, `9.5` now point to `RA2`, `CPRE`, `RED`, and `S7`).
- **R4 — WP-RE-A2 (`RE-X1`–`RE-X16`) transcription & separated corroborating audit:**
  - Transcribe `RE-X1`–`RE-X16` verdicts strictly from `research/review-artifacts/m4-v2-s3-gate-b-wp-re-a2-review-findings-v1.md` (`e2620e9a…703a39`): 7 `"VERIFIED"`, 4 `"VERIFIED WITH CORRECTIONS"`, 5 `"REJECTED"`.
  - Cite the `2026-12-13` manifest erratum (`research/MIGRATION_MANIFEST.md` lines 1058–1067).
  - Record the Gemini second audit (`research/review-artifacts/m4-v2-s3-gate-b-wp-re-a2-review-findings-agy-audit-v1.md`, `e53b7db9…fc29`) strictly in a separate subsection labelled as an unreviewed corroborating audit (NOT a verdict), noting its qualifications on `RE-X1`, `RE-X12`, and `RE-X16`.
  - Snapshot assumption: `RE-X6`, `RE-X7`, and `RE-X9`–`RE-X15` stay at their Stage A findings state; future `CMI-001` corrections will be tracked in a later versioned ledger (`-v2`).
- **R5 — Four actionable sections derived from the class column:** Include separate sections for:
  - `§Uncovered claims` (class `(f)`);
  - `§Round-1-only claims` (class `(d)`);
  - `§Needs re-review` (classes `(b)`, `(c)`, `(e)`);
  - `§Owner-blocked or missing final text` (class `(g)`).
  Each section's Claim ID set must exactly equal the corresponding class subset in the master table.
- **R6 — Governance header & input register:** Include:
  - Document type: `CURATION ARTIFACT (UNREVIEWED — NOT A REVIEW VERDICT, OWNER RECORD, OR DISPOSITION)`;
  - Compiler provider, model name, and model family;
  - UTC snapshot timestamp;
  - Complete input artifact register with relative paths, full 64-hex SHA-256 values, byte sizes, and line counts;
  - Baseline manifest anchor (`research/MIGRATION_MANIFEST.md` pre-run SHA-256, bytes, lines verified at compile time);
  - Verbatim banner: `Nothing upgraded; Gate A FROZEN · Gate B OPEN · M4-v1 NO GO · NV-1 NOT AUTHORIZED.`;
  - Explicit notice that the ledger itself requires independent cross-model verification (`CMI-003` / `CMI-017`, different model family from compiler) before reliance for Gate B exit.
- **R7 — Worktree-only safe write & operator handoff (no manifest edit, no `chmod`):**
  1. Pre-flight check: verify `research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md` does NOT exist before writing; verify `research/MIGRATION_MANIFEST.md` live SHA-256 equals `f4be52a544f3f349e62bebcb89b893fc442eda0dda896bf64d7dc9546343f49f` and byte size equals `151467` (1,077 lines) — stop and report if mismatched; take before-snapshots of `shasum -a 256` for all existing files in `research/` and the four frozen `docs/research/` files (stored only in scratch `/tmp` or memory, never inside the repo).
  2. Write ONLY `research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md` with no-overwrite semantics (`set -o noclobber` or equivalent). Do **not** run `chmod`. Do **not** modify `research/MIGRATION_MANIFEST.md` or any other file.
  3. Compute and report the new ledger's exact **SHA-256**, **byte size**, and **line count** in the structured result, together with a suggested ready-to-append manifest entry block (in the structured result only, not written to disk) so the operator can copy the file into canonical `R/` with no-overwrite, `chmod 0444`, and append the manifest entry with exact 151,467-byte prefix verification.
- **R8 — Command audit:** Only read/hash operations plus the single new-file create at `research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md`. Include a full command audit in the structured result.

## Acceptance Criteria

### Run-scoped criteria (verified during this Project OS run)
- [ ] **AC-1 (Single worktree-relative deliverable):** `research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md` did not exist before the run, now exists in the run worktree (created no-overwrite; `chmod` NOT run), and the structured result reports its exact `shasum -a 256` digest, byte size (`wc -c`), and line count (`wc -l`).
- [ ] **AC-2 (Relative paths only; zero existing-file edits):** Every file path cited in the plan, permissions, and ledger is a relative repository path (no absolute paths). Before/after `shasum -a 256` diffs confirm `research/MIGRATION_MANIFEST.md` (still `f4be52a544f3f349e62bebcb89b893fc442eda0dda896bf64d7dc9546343f49f`, `151467` bytes), every other file in `research/`, and all four frozen `docs/research/` files are byte-identical. `git status --short` is empty.
- [ ] **AC-3 (Complete Gate B coverage):** Master ledger contains all 43 `A12-*` row IDs (`A12-1.1` … `A12-12.5`), all 16 `RE-X1` … `RE-X16` IDs, every claim from the cross-model findings (`WP-B-DR2`–`DR10`, Round 2, Domain Review, `WP-SRC`, `WP-RE-A2` Stage A) and Round-1 findings, and every Scope-item-5 `REV-UNCOV` item (`C2′-J` MATH-01 v6 §K4, `O1-a`, `O2b`, `O5/G5-3`, `O4` full corollary, `O12/B3-a/Lemma F′`, `E3`, `RE C1–C3`, `NS-b A8`, `O10/O11`). Automated coverage check reports zero missing IDs.
- [ ] **AC-4 (R1 fields & 100% live hash fidelity):** Every master-table row has all R1 fields populated; every cited final-text SHA-256 and reviewer-artifact SHA-256 matches live `shasum -a 256` on disk (100% programmatic check + explicit spot-check printout of ≥10 `A12` rows and all 16 `RE-X` rows).
- [ ] **AC-5 (Sourced verdicts only):** Every non-`None` verdict cell quotes a findings file verbatim with relative path, full 64-hex SHA-256, and section/line anchor. Zero unsourced verdicts.
- [ ] **AC-6 (Exact class-to-section parity):** Separate sections for `§Uncovered` `(f)`, `§Round-1-only` `(d)`, `§Needs re-review` `(b, c, e)`, and `§Owner-blocked` `(g)` are present, and each section's Claim ID set is mathematically identical to the matching class-column subset of the master table.
- [ ] **AC-7 (`Agy` reconciliation & WP-RE-A2 fidelity):** All 43 `A12-*` rows are reconciled row-by-row against `m4-v2-s3-gate-b-a12-claim-inventory-agy-v1.md` with differences flagged (including rows `2.4`, `4.5`, `5.4`, `9.5`); `RE-X1`–`RE-X16` reflect the exact Stage A 7/4/5 tally, `2026-12-13` erratum, and separated Gemini corroborating audit notes.
- [ ] **AC-8 (No promotion language & governance header):** Header includes all R6 fields and the verbatim boundary banner (`Nothing upgraded; Gate A FROZEN · Gate B OPEN · M4-v1 NO GO · NV-1 NOT AUTHORIZED.`). Case-insensitive grep for `VERIFIED|CERTIFIED|APPROVED` confirms occurrences appear strictly inside verbatim quoted reviewer/owner text.
- [ ] **AC-9 (Restricted-material & command audit):** Command audit in the structured result shows no access to `data/`, E\* data, `.env`, `docs/research/*_results.md`, `m3_integrated_research_report.md`, or `information_decay_v1_amendment_03_results.md`, and no numerical, calibration, simulation, parameter-selection, or seed-enumeration commands.

### Post-run operator criteria (canonical `R/` persistence under DEC-119 Option A)
- [ ] **AC-10 (Operator canonical delivery):** Operator copies `research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md` into canonical `R/review-artifacts/` with no-overwrite, confirms SHA-256 and byte size match the run result, sets `chmod 0444`, and appends the manifest entry to canonical `R/MIGRATION_MANIFEST.md` with exact `151467`-byte prefix SHA-256 verification (`f4be52a544f3f349e62bebcb89b893fc442eda0dda896bf64d7dc9546343f49f`).

## Dependencies and Roles

- **Prerequisites:** `DEC-119` Option A (accepted 2026-12-13) plus the 2026-12-13 owner-approved worktree-relative delivery route. No blocking upstream task. No special `required_path_permissions` needed (`[]`) because all operations stay inside the run worktree at relative paths.
- **Downstream dependents:** `CMI-003` (`REV-UNCOV`) and `CMI-017` (`REV-FINAL`) depend on this ledger.
- **Roles:**
  - **Architect (`architect`):** Updates the technical implementation plan to use relative repository paths only (`research/...`, `docs/research/...`), remove `chmod` and `MIGRATION_MANIFEST.md` append steps, and keep `required_path_permissions: []`.
  - **Knowledge Curator / Source Auditor (`developer`):** Executes the compilation, deterministic validation, and before/after immutability checks inside the worktree, writing only `research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md` and reporting its SHA-256, byte size, line count, and suggested manifest entry. Any model family is permitted because curation transcribes only; compiler family must be recorded in the header.
  - **Human Operator (post-run):** Copies the verified ledger into canonical `R/review-artifacts/` with no-overwrite, sets `0444`, and appends the manifest entry with exact prefix SHA-256 check.
  - **Independent Cross-Model Checker (`CMI-003` / `CMI-017`):** Must run on a **different model family** from the compiler recorded in the ledger header (OD-04, gap G-3).

## Implementation Plan

1. **Pre-flight & baseline snapshots (worktree-relative paths only):** Verify `research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md` does not exist; verify `research/MIGRATION_MANIFEST.md` matches `f4be52a544f3f349e62bebcb89b893fc442eda0dda896bf64d7dc9546343f49f` and `151467` bytes (1,077 lines); snapshot `shasum -a 256` of all existing `research/` files and the four frozen `docs/research/` files; verify `git status --short` is empty.
2. **Input hashing & extraction:** Build a live hash/byte/line register of all consulted inputs in `research/` and `docs/research/`; extract claim and verbatim verdict tuples from `CLAR-01` §A12, `p5-v1` §§6 & 15, the `agy` draft, `RED` §8, `WP-RE-A2` Stage A findings, the Gemini corroborating audit, all `WP-B-DR2`–`DR10`, Round 2, Domain Review, `WP-SRC`, and Round 1 findings, and the current author drafts (`DGP-SPEC-01`, `MATH-01`, domain spec, joint feasibility, mask addendum, O3 strategy, cost feasibility, `RA2`, `CPRE`, `RED`, `S7`, closure plan v18).
3. **Deduplication, hash-match check, classification & sections:** Deduplicate Scope items 1–5 with explicit alias mapping; compare live current SHA-256 against verdict-pinned SHA-256; assign single OD-04 classes `(a)`–`(g)`; build the 43-row `agy` reconciliation table, the separated WP-RE-A2/Gemini section, and the four class-derived actionable sections.
4. **Automated pre-write validation:** Validate candidate output for 100% coverage (`43/43` A12, `16/16` RE-X, all Scope-item-5 `REV-UNCOV`), all R1 fields, 100% live SHA-256 match, verdict sourcing, exact section-to-class set equality, relative-paths-only check, and promotion-language grep audit.
5. **Single no-overwrite write & post-write audit:** Write ONLY `research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md` (no-overwrite, no `chmod`, no manifest edit); compute and report exact SHA-256, byte size, and line count; re-verify all pre-existing `research/` files (including `research/MIGRATION_MANIFEST.md`) and frozen `docs/research/` files are byte-identical and `git status --short` is empty; return the verification evidence, command audit, and a ready-to-append manifest entry snippet for the operator.

## Implementation plan (architect)

<!-- RUN-0099 · architecture · architect · 2026-12-13T16:12:13+00:00 -->

# Architectural Implementation Plan — CMI-002 (`research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md`)

> **Governance status:** Read-only architecture plan (`RUN-0099`). No files modified. Nothing upgraded.
> **Programme state:** Gate A FROZEN · Gate B OPEN · M4-v1 NO GO · NV-1 NOT AUTHORIZED.

---

## 1. Architectural Context & Worktree-Relative Delivery Route (DEC-119 Option A)

### 1.1 Delivery Route & Action Matrix (Relative Repository Paths Only)
Under the 2026-12-13 owner-approved worktree-relative delivery route for accepted decision `DEC-119` Option A (superseding the `RUN-0098` absolute-path plan that tripped Project OS's prohibited-path guard), all reads and the single new-file creation stay strictly inside the run worktree using **relative repository paths only** (`research/...`, `docs/research/...`, `docs/project/...`). `required_path_permissions` is `[]`.

| Action | Relative Repository Path | Constraints |
|---|---|---|
| `[READ]` | `research/MIGRATION_MANIFEST.md` | Read & hash only. Verify pre-run baseline (`f4be52a544f3f349e62bebcb89b893fc442eda0dda896bf64d7dc9546343f49f`, `151467` bytes, `1077` lines). **Do NOT modify or append.** |
| `[READ]` | `research/review-artifacts/*`, `research/PROJECT_ROADMAP.md` | Read & hash existing immutable artifacts and living roadmap. Zero modifications. |
| `[READ]` | `docs/research/m4_methodology_protocol_v1.md`, `docs/research/m4_v2_methodology_protocol.md`, `docs/research/m4_v2_s3_clar01_amendment_DRAFT.md`, `docs/research/m4_v2_research_problem_definition.md` | Read & hash frozen contracts only. Never modified. |
| `[READ]` | `docs/project/GATE_B_CLAIM_INVENTORY.md`, `docs/project/OPEN_ISSUES.md`, `docs/project/SOURCE_INDEX.md`, `docs/project/DECISION_REGISTER.md` | Navigation/tracker cross-checks only (non-authoritative per `SCIENTIFIC_GOVERNANCE.md` §2). |
| `[CREATE]` | `research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md` | **Single write of the entire run.** Created with exclusive no-overwrite semantics (`O_CREAT \| O_EXCL` / `set -o noclobber`). Gitignored via `.gitignore` (`/research/`), so `git diff` and `git status --short` remain empty. **Do NOT run `chmod`.** |

### 1.2 Hard Prohibitions & Scratch-Free Design
- **Zero absolute paths:** No absolute filesystem paths in the plan, permissions (`[]`), shell commands, or curator-authored content of the ledger.
- **Zero edits to existing files:** `research/MIGRATION_MANIFEST.md`, all pre-existing files in `research/`, all frozen `docs/research/` files, `docs/project/*`, and `.projectos/management/*` remain byte-identical.
- **Zero `chmod`:** File mode changes (`chmod 0444`) are deferred strictly to the post-run operator delivery step into canonical `R/`.
- **Zero temporary or scratch files:** All baseline hash snapshots, structured claim tuples, and pre-write validation assertions are held and executed **in memory** (Python 3 stdlib), followed by a single atomic exclusive-create write (`open(..., 'x', encoding='utf-8')`) once every check passes. Nothing is written to `/tmp` or anywhere else in the repository.
- **Zero restricted-path access:** Never read or open `data/`, E\* scientific data, `.env`, `docs/research/*_results.md`, `docs/research/m3_integrated_research_report.md`, `docs/research/information_decay_v1_amendment_03_results.md`, `docs/research/information_decay_v1_amendment_03_oc.json`, or `docs/research/information_decay_v1_amendment_04_inventory.json`.
- **Zero scientific execution, adjudication, or promotion:** No NV-1, calibration, simulation, parameter selection, design draws, or seed enumeration. The compiler transcribes existing verdicts verbatim from immutable findings files and never re-derives, judges, or upgrades any claim.
- **Zero Git mutations:** No commits, pushes, merges, or branch operations; only read-only `git status --short`.

---

## 2. Target Document Architecture (`research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md`)

The ledger is a deterministic 8-section Markdown curation artifact designed for both automated validation during this run and independent cross-model audit under `CMI-003` / `CMI-017` (by a different model family from the compiler).

### §0. Provenance & Governance Header (Requirement R6)
Structured metadata table containing:
- **Document type:** `CURATION ARTIFACT (UNREVIEWED — NOT A REVIEW VERDICT, OWNER RECORD, OR DISPOSITION)`
- **Obligation / Task:** `OD-04 / OD-IR (Package 5 §6, §15; Closure Plan v18 §V.1 item 6; OPEN_ISSUES OD-IR-LEDGER; Project OS CMI-002 / WBS 4.7.B.C.6)`
- **Compiler identity:** Exact provider, runtime model name (if known, else explicitly stated as not exposed), and **model family** (required for cross-model enforcement under `CMI-003`/`CMI-017`, gap G-3).
- **Snapshot timestamp (UTC):** ISO-8601 compile timestamp.
- **Baseline manifest anchor (unmodified during run):** `research/MIGRATION_MANIFEST.md` SHA-256 `f4be52a544f3f349e62bebcb89b893fc442eda0dda896bf64d7dc9546343f49f`, `151467` bytes, `1077` lines (live-verified at compile time).
- **Verbatim programme boundary banner:** `Nothing upgraded; Gate A FROZEN · Gate B OPEN · M4-v1 NO GO · NV-1 NOT AUTHORIZED.`
- **Reliance disclaimer:** Explicit notice that this ledger is an unreviewed curation artifact and must undergo independent cross-model verification (`CMI-003` / `CMI-017`, different model family from the compiler) before reliance for Gate B exit.
- **Snapshot boundary for `CMI-001`:** Explicit note that `RE-X6`, `RE-X7`, and `RE-X9`–`RE-X15` are recorded at their WP-RE-A2 Stage A findings state (`e2620e9a4cf1a25be2aa02b9899d584e24bcd3a778d2957665f7cd03d5703a39`), with future `CMI-001` author corrections to be recorded in a new versioned ledger (`-v2`).

### §1. Input Artifact Register (Requirement R6)
Complete inventory table of every consulted input file (frozen `P1`, `P2`, `CLAR-01`, `M4-v2 problem definition`; owner records `p1-v6`, `p2-v4`, `p3-v8`, `p4-v1`, `p5-v1`; `agy` starting draft `64541158…3e49`; `RA2`, `CPRE`, `RED`, `S7`, `DGP-SPEC-01 v6/v7`, `MATH-01 v6/v7`, `verification-copy-v3`, `parameter-domain-spec v3/v4`, `symbolic-joint-feasibility v1/v2`, `d1d2-mask-existence-addendum v1`, `o3-certification-strategy v1–v7`, `analytical-cost-feasibility v1–v7`, `closure-plan v17/v18`, `PROJECT_ROADMAP.md r23`; all cross-model findings `WP-B-DR2`–`DR10`, `Round 2`, `Domain Review`, `WP-SRC`, `WP-RE-A2 Stage A`; `Round 1` same-family findings; Gemini corroborating audit `e53b7db9…fc29`; and any superseded versions pinned by historical verdicts):
- Columns: `Short ID | Relative Repository Path | Artifact Role | Author / Reviewer Model Family | Current SHA-256 (full 64-hex) | Bytes | Lines`.

### §2. OD-04 Classification Taxonomy, Precedence & Quoting Policy (Requirement R2)
- Defines the seven mutually exclusive OD-04 classes `(a)`–`(g)` grounded strictly in `research/review-artifacts/m4-v2-s3-gate-b1-owner-decisions-p5-v1.md` §6 (`cb72e0d5…9913`), quoting owner-record criteria explicitly:
  - `(a)` — Hash-matched cross-model qualifying pass with matching scope and hypotheses (`OD-04` P5 §6 quoted rule: `"unchanged claims with such a verdict are not re-reviewed"`).
  - `(b)` — Cross-model verdict quoted `"WITH CORRECTIONS"` whose repaired final text has not been re-checked cross-model.
  - `(c)` — Cross-model verdict quoted `"REJECTED"` or `"FAILED"`.
  - `(d)` — Round-1-only (same model family; no waiver under `OD-04`).
  - `(e)` — Final text edited since pinned reviewer verdict (`Hash Match = N`).
  - `(f)` — Uncovered (final text exists, no findings coverage).
  - `(g)` — Owner-blocked or missing final text.
- **Deterministic single-class precedence rule** (when multiple conditions apply, assign the highest-priority single class and record secondary details in `Supersession / Notes`):
  1. Missing final text or open owner decision blocking finalization → `(g)`
  2. Cross-model `"REJECTED"` / `"FAILED"` on current text → `(c)`
  3. Cross-model `"WITH CORRECTIONS"` without re-verification of repaired final text → `(b)`
  4. Cross-model verdict exists only on an earlier hash (`Hash Match = N`) → `(e)`
  5. Only Round-1 same-family findings exist → `(d)`
  6. Final text exists with no findings coverage → `(f)`
  7. Hash-matched (`Y`) cross-model pass within matching scope and hypotheses → `(a)`
- **Zero-promotion-language discipline (AC-8):** Outside verbatim quoted reviewer findings or owner-record text (always enclosed in quotation marks with source path, hash, and anchor), the tokens `VERIFIED`, `CERTIFIED`, and `APPROVED` must NOT appear in curator prose or curator status labels. Use neutral curation wording (`qualifying cross-model pass`, `hash-matched`, `owner-recorded`, `unreviewed curation artifact`).

### §3. Master Gate B Claim Ledger (Requirements R1, R2, R3, R4)
Deduplicated union of Scope items 1–5:
1. All 43 `CLAR-01 §A12` rows (`A12-1.1` … `A12-12.5`) covering `CLAR-01` §A12 items 1–12 (`docs/research/m4_v2_s3_clar01_amendment_DRAFT.md` lines 661–712).
2. All 16 WP-RE-A2 claims (`RE-X1` … `RE-X16`) from `RED` §8 (`research/review-artifacts/m4-v2-s3-gate-b-re-obligation-disposition-v1.md` lines 235–254).
3. All claims carried in cross-model findings files (`WP-B-DR2`–`DR10`, `Round 2`, `Domain Review`, `WP-SRC`, `WP-RE-A2 Stage A`).
4. All claims reviewed only in `Round 1` same-family findings (`research/review-artifacts/m4-v2-s3-gate-b-independent-review-round1-findings-v1.md`).
5. All `REV-UNCOV` items from `docs/project/OPEN_ISSUES.md` and `docs/project/GATE_B_CLAIM_INVENTORY.md` §4 (`C2′-J` repaired text in `MATH-01 v6 §K4`, `O1-a`, `O2b`, `O5/G5-3`, `O4` full corollary, `O12/B3-a/Lemma F′`, `E3`, `RE C1–C3`, `NS-b A8`, `O10/O11`).

**16-column master table schema (relative repository paths only; full 64-char hex SHA-256 values, never truncated in data cells):**
1. `Claim ID`
2. `Short Statement`
3. `Source Artifact Path` (relative repository path `research/...` or `docs/research/...`, or `None (missing final text)`)
4. `Section / Line Anchor`
5. `Current Final-Text SHA-256` (live `shasum -a 256` at compile time, full 64-hex, or `N/A (no final text)`)
6. `Stated Hypotheses / Conditions` (e.g., `A-3` at C2 values, `BL-RE-1`, `G-SEQ`, `A14`, `P4-U-3`, `OD-01`–`OD-09`)
7. `Author Model Family`
8. `Reviewer Artifact & SHA-256` (relative path + full 64-hex SHA-256, or `None`)
9. `Reviewer Provider / Model & Family`
10. `Quoted Verdict & Anchor` (verbatim quote in `"..."` + exact section/line anchor; `None` if uncovered)
11. `Verdict-Pinned SHA-256` (full 64-hex hash pinned in the findings file, or `Not pinned` / `None`)
12. `Hash Match` (`Y` / `N` / `N/A`)
13. `Review Round` (`Cross-model` / `R1 same-family` / `None`)
14. `Supersession` (newer version or erratum with full 64-hex SHA-256, e.g., `2026-12-13` manifest erratum, or pending `CMI-001` note)
15. `Agy Draft Status (2026-11-25)` (quoted `agy` draft status for `A12-*` rows; `Not in agy draft` otherwise)
16. `OD-04 Ledger Class & Follow-up` (`(a)`–`(g)` + follow-up task ID, e.g., `None`, `CMI-001`, `CMI-003`, `CMI-004`, etc.)

### §4. Row-by-Row `Agy` Starting Draft Reconciliation (`64541158…3e49`, Requirement R3)
Complete 43-row reconciliation table (`A12-1.1` … `A12-12.5`):
- Columns: `A12 Row ID | Agy Draft Source & Hash | Current Relative Source & SHA-256 | Agy Draft Label (quoted) | Current OD-04 Class | Diff? (Y/N) | Reconciliation Notes`.
- Applies `docs/project/GATE_B_CLAIM_INVENTORY.md` §3 reconciliation:
  - `A12-2.4` (`P4-U-2`) → `RA2 §6`, `RED §2` (conditional on `A-3` at C2 values; Stage A findings linkage).
  - `A12-4.5` (`P4-U-1`) → `RA2 §5 Theorem 5.3`, `RED §1` (Stage A findings linkage).
  - `A12-5.4` (`P4-U-6`) → `RA2 §7`, `RED §3` (`E.4/E.5/C5` drafted; integrability blocked on `BL-RE-1` / `CMI-004`).
  - `A12-9.5` (`CP-RE′`) → `CPRE v1`, `S7 v7` (Stage A findings linkage).
- Flags every additional hash drift, anchor update, or class shift across all 43 rows.

### §5. WP-RE-A2 (`RE-X1`–`RE-X16`) Verdict Transcription & Separated Corroborating Audit Notes (Requirement R4)
- Transcribes `RE-X1`–`RE-X16` verdicts strictly from `research/review-artifacts/m4-v2-s3-gate-b-wp-re-a2-review-findings-v1.md` (`e2620e9a4cf1a25be2aa02b9899d584e24bcd3a778d2957665f7cd03d5703a39`): exact 7 `"VERIFIED"`, 4 `"VERIFIED WITH CORRECTIONS"`, 5 `"REJECTED"` breakdown.
- Cites the `2026-12-13` manifest erratum (`research/MIGRATION_MANIFEST.md` lines 1058–1067) explicitly (and notes as a precision detail that the immutable provenance header at line 15 of `wp-re-a2-review-findings-v1.md` truncated `RED`'s hash as `507d6643…4d4d` whereas the reviewer's actual Input Identity Register and live `shasum -a 256` match full `507d664349d33ecccbbc8838440c4f2e21d557030148c4bc078f0a4d19e28d4d`).
- Records the Gemini second audit (`research/review-artifacts/m4-v2-s3-gate-b-wp-re-a2-review-findings-agy-audit-v1.md`, `e53b7db9b20ec7cdf60595dd0ad1eebbd2879979d62d2f5fe3067d533598fc29`) strictly in a separate subsection labelled **Unreviewed Corroborating Audit (NOT a verdict)**, documenting its qualifications on `RE-X1`, `RE-X12`, and `RE-X16` without substituting them for Stage A verdicts.
- Documents the `CMI-001` snapshot assumption (`RE-X6`, `RE-X7`, `RE-X9`–`RE-X15` recorded at Stage A state; future corrections will be tracked in ledger `-v2`).

### §6. Actionable Lists by OD-04 Class (Requirement R5)
Four separate subsections generated directly from the `§3` class column so set equality holds by construction:
- **§6.1 Uncovered Claims (`class (f)`)**
- **§6.2 Round-1-Only Claims (`class (d)`)** (no waiver under `OD-04`; routed to `CMI-003`)
- **§6.3 Needs Re-Review (`classes (b), (c), (e)`)** (grouped by `(b)`, `(c)`, `(e)`; routed to `CMI-001` / `CMI-003`)
- **§6.4 Owner-Blocked or Missing Final Text (`class (g)`)** (naming blockers `G-SEQ`, `A14`, `P4-U-3`, `BL-RE-1`, and open authoring obligations `CMI-004`–`CMI-016`, `CMI-024`)

### §7. Coverage Proof & Deduplication Alias Map
- Explicit 43/43 `A12-*` checklist, 16/16 `RE-X1`–`RE-X16` checklist, and Scope-item-5 `REV-UNCOV` mapping table (`C2′-J` `MATH-01 v6 §K4`, `O1-a`, `O2b`, `O5/G5-3`, `O4` full corollary, `O12/B3-a/Lemma F′`, `E3`, `RE C1–C3`, `NS-b A8`, `O10/O11`) to exact ledger Claim IDs.
- Complete findings-file coverage map accounting for every claim in `WP-B-DR2`–`DR10`, `Round 2`, `Domain Review`, `WP-SRC`, `WP-RE-A2 Stage A`, and `Round 1`, with explicit deduplication alias links.

### §8. Summary Accounting Table
- Counts per OD-04 class `(a)`–`(g)`, total unique claims, count of `agy` draft differences, and breakdown by downstream follow-up task (`CMI-001`, `CMI-003`, authoring tasks, owner decisions).

---

## 3. Step-by-Step Developer Implementation Procedure

### Step 0 — Pre-Flight Checks & In-Memory Baseline Snapshots (R7.1)
1. Confirm `research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md` does **not** exist (`ls -la` check before run). **HARD STOP** if present.
2. Verify `research/MIGRATION_MANIFEST.md` live via `shasum -a 256`, `wc -c`, and `wc -l`:
   - SHA-256 must equal `f4be52a544f3f349e62bebcb89b893fc442eda0dda896bf64d7dc9546343f49f`;
   - Byte size must equal `151467`;
   - Line count must equal `1077`.
   - **HARD STOP** and report if any value differs.
3. Verify the four frozen `docs/research/` files match `SCIENTIFIC_GOVERNANCE.md` §1 SHA-256 digests (`P1` `26840f92…5697`, `P2` `e35bd6be…7617`, `CLAR-01` `79e5e61e…60be`, `M4-v2 problem definition` `46d80841…c329`).
4. Compute and retain (in memory / shell stdout capture, zero disk writes) the sorted baseline `shasum -a 256` manifest of every file under `research/` (including `research/MIGRATION_MANIFEST.md`) and the four frozen `docs/research/` files. Confirm all required review-artifacts registered in `research/MIGRATION_MANIFEST.md` are present in the worktree and hash-matched; **HARD STOP** if any required artifact is missing or stale.
5. Verify `git status --short` is empty.

### Step 1 — Live Hashing & Input Register Assembly
1. Read `research/MIGRATION_MANIFEST.md` tail (lines 990–1077) to confirm exact entry conventions and the `2026-12-13` erratum.
2. Compute live `shasum -a 256`, byte size, and line count for every consulted file in `research/` and the four frozen `docs/research/` contracts (cross-checking Python `hashlib.sha256` against `shasum -a 256`).
3. Confirm key anchor hashes: `p5-v1` (`cb72e0d5…9913`), `agy` draft (`64541158…3e49`), `RA2` (`2b85baa4…7b20`), `CPRE` (`1abab586…41a8`), `RED` (`507d6643…8d4d`), `S7` (`297c531b…2884`), `CP18` (`d2a60f6b…7353`), `WP-RE-A2 Stage A` (`e2620e9a…3a39`), and Gemini corroborating audit (`e53b7db9…fc29`).

### Step 2 — Claim, Hypothesis & Verbatim Verdict Extraction
Read directly from relative repository paths (never relying on summaries alone):
1. `docs/research/m4_v2_s3_clar01_amendment_DRAFT.md` (§A12, lines 661–712) and `research/review-artifacts/m4-v2-s3-gate-b1-owner-decisions-p5-v1.md` (§§6, 14–16).
2. `research/review-artifacts/m4-v2-s3-gate-b-a12-claim-inventory-agy-v1.md` (all 43 rows `A12-1.1`–`A12-12.5` and §4 Group A).
3. `research/review-artifacts/m4-v2-s3-gate-b-re-obligation-disposition-v1.md` (§§1–9, esp. §8 `RE-X1`–`RE-X16`), `research/review-artifacts/m4-v2-s3-gate-b-wp-re-a2-review-findings-v1.md` (verbatim verdicts, anchors, pinned hashes, reviewer provenance), and `research/review-artifacts/m4-v2-s3-gate-b-wp-re-a2-review-findings-agy-audit-v1.md` (corroborating qualifications on `RE-X1`, `RE-X12`, `RE-X16`).
4. All other cross-model findings (`WP-B-DR2` through `WP-B-DR10`, `independent-review-round2-findings-v1`, `independent-domain-review-findings-v1`, `wp-src-independent-source-audit-v1`) and Round-1 same-family findings (`independent-review-round1-findings-v1`).
5. Current author drafts (`DGP-SPEC-01 v6/v7`, `MATH-01 v6/v7`, `verification-copy-v3`, `parameter-domain-spec v3/v4`, `symbolic-joint-feasibility v1/v2`, `d1d2-mask-existence-addendum v1`, `o3-certification-strategy v1–v7`, `analytical-cost-feasibility v1–v7`, `RA2`, `CPRE`, `RED`, `S7`, `closure-plan-v18`) to verify exact current anchors, hypotheses, author model family, and supersession chains.
6. Note: sanitize any historical `file:///Users/...` references inherited from `agy` or `WP-SRC` into relative repository paths (`research/...`, `docs/research/...`) in all curator-authored cells.

### Step 3 — Deduplication, Hash Comparison, Classification & Section Synthesis
1. Deduplicate claims across Scope items 1–5 while recording explicit alias mappings in `§7`.
2. Compute `Hash Match` (`Y` / `N` / `N/A`) by exact 64-character equality between `Current Final-Text SHA-256` and `Verdict-Pinned SHA-256`.
3. Assign exactly one OD-04 class `(a)`–`(g)` per row via the `§2` precedence rule.
4. Build `§4` (43-row `agy` reconciliation), `§5` (WP-RE-A2 + separated Gemini audit), `§6.1`–`§6.4` (generated programmatically from `§3`'s class column), `§7` (coverage proof + alias map), and `§8` (summary accounting).

### Step 4 — In-Memory Pre-Write Automated Validation (8 Deterministic Checks)
Before creating any file on disk, run a Python 3 stdlib validation pass in memory over the rendered Markdown string asserting all 8 gates:
1. **Coverage completeness:** `43/43` `A12-*`, `16/16` `RE-X1`–`RE-X16`, and `100%` of Scope-item-5 `REV-UNCOV` items present; `missing_ids == []`.
2. **Schema completeness:** Every `§3` row has all 16 non-empty columns.
3. **100% live SHA-256 fidelity:** Every 64-hex `Current Final-Text SHA-256` and `Reviewer Artifact SHA-256` in `§1` and `§3` equals live `hashlib.sha256` of the relative path on disk (cross-checked with `shasum -a 256`).
4. **Sourced verdicts only:** Every non-`None` verdict cell contains a relative findings path, full 64-hex SHA-256, verbatim quoted verdict, and line/section anchor.
5. **Exact class-to-section parity:** Claim ID sets in `§6.1 (f)`, `§6.2 (d)`, `§6.3 (b, c, e)`, and `§6.4 (g)` have empty symmetric difference against the matching `§3` class subsets.
6. **`Agy` reconciliation completeness:** `§4` covers all 43 `A12-*` rows including reconciled rows `2.4`, `4.5`, `5.4`, `9.5`.
7. **Relative-paths-only check:** Regex scan confirms zero occurrences of `/Users/`, `file:///`, or `~/workspace/` anywhere in curator-authored text or path columns.
8. **Promotion-language audit:** Case-insensitive scan for `VERIFIED|CERTIFIED|APPROVED` confirms every match lies strictly inside verbatim quoted reviewer/owner text, and `§0` contains the verbatim governance banner.

Resolve any validation failure in memory and re-run until all 8 checks pass cleanly.

### Step 5 — Single Exclusive-Create Write (No `chmod`, No Manifest Edit)
1. Write **only** `research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md` with atomic no-overwrite semantics (`open("research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md", "x", encoding="utf-8")` or `set -o noclobber`).
2. Do **NOT** execute `chmod`.
3. Do **NOT** modify `research/MIGRATION_MANIFEST.md` or any other file.

### Step 6 — Post-Write Verification, Immutability Audit & Operator Handoff Payload
1. Measure and record the persisted ledger's exact digest and dimensions:
   - `shasum -a 256 research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md`
   - `wc -c research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md`
   - `wc -l research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md`
2. Re-run all 8 validation checks directly against the persisted file on disk, and print explicit spot-check verification of `≥10` `A12-*` rows plus all `16` `RE-X1`–`RE-X16` rows and the full `VERIFIED|CERTIFIED|APPROVED` grep audit.
3. Recompute sorted `shasum -a 256` across all pre-existing files in `research/` (including `research/MIGRATION_MANIFEST.md`, still `f4be52a544f3f349e62bebcb89b893fc442eda0dda896bf64d7dc9546343f49f` / `151467` bytes / `1077` lines) and the four frozen `docs/research/` files; confirm zero diffs from Step 0 baselines.
4. Confirm `git status --short` is empty (the new file is gitignored under `/research/`).
5. Include in the developer structured result:
   - Exact **SHA-256**, **byte size**, and **line count** of `research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md`;
   - Full **command audit** confirming only reads/hashing + the single exclusive-create write, zero `chmod`, zero manifest edits, zero restricted-path access, and zero numerical execution;
   - A **ready-to-append manifest entry snippet** (in the structured result only, NOT written to disk) matching the `research/MIGRATION_MANIFEST.md` convention, recording the ledger's SHA-256, bytes, lines, status (`CURATION ARTIFACT, UNREVIEWED; mode 0444`), compiler model family, and the exact `151467`-byte prior manifest prefix (`f4be52a544f3f349e62bebcb89b893fc442eda0dda896bf64d7dc9546343f49f`, `1077` lines).

---

## 4. Verification Strategy & Acceptance Criteria Mapping

No Python source files or tracked repository files are modified, `.projectos/config.yaml` has `test_commands: []` (`skip_for_docs_only: true`, tracked under `CMI-022`), and no new dependencies are needed (`new_dependencies: []`, `verification_components: []`).

| Criterion | Verification Mechanism | Pass Condition |
|---|---|---|
| **AC-1** Single worktree-relative deliverable | Pre-run `ls` + exclusive create + post-run `shasum -a 256`, `wc -c`, `wc -l` | Absent before run; created no-overwrite; no `chmod`; exact SHA-256, bytes, lines reported |
| **AC-2** Relative paths only; zero existing-file edits | Regex check on ledger + before/after `shasum -a 256` diffs + `git status --short` | Zero absolute paths; `research/MIGRATION_MANIFEST.md` (`f4be52a5…43f49f`, `151467` B), all other `research/` files, and 4 frozen `docs/research/` files unchanged; empty `git status --short` |
| **AC-3** Complete Gate B coverage | Automated validator coverage check | `43/43` A12, `16/16` RE-X, all findings claims, and 100% Scope-item-5 `REV-UNCOV` present; `missing_ids == []` |
| **AC-4** R1 fields & 100% live hash fidelity | Automated 16-column & 100% live SHA-256 check + explicit spot-check printout (≥10 A12 + all 16 RE-X) | Zero empty R1 fields; 100% live SHA-256 matches |
| **AC-5** Sourced verdicts only | Automated verdict-cell parser | Every non-`None` verdict cites relative findings path, full 64-hex SHA-256, verbatim quote, and anchor |
| **AC-6** Exact class-to-section parity | Automated set-equality comparison of `§6.1`–`§6.4` against `§3` | Empty symmetric difference for all four sections |
| **AC-7** `Agy` reconciliation & WP-RE-A2 fidelity | 43-row presence check on `§4` + Stage A 7/4/5 tally + `2026-12-13` erratum + separated Gemini subsection | All 43 rows reconciled (`2.4`, `4.5`, `5.4`, `9.5` updated); Stage A 7/4/5 exact; Gemini audit separated |
| **AC-8** Zero promotion language & R6 header | Case-insensitive `grep` for `VERIFIED\|CERTIFIED\|APPROVED` + header check | Matches strictly inside verbatim quoted reviewer/owner text; verbatim governance banner present |
| **AC-9** Restricted-material & command audit | Full command audit in developer structured result | Only reads/hashing + 1 exclusive create; zero restricted paths, zero `chmod`, zero manifest edits, zero numerics |
| **AC-10** Post-run operator canonical delivery | Operator copy (`cp -n`), hash/byte verify, `chmod 0444`, manifest `>>` append + `cmp -n 151467` | Performed by human operator after run completes, before worktree cleanup |

---

## 5. Post-Run Operator Handoff (Canonical `R/` Persistence Under DEC-119 Option A)

Because `/research/` is gitignored, the new ledger exists only in the `RUN-0099` worktree until the operator persists it:
1. **Before worktree cleanup**, copy `research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md` from the `RUN-0099` worktree into canonical `R/review-artifacts/` with no-overwrite (`cp -n`).
2. Verify `shasum -a 256` and `wc -c` of the copied file match the developer structured result exactly.
3. Set `chmod 0444` on the canonical copy.
4. Append the manifest entry from the developer structured result to canonical `R/MIGRATION_MANIFEST.md` using `>>` only, then verify exact `151467`-byte prefix preservation (`cmp -n 151467` against a pre-append backup and `head -c 151467 ... | shasum -a 256` = `f4be52a544f3f349e62bebcb89b893fc442eda0dda896bf64d7dc9546343f49f`).
5. Route downstream cross-model verification (`CMI-003` / `CMI-017`) to a provider from a **different model family** than the compiler family recorded in `§0` (OD-04, gap G-3).

