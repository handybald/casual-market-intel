---
schema_version: 1
id: CMI-025
title: '[CERT] WBS 4.7.B.C.6 — WP-RE-A2 author corrections for RE-X6/7/9–15 (from
  CMI-001 findings)'
project: causal-market-intel
type: research
status: backlog
priority: critical
risk: high
assigned_role: developer
dependencies:
- CMI-001
created_at: '2026-12-13T02:17:48Z'
updated_at: '2026-12-13T02:17:48Z'
branch: null
run_id: null
milestone: null
integration: null
revisions: []
providers: {}
path_grants: []
---

# Objective

Author new versioned drafts (no-overwrite, -v2 files, chmod 0444, manifest append) of RA2, CPRE and RED that address the Stage A findings in R/review-artifacts/m4-v2-s3-gate-b-wp-re-a2-review-findings-v1.md (5 REJECTED: RE-X9, RE-X10, RE-X11, RE-X13, RE-X14; 4 VERIFIED WITH CORRECTIONS: RE-X6, RE-X7, RE-X12, RE-X15) and the additional items in the unreviewed second audit ...-agy-audit-v1.md (Part C). Earlier artifacts stay immutable. Then a bounded cross-model review of the corrected final text by a reviewer of a different model family from the author. No numerical execution, parameter selection or restricted-data access. Gate B stays OPEN.

# Context

# Scope

# Out of Scope

# Requirements

# Acceptance Criteria

- [ ] New -v2 author drafts exist for every artifact whose claims were REJECTED or VERIFIED WITH CORRECTIONS, each registered in R/MIGRATION_MANIFEST.md with the previous manifest as an exact byte prefix
- [ ] Each RE-X6/7/9–15 finding and each second-audit Part C item has an explicit author disposition (fixed, withdrawn, or contested with reasons)
- [ ] A cross-model review findings file for the corrected text is persisted and hashed; the reviewer's model family differs from the author's
- [ ] No existing artifact, owner record or frozen file modified; nothing declared VERIFIED, CERTIFIED or owner-approved by the author; Gate B remains OPEN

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
