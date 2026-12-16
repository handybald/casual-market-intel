---
id: DEC-119
type: decision
status: accepted
project: causal-market-intel
task: CMI-002
run: RUN-0096
decided_at: '2026-12-13T02:33:03+00:00'
decided_by: tg:owner
supersedes: null
superseded_by: null
---

# DEC-119: Where and how should the CMI-002 ledger be written and registered: canonical R/ or the worktree copy?

## Context

The deliverable has to land in the canonical research workspace `~/workspace/Repos/causal-market-intel/research/`, including the manifest append. The Project OS worktree for this run has only a partial, git-ignored copy of R/: 40 of 114 artifacts, no a12 starting draft, no Round-1 or WP-RE-A2 findings, and 0644 file modes. The task has no path_grants. AGENT_HANDOFF §4 recommends doing R/ authoring in supervised sessions directly in R/ and tracking them in Project OS.

## Options

- **A: Grant the developer run path access to the canonical R/: read for all of research/, create for the one new ledger file, append for MIGRATION_MANIFEST.md** — consequences: The run can read every input and write the deliverable where it belongs. Project OS tracks the work end to end.; trade-offs: This widens write access to an unprotected scientific workspace (G-1), so safety depends on noclobber discipline and before/after hash checks. A human should check the manifest append before relying on it.
- **B: Supervised session directly in R/, with a human present; Project OS records the outcome only** — consequences: This follows AGENT_HANDOFF §4 and the precedent of the earlier curator persistence. The Project OS run keeps read-only access.; trade-offs: It is a manual step outside Project OS automation, so evidence has to be brought back into the task by hand.
- **C: Write in the worktree copy** — consequences: The artifact never reaches canonical R/ and the manifests diverge. The acceptance criteria cannot be met.; trade-offs: Not viable.
- **stop: Stop the run**

## Recommendation

B, or A with a narrow grant (the new ledger file plus manifest append only, and read access to research/). B matches the documented practice and the precedent of the 2026-12-13 curator persistence.

## Decision

**A: Grant the developer run path access to the canonical R/: read for all of research/, create for the one new ledger file, append for MIGRATION_MANIFEST.md**



## Consequences

The run can read every input and write the deliverable where it belongs. Project OS tracks the work end to end.
