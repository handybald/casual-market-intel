---
schema_version: 1
id: CMI-003
title: '[CERT] WBS 4.7.B.C.6 — bounded cross-model review of ledger-identified uncovered
  and Round-1-only claims'
project: causal-market-intel
type: review
status: backlog
priority: high
risk: high
assigned_role: developer
dependencies:
- CMI-002
created_at: '2026-12-12T20:21:22Z'
updated_at: '2026-12-12T20:21:22Z'
branch: null
run_id: null
milestone: Gate B
integration: null
revisions: []
providers: {}
path_grants: []
---

# Objective

Role: Independent Reviewer (cross-model vs. each claim's author). OD-04: no waiver for Round-1-only claims. Review only claims the ledger marks uncovered. OPEN_ISSUES REV-UNCOV.

# Context

# Scope

# Out of Scope

# Requirements

# Acceptance Criteria

- [ ] Findings file(s) with per-claim verdicts for every uncovered claim
- [ ] New artifact created no-overwrite (read-only) in R/review-artifacts/ and its hash appended to R/MIGRATION_MANIFEST.md per the append-only convention
- [ ] Completion does NOT promote any claim to VERIFIED/CERTIFIED, approve any owner choice, or imply Gate B exit; no frozen file, owner record or existing artifact modified; no numerical execution, parameter selection or restricted-data access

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
