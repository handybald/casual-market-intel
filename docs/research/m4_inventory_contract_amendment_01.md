# M4 Inventory Contract Amendment 01: Surprise Missingness, Parameter and Configuration Provenance

| Field | Value |
|---|---|
| Status | **APPROVED 2026-10-13. NOT AN EXECUTION AUTHORIZATION.** |
| Approval record | Machine-readable block at the end of this document: `approval_status: APPROVED`, `approved_by: handybald (project owner)`, `approval_date: 2026-10-13` |
| Amends | `m4-methodology-protocol-v1` → `f7731b0f4453a01ca67b5f243de4cd07ae69a94e`, §17 (feasibility inventory) only |
| Does not modify | The frozen methodology document, the frozen problem definition, any frozen M2/M3 artifact, or any scientific design element (features, ages, horizon, models, losses, hypotheses, multiplicity, windows) |
| Scope | §A–§C surprise missingness; §D disclosed interpretations; §E parameter provenance; §F configuration provenance; §G approval and authorization |
| Approval | Independent review completed (implementation accepted; amendment acceptable for approval). Approved by the project owner on 2026-10-13 and recorded in the approval record, committed with the frozen inventory (`m4-inventory-v1`). **Approval is positive only:** the absence of draft wording is never treated as approval. |

The frozen protocol and its tag are **not** edited or rewritten. This amendment stands alongside
them. Approval of this amendment is **not** an authorization to execute (§G): real-data execution
additionally requires a separate, committed execution authorization, which does not exist yet.

---

## A. Surprise missingness: representations and pandas semantics

### A.1 The two frozen statements

**Frozen §17.2 G** defines family eligibility as:

`family_ok = (event_status == "usable") ∧ (surprise_std_status == "ok") ∧ is_valid(surprise_std)`

and calls this "the frozen `filters.usable_std_surprise` rule, with the third conjunct evaluated on
the validity bitmap only." The historical rule, `src/research/filters.py::usable_std_surprise`
(M2/M3), is `usable_events(df) & (df["surprise_std_status"] == "ok") & df["surprise_std"].notna()`.

**Arrow validity and pandas `notna()` coincide on some representations, not all.** An earlier
revision of this amendment claimed that default `pd.read_parquet` always yields NumPy-backed `float64`. **That claim
is withdrawn.** When a file carries pandas metadata declaring the nullable `Float64` extension
dtype, default `pd.read_parquet` restores `Float64`, not NumPy `float64`.

### A.2 Value classes (`double` column)

Verified on synthetic files with pyarrow 21.0.0 and pandas 2.3.3.

| Stored representation | Arrow `is_valid` | Arrow `is_nan` | `notna()` after NumPy `float64` read | `notna()` after nullable `Float64` read |
|---|---|---|---|---|
| Arrow null | false | null | false | false |
| IEEE NaN stored **valid** | true | true | **false** | **true** |
| +∞ / −∞ | true | false | true | true |
| Ordinary finite value (incl. ±0.0) | true | false | true | true |

Which pandas dtype a read yields depends on the file's pandas metadata (`numpy_type` `float64`
versus `Float64`) or on an explicit `dtype_backend`. **The only class on which the representations
disagree is the valid IEEE NaN.** On it, `notna()` is false under NumPy `float64` and true under
nullable `Float64`, while Arrow validity is true.

**Consequence.** No single Arrow predicate reproduces pandas `notna()` across all representations:

- Arrow validity (`is_valid`) agrees with the nullable read and disagrees with the NumPy read on a
  valid NaN.
- The revision-2 predicate `is_valid AND NOT is_nan` agrees with the NumPy read and disagrees with
  the nullable read on a valid NaN.

Neither choice is representation-independent, so this amendment does not choose one silently (§C).

## B. Canonical producer precondition (M2)

**Producer behavior** (read from source code; no data values inspected).

- `src/research/surprise.py` builds `surprise_std` as `pd.array(std, dtype="Float64")` from a Python
  list. Each entry is either `None` or a Python float computed as `(raw − μ)/σ`, and only when σ is
  finite and above the dispersion tolerance.
- `scripts/build_event_response_dataset.py` writes the table with `DataFrame.to_parquet` and checks
  that the canonical content hash survives a write/read round trip.

**Synthetic investigation** (reproduced in `tests/test_m4_inventory.py`):

1. Constructing `pd.array([..., None, float("nan"), ...], dtype="Float64")` from a Python list masks
   **both** `None` and `NaN` as `<NA>`.
2. Writing such a `Float64` column with `to_parquet` stores every masked entry as an Arrow
   **null**. No valid NaN is written.
3. A NumPy `float64` column is written by pyarrow's pandas conversion with every NaN mapped to an
   Arrow **null**. No valid NaN is written.
4. A valid NaN arises only from operations the producer does not perform: `Float64` arithmetic that
   yields NaN without masking (for example `0/0` on a `Float64` array), or a non-pandas writer
   storing NaN explicitly.

**Schema-level observation.** The `surprise_std` entry in the canonical file's pandas metadata
declares `pandas_type: float64`, `numpy_type: float64`. This was obtained from the Parquet schema
metadata only. No row values, statistics or counts were read.

**Conclusion (proposed).** For canonical M2 outputs, the producer's normalization of NaN to null is
sufficient for eligibility equivalence, **provided the file contains no valid NaN**. On such a file:

- Arrow validity equals `notna()` under every pandas representation;
- frozen §17.2 G (`is_valid`) and the historical `usable_std_surprise` rule select the same
  population.

The precondition is not assumed. It is **checked** at inventory time (§C).

## C. Proposed fail-closed rule for an ambiguous valid NaN

**Proposed rule.** If any in-scope event row (family ∈ {CPI_MOM, CORE_CPI_MOM, NFP}) stores
`surprise_std` as an Arrow-**valid** IEEE NaN, the inventory returns **STOP-INTEGRITY** with code
`surprise_std_valid_nan`. It never decides that row's eligibility. Eligibility itself is evaluated
exactly as frozen §17.2 G states: `is_valid(surprise_std)`.

**Why this protects the frozen evaluation population.**

- A valid NaN is the only representation on which the frozen §17.2 G predicate and the historical
  M2/M3 rule can disagree, and on which pandas itself disagrees with itself (§A.2).
- Treating it as eligible follows §17.2 G literally, but adds an observation that the historical
  NumPy-backed M2/M3 path excluded.
- Treating it as ineligible follows the NumPy path, but departs from §17.2 G's literal text.
- Either choice would silently define a population that differs from one of the two frozen
  descriptions. Stopping makes the conflict visible and requires a separate data review. Under the
  producer precondition (§B), the canonical file contains no valid NaN, so the rule never changes
  the canonical population.

**What may be derived from the column.** Detecting a valid NaN uses Arrow's `is_valid` and `is_nan`
kernels on the projected `surprise_std` column. Only two booleans per row leave the reader
(`ProjectedParquetReader.validity_flags`). Values are never:

- converted to Python or NumPy objects;
- compared, aggregated or used for their sign or size;
- logged, serialized or written.

**Status.** Proposed as a contract decision requiring independent approval; **approved with this
amendment (2026-10-13)** and implemented in the frozen inventory code. It supersedes the earlier
proposal (`is_valid AND NOT is_nan`), which would have silently chosen the NumPy
semantics.

**Reason codes.** Null → the frozen `surprise_std_null`. A valid NaN → STOP `surprise_std_valid_nan`
(new).

## D. Additional disclosed interpretations

None of these changes a scientific rule. Each is an implementation reading of text that is silent
or underspecified.

1. **Missing SPY or QQQ symbol row.** The frozen text does not require each event to have a row for
   both symbols, and no completeness rule is invented. An event is reduced from whichever symbol
   rows exist; all present rows must agree on event-level fields. Bar status is computed per symbol
   from the bar files, independently of event rows. **Open for the reviewer:** whether a missing
   symbol row should be STOP-INTEGRITY.
2. **`release_date_et` validation scope.** `release_date_et` is read as an event-level field and must
   agree across symbol rows (STOP `inconsistent_event_fields` otherwise). It is **not**
   cross-checked against the NY date of `release_timestamp_utc`, because §17.2 does not require
   that. Cluster NY dates are always derived from the UTC instant.
3. **Duplicate `(event_id, symbol)` rows.** The canonical grain is `(event_id, symbol)` (the declared
   hash key in `metadata/research/event_response_v2.json`), and §17.2 C states no policy for
   duplicates. Proposed, fail-closed, never normalized:

   | Condition | Code | Outcome |
   |---|---|---|
   | Exact duplicate rows | `duplicate_event_symbol_row` | STOP-INTEGRITY |
   | Differing rows | `contradictory_event_symbol_rows` | STOP-INTEGRITY |
   | Symbol outside {SPY, QQQ} | `unexpected_event_symbol` | STOP-INTEGRITY |

4. **Infinite `surprise_std`.** ±∞ is Arrow-valid, and `notna()` is true for it under every pandas
   representation (§A.2), so ±∞ is eligible under both frozen descriptions. The `surprise_std_status`
   conjunct is evaluated separately and unchanged. Whether an infinite standardized surprise is
   scientifically meaningful is a data-review question, not an inventory question.
5. **Authorization and audit-hook limitations.**
   - The data-access guard is a Python audit hook. It is **defense in depth, not a sandbox**: native
     code, or code that removes the hook, can bypass it.
   - Execution grants are in-process capabilities that prevent accidental, stale or out-of-scope
     execution. They are **not a security boundary** against code running in the same process.
   - Code provenance covers only the supported static discovery model (`provenance.py`); dynamic
     imports and native extensions are not covered.
6. **Further readings.**
   - A null `release_timestamp_minute_aligned` is not "true": the event is UNPLACEABLE
     (`minute_aligned_flag_null`).
   - A true flag on a timestamp with seconds is an inconsistent event-level field (STOP).
   - The boundary table is computed for every evaluation step and both groups (§4.3(3)); an empty
     block has `block_start_utc == block_end_utc`.
   - A panel with no evaluation step writes empty fields for its undefined minima in
     `panel_summary.csv`.
   - Out-of-scope, after-research-end and unplaceable events are accounted for in the run log
     (counts only); the frozen output schema is not extended.
   - Output group order is the frozen order (CPI before NFP) regardless of YAML mapping order.

## E. Parameter provenance

The inventory configuration enforces two categories of constants **identically**: type-exact
equality, checked before any input row is read. **Their provenance differs, and this amendment does
not claim otherwise.**

**Fixed by the frozen design** (problem definition, or protocol sections labelled FROZEN):

| Constant | Source |
|---|---|
| Families CPI_MOM, CORE_CPI_MOM, NFP; groups CPI = {CPI_MOM, CORE_CPI_MOM}, NFP = {NFP} | Problem definition |
| SPY primary, QQQ secondary | Problem definition |
| Decision ages 1, 5, 15, 30 min; prediction horizon 5 min | Problem definition |
| Feature definitions Q/U/M(a), hence the 66-bar window b(−31)..b(34) | Protocol §2.1–§2.3 (FROZEN; the window is the derived consequence stated in §2.3) |
| Retrospective period 2023-01-01 .. 2026-09-30 (NY), research end 2026-09-30, hence `T_E` = 2023-01-01T05:00:00Z | Problem definition, restated in protocol §4.3 and §17 |
| Usability statuses `usable` / `ok` | Frozen M2 filter |

**PROPOSED in the protocol** (§5.1, §5.3; §17.2 "Threshold provenance (all PROPOSED)"):

| Constant | Protocol status | Status after this amendment |
|---|---|---|
| `N_min` = 24 training observations (`n_min_train`) | PROPOSED | **Finalized for the inventory** |
| 12 first-inner-fold training observations (`min_fold1_train`) | PROPOSED | **Finalized for the inventory** |
| 2 observations in each validation block (`min_val_block`) | PROPOSED | **Finalized for the inventory** |
| `n_eval ≥ 24` (`min_n_eval`) | PROPOSED | **Finalized for the inventory** |
| K = 4 inner folds (`n_folds`) | Structure FROZEN, details PROPOSED | **Finalized for the inventory** |
| §4.3 boundary construction (validation region = last ⌊n_G/2⌋ scheduled clusters; earlier blocks take the extra) | PROPOSED enforcement of the frozen rule | **Finalized for the inventory** (implemented in code, not configurable) |

"Finalized for the inventory" means only that, on approval:

- these values are the ones `config/m4_inventory_v1.yaml` and `inventory/frozen.py` enforce for the
  outcome-free inventory and for E*;
- they were not chosen with reference to any real-data outcome or eligibility count (none has been
  computed).

It does **not** retroactively make them part of the methodology freeze. The protocol's own
requirement stands: every PROPOSED parameter must also be finalized in the committed, tagged
calibration configuration before any calibration execution. If that configuration finalizes
different values, the inventory and E* must be re-run under a new amendment.

## F. Configuration provenance

**The issue.** Frozen §17.1 A names the configuration `config/m4_predictive_value_v1.yaml
(proposed path)` and requires it to be "committed at the protocol tag". No such file was committed
at `m4-methodology-protocol-v1`. The inventory is configured by **`config/m4_inventory_v1.yaml`**,
which holds only inventory parameters. The calibration configuration is a separate file, so
freezing it never changes the inventory configuration's hash.

**Proposed clarification.**

1. **When.** The inventory configuration is frozen **after** the methodology tag and **before** any
   real execution: it is committed, then approved together with this amendment. Frozen tags are
   not altered.
2. **Content.**
   - Every value is a §E constant, enforced by `inventory/frozen.py`.
   - The only operational parameter is the registry content hash of a **synthetic** fixture. The
     real profile requires the frozen registry identity.
   - The inventory is built from the code constants, after validating that the file reproduces
     them. Canonical orders, such as the group order, therefore never depend on YAML mapping order.
3. **Identity.**
   - The configuration identity is the SHA-256 of the exact file bytes.
   - It is recorded in every manifest and verified when E* is loaded.
   - At the execution boundary it is **recomputed from the file** and never taken from an object
     attribute. The rebuilt configuration must also equal the configuration object being executed.

## G. Approval and execution authorization

1. **Approval record (positive approval only).** This document carries exactly one machine-readable
   approval record (below). It counts as approved only if, in the **committed** blob:
   - `approval_status` is exactly `APPROVED`;
   - `approved_by` names an approver;
   - `approval_date` is an ISO date.

   Draft wording, or its absence, is never interpreted.
2. **Execution authorization** is a separate committed file. It binds:
   - the authorization scope;
   - the protocol and problem-definition tags and commits;
   - this amendment's path, git blob and `APPROVED` status;
   - the configuration path and SHA-256;
   - the behavior-code and test-file aggregates;
   - the dependency-scope declaration (the supported discovery model);
   - third-party versions;
   - the data root;
   - optionally, the input file-byte SHA-256 identities.
3. **Re-verified at the execution boundary.** The binding is recomputed immediately before execution,
   not only when the grant is issued. Any change after issuance makes the grant stale and the run is
   refused. This covers code, tests, configuration bytes, the configuration object, the
   authorization file bytes, the amendment, the frozen documents and dependencies. The frozen
   methodology and problem-definition **documents** at HEAD and in the working tree must equal their
   tagged blobs. An ancestor check alone is insufficient.
4. **E\* loading** requires a complete trusted historical execution identity supplied by the loading
   context, never the manifest's own claims. For a real E\* the loading context names the trust
   anchor (the full commit id holding the authorization record, optionally the record's blob id),
   independently of the manifest. The record is read from that commit's git objects and must pass
   the same semantic validation as a real execution authorization, evaluated at that commit. A
   committed record is never valid merely because it is committed. The validated record supplies:
   - the behavior-code and test-file aggregates;
   - the third-party versions;
   - the dependency-scope declaration;
   - the authorized configuration identity;
   - the input file identities;
   - optionally, the expected E\* ID.

   The manifest must match this identity exactly, with exact field names, types and canonical file
   order, and aggregates recomputed by the one provenance formula. The load-time environment is not
   required to match: a historical inventory may be loaded under different library versions.
   Execution provenance is a separate acceptance condition. A valid E\* fingerprint is necessary
   but never sufficient, and the fingerprint and E\* ID definitions are unchanged.
5. Approval of this amendment does **not** authorize execution.

<!-- m4-approval-record
approval_status: APPROVED
approved_by: handybald (project owner)
approval_date: 2026-10-13
-->
