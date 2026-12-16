# Plan — CMI-001

## Instructions for the developer (manager)

<!-- RUN-0090 · planning · manager · 2026-12-12T22:32:09+00:00 -->

## Scope
- An independent, **non-Claude** reviewer (codex, `--provider developer=codex`) reviews claims RE-X1–RE-X16 exactly as RED §8 lists them (`research/review-artifacts/m4-v2-s3-gate-b-re-obligation-disposition-v1.md` L235–254). The review covers the exact final texts:
  - RA2 `…-re-a2-exact-generation-v1.md` (sha256 `2b85baa4…7b20`, 461 lines)
  - CPRE `…-cp-re-prime-protocol-v1.md` (`1abab586…41a8`, 311 lines)
  - RED (`507d6643…4d4d`, 272 lines)
  - S7 `…-o3-certification-strategy-v7.md` (`297c531b…2884`, 67 lines) with its v1–v6 chain
- Claim-to-location map (from RED §8):
  - X1 RA2 Thm 3.1 / Rem 3.2
  - X2 RA2 Lem 5.1
  - X3 RA2 Thm 5.2 / AF-1
  - X4 RA2 Thm 5.3
  - X5 RA2 Thm 5.4 / Cor 5.5
  - X6 RA2 Rem 5.6
  - X7 RA2 Thm 6.1
  - X8 RA2 Prop 6.2
  - X9 RA2 Props 7.1–7.3
  - X10 CPRE §3
  - X11 CPRE §§4–6
  - X12 CPRE §8
  - X13 CPRE §9
  - X14 CPRE §12
  - X15 RED §5 (IF-1–IF-8)
  - X16 RED §6 (G-SEQ table, input-uniform certificate spec)
- For each claim, the reviewer:
  - reconstructs the hypotheses
  - checks the proof steps
  - looks for counterexamples
  - checks that the claim's scope matches its use in RED, S7 and closure plan v18 §V
- The reviewer reports the results in the structured result only.

## Out of Scope
- Writing any file in the repository or in `research/`. A curator persists the findings file and the manifest entry in a separate supervised session (gap G-2).
- Editing any input, frozen protocol, owner record or manifest byte.
- Numerical computation, simulation, parameter selection, seed enumeration, NV-1, and C1/C2/C3 items.
- Reading M3 results, E* data or `data/`.
- Selecting U-K1–U-K5, resolving G-SEQ, deciding P4-U-3 or A14. These are owner decisions under CMI-013/014/016.
- BL-RE-1 itself (CMI-004). RE-X9 may only confirm the *reduction* to BL-RE-1.
- Any author disposition of the findings.

## Requirements
1. **Pre-run setup fix.** Install `review-artifacts/m4-v2-s3-gate-b-symbolic-joint-feasibility-v2.md` (JF2, manifest `b9c4e3bd…461f`) into the worktree via `git.worktree_files`. RA2 L24–26 and CPRE L25 cite it by hash, and it is currently absent. Also install `m4-v2-s3-gate-b-parameter-domain-spec-v4.md` with its v1–v3 chain (manifest `0eb4203b…7243`). It is a WP-RE-A2 input, and RA2 L422 and RED L101 refer to the parameter-domain table. If these cannot be installed, the reviewer marks every claim that depends on them CONDITIONAL and names the missing source.
2. **Reviewer identity.** The reviewer model family is not Claude. The result records the provider and model ID.
3. **Hash checks first.** Before reviewing, recompute the SHA-256 of every input and compare it with `research/MIGRATION_MANIFEST.md` (2026-11-26 entry, L980ff). Report any mismatch, and do not review a file that mismatches.
4. **One verdict per claim.** Each RE-X1…RE-X16 gets exactly one verdict from {VERIFIED, VERIFIED WITH CORRECTIONS, CONDITIONAL, REJECTED, OUT OF SCOPE}. Each verdict comes with:
   - file and line anchors
   - the hypotheses as reconstructed
   - a counterexample or a gap description (for REJECTED or CONDITIONAL)
   - the exact correction wording (for VERIFIED WITH CORRECTIONS)
   - the undischarged hypothesis by name (for CONDITIONAL; for example A-3 at C2 values, or BL-RE-1)
5. **Final text only.** Verdicts bind only the exact hashed text. Anything that would require a text change cannot be VERIFIED.
6. **Read-only, no computation.** The worktree diff is empty after the run. Symbolic arithmetic checks of stated bounds (for example ≤140/≤210 in X10) are allowed by hand or reasoning. No code that executes scientific pipelines.

## Acceptance Criteria
**This run (reviewer):**
- [ ] The structured result contains exactly 16 verdict entries, RE-X1…RE-X16. Each has a verdict from the allowed set and at least one `file:line` anchor into RA2, CPRE or RED.
- [ ] The result lists the computed SHA-256 for each input and states that it matches the manifest. Any mismatch is reported.
- [ ] The result records a non-Claude reviewer provider and model.
- [ ] Every CONDITIONAL verdict names its hypothesis. Every REJECTED verdict gives a counterexample or a gap anchored to a line.
- [ ] `git status` in the worktree is clean, and no file under `research/` or `docs/research/` has changed (re-hash matches).
- [ ] No numerical execution, parameter selection or restricted-data access is recorded in the run log.

**Follow-up (curator, separate supervised session; not this run):**
- [ ] A new immutable findings file `R/review-artifacts/m4-v2-s3-gate-b-wp-re-a2-review-findings-v1.md` exists (or the owner-designated name). It is created no-overwrite, set to `0444`, and holds the verdicts verbatim from this run.
- [ ] An appended manifest entry gives the findings file's SHA-256, bytes, lines and status, and records the prior manifest SHA-256 as an exact byte prefix.

**Always:**
- [ ] Neither the task reaching `done` nor any approval promotes a claim beyond its recorded verdict or implies Gate B exit.

## Dependencies and roles
- No upstream task dependency (OPEN_ISSUES REV-REX: "Ready once assigned").
- Unblocks CMI-002 (OD-IR ledger rows for RE-X*) and CMI-018 (GATEB-EXIT).
- Roles: Independent Reviewer (codex) for this run. Knowledge Curator for persistence. The author (Claude) only for a later disposition.

## Implementation plan (architect)

<!-- RUN-0090 · architecture · architect · 2026-12-12T22:36:07+00:00 -->

# Implementation Plan — CMI-001: OD-04 Cross-Model Review of WP-RE-A2 Claims RE-X1–RE-X16

## 1. Architectural Overview & Execution Model

CMI-001 is a **strictly read-only, cross-model mathematical and protocol verification task** under OD-04 (`m4-v2-s3-gate-b1-owner-decisions-p5-v1.md`) and `docs/project/SCIENTIFIC_GOVERNANCE.md` §4. Because Project OS executes runs in isolated git worktrees where git-ignored `research/` copies are not written back to canonical `R/` (integration gap G-2, `docs/project/PROJECT_OS_OPERATIONS.md` §6), execution is architected as a **two-stage handoff**:

1. **Stage A (Project OS Read-Only Review Run — this task's execution stage):** An independent **non-Claude** reviewer (`--provider developer=codex`; author family of WP-RE-A2 is Claude) audits the exact final texts of `RA2 v1`, `CPRE v1`, `RED v1`, and `S7 v7` in the worktree, verifies SHA-256 input identities, reconstructs hypotheses, tests counterexamples, checks cross-document scope consistency, and emits all 16 per-claim verdicts (`RE-X1`–`RE-X16`) plus the input-identity register solely inside the structured JSON result. Zero repository or worktree files are created or modified.
2. **Stage B (Supervised Curator Persistence — outside this Project OS run):** A Knowledge Curator in a supervised session directly in canonical `R/` persists the reviewer's verbatim findings as a new no-overwrite, mode-`0444` file `R/review-artifacts/m4-v2-s3-gate-b-wp-re-a2-review-findings-v1.md` (or owner-designated filename), rechecks all source hashes unchanged, and appends a provenance entry to `R/MIGRATION_MANIFEST.md` preserving the prior manifest bytes as an exact prefix.

---

## 2. Worktree Input Architecture & Corrections to Setup Notes

Direct inspection of the `RUN-0090` worktree confirms **42 review/source inputs are present**:
- **3 frozen repository protocols** (`docs/research/`): `P1` (`m4_methodology_protocol_v1.md`), `P2` (`m4_v2_methodology_protocol.md`), `CLAR-01` (`m4_v2_s3_clar01_amendment_DRAFT.md`).
- **39 read-only `research/` files**: `MIGRATION_MANIFEST.md`, `PROJECT_ROADMAP.md` (r23), and **37** files under `research/review-artifacts/`:
  - **4 primary review targets:**
    - `RA2`: `m4-v2-s3-gate-b-re-a2-exact-generation-v1.md` (`2b85baa437cb77ce3cb96a9ec341c8b71e902f411de03c669bd1b12785907b20`, 461 lines)
    - `CPRE`: `m4-v2-s3-gate-b-cp-re-prime-protocol-v1.md` (`1abab5868254776611db53b4e0673c3a6fea5a7af011d388ce181e75881c41a8`, 311 lines)
    - `RED`: `m4-v2-s3-gate-b-re-obligation-disposition-v1.md` (`507d664349d33ecccbbc8838440c4f2e21d557030148c4bc078f0a4d19e28d4d`, 272 lines)
    - `S7`: `m4-v2-s3-gate-b-o3-certification-strategy-v7.md` (`297c531bb5d05c25514ced1eada02146a89c7930f61b971deda322c475962884`, 67 lines)
  - **5 owner decision records:** `p1-v6`, `p2-v4`, `p3-v8`, `p4-v1`, `p5-v1`.
  - **7 independent review findings:** `round2-findings-v1` (`R2`), `dr4`, `dr5`, `dr6`, `dr7`, `dr9`, `dr10`.
  - **2 specification & 2 proof files:** `dgp-spec-01-v6/v7`, `math-01-proof-development-v6/v7`.
  - **6 O3 strategy predecessors:** `o3-certification-strategy-v1` through `v6`.
  - **7 analytical cost files:** `analytical-cost-feasibility-v1` through `v7`.
  - **4 supporting artifacts:** `d1d2-mask-existence-addendum-v1` (`MX`), `gate-b1-verification-copy-v3` (`B1v3`), `consolidated-closure-plan-v17`, `consolidated-closure-plan-v18`.

### Correction regarding absent files (compared with `plan.md` Requirement 1)
- **`JF2` (`m4-v2-s3-gate-b-symbolic-joint-feasibility-v2.md`, `b9c4e3bd…461f`) and `parameter-domain-spec-v4` (`0eb4203b…7243`) are absent from the worktree, but are NOT directly cited by `RA2`, `CPRE`, `RED`, or `S7`.** Contrary to `plan.md` Requirement 1, `RA2 L24–26` cite frozen `P1`, `P2`, `CLAR-01` and `CPRE L25` cites `P1`, `CLAR-01`. `JF2` and `domain spec v4` appear only in the author's provenance list (`research/MIGRATION_MANIFEST.md L994–995`) and indirectly via `MATH-01 v7 §N1/§N3`, `DGP-SPEC-01 v7`, and the out-of-scope blocking lemma `BL-RE-1` (`RA2 L422`, `RED L101`, tasked separately as CMI-004).
- **`DR8` (`m4-v2-s3-gate-b-wp-b-dr8-review-findings-v1.md`, `58253310…e19e`) is absent from the worktree** and is mentioned once as historical context at `S7 L24` (B-3 completion, which is already independently recorded by installed `DR10`).
- **Action:** Absence of `JF2`, `parameter-domain-spec-v4`, and `DR8` does **not** block CMI-001. Optional hygiene: install them via `git.worktree_files` if desired; otherwise, the reviewer logs them as absent in the input register and marks any claim `CONDITIONAL` only if a direct proof step genuinely requires an absent file.

---

## 3. Step-by-Step Execution Plan for the Independent Reviewer (Stage A)

### Step 0 — Governance & Provider Gate (Pre-flight)
1. Confirm the active provider and model ID belong to a **non-Claude** model family (explicitly pin `--provider developer=codex` because `.projectos/config.yaml` has `agents: {}`, `task.md` has `providers: {}`, and workspace routing includes `claude` fallbacks — gap G-3). Record the exact provider and model ID in the structured output.
2. Enforce strict boundaries throughout the run:
   - **Read-only:** zero writes, edits, creates, deletes, or `chmod` calls on any file in the worktree.
   - **No restricted-material access:** never open M3 result files (`docs/research/*_results.md`, `m3_integrated_research_report.md`, `information_decay_v1_amendment_03_results.md`), `E*` scientific data, `data/`, or `.env`.
   - **No scientific execution:** never run Python/shell numerical calculations, simulations, parameter selection, quadrature, seed enumeration, or key allocation. Algebraic/symbolic arithmetic checks are done by reasoning only.
   - **No scope creep:** do not attempt to prove `BL-RE-1` (CMI-004), select `U-K1`–`U-K5` (CMI-016), resolve `G-SEQ` (CMI-013), decide `A14` (CMI-014), or declare Gate B closed.

### Step 1 — Input Identity & Hash Verification
1. Recompute SHA-256, byte size, and line count of all 39 `research/` files and 3 `docs/research/` frozen files (read-only shell `shasum -a 256`, `wc -c`, `wc -l`, strictly no mutation and no restricted-file access).
2. Compare every computed SHA-256 against `research/MIGRATION_MANIFEST.md` (specifically the 2026-11-26 WP-RE-A2 entry L980–1016 and earlier entries for predecessors) and `docs/project/SCIENTIFIC_GOVERNANCE.md §1` for `P1`, `P2`, `CLAR-01`.
3. Halt and do not review any file whose hash mismatches. Record the complete source-identity register (following the `DR10` Appendix A convention).
4. *Fallback if shell is unavailable to the reviewer:* explicitly state that on-disk hash recomputation was unavailable in the sandboxed reviewer session, bind all verdicts explicitly to the manifest-registered hashes, and require the operator/curator to confirm byte-identity before persistence.

### Step 2 — Claim-by-Claim Verification of `RE-X1`–`RE-X16` (Exact Final Texts)

Review each claim in order against `RED §8` (`m4-v2-s3-gate-b-re-obligation-disposition-v1.md L235–254`). For every claim: (a) cite exact `file:line` anchors, (b) reconstruct all hypotheses and check for unstated assumptions, (c) verify proof steps line-by-line against primary frozen/owner/verified sources (never taking author summaries as proof), (d) construct adversarial counterexample/boundary probes, (e) verify scope alignment with `RED`, `S7`, and `CP18 §V`, and (f) assign **exactly one** verdict from `{VERIFIED, VERIFIED WITH CORRECTIONS, CONDITIONAL, REJECTED, OUT OF SCOPE}` (with exact correction text if `VERIFIED WITH CORRECTIONS`, named undischarged hypothesis if `CONDITIONAL`, or anchored counterexample/gap if `REJECTED`). Reused cross-model verdicts (`DR4-04`, `DR5`, `DR6 FR-5`, `DR7 GR-2c`, `R2-W`) are not re-proved except where extended (`RED L256`).

| Claim | Exact Anchors | Primary Dependencies | Mandatory Verification & Counterexample Probes |
|---|---|---|---|
| **RE-X1** | `RA2` Thm 3.1 (L159–173), Rem 3.2 (L175–183); `RED` §1 (L30) | `OP4` R-1c; `OP1` DS-1; `C:159`; `DS6` §B5–§B7; `S3` §III.5 Thm J(b″)(d″-1); `DR6` §7; `RA2` (H1),(H4),(H5) | Verify product factorization over clusters given `𝔡_ret` (confirm `𝓢₀` is mask/calendar-determined with no hidden cross-cluster pattern coupling); confirm D1 status of `𝓢₀` lies in `P5 ∪ P6 ∪ P7` (disjoint from valid) under DS-1; verify partner post-release bit cancellation under (H4); check non-circularity between Thm 3.1 L172 (citing Thm 6.1 for positivity) and Thm 6.1 L352 (citing Thm 3.1 for the product display). |
| **RE-X2** | `RA2` Lem 5.1 (L248–259); `RA2` §4.2 (L217–228) | `RA2` (H2), F recursion, B0/Bk definitions | Reconstruct backward induction `k = -1, …, -35`; verify `α_{k+1}(j') > 0 ⇒ ℓ_{k+1}(j') > 0` and `D_k(j') > 0`; test structural-zero edge cases (`T_{ij}=0`, `γ_u(O)=0`, `f(k)=1 ⇒ ℓ_k(O)=0`, zero-mass branches) to ensure no `0/0` division or positive probability on zero-mass states. |
| **RE-X3** | `RA2` Thm 5.2 (L261–276), AF-1 (L238–240), §4.2 (L221) | `RA2` Lem 5.1, (H2) (`πT = π`), `OP2` A-2 | Verify telescoping product L266–271 and index alignment (`k = -35, …, -2`); verify zero-mass path equality (`α_k(a(k))=0 ⇒ q_f(a)=0` via nonnegativity of prefix summands); verify `c ∈ 𝒞₂` (`ℓ ≡ 1`) yields `α_k = π`, `W = 1`, and exact time-reversal kernel `π_i T_{ij'}/π_{j'}` (check irreducibility ⇒ `π_i > 0` for all states under A-2, and check exact `πT = π` requirement). |
| **RE-X4** | `RA2` Thm 5.3 (L278–299) | `RA2` Thm 5.2, Rem 3.2(iii), (H2),(H4),(H5); `DR4-04`, `DR6` FR-5, `DR9` | Verify marginalization over `a` (L291–293) for both `c ∈ 𝒞₁` and `c ∈ 𝒞₂`, conditional independence of symbols given `a`, post-release independence, acceptance identity `a_c = Z_f` / `Z^J_c`, and proper positivity hypotheses (`W_f > 0`, `Z_f > 0`, `Z^J_c > 0`). |
| **RE-X5** | `RA2` Thm 5.4 (L301–311), Cor 5.5 (L313) | `RA2` (H-RNG); `C4` CO-1″; `C6` §VI.2 (H-3); `C7` §VII.1–2; `DR10` JR-1/JR-3; `S2` O3-4/O3-6′(c)(2) | Verify zero-based `J` vs one-based `T = J + 1` boundary cases (`J = 0`, `J = N^RE - 1`, `J ≥ N^RE`, `N^RE = 1`, `a = 1`); verify non-anticipation (`F` and `N^RE` fixed in `H_c^0`), constant hazard `H-3`, joint factorization `P(J = j, X ∈ B)` giving `X ⟂ J`, and cross-cluster product `Π_c [1 - (1 - a_c)^{N^RE}]` under disjoint cluster randomness `(S-iv)`. |
| **RE-X6** | `RA2` Rem 5.6 (L315–319); `RA2` §3 E-g (L194) | `OP5` OD-07; `OP4` R-1b, R-1e; `P1` §7; `S2` O3-6′(d) | Verify Bayes-tilting display `P_exec(𝔡_ret) ∝ P_L1(𝔡_ret) · Π_c[1 - (1 - a_c(𝔡_ret))^{N^RE}]` (check non-degeneracy of denominator via Thm 6.1); verify design-conditional estimands (`P1 §7`, `ΔL^RE(𝔡^{1a})`) remain unaffected and no completed-only inference is licensed. |
| **RE-X7** | `RA2` Thm 6.1 (L323–358); `RED` §2 (L66–80) | `RA2` (H1)–(H5); `OP2` A-2, A-3 (`P2-U-10`); `OP5` OD-01; `OP1` P1.3; `P2:207–228`; `C:38, 382–399`; `R2-W`; `M6` §H7/§J2.4; `DR5` | Check `m_{s'} = min(γ_{s'}(S), 1 - γ_{s'}(N)) > 0` bounds `ℓ_k(i)` on `{N, S}` for both `f(k) ∈ {0, 1}`; verify `(a)` `W_f ≥ P(Z_c) m_{s'}^{35}`, `(b)` `q_f(Z_c) ≥ P(Z_c) m_{s'}^{35}` using `W_f ≤ 1`, and `(c)` `z^J_min`; re-check all-ones witness `1 ∈ 𝒢_u` for `G ∈ {0, 4}` under `OD-01` and `P1.3` (`R2-W` scope); check Remark (ii) ("without (H3), (a) holds a.s. under exact DS-1") and verify explicit conditionality on `A-3` holding at C2 values (`P2-U-10`). |
| **RE-X8** | `RA2` Prop 6.2 (L360–369) | `RA2` (H2),(H4),(H5), L132 (`G_u`, `Q_u`); `OP5` OD-06 | Verify exact separation of `p_u^8 = Q_u(0)` in both `Z_f` and `Z^J_c`; check notation consistency of `Q_u(0)` and confirm L369 scope guard against conditional `K_end` sampling. |
| **RE-X9** | `RA2` Props 7.1–7.3 & BL-RE-1 (L371–428); `RED` §3 (L82–106) | `P1:955–975, 1098`, `P1` §12.0(A), §12.7(C) (L1255–1365), §21.1; `OP4` R-1a/b/d; `OP5` OD-03; `DS6` §3.4; `B1v3` §E.4–5; `MX` §A.6; `S3` §III.5; `M6` §C.7, §D.2, §H5, §J4; `DR5/DR6` | **Scope: verify E.4, E.5, C5, and the reduction to BL-RE-1 only (do NOT prove BL-RE-1).** Verify Prop 7.1 stream-separation hypothesis (`IF-3`); verify Prop 7.2 that `Γ` uses no pattern bits and check zero-probability `m` edge wording; **critically probe Prop 7.3(iv) (L410–417):** verify against `P1 §12.7(C)` Step 1 and `M6 §D.2` whether conditioning on `(𝔡^{1a}, v, ζ^RE)` vs `(𝔡^{1a}, M_RE)` keeps the conditional law of the remaining `ω`-coordinates and the per-design constants `K_j` strictly independent of continuous `v` (so `max K_j < ∞` over finite `(𝔡^{1a}, m)` is rigorous); verify `O4` and `O7/N4` are genuinely off BL-RE-1's path. |
| **RE-X10** | `CPRE` §3 (L47–77); `S7` §VII.2 (L37) | `RA2` §4; `DR5-06`; `S3` §III.8; `S4` §IV.3; `S5` §V.3 conv (q); `S2` CP-common(a) | Verify arithmetic: `RE-B0 ≤ 2`, `RE-Bk ≤ 34 × 2 = 68`, `RE-E ≤ 35` (one-new) / `70` (both-new), `RE-P ≤ 35` / `70` ⇒ `≤ 140` (one-new), `≤ 210` (both-new); check `A(k) = O` edge case (`γ_u(O) = 0`); check `H_i`-measurability, trivial satisfaction of `conv (q)` (no auxiliary randomness), and separation of threshold comparisons from machine ops (`DR5-06`). |
| **RE-X11** | `CPRE` §§4–6 (L78–125) | `DR7` GR-2c; `S2` O3-5′(i)–(vii), CP-common(b),(c); `S3` CP-common′(c′),(g), RA-1; `S4` §IV.1; `S5` §V.3; `OB-23`; `RA2` Lem 5.1 | Verify Route Q exact-rational bit-length linear growth claim (L110) over 35 steps and `P(undecided) ≤ 2^{-b}`, `E[bits] ≤ 2`; verify Route I ratio-enclosure transience (`0 ∈ [D_k^-, D_k^+]`) via Lemma 5.1 as `w_k → 0`; check structural-zero `[0,0]` requirement (L93); check schedule bounds `ū_k` against `O3-5′(ii-b)` / `CP-common′(g)`; confirm unbounded Route I expected cost is explicitly `UNPROVED` and bounded refinement ends in `≤ K` levels with unresolved prob `≤ ū_κ` (`RA-1`). |
| **RE-X12** | `CPRE` §8 (L133–159); `S7` §VII.2 (L28–35, L41) | `OP5` OD-07; `OP4` R-1a, R-1e; `S2` §II.4 items 3,7,9,10; `S3` CP-common′(d′); `S4` EXP-1(h); `OB-25′`; `P1` §12.0(D), §15.2; `OP1` collision policy | Verify verbatim fidelity of `OD-07` quote (L135) against `OP5`; check exhaustiveness and disjointness of `F1`–`F6` (including Route I zero-containing denominator at limit `K` under F2, and F3 vs F4 resource aborts); confirm zero ND-1/ND-2 leakage, no redraw/absorption, and exact preservation of world-stage rules. |
| **RE-X13** | `CPRE` §9 (L160–185) | `S4` EXP-1′(a)–(d),(l); `S3` EXP-1(f); `C4` §IV.4; `C7` §VII.1; `RA2` Thm 5.4 | Verify union bound L164–167 and conditioning-history consistency between `H_RE^0` (L164) and `H_c^0` (L172–179) across clusters; **probe L177 symbol `𝒦_c`** against `S4 EXP-1′(c)` (verify definition and measurability alignment with `H_c^0`); check direction of coupling inequality when early aborts truncate attempts; verify reach weighting `1_{R_c}` and `1_{R_RE}` (`EXP-1′(l)`). |
| **RE-X14** | `CPRE` §12 (L239–286) | `RA2` Thms 5.3, 5.4, 6.1, Prop 6.2; `C4` CO-1″; `C6` §VI.2; `C7` §VII.1–3; `S4` EXP-1′(l); `OB-23`; `P1:957, 2171` | Verify §12.1–12.6 formulas and **explicitly test three high-value potential defects:** (1) `CPRE L250` `"under (H2)"` — check against `C4 CO-1″` vs `RA2 (H1)`/`(H2)` for label ambiguity/typo; (2) `CPRE L252` `n_RE := |𝒞_RE| ≤ 20` — check whether this relies on `PROPOSED` P1 registry values (`q = 0.10`, 50 eval slots, `RA2 L86`) without stating that condition; (3) `CPRE L264` `E[T_c] = 1/a_c ≤ 1/z_min` — test counterexample for both-new cluster `c ∈ 𝒞₂` when `γ_{s'}(S) ≤ 1 - γ_{s'}(N)` so `z^J_min = p_{s'}^8 z_min < z_min`, where `a_c ∈ [z^J_min, z_min)` violates `1/a_c ≤ 1/z_min` (needs `1/z^J_min` or `1/a_min`)! Also check Bernoulli's inequality at L254, per-class `c_k` vs uniform `c_k` in `W-2` (L278), and `W-1`/`W-3`/`W-4` scope boundaries. |
| **RE-X15** | `RED` §5 (L129–183) | `OP4` R-1d; `OP5` §12.1; `OP1` collision policy; `P1` §21.1 (L2058–2098); `C4` CO-1″ (S-i)–(S-iv); `S5` RNG-CI-1–7; `S6` §VI.1; `RA2` AF-2/3, Prop 7.1 | Verify completeness of D_RE random-variable inventory (L131–135); check every `IF-1`–`IF-8` against its cited source; confirm `U-K1`–`U-K5` remain completely unselected; verify the split between results provable under `(H-RNG)` vs conditional on P4-U-3 vs not claimed. |
| **RE-X16** | `RED` §6 (L185–217) | `C6` §VI.3 (INV-RE, five acts); `OP5` §13 (G-SEQ); `C:505–515, 728`; `C6` K1–K5; `CPRE` §11 | Audit every cell of the P-1…P-7 table (L195–203) for ordering/circularity against `INV-RE` and `K1`–`K5`; evaluate the author's input-uniform certificate specification (L205–208) against `CLAR-01` `C:505–515` and `C:728` (confirm no envelope object and no `C-i` cycle); verify `G-SEQ (a)–(c)` remain explicitly OPEN with no invented freeze rule. |

### Step 3 — Cross-Document Propagation & `S7 Part VII` Consistency Check
1. Check `S7` (`m4-v2-s3-gate-b-o3-certification-strategy-v7.md`, L1–67) against `S2`–`S6`, `OP5`, `CPRE`, `RA2`, and `RED`:
   - Confirm `§VII.1` accurately reflects owner removal of B-1 (`OD-06`) and B-2 (`OD-07`), author drafting of B-4 (`CPRE`), and `DR10` B-3 status without overstating Part VII review status.
   - Confirm every `§VII.2` supersession accurately matches `CPRE §§3–6, 8, 11` and `RED §5` (specifically noting any cascade from verdicts on `RE-X10`–`RE-X16`).
   - Confirm `§VII.3` does NOT prematurely claim `"DRAFT COMPLETE"` or `"CERTIFIED"`.
2. Check `RED §§1–4, 7, 9` dispositions and `CP18 §V` status summaries do not overclaim beyond `RA2` and `CPRE`. Report any discrepancy as a finding linked to the affected `RE-X` claim(s) or `S7`.

### Step 4 — Structured Output Assembly & Post-Run Cleanliness Verification
1. Produce the structured result containing:
   - Reviewer identity (provider + non-Claude model ID) and exact review scope;
   - Complete input-identity register (paths, computed SHA-256, bytes, lines, manifest match status; absent non-blocking files explicitly noted);
   - A summary table and 16 full claim-review sections (`RE-X1`–`RE-X16`), each with exact `file:line` anchors, reconstructed hypotheses, derivation/proof verification, counterexample tests, scope check, and single verdict from `{VERIFIED, VERIFIED WITH CORRECTIONS, CONDITIONAL, REJECTED, OUT OF SCOPE}`;
   - `S7 Part VII` & `RED`/`CP18` propagation audit section;
   - Explicit non-promotion and Gate B status statement (`Gate A FROZEN · Gate B OPEN · M4-v1 NO GO · NV-1 NOT AUTHORIZED`).
2. Verify read-only integrity before finishing:
   - `git status --short` in the worktree is completely empty;
   - Re-hash all 4 primary targets and confirm zero files under `research/` or `docs/research/` changed;
   - `modified_files` in the structured result is `[]`.

---

## 4. Stage B — Curator Persistence Handoff (Separate Supervised Session; Outside This Run)

After human review of Stage A's structured output:
1. In a supervised session directly in canonical `R/` (`~/workspace/Repos/causal-market-intel/research/`), the Knowledge Curator writes the Stage A findings verbatim (with a provenance header recording the run ID, provider, model ID, and timestamp) to a **new, no-overwrite** file `R/review-artifacts/m4-v2-s3-gate-b-wp-re-a2-review-findings-v1.md` (or owner-designated name), then sets `chmod 0444`.
2. Recheck SHA-256 of all 4 targets and all cited inputs in `R/` unchanged.
3. Compute the prior `R/MIGRATION_MANIFEST.md` SHA-256, bytes, and lines, append the new provenance entry (recording the findings file's SHA-256, bytes, lines, verdict summary, and the prior manifest SHA-256 as an exact byte prefix), and verify the prior manifest is an exact byte prefix of the updated manifest.
4. Do NOT edit `RA2`, `CPRE`, `RED`, `S7`, `MIGRATION_MANIFEST.md` history, or any frozen/owner file. If any claim receives `VERIFIED WITH CORRECTIONS` or `REJECTED`, author reconciliation happens only in a separate, subsequent versioned work package (`-v2` files) followed by bounded cross-model re-review (OD-04).

---

## 5. Verification Strategy (Testing & Acceptance Mapping)

Because CMI-001 produces **zero application code changes**, software test suites (`pytest`) are not modified or triggered (`verification.skip_for_docs_only: true`, `test_commands: []`). Verification instead checks governance and review-completeness invariants:

### Stage A Acceptance Verification (Reviewer Run)
- **Provider independence:** Run metadata and structured output record a non-Claude provider and model ID (`codex` / OpenAI family).
- **Hash integrity:** Input register lists computed SHA-256 for all 42 installed inputs matching `research/MIGRATION_MANIFEST.md` and `SCIENTIFIC_GOVERNANCE.md §1`, with zero unaddressed mismatches.
- **Claim completeness:** Exactly 16 verdict entries (`RE-X1`–`RE-X16`), each using only the 5 allowed verdicts, each anchored with `file:line` into `RA2`, `CPRE`, or `RED`, plus `S7` consistency check.
- **Verdict rigor:** Every `CONDITIONAL` verdict names its undischarged hypothesis; every `VERIFIED WITH CORRECTIONS` specifies exact replacement text; every `REJECTED` gives an anchored counterexample or gap.
- **Read-only compliance:** `git status` clean, `modified_files: []`, re-hash of `research/` and `docs/research/` unchanged, run log shows zero numerical execution, parameter selection, or restricted-data reads.

### Stage B Acceptance Verification (Curator Follow-Up)
- New immutable findings file exists in `R/review-artifacts/`, mode `0444`, created no-overwrite, matching Stage A verdicts verbatim.
- `R/MIGRATION_MANIFEST.md` updated strictly by append (prior manifest verified as exact byte prefix) with findings SHA-256, bytes, lines, and status.
- No claim is promoted beyond its recorded verdict and Gate B remains OPEN.

## Instructions for the developer (manager)

<!-- RUN-0091 · planning · manager · 2026-12-12T22:39:31+00:00 -->

## Scope

Perform an independent, **cross-model (non-Claude)**, strictly **read-only** OD-04 verification review (WBS 4.7.B.C.6; `docs/project/OPEN_ISSUES.md` `REV-REX`; closure plan `v18 §V.2`) of the 16 WP-RE-A2 claims **`RE-X1`–`RE-X16`** exactly as enumerated in `RED §8` (`research/review-artifacts/m4-v2-s3-gate-b-re-obligation-disposition-v1.md` L235–254), against the exact final texts registered in the 2026-11-26 entry of `research/MIGRATION_MANIFEST.md` (L980–1016):

- **`RA2`**: `research/review-artifacts/m4-v2-s3-gate-b-re-a2-exact-generation-v1.md` (manifest SHA-256 `2b85baa437cb77ce3cb96a9ec341c8b71e902f411de03c669bd1b12785907b20`, 34,617 bytes, 461 lines)
- **`CPRE`**: `research/review-artifacts/m4-v2-s3-gate-b-cp-re-prime-protocol-v1.md` (manifest SHA-256 `1abab5868254776611db53b4e0673c3a6fea5a7af011d388ce181e75881c41a8`, 22,219 bytes, 311 lines)
- **`RED`**: `research/review-artifacts/m4-v2-s3-gate-b-re-obligation-disposition-v1.md` (manifest SHA-256 `507d664349d33ecccbbc8838440c4f2e21d557030148c4bc078f0a4d19e28d4d`, 18,460 bytes, 272 lines)
- **`S7`**: `research/review-artifacts/m4-v2-s3-gate-b-o3-certification-strategy-v7.md` (manifest SHA-256 `297c531bb5d05c25514ced1eada02146a89c7930f61b971deda322c475962884`, 4,360 bytes, 67 lines), evaluated together with its v1–v6 addendum chain and cross-document propagation into `RED` and `CP18 §V`.

### Claim-to-Location Map (`RED §8`, L237–254)
- **RE-X1:** `RA2` Theorem 3.1; Remark 3.2 (target reduction to cluster product; D1 status of replaced pair not conditioned on)
- **RE-X2:** `RA2` Lemma 5.1 (kernel well-definedness; zero-mass unreachability)
- **RE-X3:** `RA2` Theorem 5.2; AF-1 (FFBS exactness; unit-likelihood case gives `p_A`)
- **RE-X4:** `RA2` Theorem 5.3 (A2 accepted law and acceptance, one-new and both-new)
- **RE-X5:** `RA2` Theorem 5.4; Corollary 5.5 (capped attempts: hazard H-3, exhaustion, success-conditioned law, product)
- **RE-X6:** `RA2` Remark 5.6 (selection-across-designs remark under Broad STOP)
- **RE-X7:** `RA2` Theorem 6.1 (support floors `W_f`, `z_min`, `z^J_min`)
- **RE-X8:** `RA2` Proposition 6.2 (acceptance factorization `p_u^8`)
- **RE-X9:** `RA2` Propositions 7.1–7.3 (E.4, E.5, C5 for RE-P1a; integrability reduced to `BL-RE-1`)
- **RE-X10:** `CPRE §3` (comparison inventory: `≤ 140` one-new; `≤ 210` both-new)
- **RE-X11:** `CPRE §§4–6` (Route Q/I statements; termination assumptions)
- **RE-X12:** `CPRE §8` (failure map F1–F6 under OD-07)
- **RE-X13:** `CPRE §9` (exposure application)
- **RE-X14:** `CPRE §12` (acceptance and cap formulas; uniform bound; attempt counts; W-1 to W-4)
- **RE-X15:** `RED §5` (P4-U-3 interface requirements IF-1 to IF-8)
- **RE-X16:** `RED §6` (G-SEQ procedure table; input-uniform certificate specification)

For every claim, the independent reviewer reconstructs all hypotheses, verifies proof steps against authoritative primary sources (frozen `P1`, `P2`, `CLAR-01`; owner records `OP1`–`OP5`; prior verified review artifacts), attempts counterexamples and boundary probes, verifies claim scope against `RED`, `S7`, and `CP18 §V`, and reports all findings strictly in the structured JSON result. Reused cross-model verdicts (`DR4-04`, `DR5`, `DR6 FR-5`, `DR7 GR-2c`, `R2-W`) are not re-proved except where extended (`RED` L256).

### Two-Stage Delivery Model (Gap G-2)
- **Stage A (This Project OS Run — read-only):** Non-Claude reviewer (`--provider developer=codex`) executes the review over the read-only worktree copies under `research/` and `docs/research/` and outputs the complete review in the structured result only. **Zero files are created or modified (`required_path_permissions: []`).**
- **Stage B (Separate Supervised Session — outside this Project OS run):** A Knowledge Curator operating directly in canonical `R/` (`~/workspace/Repos/causal-market-intel/research/`) persists the Stage A verdicts verbatim into a new immutable (`0444`, no-overwrite) findings artifact `R/review-artifacts/m4-v2-s3-gate-b-wp-re-a2-review-findings-v1.md` (or owner-designated name) and appends a provenance entry to `R/MIGRATION_MANIFEST.md` preserving prior manifest bytes as an exact prefix.

## Out of Scope

- Creating, editing, deleting, or changing permissions on any file in the repository or worktree during Stage A (`required_path_permissions: []`, `modified_files: []`).
- Modifying any frozen protocol (`docs/research/`), owner-decision record, existing review artifact, or prior bytes of `MIGRATION_MANIFEST.md`.
- Opening restricted materials: M3 result documents (`docs/research/*_results.md`, `m3_integrated_research_report.md`, `information_decay_v1_amendment_03_results.md`), `E*` scientific data, `data/`, or `.env`.
- Running any numerical verification (`NV-1`), simulation, quadrature, parameter selection, optimization, calibration, design draws, seed enumeration, key allocation, or scientific code pipeline.
- Proving `BL-RE-1` (`CMI-004`); `RE-X9` verifies only E.4, E.5, C5, and the *reduction* to `BL-RE-1`.
- Selecting or resolving open owner/source choices: `U-K1`–`U-K5` / `P4-U-3` (`CMI-016`), `G-SEQ (a)–(c)` (`CMI-013`), `A14` (`CMI-014`), or Gate B exit (`CMI-018`).
- Author disposition or `-v2` remediation of any defects uncovered by the review (belongs to a separate follow-up task and bounded re-review under OD-04).
- Executing `C1`/`C2`/`C3`/Gate D items (oracles, stored representations, A-3 C2 checks, test-only measurements, coverage caps).

## Requirements

1. **Zero Write Permissions & Strict Read-Only Execution (Resolves `RUN-0090` Block):** Stage A changes no files. `required_path_permissions` MUST remain empty (`[]`) and `modified_files` MUST be `[]`. The copies installed under `research/` in the worktree are read-only inputs, never write targets.
2. **Cross-Model Reviewer Independence (OD-04 / Gap G-3):** Because WP-RE-A2 (`RA2`, `CPRE`, `RED`, `S7`) was authored by Claude (`RA2` L7, `CPRE` L7, `RED` L8, `S7` L7) and `.projectos/config.yaml` (`agents: {}`) / `task.md` (`providers: {}`) do not enforce provider routing, Stage A MUST run with an explicitly pinned non-Claude provider (e.g. `--provider developer=codex`). The structured output MUST record the exact reviewer provider and model ID.
3. **Input Inventory & SHA-256 Identity Verification:** Before reviewing, verify the SHA-256, byte count, and line count of every installed input under `research/` and `docs/research/` (`P1`, `P2`, `CLAR-01`) against `research/MIGRATION_MANIFEST.md` (2026-11-26 entry L980–1016 and predecessor entries) and `docs/project/SCIENTIFIC_GOVERNANCE.md §1`. Halt and do not review any file with a hash mismatch.
   - *Verified `RUN-0091` worktree status:* `RA2`, `CPRE`, `RED`, `S7` (+ `S6`), `CP18`, `MIGRATION_MANIFEST.md`, frozen `P1`/`P2`/`CLAR-01`, and `JF2` (`m4-v2-s3-gate-b-symbolic-joint-feasibility-v2.md`), `parameter-domain-spec-v4`, and `DR8` are present in the worktree. Addendum predecessors `parameter-domain-spec-v3.md` and `symbolic-joint-feasibility-v1.md` are absent, which is non-blocking (`RA2` L24–26 and `CPRE` L25 cite `P1`/`P2`/`CLAR-01`, not `JF2`, correcting an inaccuracy in `RUN-0090`'s manager plan; `RA2` L422 / `RED` L101 reference the parameter-domain table only for out-of-scope `BL-RE-1`). If any specific proof check genuinely requires an absent predecessor text, mark that claim `CONDITIONAL` and name the absent file.
   - *Sandbox fallback:* If shell execution is unavailable in the reviewer environment, explicitly record that on-disk hash recomputation was unavailable, bind all verdicts to the manifest-registered SHA-256 hashes, and require operator/curator byte-identity verification prior to Stage B persistence.
4. **Exact Per-Claim Verdict Structure (`RE-X1`–`RE-X16`):** Produce exactly one verdict per claim in `RE-X1`–`RE-X16` from the closed set `{VERIFIED, VERIFIED WITH CORRECTIONS, CONDITIONAL, REJECTED, OUT OF SCOPE}`. Each claim entry MUST include:
   - exact `file:line` anchors into `RA2`, `CPRE`, or `RED` (and primary sources checked);
   - reconstructed hypotheses (flagging any unstated assumption);
   - line-by-line derivation/proof check and adversarial counterexample or boundary-case probes;
   - cross-document scope check against `RED`, `S7`, and `CP18 §V`;
   - for `CONDITIONAL`: the exact undischarged hypothesis by name (e.g., `A-3` at C2 values / `P2-U-10`, `BL-RE-1`, `(H-RNG)` conformance);
   - for `VERIFIED WITH CORRECTIONS`: exact proposed correction wording (note: final text requiring substantive edits cannot be marked `VERIFIED` under OD-04);
   - for `REJECTED`: an explicit anchored counterexample or proof gap.
5. **`S7 Part VII` & Propagation Audit:** Audit `S7` (`m4-v2-s3-gate-b-o3-certification-strategy-v7.md`, L1–67) against `S2`–`S6`, `OP5`, `CPRE`, `RA2`, and `RED` to confirm blocker status (`§VII.1`), supersessions (`§VII.2`), and non-premature status labels (`§VII.3` must not claim `DRAFT COMPLETE` or `CERTIFIED`), plus check `RED §§1–4, 7, 9` and `CP18 §V` for any overclaiming.
6. **Symbolic Reasoning Only:** Hand/symbolic arithmetic verification of stated bounds (e.g., `≤ 140` / `≤ 210` in `RE-X10`, `z_min` vs `z^J_min` in `RE-X7`/`RE-X14`) is permitted; no code execution of scientific or numerical pipelines is allowed.
7. **Governance & Non-Promotion:** Explicitly preserve and restate the current scientific gate state (`Gate A FROZEN · Gate B OPEN · M4-v1 NO GO · NV-1 NOT AUTHORIZED`). Do not declare Gate B complete or promote any claim beyond its recorded verdict.

## Acceptance Criteria

### Stage A — This Project OS Run (Independent Reviewer, Read-Only)
- [ ] **Provider independence:** The structured result records a non-Claude reviewer provider and model ID (e.g., `codex` / OpenAI family).
- [ ] **Hash & input identity:** The structured result includes a complete input-identity register listing manifest-matched SHA-256 hashes (recomputed on disk if shell is enabled, or explicitly flagged for operator/curator byte-identity confirmation if shell is disabled) for `RA2`, `CPRE`, `RED`, `S7`, frozen `P1`/`P2`/`CLAR-01`, and all cited worktree inputs, with zero unaddressed mismatches.
- [ ] **Complete per-claim coverage:** The structured result contains exactly 16 verdict entries (`RE-X1` through `RE-X16`), each with exactly one verdict from `{VERIFIED, VERIFIED WITH CORRECTIONS, CONDITIONAL, REJECTED, OUT OF SCOPE}` and at least one exact `file:line` anchor into `RA2`, `CPRE`, or `RED`.
- [ ] **Verdict rigor:** Every `CONDITIONAL` verdict names its undischarged hypothesis; every `VERIFIED WITH CORRECTIONS` verdict supplies exact replacement text; every `REJECTED` verdict provides an anchored counterexample or proof gap; every claim includes reconstructed hypotheses and scope verification against `RED`, `S7`, and `CP18 §V`.
- [ ] **`S7` propagation audit:** The structured result includes an explicit consistency audit of `S7 Part VII` (L1–67) and `RED`/`CP18 §V` propagation.
- [ ] **Read-only & compliance integrity:** `modified_files` is `[]`, `required_path_permissions` is `[]`, worktree `git status` is clean, no file under `research/` or `docs/research/` is modified, and the run log records zero numerical execution, parameter selection, or restricted-data access.

### Stage B — Follow-Up Supervised Curator Session (Outside This Run; Required for Full Task DoD in `R/`)
- [ ] **Immutable findings artifact:** A new file `R/review-artifacts/m4-v2-s3-gate-b-wp-re-a2-review-findings-v1.md` (or owner-designated name) is created no-overwrite, set to mode `0444`, and records the Stage A verdicts verbatim with run/provider/model provenance.
- [ ] **Append-only manifest registration:** `R/MIGRATION_MANIFEST.md` is updated strictly by append (prior manifest verified as an exact byte prefix) recording the findings file's SHA-256, bytes, lines, and status, and confirming all reviewed sources remain unchanged.

### Non-Promotion Invariant (Always)
- [ ] Neither the Project OS task reaching `done` nor any Project OS approval promotes any scientific claim beyond the verdicts recorded in the findings file or implies Gate B exit.

## Dependencies and Roles

- **Upstream task dependencies:** None (`docs/project/OPEN_ISSUES.md` `REV-REX`: "None. Ready once assigned"; `task.md` `dependencies: []`).
- **Downstream tasks unblocked:** `CMI-002` (OD-IR final claim/hash/hypothesis/reviewer ledger rows for `RE-X1`–`RE-X16`) and `CMI-018` (`GATEB-EXIT` evidence package).
- **Specialists / Roles:**
  1. **Independent Reviewer (Stage A):** Non-Claude provider (`--provider developer=codex`, read-only).
  2. **Knowledge Curator (Stage B, supervised session in `R/`):** Persists immutable findings file (`0444`) and appends manifest provenance entry.
  3. **Proof Author (future task only, if needed):** Claude or another author for any `-v2` remediation of `VERIFIED WITH CORRECTIONS`/`REJECTED` findings, followed by bounded cross-model re-review (OD-04).

## Risks and Constraints

- **Provider routing (Gap G-3):** `.projectos/config.yaml` (`agents: {}`) and `task.md` (`providers: {}`) inherit workspace routing with `claude` fallbacks (`docs/project/PROJECT_OS_OPERATIONS.md` §5); operator MUST pin `--provider developer=codex` and confirm the model family before accepting results.
- **Unenforced protected paths (Gap G-1):** Project OS does not enforce write protection on `docs/research/**` or `research/**`; read-only discipline relies on `0444` modes, zero write permissions, and post-run verification.
- **Worktree isolation (Gap G-2):** Git-ignored `research/` files are read-only copies in the worktree and are not synced back to canonical `R/`; Stage B supervised persistence is mandatory.
- **Environment assumption:** If the Stage A reviewer sandbox lacks shell access (as in this planning session), SHA-256 recomputation must be deferred to an explicit operator/curator pre-persistence check.
- **Addendum predecessors:** `parameter-domain-spec-v3.md` and `symbolic-joint-feasibility-v1.md` are absent from the `RUN-0091` worktree (inferred non-blocking based on direct inspection of `RA2` L24–26, L422, `CPRE` L25, `RED` L101, and `S7` L24).

## Implementation plan (architect)

<!-- RUN-0091 · architecture · architect · 2026-12-12T22:42:13+00:00 -->

# Implementation Plan — CMI-001: OD-04 Cross-Model Review of WP-RE-A2 Claims RE-X1–RE-X16 (RUN-0091)

## 1. Architectural Overview & Two-Stage Execution Model

CMI-001 (`WBS 4.7.B.C.6`, `docs/project/OPEN_ISSUES.md` `REV-REX`, closure plan `v18 §V.2`) is a **strictly read-only, cross-model mathematical and protocol verification task** governed by **OD-04** (`m4-v2-s3-gate-b1-owner-decisions-p5-v1.md`) and `docs/project/SCIENTIFIC_GOVERNANCE.md §4`.

Because Project OS executes runs in isolated git worktrees where git-ignored `research/` copies are read-only inputs and never written back to canonical `R/` (`~/workspace/Repos/causal-market-intel/research/`, integration gap **G-2** in `docs/project/PROJECT_OS_OPERATIONS.md §6`), and because `RUN-0090` was blocked when `research/` was declared as a writable path, execution is architected as a **strictly decoupled two-stage handoff**:

1. **Stage A — Project OS Read-Only Review Run (this run's execution stage):**
   - Executed by an independent **non-Claude** model family (`--provider developer=codex`; all four WP-RE-A2 deliverables were authored by Claude per `RA2:7`, `CPRE:7`, `RED:8`, `S7:7`).
   - **Zero file mutations:** `required_path_permissions: []`, `modified_files: []`, and no `edit`/`create`/`delete` capabilities requested. All files under `research/` and `docs/research/` are strictly read-only inputs.
   - Verifies input SHA-256 identities against `research/MIGRATION_MANIFEST.md` and `docs/project/SCIENTIFIC_GOVERNANCE.md §1`, audits the exact final texts of `RA2 v1`, `CPRE v1`, `RED v1`, and `S7 v7` (with its `v1`–`v6` chain), checks all 16 claims `RE-X1`–`RE-X16` listed in `RED §8` (`L235–254`), audits `S7 Part VII` and cross-document propagation into `RED` and `CP18 §V`, and returns all verdicts and provenance solely in the structured JSON result.
2. **Stage B — Supervised Curator Persistence (separate session outside this Project OS run):**
   - After human review of Stage A's structured output, a Knowledge Curator operating directly in canonical `R/` persists the reviewer's verbatim findings (with run/provider/model/timestamp provenance) as a new, no-overwrite, mode-`0444` file `R/review-artifacts/m4-v2-s3-gate-b-wp-re-a2-review-findings-v1.md` (or owner-designated filename), confirms all reviewed source hashes remain unchanged, and appends a provenance entry to `R/MIGRATION_MANIFEST.md` verifying that the prior manifest bytes form an exact byte prefix.

---

## 2. Verified `RUN-0091` Worktree Input Architecture

Direct read-only inspection of the `RUN-0091` worktree (`/Users/ratatosk/.local/state/projectos/worktrees/causal-market-intel/RUN-0091/`) confirms **45 directly inspected review/source inputs are present** (3 more than in `RUN-0090`):

- **3 frozen repository protocols (`docs/research/`):**
  - `P1`: `m4_methodology_protocol_v1.md` (2,234 lines; frozen SHA-256 `26840f928ea89ca7523a5278d8e594ac6f36e9a6d08d2eedc73a3298490b5697`)
  - `P2`: `m4_v2_methodology_protocol.md` (1,682 lines; frozen SHA-256 `e35bd6be7a1848346416ae13ee0173c46ca2366b0af6d0c1da9d7f2abb997617`)
  - `CLAR-01`: `m4_v2_s3_clar01_amendment_DRAFT.md` (1,484 lines; frozen SHA-256 `79e5e61e778eb26237a3d949b5683be96eacf9e0b88bc45f487c31a6335860be`, frozen by tag `m4-v2-s3-clar01-gate-a-v1`)
- **2 top-level research management records (`research/`):**
  - `MIGRATION_MANIFEST.md` (1,042 lines; WP-RE-A2 registration at `L980–1016`, CUT-1 at `L1018–1028`, agy inventory at `L1030–1042`)
  - `PROJECT_ROADMAP.md` (r23, 515 lines)
- **40 read-only artifacts under `research/review-artifacts/`:**
  - **4 primary review targets (manifest 2026-11-26 entry, `MIGRATION_MANIFEST.md L1004–1009`):**
    - `RA2`: `m4-v2-s3-gate-b-re-a2-exact-generation-v1.md` (`2b85baa437cb77ce3cb96a9ec341c8b71e902f411de03c669bd1b12785907b20`, 34,617 bytes, 461 lines)
    - `CPRE`: `m4-v2-s3-gate-b-cp-re-prime-protocol-v1.md` (`1abab5868254776611db53b4e0673c3a6fea5a7af011d388ce181e75881c41a8`, 22,219 bytes, 311 lines)
    - `RED`: `m4-v2-s3-gate-b-re-obligation-disposition-v1.md` (`507d664349d33ecccbbc8838440c4f2e21d557030148c4bc078f0a4d19e28d4d`, 18,460 bytes, 272 lines)
    - `S7`: `m4-v2-s3-gate-b-o3-certification-strategy-v7.md` (`297c531bb5d05c25514ced1eada02146a89c7930f61b971deda322c475962884`, 4,360 bytes, 67 lines)
  - **5 owner decision records:** `p1-v6` (432 L), `p2-v4` (375 L), `p3-v8` (710 L), `p4-v1` (137 L), `p5-v1` (235 L).
  - **8 independent review findings:** `round2-findings-v1` (`R2`, 170 L), `dr4` (406 L), `dr5` (290 L), `dr6` (360 L), `dr7` (425 L), `dr8` (364 L — newly present in `RUN-0091`), `dr9` (229 L), `dr10` (215 L).
  - **2 specification & 2 proof files:** `dgp-spec-01-v6` (302 L), `dgp-spec-01-v7` (20 L), `math-01-proof-development-v6` (1,806 L), `math-01-proof-development-v7` (87 L).
  - **6 O3 strategy predecessors:** `o3-certification-strategy-v1` (591 L) through `v6` (47 L).
  - **7 analytical cost files:** `analytical-cost-feasibility-v1` (466 L) through `v7` (81 L).
  - **6 supporting artifacts:** `d1d2-mask-existence-addendum-v1` (`MX`, 152 L), `gate-b1-verification-copy-v3` (`B1v3`, 1,195 L), `consolidated-closure-plan-v17` (78 L), `consolidated-closure-plan-v18` (62 L), `symbolic-joint-feasibility-v2` (`JF2`, 351 L — newly present in `RUN-0091`), `parameter-domain-spec-v4` (82 L — newly present in `RUN-0091`).

### Absent Addendum Predecessors (Verified Non-Blocking)
- `m4-v2-s3-gate-b-parameter-domain-spec-v3.md` (referenced by `parameter-domain-spec-v4:4`) and `m4-v2-s3-gate-b-symbolic-joint-feasibility-v1.md` (referenced by `JF2:3`) were verified absent from the `RUN-0091` worktree.
- **Assessment (inferred non-blocking):** Neither `JF2` nor `parameter-domain-spec-v4` is directly cited by `RA2:24–26` or `CPRE:25` (those lines cite frozen `P1`/`P2`/`CLAR-01`; `JF2` and `parameter-domain-spec-v4` appear only in the author's provenance list at `MIGRATION_MANIFEST.md L994–995`, and the parameter-domain table is mentioned at `RA2:422` and `RED:101` solely for out-of-scope blocking lemma `BL-RE-1`, tasked separately as `CMI-004`). If any direct proof check in `RE-X1`–`RE-X16` unexpectedly requires text contained only in `parameter-domain-spec-v3` or `symbolic-joint-feasibility-v1`, the reviewer marks that specific claim `CONDITIONAL` and names the absent predecessor file.

---

## 3. Step-by-Step Execution Plan for Stage A (Independent Reviewer)

### Step 0 — Governance, Provider Independence & Boundary Gate
1. **Cross-model enforcement (OD-04 / Gap G-3):** Because `.projectos/config.yaml` has `agents: {}` (`L11`) and `task.md` has `providers: {}` (`L19`), workspace routing defaults include Claude fallbacks (`docs/project/PROJECT_OS_OPERATIONS.md §5`). Stage A MUST run with an explicitly pinned non-Claude provider (`--provider developer=codex`). The reviewer records its exact provider and model ID in the structured output.
2. **Hard prohibitions enforced throughout:**
   - **Read-only:** zero writes, edits, creates, deletes, or `chmod` calls on any worktree or repository file.
   - **No restricted-material access:** never open M3 result files (`docs/research/*_results.md`, `m3_integrated_research_report.md`, `information_decay_v1_amendment_03_results.md`), `E*` scientific data, `data/`, or `.env`.
   - **No scientific execution:** zero numerical verification (`NV-1`), simulation, quadrature, parameter selection, calibration, design draws, seed enumeration, key allocation, or Python/shell execution of scientific code. Symbolic/algebraic arithmetic checks are performed by reasoning only.
   - **No scope creep:** do not prove `BL-RE-1` (`CMI-004`), select `U-K1`–`U-K5` (`CMI-016`), resolve `G-SEQ` (`CMI-013`), decide `A14` (`CMI-014`), or declare Gate B closed.

### Step 1 — Input Identity & SHA-256 Verification
1. Using read-only shell commands (`shasum -a 256`, `wc -c`, `wc -l`) on the 42 `research/` files and 3 frozen `docs/research/` files (never touching restricted files), recompute SHA-256, byte count, and line count of every input.
2. Compare every computed digest against `research/MIGRATION_MANIFEST.md` (especially the 2026-11-26 WP-RE-A2 entry `L980–1016` and earlier entries for predecessors) and `docs/project/SCIENTIFIC_GOVERNANCE.md §1` for `P1`/`P2`/`CLAR-01`.
3. **Halt on any mismatch:** do not review a file whose computed hash differs from the manifest; report the mismatch immediately.
4. Record the complete source-identity register in the structured output (following the `DR10` Appendix A convention), noting absent non-blocking predecessors (`parameter-domain-spec-v3.md`, `symbolic-joint-feasibility-v1.md`).
5. **Sandbox fallback:** If shell execution is unavailable in the Stage A reviewer environment, explicitly record that on-disk hash recomputation could not be run, bind every verdict explicitly to the manifest-registered SHA-256 hashes, and require operator/curator on-disk byte-identity confirmation before Stage B persistence.

### Step 2 — Claim-by-Claim Verification of `RE-X1`–`RE-X16` (Exact Final Texts)

Audit each claim sequentially in the exact order of `RED §8` (`L237–254`). For **every** claim:
- Cite exact `file:line` anchors into `RA2`, `CPRE`, or `RED` and every primary frozen/owner/verified source consulted;
- Reconstruct all hypotheses explicitly and flag any unstated or implicit assumption;
- Verify every derivation/proof step line-by-line against primary sources (never treating author summaries as proof);
- Run adversarial counterexample and boundary-case probes;
- Check cross-document scope alignment against `RED`, `S7`, and `CP18 §V`;
- Assign **exactly one** verdict from the closed set `{VERIFIED, VERIFIED WITH CORRECTIONS, CONDITIONAL, REJECTED, OUT OF SCOPE}`:
  - `VERIFIED`: exact final text holds as written within its stated hypotheses (no text edit needed);
  - `VERIFIED WITH CORRECTIONS`: core result holds, but exact final text requires bounded wording/formula corrections (MUST supply exact replacement text; under OD-04 a substantive text edit cannot be marked `VERIFIED`);
  - `CONDITIONAL`: holds only under a named, undischarged hypothesis (MUST name the exact hypothesis, e.g., `A-3` at C2 values / `P2-U-10`, `BL-RE-1`, `(H-RNG)` conformance);
  - `REJECTED`: false or unproved gap in the exact final text (MUST provide an anchored counterexample or explicit proof gap);
  - `OUT OF SCOPE`: outside the claim's authorized review boundary (with rationale).
- Per `RED:256`, reused cross-model verdicts (`DR4-04`, `DR5`, `DR6 FR-5`, `DR7 GR-2c`, `R2-W`) are not re-proved except where extended.

#### Claim-by-Claim Verification Matrix & Pre-Identified Adversarial Probes

| Claim | Exact Anchors | Authoritative Dependencies | Mandatory Verification Steps & Adversarial Probes |
|---|---|---|---|
| **RE-X1** | `RA2` Thm 3.1 (`L159–173`), Rem 3.2 (`L175–183`); `RED §1` (`L30`) | `OP4` R-1c; `OP1` DS-1; `C:159`; `DS6 §B5–§B7`; `S3 §III.5` Thm J(b″)(d″-1); `DR6 §7`; `RA2` `(H1),(H4),(H5)` | Verify product factorization over clusters given `𝔡_ret` (confirm `𝓢₀` is mask/calendar-determined with no hidden cross-cluster pattern coupling); confirm D1 status of `𝓢₀` lies in `P5 ∪ P6 ∪ P7` (disjoint from valid) under DS-1; verify partner post-release bit cancellation under `(H4)`; **probe dependency DAG** between `Thm 3.1 L172` (citing `Thm 6.1` for positivity) and `Thm 6.1 L352` (citing `Thm 3.1` for the product display) to confirm `Thm 6.1(a)–(c)` establish per-cluster positivity non-circularly. |
| **RE-X2** | `RA2` Lem 5.1 (`L248–259`); `RA2 §4.2` (`L217–228`) | `RA2 (H2)`, F recursion, B0/Bk definitions | Reconstruct backward induction `k = -1, …, -35`; verify `α_{k+1}(j') > 0 ⇒ ℓ_{k+1}(j') > 0` and `D_k(j') = α_{k+1}(j')/ℓ_{k+1}(j') > 0`; test structural-zero edge cases (`T_{ij} = 0`, `γ_u(O) = 0`, `f(k) = 1 ⇒ ℓ_k(O) = 0`, zero-mass branches) to ensure no `0/0` division and zero probability on zero-mass states. |
| **RE-X3** | `RA2` Thm 5.2 (`L261–276`), `AF-1` (`L238–240`), `§4.2` (`L221`) | `RA2` Lem 5.1, `(H2)` (`πT = π`), `OP2` A-2 | Verify telescoping product `L266–271` and index bounds (`k = -35, …, -2`); verify zero-mass path equality (`α_k(a(k)) = 0 ⇒ q_f(a) = 0` via nonnegativity of prefix summands); verify `c ∈ 𝒞₂` (`ℓ ≡ 1`) yields `α_k = π`, `W = 1`, and exact time-reversal kernel `π_i T_{ij'}/π_{j'}` (confirm irreducibility under A-2 guarantees `π_i > 0` for all `i ∈ {N, S, O}` and check exact `πT = π` requirement). |
| **RE-X4** | `RA2` Thm 5.3 (`L278–299`) | `RA2` Thm 5.2, Rem 3.2(iii), `(H2),(H4),(H5)`; `DR4-04`, `DR6 FR-5`, `DR9` | Verify marginalization over `a` (`L291–293`) for both `c ∈ 𝒞₁` and `c ∈ 𝒞₂`, conditional independence of symbols given `a`, post-release independence, acceptance identity `a_c = Z_f` / `Z^J_c`, and explicit positivity hypotheses (`W_f > 0`, `Z_f > 0`, `Z^J_c > 0`). |
| **RE-X5** | `RA2` Thm 5.4 (`L301–311`), Cor 5.5 (`L313`) | `RA2 (H-RNG)`; `C4 CO-1″`; `C6 §VI.2 (H-3)`; `C7 §VII.1–2`; `DR10 JR-1/JR-3`; `S2 O3-4/O3-6′(c)(2)` | Verify zero-based `J` vs one-based `T = J + 1` boundary cases (`J = 0`, `J = N^RE - 1`, `J ≥ N^RE`, `N^RE = 1`, `a = 1`); verify non-anticipation (`F` output and `N^RE` fixed in `H_c^0`), constant hazard `H-3`, joint factorization `P(J = j, X ∈ B)` yielding `X ⟂ J`, and cross-cluster product `Π_c [1 - (1 - a_c)^{N^RE}]` under disjoint per-cluster randomness `(S-iv)`. |
| **RE-X6** | `RA2` Rem 5.6 (`L315–319`); `RA2 §3 E-g` (`L194`) | `OP5 OD-07`; `OP4 R-1b, R-1e`; `P1 §7`; `S2 O3-6′(d)` | Verify Bayes-tilting formula `P_exec(𝔡_ret) ∝ P_L1(𝔡_ret) · Π_c[1 - (1 - a_c(𝔡_ret))^{N^RE}]` (confirm denominator positivity via Thm 6.1); verify design-conditional estimands (`P1 §7`, `ΔL^RE(𝔡^{1a})`) remain unaffected and no completed-only inference is licensed. |
| **RE-X7** | `RA2` Thm 6.1 (`L323–358`); `RED §2` (`L66–80`) | `RA2 (H1)–(H5)`; `OP2 A-2, A-3 (P2-U-10)`; `OP5 OD-01`; `OP1 P1.3`; `P2:207–228`; `C:38, 382–399`; `R2-W`; `M6 §H7/§J2.4`; `DR5` | Verify `m_{s'} = min(γ_{s'}(S), 1 - γ_{s'}(N)) > 0` bounds `ℓ_k(i)` on `{N, S}` for both `f(k) ∈ {0, 1}`; verify `(a)` `W_f ≥ P(Z_c)m_{s'}^{35}`, `(b)` `q_f(Z_c) ≥ P(Z_c)m_{s'}^{35}` using `W_f ≤ 1`, and `(c)` `z^J_min`; re-check all-ones witness `1 ∈ 𝒢_u` for `G ∈ {0, 4}` under `OD-01` and `P1.3` (`R2-W`); **probe Remark (ii) (`L356`)** — without `(H3)`, `P(Z_c)` can be `0`, so check whether saying "`(a)` still holds a.s. under exact DS-1" overstates the inequality `W_f ≥ P(Z_c)m_{s'}^{35} > 0` vs `W_f > 0`; confirm explicit conditionality on `A-3` at C2 values (`P2-U-10`). |
| **RE-X8** | `RA2` Prop 6.2 (`L360–369`) | `RA2 (H2),(H4),(H5)`, `L132` (`G_u`, `Q_u`); `OP5 OD-06` | Verify exact separation of `p_u^8` in `Z_f` and `Z^J_c`; **probe notation mismatch** between `RA2:132` (`Q_u := p_u^8`) and `RA2:365` (`p_u^8 = Q_u(0)`); confirm `L369` scope guard against conditional `K_end` sampling outside `OD-06`. |
| **RE-X9** | `RA2` Props 7.1–7.3 & `BL-RE-1` (`L371–428`); `RED §3` (`L82–106`) | `P1:955–975, 1098`, `P1 §12.0(A)`, `§12.7(C)` (`L1255–1365`), `§21.1`; `OP4 R-1a/b/d`; `OP5 OD-03`; `DS6 §3.4`; `B1v3 §E.4–5`; `MX §A.6`; `S3 §III.5`; `M6 §C.7, §D.2, §H5, §J4`; `DR5/DR6` | **Scope: verify E.4, E.5, C5, and the reduction to `BL-RE-1` ONLY (do NOT prove `BL-RE-1`).** Verify Prop 7.1 stream-separation hypothesis (`IF-3`); **probe Prop 7.2 (`L392–399`)** for missing `P(M_RE = m) > 0` guard and confirm `Γ` uses no pattern bits; **high-priority probe on Prop 7.3(iv) (`L410–417`):** verify against `P1 §12.7(C)` Step 1 and `M6 §D.2` whether conditioning on `(𝔡^{1a}, v, ζ^RE)` (which fixes continuous volatility `v`, tilted by `Γ`) validly invokes `BL-RE-1` (stated unconditionally under `p_{0,N1,κ=2}`), and whether the per-design constants `K_j` are genuinely independent of continuous `v` so that `max K_j < ∞` over finite `(𝔡^{1a}, m)` is rigorous; verify `O4` and `O7/N4` are off `BL-RE-1`'s path. |
| **RE-X10** | `CPRE §3` (`L47–77`); `S7 §VII.2` (`L37`) | `RA2 §4`; `DR5-06`; `S3 §III.8`; `S4 §IV.3`; `S5 §V.3 conv (q)`; `S2 CP-common(a)` | Verify arithmetic: `RE-B0 ≤ 2`, `RE-Bk ≤ 34 × 2 = 68`, `RE-E ≤ 35` (one-new) / `70` (both-new), `RE-P ≤ 35` / `70` ⇒ `≤ 140` (one-new), `≤ 210` (both-new); check `A(k) = O` (`γ_u(O) = 0`) edge case; verify `H_i`-measurability, trivial satisfaction of `conv (q)`, and separation of threshold comparisons from machine ops (`DR5-06`). |
| **RE-X11** | `CPRE §§4–6` (`L78–125`) | `DR7 GR-2c`; `S2 O3-5′(i)–(vii)`, `CP-common(b),(c)`; `S3 CP-common′(c′),(g)`, `RA-1`; `S4 §IV.1`; `S5 §V.3`; `OB-23`; `RA2` Lem 5.1 | Verify Route Q rational numerator/denominator bit-length linear growth recurrence (`L110`) over 35 steps, `P(undecided after b bits) ≤ 2^{-b}` (`L83`, `L98`) and `E[bits] ≤ 2` (`L116`) under half-open dyadic cell semantics; verify Route I zero-containing denominator transience (`L91`) via Lem 5.1 as `w_k → 0`; check structural-zero `[0,0]` requirement (`L93`); check `ū_k` schedule bounds (`L96–98`) against `O3-5′(ii-b)` / `CP-common′(g)`; confirm unbounded Route I expected cost is explicitly `UNPROVED` and bounded refinement terminates in `≤ K` levels with unresolved prob `≤ ū_κ` (`RA-1`). |
| **RE-X12** | `CPRE §8` (`L133–159`); `S7 §VII.2` (`L28–35, L41`) | `OP5 OD-07`; `OP4 R-1a, R-1e`; `S2 §II.4` items 3, 7, 9, 10; `S3 CP-common′(d′)`; `S4 EXP-1(h)`; `OB-25′`; `P1 §12.0(D), §15.2`; `OP1` collision policy | Verify verbatim fidelity of `OD-07` quote (`L135`) against `OP5`; check exhaustiveness and disjointness of `F1`–`F6` (including Route I zero-containing denominator at limit `K` under `F2`, and `F3` vs `F4` resource aborts); confirm zero `ND-1`/`ND-2` leakage, no redraw/absorption, and preservation of world-stage rules. |
| **RE-X13** | `CPRE §9` (`L160–185`) | `S4 EXP-1′(a)–(d),(l)`; `S3 EXP-1(f)`; `C4 §IV.4`; `C7 §VII.1`; `RA2` Thm 5.4 | Verify union bound `L164–167` and conditioning-history consistency between `H_RE^0` (`L164`) and `H_c^0` (`L172–179`) across clusters; **probe `L177` unintroduced symbol `𝒦_c`** against `S4 EXP-1′(c)` (verify definition and measurability alignment with `H_c^0`); check direction of coupling inequality under early-cluster aborts; verify reach weights `1_{R_c}` and `1_{R_RE}` (`EXP-1′(l)`). |
| **RE-X14** | `CPRE §12` (`L239–286`) | `RA2` Thms 5.3, 5.4, 6.1, Prop 6.2; `C4 CO-1″`; `C6 §VI.2`; `C7 §VII.1–3`; `S4 EXP-1′(l)`; `OB-23`; `P1:957, 2171` | Audit `§12.1–12.6` and **explicitly probe four high-value potential defects:** (1) `CPRE:250` `"under (H2)"` — check whether `(H2)` refers to `C4` vs `RA2 (H2)` (label ambiguity/typo); (2) `CPRE:252` `n_RE := |𝒞_RE| ≤ 20` — relies on `PROPOSED` P1 registry values (`q = 0.10`, 50 eval slots, `RA2:86`) without stating that condition; (3) **`CPRE:264` `E[T_c] = 1/a_c ≤ 1/z_min`** — test counterexample for both-new cluster `c ∈ 𝒞₂` when `γ_{s'}(S) ≤ 1 - γ_{s'}(N)` so `z^J_min = p_{s'}^8 z_min < z_min`, where `a_c ∈ [z^J_min, z_min)` falsifies `1/a_c ≤ 1/z_min` (also check bare `z_min` vs `min_{(s,s')} z_min(s, s')` at `L246, L252, L264`); (4) `CPRE:278` (`W-2`) collapsing per-class `(K, c_k)` (`CPRE §5 L102`) into a single `n_cmp(c) · Σ_{k≤K} c_k` without taking a class-wise max or per-class sum. Also check Bernoulli's inequality (`L254`) and `W-1`/`W-3`/`W-4` scope boundaries. |
| **RE-X15** | `RED §5` (`L129–183`) | `OP4 R-1d`; `OP5 §12.1`; `OP1` collision policy; `P1 §21.1` (`L2058–2098`); `C4 CO-1″ (S-i)–(S-iv)`; `S5 RNG-CI-1–7`; `S6 §VI.1`; `RA2 AF-2/3`, Prop 7.1 | Verify completeness of `D_RE` random-variable inventory (`L131–135`); check every `IF-1`–`IF-8` against its cited source; confirm `U-K1`–`U-K5` remain completely unselected; verify the three-way split (provable under `(H-RNG)` vs conditional on `P4-U-3` vs not claimed). |
| **RE-X16** | `RED §6` (`L185–217`) | `C6 §VI.3 (INV-RE, five acts)`; `OP5 §13 (G-SEQ)`; `C:505–515, 728`; `C6 K1–K5`; `CPRE §11` | Audit every cell of the `P-1`…`P-7` table (`L195–203`) for ordering/circularity against `INV-RE` and `K1`–`K5`; evaluate the input-uniform certificate specification (`L205–208`) against `CLAR-01` `C:505–515` and `C:728` (confirm no envelope object and no `C-i` cycle); verify `G-SEQ (a)–(c)` remain explicitly OPEN with no invented freeze rule. |

### Step 3 — `S7 Part VII` & Cross-Document Propagation Audit
1. Audit `S7` (`m4-v2-s3-gate-b-o3-certification-strategy-v7.md`, `L1–67`) against `S1`–`S6`, `OP5`, `DR8`, `DR10`, `CPRE`, `RA2`, and `RED`:
   - Verify `§VII.1` accurately reports removal of `B-1` (`OD-06`) and `B-2` (`OD-07`), author drafting of `B-4` (`CPRE`), and `B-3` review completion (`DR8`/`DR9`/`DR10`) while keeping Part VII unreviewed.
   - Verify every `§VII.2` supersession (`S2 §II.4 item 3`, `S2 §II.3`/`S3 §III.4`, `S3 §III.5 RE-M3′`, `S4 §IV.3 item 3`, `S5 §V.2 PG-7`, `S5 §V.6`, `OB-04`/`OB-05`/`OB-12`, `S6 §VI.1 item 7`) faithfully matches `CPRE §§3–6, 8, 11` and `RED §5`, noting any cascades from `RE-X10`–`RE-X16` verdicts.
   - Confirm `§VII.3` does NOT prematurely claim `"DRAFT COMPLETE"` or `"CERTIFIED"`.
2. Audit `RED §§1–4, 7, 9` dispositions and `CP18 §V` (`L1–62`) status summaries to confirm zero overclaiming beyond `RA2` and `CPRE`. Report any discrepancy anchored to line numbers and linked to the affected `RE-X` claim(s) or `S7`.

### Step 4 — Structured Output Assembly & Post-Run Cleanliness Verification
1. Assemble the structured JSON result containing:
   - Reviewer identity (provider + exact non-Claude model ID) and review scope;
   - Complete input-identity register (45 files: paths, SHA-256, bytes, lines, manifest match status; absent non-blocking predecessors explicitly recorded; shell-unavailable fallback note if applicable);
   - Summary verdict table + 16 full per-claim sections (`RE-X1`–`RE-X16`) meeting every requirement in Step 2;
   - `S7 Part VII` & `RED`/`CP18 §V` propagation audit section;
   - Explicit non-promotion and Gate B status banner: `Gate A FROZEN · Gate B OPEN · M4-v1 NO GO · NV-1 NOT AUTHORIZED`.
2. Confirm read-only integrity before completing Stage A:
   - `modified_files: []` and `required_path_permissions: []`;
   - If shell is available: `git status --short` is empty and re-hashing `RA2`, `CPRE`, `RED`, `S7` matches Step 1 byte-for-byte.

---

## 4. Stage B — Curator Persistence Handoff (Separate Supervised Session; Outside This Run)

After human review of Stage A's structured output:
1. In a supervised session directly in canonical `R/` (`~/workspace/Repos/causal-market-intel/research/`), the Knowledge Curator verifies byte-identity of all 45 reviewed inputs (mandatory if Stage A ran without shell), writes Stage A's findings verbatim (with a provenance header recording run ID, provider, model ID, and timestamp) to a **new, no-overwrite** file `R/review-artifacts/m4-v2-s3-gate-b-wp-re-a2-review-findings-v1.md` (or owner-designated name), and sets `chmod 0444`.
2. Computes the prior `R/MIGRATION_MANIFEST.md` SHA-256, bytes, and lines, appends the new provenance entry (findings file SHA-256, bytes, lines, per-claim verdict summary, unchanged source confirmation, and prior manifest SHA-256 as an exact prefix), and verifies byte-prefix preservation.
3. Does NOT edit `RA2`, `CPRE`, `RED`, `S7`, any frozen/owner file, or prior manifest bytes. Any `VERIFIED WITH CORRECTIONS` or `REJECTED` findings are remediated only in a separate, subsequent versioned author work package (`-v2` files) followed by bounded cross-model re-review (OD-04).

---

## 5. Verification Strategy & Acceptance Mapping

Because CMI-001 modifies **zero source files**, software test suites (`pytest`) are untouched (`.projectos/config.yaml` `test_commands: []`, `skip_for_docs_only: true`, `verification_components: []`). Verification checks scientific governance and review-completeness criteria directly:

### Stage A Acceptance Criteria (This Run — Independent Reviewer)
- **Provider independence:** Structured result records a non-Claude provider and model ID (`codex` / OpenAI family).
- **Hash & input identity:** Input register lists all 45 installed inputs with manifest-matched SHA-256 digests (recomputed on disk if shell is enabled, or explicitly flagged for operator/curator byte-identity confirmation if shell is disabled) and zero unaddressed mismatches.
- **Complete per-claim coverage:** Exactly 16 verdict entries (`RE-X1`–`RE-X16`), each with exactly one verdict from `{VERIFIED, VERIFIED WITH CORRECTIONS, CONDITIONAL, REJECTED, OUT OF SCOPE}` and exact `file:line` anchors into `RA2`, `CPRE`, or `RED`.
- **Verdict rigor:** Every `CONDITIONAL` names its undischarged hypothesis; every `VERIFIED WITH CORRECTIONS` gives exact replacement text; every `REJECTED` gives an anchored counterexample or gap; every claim includes reconstructed hypotheses and scope alignment against `RED`, `S7`, and `CP18 §V`.
- **`S7` propagation audit:** Explicit consistency audit of `S7 Part VII` (`L1–67`) and `RED`/`CP18 §V`.
- **Read-only compliance:** `modified_files: []`, `required_path_permissions: []`, worktree `git status` clean, zero edits under `research/` or `docs/research/`, and zero numerical execution, parameter selection, or restricted-data access in run logs.

### Stage B Acceptance Criteria (Out-of-Run Supervised Curator Session)
- Immutable (`0444`, no-overwrite) findings file exists in `R/review-artifacts/` with verbatim Stage A verdicts and provenance.
- `R/MIGRATION_MANIFEST.md` updated strictly by append (prior manifest verified as exact byte prefix) with findings SHA-256, bytes, lines, and status.
- Non-promotion invariant preserved: neither task completion nor Project OS approval promotes any claim beyond its recorded verdict or implies Gate B exit.
