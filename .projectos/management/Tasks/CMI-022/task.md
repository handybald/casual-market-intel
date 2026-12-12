---
schema_version: 1
id: CMI-022
title: '[ENG] Configure trusted Project OS verification commands (pytest)'
project: causal-market-intel
type: chore
status: backlog
priority: low
risk: low
assigned_role: developer
dependencies: []
created_at: '2026-12-12T20:21:25Z'
updated_at: '2026-12-12T20:21:25Z'
branch: null
run_id: null
milestone: Infrastructure
integration: null
revisions: []
providers: {}
path_grants: []
---

# Objective

Role: Developer. Inspect tests/ to confirm no test reads restricted data (E*, M3 results, data/ licensed sets) or calls network APIs before adding '[".venv/bin/python","-m","pytest","-q"]' via pos configure --test-cmd.

# Context

# Scope

# Out of Scope

# Requirements

# Acceptance Criteria

- [ ] Audit note of tests confirming no restricted-data access
- [ ] pos configure applied with argv array
- [ ] No scientific pipeline executed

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
