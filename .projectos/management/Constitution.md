---
type: constitution
project: causal-market-intel
---

# Causal Market Intelligence — Project Constitution

Project-specific rules for humans and agents. Workspace-level policies still apply and cannot be
weakened here. The full rules are in `docs/project/SCIENTIFIC_GOVERNANCE.md`, which takes
precedence over this summary.

## Principles

- Frozen protocols, owner-decision records, review artifacts and manifest history are immutable.
  Changes happen only through new, versioned, owner-approved artifacts.
- Source precedence: frozen requirements > owner records > independently verified exact claims >
  author drafts > summaries (including every Project OS management file).
- OWNER APPROVED, INDEPENDENTLY VERIFIED, CERTIFIED and EXECUTED are distinct states. A Project OS
  task status never represents them.
- Only the research owner approves scientific choices or gate exits. Only an independent cross-model
  reviewer verifies a claim, and only its exact final text (OD-04).
- No scientific execution, numerical verification, calibration or restricted-data access without
  explicit owner authorization.
- Preserve existing behaviour of the data pipeline unless a task explicitly changes it. Every
  behaviour change ships with tests.

## Conventions

- Python 3 with a virtual environment in `.venv/` (`requirements.txt`). Tests: `.venv/bin/python -m pytest tests/ -q`.
- Base branch for runs: `main` (fast-forwarded to the active branch on 2026-12-12).
- Task titles carry a workstream tag `[SCI]`/`[CERT]`/`[ENG]`/`[GOV]`/`[PROD]` and the scientific WBS ID.
- Research artifact naming: `m4-v2-s3-<family>-vN.md`, read-only, registered in `MIGRATION_MANIFEST.md`.
