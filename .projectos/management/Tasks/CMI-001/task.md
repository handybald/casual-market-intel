---
schema_version: 1
id: CMI-001
title: '[CERT] WBS 4.7.B.C.6 — OD-04 cross-model review of WP-RE-A2 claims RE-X1–RE-X16'
project: causal-market-intel
type: review
status: backlog
priority: critical
risk: high
assigned_role: developer
dependencies: []
created_at: '2026-12-12T20:20:33Z'
updated_at: '2026-12-12T20:20:33Z'
branch: null
run_id: null
milestone: Gate B
integration: null
revisions: []
providers: {}
path_grants: []
---

# Objective

Role: Independent Reviewer (cross-model: provider must NOT be Claude, the WP-RE-A2 author family). Independently check claims RE-X1–RE-X16 listed in R/review-artifacts/m4-v2-s3-gate-b-re-obligation-disposition-v1.md §8 against the exact final texts RA2 v1, CPRE v1, RED v1, O3 strategy v7 (hashes in R/MIGRATION_MANIFEST.md 2026-11-26 entry). Reconstruct hypotheses, attempt counterexamples, verify claim scope. Read-only on all existing artifacts. Source: closure plan v18 §V.2 (Cross-model review). See docs/project/OPEN_ISSUES.md REV-REX.

# Context

# Scope

# Out of Scope

# Requirements

# Acceptance Criteria

- [ ] A new immutable findings file R/review-artifacts/m4-v2-s3-gate-b-wp-re-a2-review-findings-v1.md (or owner-designated name) exists, created no-overwrite, with a per-claim verdict for every RE-X1–RE-X16
- [ ] Findings file hash appended to R/MIGRATION_MANIFEST.md under the append-only convention (previous manifest is an exact byte prefix)
- [ ] No existing artifact, owner record or frozen file modified; no numerical execution, parameter selection or restricted-data access
- [ ] Task completion does NOT promote any claim beyond the verdicts recorded in the findings file and does NOT imply Gate B exit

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
