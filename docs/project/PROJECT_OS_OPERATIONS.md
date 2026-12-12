# Project OS Operations — Causal Market Intelligence

Project OS is the owner's locally developed orchestration system. Its framework lives at
`~/workspace/Development/project-os/` (`projectos 0.1.0`, template version 1, CLI `~/.local/bin/pos`).
Everything below was checked against `pos --help`, the per-command help and the framework source
on 2026-12-12. Commands are labelled **[TESTED]** (run during consolidation) or **[DOCUMENTED]**
(help text only; not run here).

## 1. Identity and layout

| Item | Value |
|---|---|
| Project id / name / task prefix | `causal-market-intel` / Causal Market Intelligence / `CMI` |
| Canonical root | `~/workspace/Repos/causal-market-intel/` |
| Repository-local config | `.projectos/config.yaml` (trusted; agents cannot write it) |
| Management directory | `.projectos/management/`: Overview, Constitution, Roadmap, Knowledge/, Tasks/, Decisions/, Reports/ |
| Global workspace (Obsidian vault) | `~/workspace/Development/workspace/`. The registry is `projects.yaml`; machine paths are kept in the local machine config |
| Vault link | `~/workspace/Development/workspace/Projects/causal-market-intel/management` → `.projectos/management` (created by `pos sync`) |
| Runtime state (never in Git) | `~/.local/state/projectos/`: `projectos.db`, daemon socket/pid, `logs/`, `worktrees/<project>/RUN-nnnn/` |
| Daemon | `python -m projectos daemon start --foreground` (already running; not started or stopped by the migration) |

The Project OS framework is **not** copied into this repository, and the global workspace is **not**
duplicated.

## 2. Project configuration (as set on 2026-12-12)

| Key | Value | Why |
|---|---|---|
| `git.base_branch` | `feat/information-decay-analysis` | `init` defaulted to `main`, which was then 41 commits behind. Since 2026-12-12 `main` is fast-forwarded to the same tip, so either works; keep the active branch until the owner says otherwise |
| `execution.autonomy_level` | `1` | Human authorization is required before any implementation (enforced) |
| `workflow_profile` | `strict` | Strictest built-in workflow |
| `execution.agent_access` | `sandboxed` | Agents run under provider sandboxes |
| `execution.allow_local_commits` / `allow_push` / `auto_merge` | `false` / `false` / `false` | Agents never commit, push or merge (enforced) |
| `approval.*`, including `merge` | `true` | Every gate needs human approval |
| `telegram.allow_remote_execution` / `allow_remote_merge` | `false` / `false` | No remote execution or merge |
| `autopilot.enabled` | `false` | Nothing starts automatically |
| `verification.*` | empty | Not configured yet (task CMI-022) |
| `context` | `docs/project/AGENT_HANDOFF.md`, `docs/project/SCIENTIFIC_GOVERNANCE.md` | Always included in agent context |
| `agents` | `{}` (inherits the workspace) | See §5 |

## 3. Commands

| Purpose | Command | Status |
|---|---|---|
| Framework version | `pos version` | [TESTED] |
| List projects | `pos projects` | [TESTED]: one `causal-market-intel` / `CMI` entry |
| Project status | `pos status causal-market-intel` | [TESTED] |
| List tasks | `pos tasks causal-market-intel` (add `--all`, `--status blocked`, `--json`) | [TESTED] |
| Show one task | `pos task show CMI-001` | [DOCUMENTED] |
| Create a task | `pos task create causal-market-intel -t "…" --type research -c "criterion" --depends CMI-00n --milestone "Gate B"` | [TESTED] |
| Change status | `pos task status CMI-00n ready` (transitions are enforced) | [TESTED] (`→ blocked`) |
| Validate tasks/config | `pos task validate --project causal-market-intel`; `pos hooks run` (from the repo root) | [TESTED] |
| Regenerate indexes, dashboards, vault links | `pos sync` | [TESTED] |
| Read-only onboarding report | `pos onboard causal-market-intel` (writes `Reports/Onboarding-Report.md`) | [TESTED]. `--agent` was not run |
| Policies | `pos policies` | [TESTED] |
| Runs needing attention | `pos runs` | [TESTED]: no CMI runs |
| Pending decisions | `pos decisions --project causal-market-intel` | [DOCUMENTED] |
| Read-only consultation | `pos ask causal-market-intel <role> "<question>"` | [DOCUMENTED] |
| Planning only | `pos plan causal-market-intel "<objective>"` | [DOCUMENTED] |
| Start a task run | `pos run causal-market-intel --task CMI-00n --profile strict` | [DOCUMENTED]. **Never run during the migration** |
| Independent code review | `pos review causal-market-intel CMI-00n` | [DOCUMENTED] |
| Approve / merge / reject | `pos approve <DEC or RUN>`; `pos merge <RUN>` (never pushes); `pos reject <RUN>` | [DOCUMENTED] |
| Pause / resume / cancel | `pos pause <RUN>`; `pos resume <RUN> [--from STATE]`; `pos cancel <RUN>` | [DOCUMENTED] |
| Logs / changes | `pos logs <RUN>`; `pos changes <RUN>` | [DOCUMENTED] |
| Worktrees | `pos worktrees`; `pos cleanup` (dry run unless `--completed`) | [DOCUMENTED] |

## 4. Task lifecycle

`backlog → ready → in_progress → (awaiting_decision | in_review | awaiting_approval) → done`, with
`blocked` and `cancelled` reachable as the source code allows (`models/task.py` `TRANSITIONS`). A task
becomes `done` only with verification evidence and human approval. **These statuses track work
management, not scientific states.** The mapping and its non-implications are in
[SCIENTIFIC_GOVERNANCE.md](SCIENTIFIC_GOVERNANCE.md) §3.1.

Project conventions:
- Title tags give the workstream: `[SCI]`, `[CERT]`, `[ENG]`, `[GOV]`, `[PROD]`. Titles include the
  scientific WBS ID where one exists. WBS IDs are never renumbered.
- `--milestone` gives the scientific stage (`Gate B`, `NV-1 (before B2)`, `Gate C1`, `Infrastructure`,
  `Strategy`).
- The intended role is written at the start of the Objective. Project OS stores `assigned_role:
  developer` by default and `task create` has no role flag. This is integration gap G-4.
- Owner-decision and stage-gated tasks are kept `blocked`. A task moves to `ready` only when the
  owner or supervisor authorizes the work.

## 5. Providers and roles

The workspace (`workspace.yaml`) routes roles as follows: manager → claude (70) / antigravity (30),
fallback codex; architect → antigravity, fallback claude; developer → codex (50) / antigravity (50),
fallback claude; qa → codex; reviewer → antigravity, fallback claude; knowledge_curator →
antigravity; portfolio_manager → claude. The project does not override these.

Scientific role mapping:

| Scientific role | Project OS role | Constraint |
|---|---|---|
| Manager | `manager` | Plans and tracks. Never approves scientific assumptions |
| Scientific Architect / Proof Author | `architect` | Produces versioned AUTHOR DRAFTs. Never verifies its own claims |
| Independent Reviewer | `reviewer` | **Must be a different model family from the claim's author** (OD-04). Pin it per task with the task's `providers` field or check before starting |
| Source Auditor | `ask`/`reviewer` (read-only) | Never invents owner approvals |
| Developer | `developer` | Implements only authorized algorithms (C1 and later) |
| QA / Certification | `qa` | Keeps prospective plans separate from executed certificates |
| Knowledge Curator | `knowledge_curator` | Maintains indices and the ledger; writes `docs/project/` and `Knowledge/` |

Because routing is weighted and has fallbacks, a reviewer run could land on the same model family as
the author. Cross-model independence is therefore **not guaranteed by configuration**. A person must
confirm the provider before accepting a review (gap G-3).

## 6. Integration gaps

| ID | Gap | Consequence | Workaround |
|---|---|---|---|
| G-1 | No project-configurable protected paths. `docs/research/**` and `research/**` count as writable "code" | Frozen protocols and immutable artifacts are not protected by Project OS | Read-only file modes (63 research files are `0444`); Git diff review; human approval of every run; governance prose |
| G-2 | Runs execute in git worktrees of committed code. The research workspace `R/` is outside Git (and after cutover `research/` is git-ignored), so runs cannot read or write research artifacts. `worktree_files` only copies git-ignored files in and never writes back | Scientific author and review tasks cannot be executed through `pos run` | Track tasks in Project OS. Do the scientific work in supervised sessions directly in `R/`, under the provenance rules. Whether to track `research/` in Git (and so publish it to the remote) is an **open owner decision** |
| G-3 | Weighted provider routing with fallbacks | OD-04 cross-model independence is not guaranteed | Per-task provider pin plus a human check |
| G-4 | `task create` has no role flag | Role recorded only in the Objective text | Read the Objective |
| G-5 | Project OS has no scientific-state fields | Scientific state lives only in the `R/` records | Mapping table in SCIENTIFIC_GOVERNANCE §3.1 |

## 7. Backlog mapping (WBS → task → source)

Full detail: [OPEN_ISSUES.md](OPEN_ISSUES.md). Statuses as of 2026-12-12.

| Task | Status | Issue / WBS | Depends on |
|---|---|---|---|
| CMI-001 | backlog | REV-REX · 4.7.B.C.6 | — |
| CMI-002 | backlog | OD-IR-LEDGER · 4.7.B.C.6 | — |
| CMI-003 | backlog | REV-UNCOV | CMI-002 |
| CMI-004 | backlog | BL-RE-1 · 4.7.B.C.2 | — |
| CMI-005 | backlog | DGP-COMPLETE · 4.7.B.C.1 | — |
| CMI-006 | backlog | H-SUPPORT | CMI-005 |
| CMI-007 | backlog | O10-O12 · 4.7.B1.3.2 | — |
| CMI-008 | backlog | O11 · 4.7.B1.3.3 | CMI-007 |
| CMI-009 | backlog | O6-O7-DOM · 4.7.B.C.3 | — |
| CMI-010 | backlog | ENV-REAL · 4.7.B1.3.3.1 | CMI-008 |
| CMI-011 | backlog | A8-APP · 4.7.B.C.4 | — |
| CMI-012 | backlog | SR-7 · 4.7.B.C.5 | — |
| CMI-013 | **blocked (owner)** | G-SEQ | — |
| CMI-014 | **blocked (owner)** | A14 / O9 CON-3 | — |
| CMI-015 | backlog | O9-CALLMAP | — |
| CMI-016 | **blocked (owner)** | P4-U-3 | — |
| CMI-017 | backlog | REV-FINAL | CMI-003, 004–012, 015 |
| CMI-018 | **blocked (owner)** | GATEB-EXIT | CMI-001, 013, 014, 016, 017 |
| CMI-019 | **blocked (owner)** | NV-1 · 4.7.B.C.7 | — |
| CMI-020 | **blocked (stage)** | C1-IMPL · 4.7.C1 | CMI-018 |
| CMI-021 | **blocked (active session)** | CUT-1 | — |
| CMI-022 | backlog | VERIFY-CMDS | — |
| CMI-023 | **blocked (owner)** | WBS 0.5 | — |

## 8. Safe operation and recovery

- Never start `pos run` for a task in `blocked`. Before a task moves to `ready`, check that the
  owner/supervisor authorization exists.
- If a run touches `docs/research/**`, `research/**` or the manifest unexpectedly: `pos pause <RUN>`,
  inspect it with `pos changes <RUN>`, and if needed `pos reject <RUN>` (the branch is kept; the task
  returns to `ready`).
- For a failed or blocked run: `pos logs <RUN>`, then `pos resume <RUN> --from <STATE>` or `pos cancel <RUN>`.
- Run logs and worktrees stay under `~/.local/state/projectos/` and are never copied into the repo.
- Unregistering is non-destructive: `pos unregister causal-market-intel` leaves repository files untouched.
