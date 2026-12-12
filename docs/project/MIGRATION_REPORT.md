# Migration Report — Workspace Consolidation and Project OS Onboarding (2026-12-12)

Infrastructure-only operation, done on the research owner's consolidation instruction. **Scope is
workspace location, configuration, orchestration and documentation.** It implies no scientific owner
approval, review verdict or amendment. No Git commit, push, history rewrite or scientific execution
was performed.

## 1. Locations

| Role | Path | Outcome |
|---|---|---|
| Canonical repository (preserved) | `~/workspace/Repos/causal-market-intel/` | Kept: same `.git`, branches, tags, remote and HEAD |
| Scientific research workspace | `~/workspace/Research/causal-market-intel/` | **Unchanged.** Staged and verified; cutover deferred (§6) |
| Planned destination | `~/workspace/Repos/causal-market-intel/research/` | Does not exist yet (git-ignored in advance) |
| Project OS framework | `~/workspace/Development/project-os/` | Read only; not copied, not modified |
| Global workspace vault | `~/workspace/Development/workspace/` | `pos sync` added `Projects/causal-market-intel/` (Dashboard + management symlink) |
| Runtime state | `~/.local/state/projectos/` | Registry DB updated by `pos init`/`task create`. No runs |
| Backups and evidence | `~/workspace/.cmi-migration-20261212/` | Created (§5) |

## 2. Preflight findings (read-only)

- **Active work.**
  - Antigravity (`agy`, PID 3404) and its shell (PID 3360) have their working directory **inside the
    research workspace**, running in the foreground since 2026-11-21. Moving the workspace would
    disrupt that session, so the cutover is blocked.
  - A Python process (PID 59629, running since 2026-10-18, sleeping) has its working directory in
    the repository. It was left untouched.
  - Codex app-server processes are running, with no working directory in either workspace. A Project
    OS daemon is running.
  - No `.lock` files in `.git`.
- **Git.**
  - Branch `feat/information-decay-analysis` @ `52d38e7` (= Gate A tag).
  - `main` @ `1cb3ccf` (41 commits behind).
  - Other branches: `fix/mql5-export-runner-review`, `forex-factory-historical-import` (its remote
    branch is gone).
  - One worktree; 25 tags.
  - Working tree clean except the untracked restricted M3 file (hash-only).
  - **23 commits and 14 tags exist only locally.**
- **Sizes.** Repository 1.8 GB (data/ 1.6 GB git-ignored; `.venv` 205 MB; `.git` 2 MB). Research
  workspace 548 files, 8,714,470 bytes, 1 symlink (a historical dangling link inside the audit-log
  scratchpad copy).
- **Secrets.** `.env` exists and is git-ignored. No hardcoded research-workspace paths in `src/`,
  `scripts/`, `config/`, `tests/` or `metadata/`.
- **Project OS.** Not previously registered under any ID (existing projects: walletify, project-os,
  shitpost-bot).

## 3. Related repositories

| Candidate | Finding | Action |
|---|---|---|
| `macro-event-model-v0` (`~/.codex/.chatgpt-projects/g-p-6a91ef93b3588191a8f6c740d65004ab/`) | Separate repo, 2 commits (2026-09-07), pushed to its own remote; never merged; superseded conceptually | Archived as bundle + snapshot in `legacy/macro-event-model-v0/` (original untouched) |
| Codex ChatGPT-project folder (same parent) | Agent review scratch, project memory, derived Parquet data | **Referenced, not copied** (agent runtime material; licensed-data derivatives) |
| `~/Repos/causal-market-intel` (old path) | Does not exist (historical location) | None |
| "casual-market-intel" | It is the GitHub remote name of the canonical repo, not a separate repository | None |
| Walletify, shitpostBot, portfolioManager, cv, satellite, Project OS | Unrelated | Not touched |

## 4. Changes made to the repository (committed afterwards by the owner; see §11)

- `.gitignore`: appended `/research/` (4 lines). This is the only tracked-file modification.
- Created by `pos init`: `.projectos/` (config, manifest, management templates), `AGENTS.md`, `CLAUDE.md`.
- Edited after init:
  - `.projectos/config.yaml`: base branch, strict settings and context (PROJECT_OS_OPERATIONS §2).
  - `AGENTS.md`: scientific "READ FIRST" section.
  - Management `Overview.md`, `Constitution.md`, `Roadmap.md`, `Knowledge/Architecture.md`,
    `Knowledge/Product.md`.
- Created by `pos onboard`: `.projectos/management/Reports/Onboarding-Report.md`.
- Created by `pos task create`: `.projectos/management/Tasks/CMI-001…CMI-023/task.md`.
- `docs/project/`: 11 knowledge-base documents.
- `legacy/macro-event-model-v0/`: README, bundle and 30-file snapshot.

Exclusions (deliberately not imported): `data/` contents, `.env`, `.venv`, Project OS runtime and
worktrees, agent logs, the Codex project folder, the Claude project memories, and the research
workspace itself (pending CUT-1, and git-ignored even after it).

## 5. Backups and integrity baselines (`~/workspace/.cmi-migration-20261212/`)

| File | Content |
|---|---|
| `causal-market-intel-allrefs.bundle` | `git bundle --all` of the repository (includes the 23 unpushed commits and all tags); `git bundle verify` okay |
| `staging-research/` | `ditto` copy of the research workspace (perms, xattrs and symlinks preserved) |
| `baseline-research.{sha256,modes,symlinks}` | Per-file SHA-256, mode+size, symlink targets (548 files) |
| `baseline-git-{refs,index,status}.txt`, `baseline-repo-docs-research.sha256` | Git and frozen-doc baselines |
| `cutover.sh` | CUT-1 procedure with preflight, dry-run, execute and rollback |

## 6. Research workspace cutover: CUT-1 (COMPLETED 2026-12-12, see §12)

- **Staging:** COMPLETED and VERIFIED. Hashes, modes, sizes, symlinks and the file tree of the copy
  are identical to the source (548 files, 8,714,470 bytes). The source was re-verified afterwards
  and was unchanged.
- **Cutover:** NOT PERFORMED. `bash ~/workspace/.cmi-migration-20261212/cutover.sh` (dry run)
  reports `ABORT: workspace in use by: agy pid=3404, zsh pid=3360`.
- **To finish:**
  1. End the Antigravity session.
  2. Run `bash ~/workspace/.cmi-migration-20261212/cutover.sh` (dry run). It must report no active
     users and an intact manifest prefix.
  3. Run `bash ~/workspace/.cmi-migration-20261212/cutover.sh --execute`. It takes a fresh verified
     backup, runs `mv -n` (an atomic rename on the same volume), creates the symlink
     `~/workspace/Research/causal-market-intel → ~/workspace/Repos/causal-market-intel/research`,
     verifies the hashes through both paths, and **appends** a manifest provenance entry with
     prefix verification.
  4. Update this section and close CMI-021.
- **Rollback:** `cutover.sh --rollback` removes the symlink (only if it is a symlink) and moves the
  directory back. The appended manifest entry stays as history, and a rollback note should be
  appended after it.
- No manifest entry was appended now. The manifest is a living file inside an actively used
  workspace, and the move it would record has not happened.

## 7. Hash verification results (2026-12-12)

| Check | Result |
|---|---|
| P1 `26840f92…5697`, P2 `e35bd6be…7617`, CLAR-01 `79e5e61e…860be` (working tree **and** blob at tag `52d38e7`) | PASS |
| P1 identity | The historical "P1" hash belongs to `m4_methodology_protocol_v1.md` (manifest line "frozen; unchanged"), not to the M4-v2 problem definition |
| Package 5 `cb72e0d5…9913`; WP-B-DR10 `84066b6f…dd1a` | PASS |
| All 112 path/hash entries in `MIGRATION_MANIFEST.md` (including Packages 1–5 and every review artifact) | 112/112 PASS, 0 missing |
| Manifest append-only chain: first 137,692 bytes = `9837fd26…f65e`, as recorded in the 2026-11-26 entry | PASS |
| Roadmap r23 `abdf4048…4848` | PASS |
| Audit-log scratchpad `claude-scratchpad-cfe2841f.sha256` (run inside the directory) | 423/423 PASS |
| Restricted M3 file (hash only) `8afe2d8a…975c` | Unchanged; not opened |
| `docs/research/` tracked files vs baseline after all changes | PASS |

## 8. Git preservation results

Refs, branches and tags unchanged (exact compare against baseline). Index unchanged (nothing
staged). HEAD = `52d38e7`. Remote = `git@github.com:handybald/casual-market-intel.git`. No nested
`.git` in the working tree. No commit, push or history rewrite.

## 9. Project OS results

`pos init` created the management layer and registered the project. `pos configure` and config edits
applied the strict settings. `pos hooks run` exited 0. `pos onboard` (deterministic) succeeded. 23
tasks were created; `pos task validate` reports all ok. `pos sync` regenerated the dashboards and the
vault link. `pos projects` lists exactly one `causal-market-intel`. `pos status` shows backlog 15,
blocked 8. `pos runs` shows no CMI run. **No `pos run`, `plan`, `review`, `ask` or `onboard --agent`
was executed.**

## 10. Deferred and outstanding

| Item | Owner of next step |
|---|---|
| CUT-1 cutover (§6) | Research owner, after the Antigravity session ends |
| ~~Commit the consolidation files~~ | Done by the owner (§11) |
| ~~Push 23 local commits and 14 local tags~~ | Done (§11) |
| Decide whether `research/` should ever be tracked in Git (gap G-2; publication consequences) | Research owner |
| Project OS gaps G-1 (protected paths), G-3 (cross-model routing) | Project OS framework change (not done here) |
| Verification commands (CMI-022) | Developer task |
| Roadmap WBS 1.7 "no M1 label" vs existing tag `m1-validated-data-pipeline` | Roadmap maintainer, as a reported discrepancy |

## 11. After the report (2026-12-12, owner-instructed)

§2 and §8 above record the state **before** these events and are kept as written.

1. The owner committed the consolidation files as `7863500` and pushed it. That commit also added
   the restricted M3 results file, so the file was briefly on the **public** remote.
2. On owner instruction, the file was purged:
   - backup bundle `~/workspace/.cmi-migration-20261212/pre-purge-allrefs-20261212T223312.bundle`;
   - `7863500` was amended to `eba960a`, same content minus the file, with the path added to
     `.gitignore`;
   - `git push --force-with-lease` replaced the remote branch.

   The file is unchanged on disk (`8afe2d8a…`). GitHub may still serve the orphaned commit by its
   SHA until GitHub garbage-collects it or Support purges it.
3. `main` was fast-forwarded to the active branch. Both side branches were already fully merged
   and were deleted locally and on the remote. `main`, the active branch and all 25 tags were pushed.
4. The trackers were tidied: resolved items were removed from OPEN_ISSUES, and the git state was
   refreshed across the docs. No owner record, review artifact or manifest byte was touched.

## 12. CUT-1 executed and Project OS base branch (2026-12-12, owner-instructed)

- **Precondition:** the Antigravity session had ended. The dry run found no active users, no change
  since the baseline, and an intact manifest prefix.
- **Cutover:** `cutover.sh --execute`:
  - fresh verified backup at `~/workspace/.cmi-migration-20261212/backup-precutover-20261212T213726Z`;
  - `mv -n` to `research/`;
  - destination hashes identical to the source;
  - symlink `~/workspace/Research/causal-market-intel → research/`, which resolves with no loop;
  - `research/` confirmed git-ignored;
  - manifest provenance entry appended, with the earlier prefix verified.

  CMI-021 is done, with `verification.md` as evidence.
- **agy audit:** that session's final read-only audit (written 2026-11-25) was persisted as
  `R/review-artifacts/m4-v2-s3-gate-b-a12-claim-inventory-agy-v1.md` with a second manifest entry.
  See [GATE_B_CLAIM_INVENTORY.md](GATE_B_CLAIM_INVENTORY.md).
- **Base branch:** Project OS `git.base_branch` is now `main`. `pos hooks run` exits 0.
