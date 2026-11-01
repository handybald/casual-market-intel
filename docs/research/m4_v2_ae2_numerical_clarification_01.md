# M4-v2 §AE2 Numerical Clarification 01: Spearman, Quartile and Output Conventions

| Field | Value |
|---|---|
| Status | **APPROVED** by the project owner (handybald) on 2026-11-01 after independent verification. NOT AN EXECUTION AUTHORIZATION. |
| Kind | Append-only, prospective numerical clarification of methodology §AE2. It does not edit the frozen protocol or problem definition, and it does not assert that the frozen text already contained these choices. |
| Clarifies (by reference, without editing) | `docs/research/m4_v2_methodology_protocol.md`, §AE2 (tag `m4-v2-methodology-protocol`, commit `39be98fbf3653a6537b386ca95c4f0b8250f8682`) |
| Date | 2026-11-01 (America/New_York) |
| Trigger | M4-v2-AE2-IMPL stopped because the frozen §AE2 text does not determine the Spearman tie treatment, formula or undefined cases, or several output encodings. |
| Data state | **No real numerical surprise value, price, return, target, feature or model output has been inspected.** All examples below are synthetic. These conventions were fixed without reference to the distribution of any real S value. |

---

## 1. Bound context

| Item | Identity |
|---|---|
| Methodology protocol | `docs/research/m4_v2_methodology_protocol.md`, SHA-256 `e35bd6be7a1848346416ae13ee0173c46ca2366b0af6d0c1da9d7f2abb997617`, tag `m4-v2-methodology-protocol` → `39be98f` |
| Problem definition | `docs/research/m4_v2_research_problem_definition.md`, SHA-256 `46d80841a0635a42eb46c82be0640c93a9bfe20ed36de79128a48fa0f7b0c329`, tag `m4-v2-problem-definition` → `39be98f` |
| Acquisition recovery amendment 01 | `docs/research/m4_v2_acquisition_recovery_amendment_01.md`, SHA-256 `648e395a7647f9de94d83fed56a4591de62950de360a08d4439a3ae862ac299a`, commit `201baad` |
| Inherited M4-v1 inventory contract | v1 protocol §17.1–§17.2 (tag `m4-methodology-protocol-v1`); `docs/research/m4_inventory_contract_amendment_01.md` (APPROVED 2026-10-13) |
| D14 inventory implementation | tag `m4-v2-d14-inventory-impl-v1` → `52cbbb7ab89a7badc372866e986c2fcafc10c015` |
| D14 result binding | commit `631eeab64298031e649e562e14bc151d4e3a5709`, record `metadata/research/m4v2_inventory_d14_result_binding_v1.json`, SHA-256 `0ed2cb639060448a61d187733020835bf4877b92586f748fa0ac04af280d54ae` |
| D14 result | verdict GO-ELIGIBLE; manifest SHA-256 `8c41c4a7e3ce501887b21a58dc4024e181363f39d2490cacdff9b58f80a014e6` |
| E*-v2 | fingerprint `b2dbf70b3d256050be3a2ce84f4cdc1a0a45d61fed683999fb9c56323cf2a799`, ID `Estar-v2-b2dbf70b3d256050` |
| Event table bound by D14 | `data/processed/event_response/event_response_v2.parquet`, byte SHA-256 `5bbdb16dc7256763d80c7bef39ae82be83ce7619f4cdee0091410e80364f3e03` as recorded in the D14 manifest inputs (identical to run-01) |

## 2. Frozen text being clarified

§AE2, verbatim:

> **Timing and authorization.** Run only after an inventory result of GO-ELIGIBLE with E*-v2 frozen, before any model
> fitting, and only under a separate, explicit project-owner authorization. They are predefined here and are not part
> of the inventory.
>
> **Data permissions.**
> - Allowed:
>   - the frozen E*-v2 eligibility metadata: `bar_status_{A′,B,C}`, `observation_detail.csv`, the design-C
>     `panel_eligibility`;
>   - the numerical `surprise_std` values of in-scope events, read from the bound event table by an explicit column
>     projection.
> - Not allowed: Y, bar prices, features, predictions, losses or any model output.
>
> **Diagnostics**, per family f, symbol s and design D:
> 1. Eligibility counts by sign of S: S < 0, S = 0 and S > 0.
> 2. Eligibility counts by |S| quartile. Quartiles are formed by rank of |S| among all in-scope clusters of family f
>    that have a usable S. Ties are broken by `cluster_id`. Quartile sizes differ by at most 1, with earlier quartiles
>    taking the extra element.
> 3. The Spearman rank correlation between |S| and the eligibility indicator.
>
> **Output schema.**
>
> | File | Columns |
> |---|---|
> | `s_sign_eligibility.csv` | `event_family`, `symbol`, `design`, `sign`, `n_clusters`, `n_eligible` |
> | `s_abs_quartile_eligibility.csv` | `event_family`, `symbol`, `design`, `quartile`, `n_clusters`, `n_eligible` |
> | `s_spearman.csv` | `event_family`, `symbol`, `design`, `n`, `rho_e6` (Spearman ρ × 10⁶, rounded half to even to an integer) |
>
> Format: integers and identifiers only, with v1 serialization.
>
> **Constraints.**
> - These diagnostics are descriptive. They are not gates.
> - They must not modify eligibility, G, thresholds or any part of the methodology.

Inherited provisions relied on:

- **Usable S.** v1 §17.2 G defines the predicate `usable_std_surprise = (event_status == "usable") ∧ (surprise_std_status == "ok") ∧ is_valid(surprise_std)`, "the frozen `filters.usable_std_surprise` rule" (in v1 it is called `family_ok`). Amendment 01 §A–§D: validity is Arrow validity; an Arrow null is not usable; a valid IEEE NaN is STOP-INTEGRITY (`surprise_std_valid_nan`); ±∞ is valid and therefore usable when the other two conjuncts hold. §AE2 applies this unchanged predicate to its own authorized inputs (C3); it does not read the D14 file `family_status.csv`.
- **S** is the frozen M2 `surprise_std`, unchanged and not recomputed (§T).
- **Clusters.** 𝒦 and the CPI/Core CPI shared cluster (§C; v1 §4.1, §17.2 C and G). Good Friday clusters remain in 𝒦 (§X).
- **Common support.** `panel_ok_D(c, f, s) = family_ok(c, f) ∧ (bar_status_D(c, s) = valid)` (§W).
- **Serialization.** v1 §17.2 M: UTF-8, LF, comma, one header row, no quoting, base-10 integers without padding, an undefined value is the empty field (amendment 01 §D.6). Family order `CPI_MOM` < `CORE_CPI_MOM` < `NFP`; symbol order `SPY` < `QQQ`.
- **Event-table identity.** §B: "Byte SHA-256; content hash `a6f83a05…` at real-data time"; v1 §17.4 places the content-hash verification in the real-data runner.

## 3. Clarifications

Each statement carries one class:

- **[F]** an existing frozen requirement made explicit;
- **[M]** a standard mathematical definition;
- **[N]** a newly specified deterministic convention.

### C1. Population P(f)
1. **[F]** For family f, P(f) is the set of clusters c ∈ 𝒦 that carry an event of family f with a usable S: the unchanged inherited predicate `usable_std_surprise` holds for that event. This is the population §AE2 states for item 2. P(f) is built from authorized inputs only, by the procedure of C3.
2. **[N]** The same P(f) is the population of items 1 and 3. The frozen text states it only for item 2.
3. **[F]** P(f) is defined per family. It does not depend on the symbol or the design, and it never depends on eligibility. Clusters with eligibility 0 and with eligibility 1 both belong to it.
4. **[F]** Good Friday (non-session) clusters with a usable S belong to P(f), because they remain in 𝒦 (§X). Their eligibility is 0 in every design (P0).
5. **[F]** Each (cluster, family) pair appears at most once in P(f). A CPI/Core CPI cluster contributes one element to P(CPI_MOM) and one to P(CORE_CPI_MOM), never two to the same family.

### C2. Eligibility indicator
1. **[F]** For (c, f, s, D) with c ∈ P(f), the indicator is e = 1 if `panel_ok_D(c, f, s)` holds, and e = 0 otherwise.
2. **[F]** For design C this is the design-C `panel_eligibility.csv` value `panel_ok`. For A′ and B it is `bar_status_D(c, s) = valid`, read from `bar_status_A_prime.csv` and `bar_status_B.csv`; on P(f) this equals `panel_ok_D`, because the usable-S predicate holds there.
3. **[F]** The indicator is read from the bound E*-v2 files. It is never recomputed.

### C3. Authorized inputs, usable-S population selection and consistency checks

**Authorized inputs.** §AE2 permits exactly two input classes, and nothing else is read for its content:

- the E*-v2 eligibility metadata it names: `bar_status_A_prime.csv`, `bar_status_B.csv`, `bar_status_C.csv`, `observation_detail.csv` and the design-C `panel_eligibility.csv`;
- the numerical `surprise_std` values of in-scope events, read from the bound event table through an explicit column projection.

`family_status.csv` is **not** an §AE2 input. Neither are the other E*-v2 or D14 files outside the list above. Being part of the E*-v2 fingerprint does not authorize reading a file's contents. The bytes of all 18 D14 output files are hashed only as opaque identity verification (C10.1); that is not a semantic reading.

**Two distinct operations.**

- *Diagnostic usable-S population selection* (this clarification): it applies the unchanged inherited predicate to the authorized inputs, to form P(f).
- *D14 eligibility calculation*: it is frozen. It is never recomputed or modified, and its indicators are read only from the D14 outputs (C2).

P(f) is never inferred from the eligible panels or from their union.

**Procedure.**

1. **[F]** *Family-cluster domain.* For family f, the matched domain M(f) is the set of (`cluster_id`, `event_family` = f) pairs listed in the design-C `panel_eligibility.csv`. By the v1 schema (v1 §17.2 L) that file lists every cluster of 𝒦 with each family it carries and each symbol. M(f) therefore includes non-session (Good Friday) clusters, whose rows are all `panel_ok = false`.
2. **[N]** *Domain shape check.* Each pair in M(f) must have exactly one row for each frozen symbol (`SPY`, `QQQ`). Otherwise STOP-INTEGRITY.
3. **[N]** *Event-table projection.* Exactly these columns are requested: `event_id`, `event_family`, `release_timestamp_utc`, `symbol`, `event_status`, `surprise_std_status` and `surprise_std`. The first six are v1 §17.1 A allowlisted metadata; the numerical `surprise_std` values are permitted by §AE2. **[F]** A request for any other column is refused (v1 §17.1 B reader rule).
4. **[N]** *Event-to-family-cluster alignment, over the full domain M(f).* For each pair (c, f), the event-table rows with `event_family` = f and `release_timestamp_utc` equal to the UTC instant of `cluster_id` c must carry exactly one `event_id`.
   - No such event, or more than one distinct `event_id`, is STOP-INTEGRITY.
   - An `event_id` matched to more than one family-cluster is STOP-INTEGRITY.
5. **[F]** *Row integrity* (amendment 01 §D.3). For each matched event:
   - a symbol outside {`SPY`, `QQQ`} is STOP `unexpected_event_symbol`;
   - an exact duplicate (`event_id`, `symbol`) row is STOP `duplicate_event_symbol_row`;
   - differing duplicate rows are STOP `contradictory_event_symbol_rows`.
6. **[F]** *Event-level field agreement* (v1 §17.2 C; amendment 01 §C). Across an event's symbol rows, `event_family`, `release_timestamp_utc`, `event_status`, `surprise_std_status` and the Arrow validity of `surprise_std` must be identical. Otherwise STOP `inconsistent_event_fields`.
7. **[N]** *Replicated-value agreement.* Where `surprise_std` is valid, its binary64 values must be equal under IEEE-754 equality across the event's symbol rows. Otherwise STOP-INTEGRITY.
8. **[F]** *Arrow semantics.* An Arrow-valid IEEE NaN in any matched event is STOP `surprise_std_valid_nan`. An Arrow null is not usable and is not a STOP.
9. **[N]** *Scope of checks 2–8.* All of them apply to every pair of M(f), whether or not it is eligible or usable. Malformed data is never discarded silently because its panel is ineligible.
10. **[F]** *Population.* P(f) = { c : (c, f) ∈ M(f) and `usable_std_surprise` holds for the matched event }, using the unchanged predicate. Eligibility-0 and eligibility-1 clusters, and usable Good Friday clusters, all belong to it. Each family-cluster appears once.
11. **[F]** *Families stay separate.* CPI_MOM and CORE_CPI_MOM are distinct events with their own `surprise_std` values. They form separate family diagnostics. Their values are never pooled, compared or substituted for each other, and a shared release is never treated as two independent events within one family.
12. **[N]** *Consistency with the frozen indicator* (a check only). If `panel_ok = true` for any symbol of (c, f), then `usable_std_surprise` must hold for that event, because frozen `panel_ok` implies a usable S. Otherwise STOP-INTEGRITY. This check never adds members to P(f), removes them, or replaces any stored indicator.
13. **[F]** *Infinities.* ±∞ is usable when the complete predicate holds (amendment 01 §D.4). **[N]** For the absolute value, both infinities map to +∞. +∞ ranks above every finite |S|, and equal infinities tie. sign(−∞) = −1 and sign(+∞) = 1.
14. **[N]** *Exact comparison.* Values are compared as IEEE-754 binary64, with no tolerance. −0.0 and +0.0 are equal: both are in the sign-0 group and have |S| = 0.

### C4. Sign (item 1)
**[N]** `sign(S)` is −1 if S < 0, 0 if S = 0 (including −0.0), and 1 if S > 0.

### C5. Quartiles (item 2)
1. **[F]** Quartiles are formed by rank of |S| over P(f), with ties broken by `cluster_id`. **[N]** The ranking is ascending: Q1 contains the smallest |S| and Q4 the largest.
2. **[N]** The `cluster_id` tie-break is ascending lexicographic string order. ISO-8601 identifiers make this chronological.
3. **[F]** With n = |P(f)| = 4q + r (0 ≤ r < 4), quartile i has size q + 1 for i ≤ r and q otherwise. Consecutive elements of the ordering are assigned in order: Q1 first.
4. **[N]** If n < 4, the later quartiles are empty (for example, n = 2 gives sizes 1, 1, 0, 0).
5. **[F]** Quartiles are assigned per family. They are shared by both symbols and all three designs.
6. **[N]** The `cluster_id` tie-break is used for quartile assignment only. It never affects the Spearman ranks (C6).

### C6. Spearman ρ (item 3)
1. **[N]** For each (f, s, D), the n = |P(f)| pairs are (xᵢ, yᵢ) = (|Sᵢ|, eᵢ). No pair is excluded because of its eligibility value.
2. **[M]** Each variable is ranked in ascending order. Ranks are 1..n, and tied values receive the average of the positions they occupy (mid-ranks). This is done for both variables.
3. **[M]** ρ is the Pearson correlation of the two rank vectors: ρ = Sxy / √(Sxx · Syy), with
   - Sxy = n·Σ RxRy − ΣRx·ΣRy;
   - Sxx = n·ΣRx² − (ΣRx)²;
   - Syy = n·ΣRy² − (ΣRy)².
4. **[N]** The no-ties shortcut 1 − 6Σd²/(n(n² − 1)) is **not** used. With ties it differs from 3.
5. **[N]** Spearman ties are **never** broken by `cluster_id` or by any other key.
6. **[M]** The result does not depend on the order of the input rows.

### C7. Undefined ρ
1. **[M]** ρ is undefined when n < 2, or when Sxx = 0 or Syy = 0: either every |S| is equal, or every indicator is equal (all eligible or none eligible).
2. **[N]** The row is still written, with its `n`, and `rho_e6` is the empty field. This is compatible with the inherited v1 rule that an undefined value is the empty field (amendment 01 §D.6).
3. **[N]** An undefined ρ is never replaced by 0, perturbed, or made defined by any tie-breaking. It carries no scientific meaning, and it never changes GO-ELIGIBLE or E*-v2.

### C8. Exact rounding
1. **[F]** For a defined ρ, `rho_e6 = round_half_even(1_000_000 · ρ)`, a signed integer in [−1_000_000, 1_000_000].
2. **[N]** The computation is exact. Mid-ranks are multiplied by 2 so that every rank is an integer, which leaves ρ unchanged. Sxy, Sxx and Syy are then exact integers.
3. **[N]** Let N = 1_000_000 · Sxy and D = Sxx · Syy > 0, with t = |N| / √D.
   - Find the largest integer k with k² · D ≤ N² (integer square-root search).
   - Round up to k + 1 if (2k + 1)² · D < 4N². If (2k + 1)² · D = 4N² (an exact halfway case), round up only when k is odd. Otherwise keep k.
   - `rho_e6` = sign(N) · result.
4. **[N]** No binary floating-point value takes part in the final rounding decision.
5. **[F]** No p-value, interval or test is computed. The frozen protocol requires none, and the diagnostics are descriptive.

### C9. Output encoding, rows and order
1. **[F]** The three files, their names and their columns are exactly as frozen in §AE2. No other mandatory scientific output is introduced.
2. **[N]** `design` is `A_prime`, `B` or `C` (the identifiers of the D14 outputs). `sign` is the integer −1, 0 or 1, serialized `-1`, `0`, `1` with v1 integer serialization (no `+` sign). `quartile` is the integer 1, 2, 3 or 4.
3. **[N]** Every combination is written, including zero-count groups:
   - `s_sign_eligibility.csv`: 3 families × 2 symbols × 3 designs × 3 signs = 54 rows;
   - `s_abs_quartile_eligibility.csv`: 3 × 2 × 3 × 4 = 72 rows;
   - `s_spearman.csv`: 3 × 2 × 3 = 18 rows.

   `n_clusters` is the size of the group within P(f), and `n_eligible` the number of group members with e = 1.
4. **[N]** Rows are ordered by family, then symbol, then design (A_prime < B < C), then sign (−1 < 0 < 1) or quartile (1 < 2 < 3 < 4).
5. **[F]** Serialization follows v1 §17.2 M. Only integers, identifiers and empty fields appear.

### C10. Identity verification at the §AE2 stage
1. **[N]** *Admission.* Before any `surprise_std` value is read, the D14 result must verify:
   - the binding record at `631eeab` (`0ed2cb63…`);
   - the byte SHA-256 of all 18 D14 output files, against the binding (opaque hashing only, C3);
   - the manifest `8c41c4a7…`, and E*-v2 `b2dbf70b…` recomputed from its eight designated files;
   - the trusted snapshot fingerprint `sha256:5c590db7…` and the Stage-B record `c7046ce5…`, against the bound values.

   These admission steps are implementation details specified here, not original frozen requirements.
2. **[F]** §B binds the event table by its byte SHA-256. **[N]** At the §AE2 stage, the file's byte SHA-256 is checked against the value recorded in the D14 manifest inputs before the projection is read.
3. **[F]** *Content-hash timing.* §B binds the canonical content hash `a6f83a05…` "at real-data time". v1 §17.4 places that check in the later real-data runner: before any predictive computation, it verifies the frozen content hashes (event table `a6f83a05…`, market dataset) with the existing M2 routines.
   - §AE2 is a separately authorized, descriptive pre-fit diagnostic, not that predictive-computation boundary, so it does not perform the canonical content-hash check.
   - This clarification does not remove, relax or replace that check. It stays mandatory when its frozen boundary is reached.
   - An opaque file-byte SHA-256 is not equivalent to a canonical content hash; neither substitutes for the other.
   - The existing canonical algorithm (`src/research/dataset.py::canonical_content_sha256`) processes more columns than the §AE2 projection permits. That is consistent with its frozen place at the real-data boundary, where v1 §17.4 permits the runner to read the data.
4. **[F]** The historical C3 dataset is not an input to §AE2. It is not on the §AE2 list of allowed inputs.

### C11. Non-interference
**[F]** This clarification cannot change:
- D14 eligibility or E*-v2;
- G = 4 or G = 0;
- the decision ages, the event families or the folds;
- the §AB thresholds;
- the confirmatory hypotheses, the Holm correction or the model specifications.

The diagnostics remain descriptive. They are not gates, and they may not inform any change to a researcher choice. Any later change requires its own documented amendment.

## 4. Synthetic examples (hand-checkable)

Mid-ranks are shown as fractions. The values below were reproduced with exact rational arithmetic.

| Case | \|S\| | e | Ranks of \|S\| | Ranks of e | Sxy, Sxx, Syy | ρ | `rho_e6` |
|---|---|---|---|---|---|---|---|
| A. No ties (n = 2) | 1, 2 | 0, 1 | 1, 2 | 1, 2 | 1, 1, 1 | 1 | 1000000 |
| B. Ties in \|S\| (reference oracle) | 1, 1, 2, 2, 3, 5 | 0, 1, 1, 0, 1, 1 | 3/2, 3/2, 7/2, 7/2, 5, 6 | 3/2, 9/2, 9/2, 3/2, 9/2, 9/2 | 36, 99, 72 | 0.426401433… | **426401** |
| C. Ties in e only | 1, 2, 3, 4, 5 | 0, 0, 1, 0, 1 | 1, 2, 3, 4, 5 | 2, 2, 9/2, 2, 9/2 | 25, 50, 75/2 | 0.577350269… | 577350 |
| D. Both tied | 1, 1, 2, 2 | 0, 0, 1, 1 | 3/2, 3/2, 7/2, 7/2 | 3/2, 3/2, 7/2, 7/2 | 16, 16, 16 | 1 | 1000000 |
| E. All eligible | 1, 2, 3 | 1, 1, 1 | 1, 2, 3 | 2, 2, 2 | 0, 6, 0 | undefined | *(empty)* |
| F. None eligible | 1, 2, 3 | 0, 0, 0 | 1, 2, 3 | 2, 2, 2 | 0, 6, 0 | undefined | *(empty)* |
| G. n = 1 or n = 0 | 4 / — | 1 / — | — | — | — | undefined | *(empty)*; `n` = 1 or 0 |
| H. Negative | 1, 2, 3, 4 | 1, 1, 0, 0 | 1, 2, 3, 4 | 7/2, 7/2, 3/2, 3/2 | −16, 20, 16 | −0.894427191… | −894427 |
| H′. Constant \|S\| | 2, 2, 2 | 0, 1, 1 | 2, 2, 2 | 1, 5/2, 5/2 | 0, 0, 9/2 | undefined | *(empty)* |

**For case B, the alternatives are rejected by C6:**

| Reading | `rho_e6` |
|---|---|
| Shortcut formula on mid-ranks | 528571 |
| \|S\| ties broken by `cluster_id` | 414039 |
| Shortcut formula with tie-broken ranks | 500000 |

Case B gives 426401 under every one of its 720 input orderings.

**I. Half-even rounding**, applied to exact values of 10⁶·ρ:

| 10⁶·ρ | 0.5 | 1.5 | 2.5 | −0.5 | −1.5 | −2.5 | 500000.5 |
|---|---|---|---|---|---|---|---|
| `rho_e6` | 0 | 2 | 2 | 0 | −2 | −2 | 500000 |

The square-root form of C8.3 reaches the same decisions:

| Expression | Result |
|---|---|
| round_half_even(5/√4 = 2.5) | 2 |
| round_half_even(7/√4 = 3.5) | 4 |
| round_half_even(−5/√4) | −2 |
| round_half_even(−7/√4) | −4 |

**J. The quartile tie-break is independent of the Spearman ranks.** Take \|S\| = 1, 1, 1, 2 and e = 1, 0, 1, 1 (n = 4, quartile sizes 1, 1, 1, 1):

| `cluster_id` months of the four elements | Quartile labels | Mid-ranks of \|S\| | `rho_e6` |
|---|---|---|---|
| 2020-03, 2020-01, 2020-02, 2020-04 | 3, 1, 2, 4 | 2, 2, 2, 4 | 333333 (ρ = 4/√144 = 1/3) |
| 2020-01, 2020-03, 2020-02, 2020-04 | 1, 3, 2, 4 | 2, 2, 2, 4 | 333333 |

Reordering the identifiers changes the quartile labels but not the Spearman result.

**Quartile sizes by n** (C5.3–C5.4):

| n | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|---|
| Sizes | 0,0,0,0 | 1,0,0,0 | 1,1,0,0 | 1,1,1,0 | 1,1,1,1 | 2,1,1,1 | 2,2,1,1 | 2,2,2,1 | 2,2,2,2 | 3,2,2,2 |

## 5. Classification summary

| Ref | [F] frozen requirement made explicit | [M] standard mathematics | [N] newly specified convention |
|---|---|---|---|
| C1 | C1.1 (item-2 population), C1.3, C1.4 (§X), C1.5 | — | C1.2 (the same population for items 1 and 3) |
| C2 | C2.1–C2.3 (§W; indicators read from the frozen D14 outputs) | — | — |
| C3 | the authorized-input list; C3.1; C3.3 (reader refusal); C3.5; C3.6; C3.8; C3.10; C3.11; C3.13 (±∞ usability) | — | C3.2; C3.3 (exact projection); C3.4; C3.7; C3.9; C3.12; C3.13 (absolute value and ordering of ±∞); C3.14 |
| C4 | — | — | C4 (integer sign encoding) |
| C5 | C5.1 (rank of \|S\|, `cluster_id` tie-break), C5.3, C5.5 | — | C5.1 (ascending direction), C5.2, C5.4, C5.6 |
| C6 | — | C6.2, C6.3, C6.6 | C6.1 (population choice), C6.4, C6.5 |
| C7 | — | C7.1 (when ρ is undefined) | C7.2 (empty-field representation), C7.3 |
| C8 | C8.1 (`rho_e6` half-even), C8.5 | — | C8.2–C8.4 (exact integer method) |
| C9 | C9.1, C9.5 | — | C9.2, C9.3 (complete grids), C9.4 (row order) |
| C10 | C10.2 (byte binding), C10.3, C10.4 | — | C10.1 (admission details), C10.2 (timing of the byte check) |
| C11 | C11 | — | — |

No prospective choice is presented as already frozen.

## 6. Contradiction review

No contradiction with the frozen text was found.

- **Empty `rho_e6` field.** It is compatible with "integers and identifiers only, with v1 serialization", because v1 represents an undefined value by the empty field (amendment 01 §D.6).
- **Input list (C3).** Every numerical and membership input comes from the frozen §AE2 list: the design-C `panel_eligibility`, `bar_status_{A′,B,C}` and the projected event table. `family_status.csv` is not read for its content. P(f) is formed by the unchanged inherited predicate, not from D14's stored family flags or from panel eligibility.
- **Content hash (C10.3).** The canonical content-hash check stays at its frozen boundary, before predictive computation in the real-data runner (§B; v1 §17.4). §AE2 performs the byte-identity check only. Neither replaces the other, and no mandatory check is omitted.

## 7. Approval record

Positive approval only. Absent or draft wording is never treated as approval.

<!-- m4v2-ae2-clarification-01-approval-record
approval_status: APPROVED
approved_by: handybald (project owner)
approval_date: 2026-11-01
reviewed_draft_sha256: b9c08f3d7facec4f697509e8d42fe65fb070edeb2418b333ab7837cb04fed41d
-->
