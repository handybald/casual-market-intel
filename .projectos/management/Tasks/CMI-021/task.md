---
schema_version: 1
id: CMI-021
title: '[GOV] CUT-1 — complete research workspace cutover into research/ (BLOCKED:
  active Antigravity session)'
project: causal-market-intel
type: chore
status: blocked
priority: high
risk: medium
assigned_role: developer
dependencies: []
created_at: '2026-12-12T20:21:25Z'
updated_at: '2026-12-12T20:21:30Z'
branch: null
run_id: null
milestone: Infrastructure
integration: null
revisions: []
providers: {}
path_grants: []
---

# Objective

Role: research owner runs it (or authorizes it explicitly). Procedure: docs/project/MIGRATION_REPORT.md §6. Precondition: no process has cwd or open files in ~/workspace/Research/causal-market-intel.

# Context

# Scope

# Out of Scope

# Requirements

# Acceptance Criteria

- [ ] Preflight shows no active users
- [ ] All baseline hashes re-verified; deltas since 2026-12-12 recorded
- [ ] Directory moved with mv -n; compatibility symlink created; old paths resolve
- [ ] Append-only manifest entry recorded; previous manifest verified as exact prefix

# Implementation Plan

_To be produced during planning._

# Risks and Constraints

# Verification

_Evidence is recorded in verification.md by Project OS._

# Execution Summary

_Not started._

# Definition of Done

- All acceptance criteria have verification evidence.
- Changes reviewed and approved by a human.
