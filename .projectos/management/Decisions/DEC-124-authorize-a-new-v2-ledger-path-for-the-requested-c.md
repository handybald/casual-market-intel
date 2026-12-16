---
id: DEC-124
type: decision
status: accepted
project: causal-market-intel
task: CMI-002
run: RUN-0099
decided_at: '2026-12-13T18:09:38+00:00'
decided_by: tg:owner
supersedes: null
superseded_by: null
---

# DEC-124: Authorize a new v2 ledger path for the requested corrections?

## Context

Your objective prohibits modifying existing files and allows only the already occupied v1 path. Scientific governance also requires new versioned artifacts.

## Options

- **A: Authorize exclusive creation of v2 [new_v2]** — consequences: Create research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v2.md with all repairs, preserving v1.; trade-offs: Preserves provenance; requires updating the delivery target.
- **B: Explicitly authorize replacement of rejected worktree v1 [replace_draft]** — consequences: Repair the existing worktree draft at the specified path.; trade-offs: Requires an explicit exception to the current immutability and no-overwrite requirements.
- **stop: Stop the run**

## Recommendation

new_v2

## Decision

**A: Authorize exclusive creation of v2 [new_v2]**



## Consequences

Create research/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v2.md with all repairs, preserving v1.
