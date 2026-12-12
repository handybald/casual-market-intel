---
schema_version: 1
id: CMI-002
title: '[CERT] WBS 4.7.B.C.6 — OD-IR final claim/hash/hypothesis/reviewer ledger (OD-04)'
project: causal-market-intel
type: review
status: backlog
priority: critical
risk: medium
assigned_role: developer
dependencies: []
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

Role: Knowledge Curator + Source Auditor. Build the ledger required by OD-04 (Package 5 §6, §15): every Gate B claim with exact final-text SHA-256, hypotheses, reviewer, model family, verdict and supersession; include RE-X1–RE-X16 (RED §8). Identify uncovered and Round-1-only claims. Closure plan v18 §V.1 item 6 (not started). OPEN_ISSUES OD-IR-LEDGER.

# Context

Starting draft: R/review-artifacts/m4-v2-s3-gate-b-a12-claim-inventory-agy-v1.md (unreviewed Gemini-family audit, 2026-11-25; stale on WP-RE-A2). Re-check every row against the final-text hashes; see docs/project/GATE_B_CLAIM_INVENTORY.md.

# Scope

# Out of Scope

# Requirements

# Acceptance Criteria

- [ ] Ledger artifact R/review-artifacts/m4-v2-s3-gate-b-od-ir-claim-ledger-v1.md exists listing claim, hash, hypotheses, reviewer, verdict for every Gate B claim
- [ ] New artifact created no-overwrite (read-only) in R/review-artifacts/ and its hash appended to R/MIGRATION_MANIFEST.md per the append-only convention
- [ ] List of uncovered / Round-1-only claims included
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
