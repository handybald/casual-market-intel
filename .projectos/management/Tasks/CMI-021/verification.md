# CMI-021 verification (2026-12-12)

Executed by the consolidation agent on the owner's explicit instruction ("Move the research files"), after the Antigravity session ended.

- `cutover.sh` dry run: no active users (lsof), all files unchanged since the 2026-12-12 baseline, manifest prefix intact.
- `cutover.sh --execute`: fresh verified backup `~/workspace/.cmi-migration-20261212/backup-precutover-20261212T213726Z`; `mv -n` on the same APFS volume; destination hashes identical to the pre-cutover hashes; the legacy path `~/workspace/Research/causal-market-intel` is a symlink to `research/` and resolves with no loop; `research/` is git-ignored.
- Manifest: CUT-1 provenance entry appended; the earlier 143,798-byte prefix (`c8dc015e…90ac`) was verified after the append.
