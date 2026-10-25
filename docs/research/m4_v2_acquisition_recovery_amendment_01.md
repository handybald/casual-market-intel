# M4-v2 Acquisition Recovery Amendment 01

| Field | Value |
|---|---|
| Status | **APPROVED** by the project owner (M4-v2-D13-RECOVERY-A, 2026-10-25). Frozen by the annotated tag `m4-v2-acquisition-recovery-amendment-01` on the commit that adds this document. |
| Kind | Append-only, versioning-only amendment. It changes **snapshot identity and recovery authorization only**. It does not change the confirmatory statistical protocol. |
| Amends (by reference, without editing) | `docs/research/m4_v2_methodology_protocol.md` (tag `m4-v2-methodology-protocol`) and `docs/research/m4_v2_research_problem_definition.md` (tag `m4-v2-problem-definition`), both frozen at `39be98fbf3653a6537b386ca95c4f0b8250f8682`. Both documents, their SHA-256 values and their tags remain unchanged and separately bound. |
| Original documents | Protocol `e35bd6be7a1848346416ae13ee0173c46ca2366b0af6d0c1da9d7f2abb997617`; problem definition `46d80841a0635a42eb46c82be0640c93a9bfe20ed36de79128a48fa0f7b0c329` |
| M4-v1 | M4-v1 and its NO GO remain frozen and unchanged. |

---

## 1. Facts: the interrupted acquisition `alpaca-sip-m4v2-acq-v1`

- **Authorization.** One real acquisition, authorized by
  `config/m4v2_acquisition_authorization_v1.yaml` (SHA-256 `3c8b3565…`,
  commit `01f5dc7edcbf181c6d68555bfbaa3e5f7cd06ef2`), bound to Stage-A v2
  (`m4-v2-acquisition-stage-a-v2` → `658711494fb44bae0fe8b3daf925a2ad13ac8593`;
  manifest `4e2ac248…`).
- **Execution.** 2026-10-25, 14:18:56Z to 14:35:52Z.
- **Interruption.** The execution host, a laptop, was disconnected from AC power
  and its lid was closed, so macOS forced clamshell sleep at 14:25:06Z. During a
  later brief maintenance wake with no network, the next attempt timed out and
  its retry failed DNS resolution. Under the frozen P4.4 rules this was a
  `dns_permanent` abort on `2023-06-13T12:30:00Z|SPY`. The provider was not at fault:
  all 351 responses received were HTTP 200.
- **Outcome.**
  - Process exit 12. The snapshot verdict is **NOT VERIFIED** (P4.6).
  - 351 of 500 intervals COMPLETE, 149 FAILED (1 aborted, 148 not attempted).
  - 353 of 1,500 attempt reservations used.
  - Failed checks: `all_intervals_complete`, `no_abort`,
    `no_unresolved_failures` and `run_record_consistent` (wall-clock and
    monotonic timings diverged during sleep).
- **Audit evidence.** The snapshot manifest
  `data/interim/alpaca-sip-m4v2-acq-v1/snapshot_manifest.json` has SHA-256
  `db54fcc1817912b39eb659d2a4c81009d59974c2f63a9351468f9f0168ebe390`.
  It identifies audit evidence only. It is **not** a trusted dataset fingerprint.
- **Not written.** No binding record, dataset descriptor or Stage-B
  verification record exists for acq-v1, and none will be written.
- **What was examined.** For the failure diagnosis, only acquisition metadata
  was examined: HTTP statuses, attempt and interval outcomes, timings,
  rate-limit headers and per-interval bar counts. No price, return, feature,
  target or model output of acq-v1 was read.

## 2. Recovery rules

**R1. acq-v1 status (permanent).**

- `alpaca-sip-m4v2-acq-v1` is NOT VERIFIED.
- It is retained read-only for audit, as P4.6 requires.
- It is excluded from the confirmatory inventory and from every confirmatory
  analysis.
- It can never become the bound data snapshot of §B or an eligible
  confirmatory snapshot. No later step may re-verify, re-bind, re-classify,
  repair or complete it.

**R2. No reuse of acq-v1.** None of the following is reused, merged, copied,
or used as an input by acq-v2, the inventory or any confirmatory or
diagnostic computation:

- acq-v1's 351 COMPLETE intervals;
- its raw response bodies;
- its normalized rows;
- any other acq-v1 market data.

acq-v1 identifiers and metadata may appear only in audit records.

**R3. One replacement acquisition, separately authorized.**

- Exactly one fresh acquisition, `alpaca-sip-m4v2-acq-v2`, may be attempted.
- It runs only under its own separate owner execution authorization.
- It is not a completion operation in the sense of P4.6, because it does not
  collect the non-COMPLETE intervals of acq-v1. It is a new snapshot that
  collects its own complete plan.
- It is not an automatic retry facility.
- It does not authorize a sequence of acquisitions. If acq-v2 is also
  NOT VERIFIED, any further acquisition requires a new amendment.

**R4. Independent full collection and verification.**

- acq-v2 collects all 500 logical intervals of P4.1: 250 NYSE-session
  release clusters × {SPY, QQQ}, each with exactly 70 planned minute offsets.
- It follows P4.2–P4.5 unchanged.
- It is verified strictly and independently under P4.6, which requires all 500
  intervals COMPLETE within acq-v2 itself.

**R5. Separate identities.** acq-v2 has its own:

| Identity | Value |
|---|---|
| Acquisition identifier | `alpaca-sip-m4v2-acq-v2` |
| Raw namespace | `data/raw/alpaca-sip-m4v2-acq-v2/` |
| Interim namespace | `data/interim/alpaca-sip-m4v2-acq-v2/` |
| Dataset descriptor | `metadata/datasets/alpaca-sip-m4v2-acq-v2.json` |
| Snapshot manifest | the acq-v2 snapshot manifest |
| Execution authorization | `config/m4v2_acquisition_authorization_v2.yaml` |
| Stage-B verification record | `config/m4v2_stage_b_verification_v2.yaml` |
| Stage-A identity | Stage-A v3: manifest `stage_a_manifest_v3.json`, annotated tag `m4-v2-acquisition-stage-a-v3` |

- Stage-A v3 supersedes Stage-A v2 for new executions only.
- Stage-A v1, Stage-A v2, the acq-v1 authorization and all acq-v1 artifacts
  remain unchanged.
- No authorization for acq-v1 can authorize acq-v2.

**R6. Reading of the frozen text.**

- Under policy C, the frozen documents name `alpaca-sip-m4v2-acq-v1` in these
  roles:
  - the bound data snapshot of §B;
  - its storage namespaces and descriptor (P4.7, P4.8);
  - its Stage-B identities (§B, P4.8);
  - `new_dataset_id` of the §AH cross-version diagnostic;
  - the preassigned identifier of P4.8 and of the Appendix C decisions;
  - the problem definition's data-policy row.
- In each of these roles, that name is read as `alpaca-sip-m4v2-acq-v2`, with
  the namespaces of R5.
- In the §AH cross-version diagnostic, `old_dataset_id` remains the historical
  dataset of policy B. acq-v1 is never an old or new dataset there.
- Milestone 3 ("the single authorized acquisition", P4.0) refers to the single
  authorized acq-v2 acquisition.
- The P4.6 statement that a completion operation must define its relation to
  `alpaca-sip-m4v2-acq-v1` is satisfied by R1–R5: there is no completion, no
  merge and no relation other than audit.

**R7. Scope of the P4.6 and P4.0 safeguards.**

- *P4.6, "No automatic re-acquisition".*
  - The rule remains in force. The acquisition tool never re-requests anything
    automatically.
  - No FAILED interval of acq-v1 is ever re-requested into acq-v1.
  - The same rule applies to acq-v2 itself.
  - The time windows that acq-v2 requests are its own planned intervals under
    the owner authorization of R3.
- *P4.0, "No Stage A item may change after any response has been observed".*
  - Stage-A v2 and every identity bound to acq-v1 remain unchanged.
  - Stage-A v3 is a new Stage A for the new acquisition. It differs from v2
    only in identity and versioning values: the acquisition identifier, the
    namespaces, the control-record paths, the Stage-A version, the binding of
    this amendment, and refreshed documentation evidence (P4.8).
  - None of these values depends on any retrieval outcome.
  - No operational, validation, retry, rate, timeout, pagination, provenance,
    normalization or serialization rule changes.

**R8. Documentation evidence.**

- P4.8 requires documentation re-verification immediately before a
  milestone-2 freeze, so it applies to Stage-A v3.
- The relied-on semantics of P4.10 are unchanged by this amendment. Any
  semantic change found at re-verification requires review before the
  Stage-A v3 freeze.

## 3. Unchanged by this amendment

The following remain exactly as frozen at `39be98f`:

- **Hypotheses and research questions.** The research questions and the H1
  hypothesis (problem definition §1–§2). The confirmatory family of 12 SPY
  tests, with design C (G = 4) the sole confirmatory design (§15).
- **Events.** The CPI m/m (`CPI_MOM`), Core CPI m/m (`CORE_CPI_MOM`) and NFP
  event definitions and release families (problem definition §9). The event
  table and S (protocol §A, §T).
- **Calendar.** The frozen release calendar (calendar SHA-256 `9456d03e…`),
  the global cluster calendar 𝒦 and boundary algorithm (§C, §Y). The 250
  eligible NYSE-session clusters and the 5 excluded non-session clusters
  (P4.1). The NYSE session definition (§D).
- **Instruments.** SPY as the primary instrument and QQQ as the secondary
  instrument, with its own separate Holm family (problem definition §7–§8,
  protocol §AD).
- **Features.** The F0 and F1 feature definitions: F0 `(Q*, U*, M*(a))` and
  F1 `(Q*, U*, M*(a), S)` (problem definition §12; protocol §Q, §S).
- **Ages, outcomes and reference prices.** The decision ages
  a ∈ {1, 5, 15, 30} (problem definition §10). The return outcome
  `Y(a) = C(a+4)/C(a−1) − 1` and the target rules (§11; §P, §U, §V). The
  as-of reference-price rules and observation ages (§H, §I). The observation
  window [−35, +34] (§G).
- **Eligibility.** The minute-index, bar-existence, exception, coverage,
  common-support, Good Friday and eligibility rules (§E–§F, §J–§O, §R, §W,
  §X).
- **Folds and thresholds.** The original global fold algorithm and boundary
  assertion (§Y), the holdout and chronological grouping (§Z), the nested
  ridge configuration (§AA), and the minimum training and evaluation
  thresholds (§AB).
- **Multiple testing.** The Holm correction at FWER α = 0.05 (§AC) and the
  separate QQQ family (§AD).
- **Acquisition rules.** Every frozen acquisition rule of Appendix P4.1–P4.5,
  P4.7 and P4.9:
  - SIP, 1Min, raw;
  - the request windows and parameters;
  - concurrency 1;
  - at most 60 attempt starts per rolling 60 s, at least 1,000 ms apart;
  - the 30 s attempt deadline;
  - at most 2 additional retries per page and 3 pages per interval;
  - the 2 MiB response cap;
  - the global budget of 1,500 attempt reservations;
  - the retry, failure and abort rules;
  - pagination;
  - the response-evidence, provenance and raw-to-normalized chain rules;
  - normalization and writer settings.
- **Verification.** The strict all-500 snapshot verification of P4.6.
- **Inventory.** The outcome-free inventory requirements and the input
  allowlist (§AE, §B). The separately authorized §AE2 diagnostics. All stop
  conditions (§AG) and the audit trail (§AH).

No scientific eligibility rule is redefined or relaxed.

## 4. Operational note (non-normative)

These operator requirements apply to the execution host for acq-v2. They are
operator procedure and do not change the acquisition contract or
implementation:

- the host is on AC power for the whole run;
- if the host is a laptop, its lid stays physically open;
- there is no system sleep, no network switching, and no automatic restart
  or resume.

## 5. What this amendment does not authorize

This amendment authorizes none of the following. Each requires its own
explicit owner decision:

- the Stage-A v3 freeze commit and tag;
- the acq-v2 execution authorization record;
- the acq-v2 API execution;
- the acq-v2 Stage-B trusted binding;
- the inventory;
- any model fitting.
