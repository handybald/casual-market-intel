Read HANDBOOK.md at the repository root before doing anything. It is the single source of truth for rules, conventions and current work.

## Hard rules

1. **Never modify frozen protocols** in `docs/research/` (P1, P2, CLAR-01 and all other frozen
   files), owner-decision records, review artifacts, or existing content of `MIGRATION_MANIFEST.md`.
   New research artifacts are new versioned files only, created no-overwrite and registered by
   *appending* a manifest entry.
2. **Never open restricted material:** M3 result documents (`docs/research/*_results.md`,
   `m3_integrated_research_report.md`, including the git-ignored amendment-03 results), E\* scientific
   data, or `data/` contents. Hash-only checks are allowed.
3. **Never run** numerical verification (NV-1), parameter selection, calibration, simulation, design
   draws, seed enumeration, or any scientific pipeline unless a persisted owner record explicitly
   authorizes it.
4. **Never declare** a claim VERIFIED, CERTIFIED or OWNER APPROVED, or declare Gate B complete. Owner
   approval comes only from the research owner. Verification comes only from an independent
   cross-model review of the exact final text (OD-04). Never review your own claim.
5. A Project OS task reaching `done`, a passing test, or a Project OS approval/merge **is not** a
   scientific state change.

Gate A FROZEN · Gate B OPEN · M4-v1 NO GO · NV-1 NOT AUTHORIZED.
