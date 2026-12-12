# Legacy: macro-event-model-v0 (Macro Event Model proof of concept)

This is a historical archive and is **not active code**. Nothing here is imported by `src/`.

| Field | Value |
|---|---|
| Original repository | `git@github.com:handybald/macro-event-model-v0.git` (branch `main`, in sync with `origin/main` on 2026-12-12) |
| Local origin of this copy | `~/.codex/.chatgpt-projects/g-p-6a91ef93b3588191a8f6c740d65004ab/macro-event-model-v0` (left intact) |
| History | 2 commits, both 2026-09-07: `9708b39` (initialize), `536f9a3` (build reproducible macro-event data pipeline) |
| Relationship to this repo | **Never merged.** This repository was started fresh (`43a2525`, 2026-09-10). No v0 file exists in the current tree. The v0 concepts (raw/interim/processed layering, provider-independent schemas, FRED/BLS validation) were re-implemented in `src/data/`. The v0 Trading Economics adapter has no current equivalent |
| Archived | 2026-12-12 during workspace consolidation |

## Contents

- `macro-event-model-v0.bundle`: full Git history as a single bundle file, so no nested `.git` is
  needed. SHA-256 `8f7b91ac0148b4366036b62cf76c1b92154dc4ef6ae8dfb9d4d8ed5ea6e4a641`; `git bundle verify` reports it okay.
  Restore with `git clone legacy/macro-event-model-v0/macro-event-model-v0.bundle /tmp/mem-v0`.
- `snapshot/`: `git archive` of commit `536f9a3` (30 tracked files, readable source). Its own
  `.gitignore` is part of the historical snapshot. `.env.example` contains empty placeholders only.

No history rewriting was done. The original repository and its remote are untouched.
