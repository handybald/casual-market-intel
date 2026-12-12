---
type: onboarding-report
project: causal-market-intel
generated_at: 2026-12-12T20:14:42+00:00
generator: pos onboard (deterministic discovery, read-only)
---

# Onboarding Report — Causal Market Intelligence

Generated from repository files only. No dependencies were installed and no project commands were executed.

## Verified Facts

- Files scanned (excluding vendored/build dirs): 2409
- Languages by file extension: Python (279 files), Shell (1 files)
- Build/dependency manifests: requirements.txt
- Existing agent instruction files: AGENTS.md, CLAUDE.md
- CI configuration: none
- Git: {"branch": "feat/information-decay-analysis", "base": "main", "has_commits": true, "dirty": true}
- Top-level entries: .DS_Store, .env, .env.example, .gitignore, .projectos/, .pytest_cache/, .venv/, AGENTS.md, CLAUDE.md, README.md, config/, data/, docs/, legacy/, metadata/, mql5_exporter/, requirements.txt, scripts/, src/, tests/

## Inferences

- Frameworks/libraries referenced in manifests: none
- Candidate verification commands (UNTRUSTED until you add them to `.projectos/config.yaml` → `verification`):
- none identified

## Existing Documentation

- `AGENTS.md`
- `CLAUDE.md`
- `README.md`
- `docs/research/information_decay_ksg_sensitivity_v1_results.md`
- `docs/research/information_decay_primary_v1_results.md`
- `docs/research/information_decay_qqq_replication_v1_results.md`
- `docs/research/information_decay_residual_spy_v1_results.md`
- `docs/research/information_decay_v1_amendment_01.md`
- `docs/research/information_decay_v1_amendment_02.md`
- `docs/research/information_decay_v1_amendment_02_results.md`
- `docs/research/information_decay_v1_amendment_03.md`
- `docs/research/information_decay_v1_amendment_03_results.md`
- `docs/research/information_decay_v1_amendment_04.md`
- `docs/research/information_decay_v1_amendment_04_results.md`
- `docs/research/information_decay_v1_methodology.md`
- `docs/research/m3_integrated_research_report.md`
- `docs/research/m4_inventory_contract_amendment_01.md`
- `docs/research/m4_methodology_protocol_v1.md`
- `docs/research/m4_research_problem_definition.md`
- `docs/research/m4_v2_acquisition_implementation_decisions.md`
- `docs/research/m4_v2_acquisition_recovery_amendment_01.md`
- `docs/research/m4_v2_ae2_numerical_clarification_01.md`
- `docs/research/m4_v2_methodology_protocol.md`
- `docs/research/m4_v2_research_problem_definition.md`
- `docs/research/m4_v2_s3_clar01_amendment_DRAFT.md`
- `legacy/macro-event-model-v0/snapshot/README.md`

## Documentation Gaps

- No test command could be identified from repository evidence.
- No CI configuration found.

## Risks

- A .env file exists in the working tree; verify it is git-ignored and contains no committed secrets.
- Working tree has uncommitted changes; runs use isolated worktrees and will not include them.

## Unknowns

- Runtime architecture, deployment targets, and external integrations are not inferred from file names; run the onboarding agent workflow (`pos onboard <id> --agent`) or document them in `Knowledge/`.

## Recommendations

1. Review the candidate commands above and add the trusted ones to the project config.
2. Fill in `Overview.md` and `Knowledge/Architecture.md`.
3. Create initial tasks with `pos task create`.
