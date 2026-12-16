# Source Index — Causal Market Intelligence

A map of where authoritative material lives. **Hashes:** use `R/MIGRATION_MANIFEST.md` (for every
research artifact) and `R/PROJECT_ROADMAP.md` §J (the current-version table). Hashes are not copied
here except for the anchors, so the index cannot drift from the ledger. `R/` is defined in
[PROJECT_CHARTER.md](PROJECT_CHARTER.md). Research artifacts are all in `R/review-artifacts/` and
named `m4-v2-s3-<family>-vN.md`. **The highest vN is current. Earlier versions are preserved history.**

## 1. Frozen protocols (repository, `docs/research/`)

| Document | File |
|---|---|
| M3 information-decay methodology (frozen) | `information_decay_v1_methodology.md`, amendments 01–04 (`information_decay_v1_amendment_0N.md`) |
| M4 problem definition | `m4_research_problem_definition.md` |
| **P1**: M4 methodology protocol v1 | `m4_methodology_protocol_v1.md` |
| M4 inventory contract amendment 01 | `m4_inventory_contract_amendment_01.md` |
| M4-v2 problem definition | `m4_v2_research_problem_definition.md` |
| **P2**: M4-v2 methodology protocol | `m4_v2_methodology_protocol.md` |
| M4-v2 acquisition decisions, recovery amendment 01, AE2 clarification 01 | `m4_v2_acquisition_implementation_decisions.md`, `m4_v2_acquisition_recovery_amendment_01.md`, `m4_v2_ae2_numerical_clarification_01.md` |
| **CLAR-01**: Gate A (frozen by tag despite the "DRAFT" name) | `m4_v2_s3_clar01_amendment_DRAFT.md` |
| **RESTRICTED: do not open** | all `*_results.md`, `m3_integrated_research_report.md`, `information_decay_v1_amendment_03_oc.json`, `information_decay_v1_amendment_04_inventory.json` |

Freeze tags: `git tag -n1`. Result bindings: `metadata/research/*.json`.

## 2. Living management records (`R/`)

| Record | Current state |
|---|---|
| `PROJECT_ROADMAP.md` | **r23**, 2026-11-26, SHA-256 `abdf40480b86a557e8200851490b252c63e75ac786a6e194002eb9271baa4848` |
| `MIGRATION_MANIFEST.md` | 151,467 bytes, SHA-256 `f4be52a544f3f349e62bebcb89b893fc442eda0dda896bf64d7dc9546343f49f` (as of 2026-12-13). Last entry: 2026-12-13 erratum + WP-RE-A2 second audit |

## 3. Owner records

`gate-b1-owner-decisions-p1` (v1–v6), `-p2` (v1–v4), `-p3` (v1–v8), `-p4` (v1), `-p5` (v1).
Index: [DECISION_REGISTER.md](DECISION_REGISTER.md). These are **not** owner records: `gate-b-owner-decision-packet`
v1–v4 (PROPOSED), `gate-b1-package4-r1-decision-brief` v1–v2, and `gate-b1-verification-copy`
v1–v3 (a B1 review artifact; v1 had defects; v2 is the WIP checkpoint).

## 4. Specifications and proofs (author drafts unless a review verified a specific claim)

| Family | Versions | Role |
|---|---|---|
| `dgp-spec-01` | v1–v7 (v7 current, addendum form) | Consolidated DGP law specification |
| `math-01-proof-development` | v1–v7 (v7 current, addendum form) | Proof threads T1–T6 |
| `gate-b-parameter-domain-spec` | v1–v4 (v4 current) | Symbolic parameter domains |
| `gate-b-symbolic-joint-feasibility` | v1–v2 (v2 current; Theorem J) | Joint nonemptiness |
| `gate-b-d1d2-mask-existence-addendum` | v1 | Deterministic D1/D2 mask existence |
| `gate-b-re-a2-exact-generation` | v1 | **RE-A2 (latest; unreviewed)** |
| `gate-b-cp-re-prime-protocol` | v1 | **CP-RE′ (latest; unreviewed)** |
| `gate-b-re-obligation-disposition` | v1 | **P4-U-1/-2/-6, P4-U-3 interface, G-SEQ (latest; unreviewed)** |

## 5. Certification and cost (prospective; nothing executed)

| Family | Versions |
|---|---|
| `gate-b-o3-certification-strategy` | v1–v7 (v7 current) |
| `gate-b-analytical-cost-feasibility` | v1–v7 (v7 current) |
| `gate-b-wp-o3s-wp-cost-briefs` | v1 (executed briefs) |

## 6. Independent review trail (immutable findings, then the author's disposition)

| Review | Findings | Disposition | Mode |
|---|---|---|---|
| Review packet | `gate-b-independent-review-packet-v1` | — | — |
| Round 1 | `gate-b-independent-review-round1-findings-v1` | `gate-b-review-round1-disposition-v1` | Separate session, **same model family** |
| Round 2 | `gate-b-independent-review-round2-findings-v1` | `gate-b-review-round2-disposition-v1` | Cross-model (Codex) |
| Parameter-domain | `gate-b-independent-domain-review-findings-v1` | `gate-b-independent-domain-review-disposition-v1` | Cross-model (Codex) |
| WP-B-DR2 … DR9 | `gate-b-wp-b-drN-review-findings-v1` | `gate-b-wp-b-drN-disposition-v1` | Cross-model (Codex) |
| WP-B-DR10 | `gate-b-wp-b-dr10-review-findings-v1` (`84066b6f…dd1a`): JR-1–JR-5 VERIFIED; local correction review complete | (registered with Package 5) | Cross-model (Codex) |
| WP-SRC | `gate-b-wp-src-independent-source-audit-v1` | used as evidence for packet v1 | Antigravity; evidence, not owner authority |

A verdict applies only to the exact claim and text version it reviewed. To find a claim's status, go
from the closure plan's register to the latest findings file that names it.

## 6a. Agent audits (unreviewed; never evidence by themselves)

- `R/review-artifacts/m4-v2-s3-gate-b-a12-claim-inventory-agy-v1.md` (`64541158…3e49`): Gemini-family read-only A12 claim inventory, 2026-11-25. Summary and reconciliation: [GATE_B_CLAIM_INVENTORY.md](GATE_B_CLAIM_INVENTORY.md).

## 7. Planning artifacts

`gate-b-consolidated-closure-plan` v1–v18. **v18 §V is the current evidence status.** Each vN is
v(N−1) plus a new section, and the new section is current where it differs.

## 8. Audit logs and run evidence (`R/audit-logs/`)

- `run-evidence/`: AE2, D14 and acquisition execution logs referenced by result bindings. Paths in
  the bindings use `$HOME/...` (historical); the manifest records the path mapping.
- `claude-scratchpad-cfe2841f/` with `claude-scratchpad-cfe2841f.sha256`: 423 files, all verified
  2026-12-12 (run `shasum -c` from inside the directory). Contains one historical symlink to
  `/Users/ratatosk/Repos/causal-market-intel/...`, which no longer resolves. It is preserved as is.

## 9. Repository engineering sources

| Area | Location |
|---|---|
| Data pipeline docs | [`README.md`](../../README.md) |
| Ingestion, adapters, validation | `src/data/`, `scripts/`, `config/data_sources.yaml` |
| Features / research code (M3, M4-v2 cores) | `src/features/`, `src/research/` |
| Event-response spec | `config/event_research.yaml` |
| Provenance metadata | `metadata/` |
| MQL5 exporter | `mql5_exporter/` |
| Tests | `tests/` |
| Legacy proof of concept | [`legacy/macro-event-model-v0/`](../../legacy/macro-event-model-v0/README.md) |

## 10. External, local-only references (not copied)

- Codex ChatGPT-project workspace with early project memory and Codex review scratch (M3 reviews,
  review rounds; includes derived Parquet data):
  `~/.codex/.chatgpt-projects/g-p-6a91ef93b3588191a8f6c740d65004ab/`
- Claude Code project memories: `~/.claude/projects/-Users-ratatosk-Repos-causal-market-intel/`,
  `~/.claude/projects/-Users-ratatosk-workspace-Research-causal-market-intel/`
- Consolidation backups: `~/workspace/.cmi-migration-20261212/`
