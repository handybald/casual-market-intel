# M4-v2 Calibration Amendment 01 (DRAFT): Informative Existence, Fixed-Design Conditioning and Selection Worlds

> **DRAFT — AMENDMENT TEXT NOT APPROVED — NOT FROZEN — NO CALIBRATION AUTHORIZATION**
>
> This file is an untracked review copy. It changes no frozen methodology, code, test, configuration or metadata.
> The research owner has approved the Gate A scientific directions D01–D11. They are recorded in the Gate A Research-Owner Decision Record below and marked **OWNER APPROVED — GATE A SCIENTIFIC DIRECTION** where they are used.
> The amendment text itself is **not** approved or frozen. Every distribution, parameter, implementation and other choice outside D01–D11 remains **PENDING**. Nothing here is in effect.

| Field | Value |
|---|---|
| Status | DRAFT for a final bounded independent check. It incorporates the owner-approved Gate A directions D01–D10 (Gate A Revision 01) and D11 (D11 Final Revision), and corrects the random-existence and fixed-design notation (Exogeneity Correction 01). The amendment text is not approved, not frozen and not in effect. |
| Repository baseline | HEAD `b0d7b8c345eda6dec0c07210db03733ef0dcd77d`; frozen tags `m4-v2-predictive-core-s1-v1`, `m4-v2-inference-core-s2-v1` |
| Amends (if approved) | P1 = `docs/research/m4_methodology_protocol_v1.md`; P2 = `docs/research/m4_v2_methodology_protocol.md` |
| Text provenance | Sections A1–A17 and B–I are transferred from the Claude report "M4-v2-S3-CLAR-01 AMENDMENT DRAFT READY" (task M4-v2-S3-CLAR-01-AMENDMENT-DRAFT-02). The section "Independent Review Issues" is new. Annotations added during materialization are marked **[MATERIALIZATION NOTE]**. No scientific choice was changed during transfer. |
| Revision history | **Gate A Revision 01** (task M4-v2-S3-CLAR-01-GATE-A-REVISION-01) was applied to SHA-256 `41b5c5c17441859b8d8fe96753b4ad956abc2528063d226341d847b2e5aa43b4`. That version had passed the Codex independent document review, and Correction 03 had added the Gate D execution-evidence requirement. The revision incorporates the owner-approved directions D01–D10. It replaces the superseded NS-a common-shock proxy with a genuine conditional-volatility requirement (D05, D08), and withdraws or defers the NS-a mathematics that relied on the proxy. NS-b, K = 480, the accepted numerical and provenance clauses and Gates A–D are preserved. See the revision log at the end. **D11 Final Revision** (task M4-v2-S3-CLAR-01-D11-FINAL-REVISION) was applied to SHA-256 `ee875f238b437e06ff8403db321148e2bde0ff23a548a6c017cd66ab2e12d43c`, after the Codex review "GATE A SCIENTIFIC REVISION — OWNER DECISION REQUIRED" on the NS-a response coefficient κ. It incorporates the owner-approved D11 (κ_NS-a = 0 and every other direct surprise-to-price channel disabled), closes former open decision 13, and corrects the activity–volatility coupling boundary. See the D11 revision log at the end. **Exogeneity Correction 01** (task M4-v2-S3-CLAR-01-EXOGENEITY-CORRECTION-01) was applied to SHA-256 `4edc93644cede3db7cda8e8c256066962f87fcf9d0af2567f2887aa1313ba338`, after the Codex review "FINAL GATE A VERIFICATION FAILED — EXACT CORRECTION REQUIRED". It distinguishes the random existence E from the fixed pattern e\* and the event H, restates the NS-a parent exogeneity as S ⟂ W₀ = (V, X, A), and corrects the B3-a proof accordingly. No owner decision is reopened. See the correction log at the end. |
| Correction history | **Correction 02** (task M4-v2-S3-CLAR-01-FINAL-CORRECTION-02) was applied to the reverified candidate SHA-256 `679a8afacd9477b5db487a68ff9b22802841318747ec5d88f2e3bf36c55c3dc1`, after the Codex review "TARGETED REVERIFICATION FAILED — SPECIFIC CORRECTIONS REQUIRED". It corrects the B3 residual (two-close log-ratio versus simple-return bound), the M3 residual (the implementation/benchmark dependency cycle, replaced by Gates A–D) and one minor activity-posterior statement. The PASS findings B1, B2, B4, M1, M2 and M4 are unchanged. **Correction 01** (task M4-v2-S3-CLAR-01-DOC-CORRECTION-01) was applied to the independently reviewed candidate SHA-256 `81692ca404b07f59a4f478614d2d9da37543acfa54e17f2535435821aa97a54d`, after the Codex document review "TARGETED CORRECTION REQUIRED". Blockers B1–B4 are repaired in the operative clauses. Major findings M1–M4 are corrected, qualified or deferred. The two minor findings are fixed. No pending owner choice was adopted. See the Correction log at the end. |
| Effective commit / tag | ‹placeholder› |
| Owner approval | Gate A scientific directions D01–D11: **OWNER APPROVED — GATE A SCIENTIFIC DIRECTION**. The approvals were communicated in the conversation and are pending incorporation into a formally frozen repository artifact; no timestamp, signature or commit identity is recorded. Amendment text: ‹owner, date› — PENDING |
| Independent review | Gate A Revision 01: Codex scientific revision review, "OWNER DECISION REQUIRED" (κ in NS-a; resolved by D11). D11 Final Revision: Codex final Gate A verification, "FAILED — EXACT CORRECTION REQUIRED" (random-existence and fixed-design notation; D11 found scientifically correct). Exogeneity Correction 01: ‹reviewer, verdict› — PENDING |

**Notation.**

- S: surprise primitives, as in P1 §12.3.
- X (or X_W in world W): price primitives and observation noise. Observed closes are C = f_W(S, X_W, e), with world-specific dependence (A4.1). Here e is the existence pattern at which closes are observed; in the conditional experiment it is the fixed design pattern e\* (A3). *[EXOGENEITY CORRECTION 01]* e is never an independent random primitive coordinate.
- V: in NS-a only, the volatility-state primitives of the conditional-volatility mechanism (A6, D05, D08). Its law is a Gate B obligation. In NS-a, X denotes the price primitives other than V.
- σ_{c,s}: in NS-a only, the conditional standard deviation that controls existence (D08). Its exact definition is a Gate B obligation.
- A: pre-release activity regimes.
- E: existence bits.
- *[EXOGENEITY CORRECTION 01]* **Random existence versus fixed design.**
  - **E** is the random existence process of the parent stochastic model. Under informative existence it generally depends on the surprise magnitude, and in NS-a also on conditional volatility, for example through the illustrative and not approved A6 kernel P(E_{c,s,k} = 1 | S_c = s, V_c = v) = p(α_{s,k} + β_S·\|s^rel_c\| + β_σ·h(σ_{c,s}(v))). So S and E are generally **dependent** under p₀ (in NS-b and NS-a), and fixing the realized design afterwards does not make them independent.
  - **e\*** is the authorized fixed existence pattern of the conditioning design (A3).
  - **H** is the complete fixed-design conditioning event: the exact valid patterns {E = e\*} and the P5/P6/P7 status events (A3).
  - Within the conditional experiment, e\*, the P0–P4 statuses and the external eligibility metadata are constants, not random primitive coordinates. Existence bits not fixed by H (those of bar-invalid pairs, beyond their status events) remain random under q(· | H).
- W₀ = (V, X, A): in NS-a only, the non-surprise parent primitives (A4.4, F5-a). It does not contain E or e.
- p₀: the parent prior law.
- q(· | H): the conditional law given the fixed-design event H.
- σ(z) = 1/(1 + e^{−z}), and p(z) = ε + (1 − 2ε)σ(z).
- K_end = {0, 4, 5, 9, 14, 19, 29, 34}.
- θ_c: the cluster-level scalar index of NS-b. NS-a's index structure (cluster- or symbol-specific, scalar or not) is a Gate B obligation.
- D_w(f, a): the paired-loss mean of world w.

**Status labels.**

- **OWNER APPROVED — GATE A SCIENTIFIC DIRECTION (Dxx)** marks a clause that implements an approved direction. The wording itself is still unapproved draft text.
- **PENDING** marks a choice that is not approved.
- **Gate B obligation** marks a specification or proof that D10 assigns to Gate B, to be made within the approved invariants.
- No distribution, parameter value, implementation or sampler is approved by this document.

---

## Gate A Research-Owner Decision Record

**OWNER APPROVED — GATE A SCIENTIFIC DIRECTION.** The research owner approved D01–D10, and then D11 after the Codex scientific revision review. The approvals were communicated in the conversation. They are pending incorporation into a formally frozen repository artifact. This record contains no approval timestamp, signature or commit identity. The amendment text is not approved, not frozen and not in effect, and nothing here authorizes an amendment freeze, implementation, simulation, calibration, benchmark, replay or real-data access.

| ID | Approved scientific direction | Affected clauses | Consequence for estimand or gate membership | Remaining Gate B obligation | Approval boundary |
|---|---|---|---|---|---|
| D01 | Route B is the primary calibration architecture, using a fixed-design conditional law. Route D is a separate, currently unauthorized research direction, never a fallback after an unfavorable Route B outcome | A1, A5, A17; H | Primary estimand ΔL_{W,E} = E_q[D \| H] | None at the architecture level | Route D is not authorized |
| D02 | H = exact patterns of bar-valid pairs ∩ the complete P5/P6/P7 status events of bar-invalid pairs. P0–P4 and the applicable external eligibility metadata (`family_ok`) are fixed design. Reason flags are excluded. CPI/Core CPI status is counted once per pair. SPY and QQQ enter jointly through shared release-cluster variables. RE keeps its independent random-eligibility experiment and is not conditioned on H | A3, A4.3, A7, A14, C; IR-2 | Defines q(· \| H) for every world except RE | The D1/D2 synthetic design law; O2b | Corrected D14 provenance (A14) preserved; no D14 rerun |
| D03 | NS-b is mandatory: N1's surprise-independent price structure plus surprise-magnitude-dependent existence. It is an **intended Null**, not an analytically VERIFIED NULL. Common truth family K = 480, with the verified G1/G2 accounting | A6, A9, B, F | VERIFIED NULL: proceed subject to the other requirements. INCONCLUSIVE: no GO. Contradictory VERIFIED ALTERNATIVE: STOP. No post-result relabeling or truth reruns | The NS-b kernel parameters; O2b, O4, O5 | The established proofs keep their stated assumptions; nothing is strengthened |
| D04 | NS-a is an isolated diagnostic experiment with proposed K_diag = 36, outside the common K = 480, G1/G2/G4, power scoring, candidate eligibility, selection and primary confirmation. Diagnostic outcomes cannot retroactively select a candidate. Shared numerical, implementation, provenance or reproducibility defects keep their global consequences. ND-1/ND-2/ND-3 preserved | A9, A10, E, F; IR-4 | No NS-a output enters a primary gate or the selection | NS-a law and sampler (O1-a, O10–O12) | Isolation never protects a defective shared implementation |
| D05 | The proxy \|ξ^com_c(0)\| must not be used as conditional volatility. NS-a depends on a genuine, nonconstant conditional-volatility quantity | A4.4, A6, A8, B, E; IR-1 | NS-a estimand redefined (A6); the proxy has no operative force | The exact stochastic law, scaling, transition structure and sampling implementation | No numerical volatility parameter is approved |
| D06 | NS-a runs after the primary candidate selection and confirmatory results are frozen, and before access to real predictive scientific outcomes. Its methodology and parameter-selection rules are frozen before any primary calibration outcome is examined. A completed diagnostic, favorable or not, permits continuation subject to other gates; unfavorable findings are reported and limit robustness claims. ND-1 blocks real-data admission pending a separate, explicit owner risk decision. ND-2 needs investigation and disposition before reliance on potentially affected primary results. ND-3 keeps its global consequences. No successful-world-only summary replaces an incomplete required experiment | A10, A12, E; I; IR-4 | Defines NS-a's role in real-data admission; no effect on primary scoring | The NS-a diagnostic specification, frozen at C2 (A10) | A later owner risk decision after ND-1 is not automatic authorization |
| D07 | Informative existence is defined in a parent stochastic model. The primary experiment conditions on H: q(· \| H) ∝ p₀(·)·P(H \| ·). It is a conditional fixed-design robustness experiment. It does not establish that the real existence mechanism equals the synthetic parent, nor robustness to all random-selection or MNAR mechanisms. Route D's random-design estimand is not substituted | A1, A5 | Scope of every Route B conclusion | — | Interpretation only |
| D08 | NS-a invariants: (1) a genuine conditional SD controls existence; (2) it is defined on an explicitly stated pre-release information set, not from the realized post-release outcome; (3) the volatility state is nondegenerate across the calibration population; (4) the same mechanism materially affects the price-generation law; (5) the existence kernel depends nontrivially on both \|S\| and conditional volatility; (6) the parent law states the relations among surprises, volatility states, innovations and activity; (7) the experiment distinguishes structural effects from information induced by conditioning on existence; (8) the full model and conditional-sampling proofs are Gate B obligations | A4.4, A6, A12 (O10–O12); E | Defines the NS-a scientific question | The law and dynamics of V, V → asset-volatility map, normalization, h, coefficients, cluster- vs symbol-specific structure, sampler, certification parameters | The A6 expressions are illustrations, not approved parameterizations |
| D09 | R1 (S2-U3): undefined degenerate one-sided lower bounds stay undefined; occurrence counts and available unconditional coverage or identification bounds are reported. C1: Candidate C is diagnostic only in prospectively specified contexts and never selectable. U1-b: a byte-identical D14 verification replay may be proposed only under separate explicit authorization, after the original single-use conflict is formally resolved. U-4: descriptive-specific A′/B panel contract failures stay isolated from Design C; shared integrity defects keep global consequences. S2-U1: Clark–West stays out of scope. S2-U2: the refusal on unsupported QQQ-family scope is preserved | A16 | No new statistical procedure or selectable candidate; no change to A/B selection rules, Design C's estimand or the confirmatory family | — | The D14 replay is **not** authorized |
| D10 | Gate A freezes the eventual scientific contract once formally authorized. Gate B specifies and validates the detailed DGP laws and distribution-dependent proofs, choosing details only within the Gate A invariants. Changing an invariant needs another prospective scientific amendment | A12, G; I | Fixes the Gate A / Gate B boundary | The downstream obligations listed in A12 (Gate B) and G | The amendment freeze is not authorized |
| D11 | NS-a structural-response isolation. The primary NS-a diagnostic uses **κ_NS-a = 0**, and every other direct surprise-dependent price-response channel is disabled, including the applicable immediate and delayed surprise-driven drift terms. The parent model keeps surprise exogeneity relative to volatility states, price innovations and observation activity, subject to the approved world-specific assumptions. Genuine conditional volatility must still be nonconstant across the relevant population, materially affect synthetic price generation, affect post-release existence probabilities nontrivially, and be defined on an appropriate pre-release information set. Post-release existence stays nontrivially dependent on surprise magnitude. NS-a studies (1) selection-induced surprise–volatility dependence, (2) heteroskedasticity under informative observation, (3) finite-sample predictive-procedure behaviour, (4) inference size and coverage robustness, and (5) potential nonlinear or distributional information that the frozen F1 model does not necessarily capture. NS-a is **not** designed to guarantee positive incremental population linear predictive information for signed surprise variables. Its results are diagnostic and enter neither primary candidate selection nor confirmation. A future κ ≠ 0 combined structural-response/selection experiment needs separate prospective scientific approval | A4.4 (F5-a), A6, A12 (O10, O12), A13, B (B3-a), E; H; I; IR-6 | NS-a has no direct structural surprise-to-price channel; any S–price dependence under q(· \| H) is selection-induced. Closes former open decision 13 | A price-generation equation consistent with κ = 0 and with no other direct S-dependent term; the conditional-volatility law (O10); verification that the Gate B law has no direct channel (O12); the B3-a hypotheses, if B3-a is invoked; O1-a, O2b, O3–O6, O11 | κ = 0 is a structural restriction, not a tunable value; Gate B may not reverse it. No volatility law, kernel function, transition process or coefficient is chosen. A κ ≠ 0 experiment is not authorized |

---

## A. Draft amendment text

### A1. Scope and rationale (directions OWNER APPROVED — D01, D07; text not frozen)

Three frozen provisions have to be reconciled:

- P2 §AF.2 requires minute-level existence that depends on activity, with "selection on |S|" in at least one mandatory world.
- P2 §AF.3 fixes E\*-v2's real existence patterns.
- P1 §12.2 fixes the calendar and eligibility.

This amendment reconciles them through a fixed-design conditional experiment. The experiment is derived from an explicit parent model of informative existence. It adds a mandatory world NS-b and an isolated diagnostic experiment NS-a.

**Architecture (OWNER APPROVED — GATE A SCIENTIFIC DIRECTION, D01).** Route B is the primary calibration architecture, and the primary estimand uses the fixed-design conditional law (A5). Route D is a separate, currently unauthorized research direction (A17). It is not a fallback after an unfavorable Route B outcome.

**Interpretation (OWNER APPROVED — GATE A SCIENTIFIC DIRECTION, D07).** Informative existence is defined in a parent stochastic model p₀. The primary experiment conditions on the authorized fixed-design event H:

  q(· | H) ∝ p₀(·)·P(H | ·)

This is a conditional fixed-design robustness experiment. It does **not** establish:

- that the true, unknown real-world existence mechanism equals the synthetic parent model;
- robustness to all random-selection or missing-not-at-random mechanisms.

Route D's random-design estimand is never substituted for the Route B estimand.

It does not change:

- H1 or Holm;
- frozen S1/S2;
- G1–G8 thresholds;
- the definitions of N1–N4, NB, PN, PW, RE and CD, beyond the §AF-mandated existence, noise and window extensions of A11.

### A2. Provisions superseded or supplemented (text PENDING; the affected directions are D01–D10)

| Provision | Action |
|---|---|
| P1 §12.0(A)–(E) | Supplement: parent law, conditional law, sampler-defined law, scope of the proposition |
| P1 §11.4; §12.0(D) | Supplement: rejection *inside* the sampler is part of the law, not a world redraw |
| P1 §12.1 | Supplement: D1/D2 fixed existence designs; timestamp representation (A14) |
| P1 §12.2 | Supplement: fixed existence design per configuration, for every world except RE. RE keeps its inherited random-eligibility design (A4.3) |
| P1 §12.3, exogeneity row | Exception: NS-b and NS-a only, and only for existence (the parent independence of S from the price and volatility primitives is kept, A4.4) |
| P1 §12.4–§12.5 | Supplement: extended window, observation noise (A11). NS-a only: a conditional-volatility mechanism in price generation (A6; law deferred to Gate B). N1 itself is not modified |
| P1 §12.6 | New rows NS-b (mandatory) and NS-a (diagnostic) |
| P1 §11.3 | Supplement: N1's guarantee is unaffected |
| P1 §11.5; §13.2; §13.3 | K, mandatory list, cell counts (A9) |
| P1 §12.7(C) | Supplement: proposition scope and new obligations (A12) |
| P1 §15.1–§15.2; §12.0(D); G7 | Supplement: NS-a failure scope (A10) |
| P1 §16; §21.1–§21.3; §22 | Streams, counts, reuse, new PROPOSED parameters |
| P2 §AF.2–§AF.4 | Interpretation of §AF.2; event H for §AF.3; noise law for §AF.4 |

### A3. Fixed-design event H (direction OWNER APPROVED — D02; text not frozen)

**OWNER APPROVED — GATE A SCIENTIFIC DIRECTION (D02).** H consists of the exact existence patterns of bar-valid pairs and the complete P5/P6/P7 status events of bar-invalid pairs. P0–P4 and the applicable external eligibility metadata are fixed design, and the reason audit flags are excluded. Shared CPI/Core CPI status is counted once per pair. SPY and QQQ enter jointly through their shared release-cluster variables. RE keeps its independent random-eligibility experiment and is not conditioned on H. The detailed D1/D2 synthetic design law is a Gate B obligation.

Every configuration E ∈ {D1, D2, E\*-v2} fixes the following as design, not as random outcomes:

- the calendar, groups, families and `family_ok` (the applicable external eligibility metadata);
- sessions;
- every P0–P4 status (session, provisional, retrieval, exceptions);
- boundaries and masks.

For session pairs (c, s) whose status is not P0–P4:

  H = ⋂_{(c,s)∈V} {E_{c,s} = e\*_{c,s}} ∩ ⋂_{(c,s)∈I₅} P5_{c,s} ∩ ⋂_{(c,s)∈I₆} P6_{c,s} ∩ ⋂_{(c,s)∈I₇} P7_{c,s}

where:

- V is the set of design-C bar-valid pairs, each with its exact 70-bit pattern e\*_{c,s} on [−35, 34];
- I₅, I₆ and I₇ are the bar-invalid pairs whose first-failure status is P5, P6 or P7 respectively.

Further rules:

- Status codes are used; the reason audit flags are not. This exclusion is an explicit prospective design choice, **OWNER APPROVED (D02)**. It is not a consequence of the model, because the flags are not innocuous:
  - a P5 flag lists the missing K_end offsets (frozen D14 `eligibility.py`, e.g. `insufficient_endpoint:5|9`). Those are post-release bits, and they would change the likelihood of S;
  - P6 and P7 flags carry pre-release information.
- A pair's bar status is shared by both CPI families and is counted once per (c, s).
- SPY and QQQ enter jointly through their shared release-cluster variables (A4).
- H applies to every world except RE (A4.3).

Sources of the design:

- **E\*-v2** (A14):
  - bar validity and first-failure statuses come from `bar_status_C.csv`;
  - V and the exact patterns come from `existence_C.csv`;
  - `family_ok` comes from `family_status.csv`;
  - the bound panel mask `panel_ok` comes from `panel_eligibility.csv`.

  The invariant panel_ok = family_ok ∧ bar_valid is **validated** and is never used to reconstruct `family_ok`. Bar-invalid, family-invalid and panel-ineligible are distinct conditions. H conditions only on bar-level existence events; `family_ok` is fixed design (E4).
- **D1/D2:** the P1 §12.2 masks, plus patterns drawn once per configuration from the exogenous existence design of A4.2 (θ ≡ 0), conditional on each pair's mask status. Stream ("design", E, symbol, group, j). If the cap is exceeded, the configuration is invalid → STOP. The detailed D1/D2 synthetic design law is a Gate B obligation (D02, D10).

**[MATERIALIZATION NOTE — IR-2]** The P5 intersection ⋂_{(c,s)∈I₅} P5_{c,s} is present in the source report's A3 and is reproduced unchanged. No transcription fix was needed. See IR-2.

### A4. World laws, existence design and selection-world assumptions (text PENDING; directions D02, D03, D05, D08 OWNER APPROVED)

*[GATE A REVISION 01 — D05, D08: the NS-a assumptions of A4.4 are replaced. The former NS-a kernel on the common-shock proxy \|ξ^com_c(0)\| is superseded and has no operative force.]*

*[CORRECTION 01 — B1, M2: the former universal assumptions F1–F5 are replaced by the scoped clauses A4.1–A4.4. F1 had asserted cross-cluster independence and an S-free price map for all worlds.]*

**Primitives in world W.**

- S = (S_c), the surprise primitives of world W (P1 §12.3; the N4 variant where applicable).
- X_W: the price primitives of world W (P1 §12.4–§12.5), plus observation noise (A11).
- A = (A_{c,s}), the pre-release activity regimes. This is a new design component.

**A4.1 Inherited world laws are preserved.** For every inherited world W (N1–N4, NB-E, NB-L, PN1, PN2, PW1–PW4, RE, CD), the P1 §12.3–§12.6 laws of the surprises and price primitives are unchanged. This includes:

- N3: heavy-looking innovations, the φ_v = 0.8 volatility AR(1) along the global calendar, jumps and regimes;
- N4: near-discrete CPI/Core CPI surprises with golden-ratio offsets, and heavy-looking NFP;
- CD: the ρ_m = 0.1 within-cluster innovation AR(1);
- NB, PN, PW: the S-dependent drift kernels m_G·w(k)·σ_base,s·λ_s·ρ_r·L_G(c);
- every inherited κ.

In world W, observed closes are C = f_W(S, X_W, e). S may enter through κ and the drift kernel. X_W keeps its inherited temporal and cross-cluster dependence. **This amendment imposes no independence across clusters and no S–X independence on any inherited world.**

**A4.2 P2-mandated extensions.** These apply to all worlds. They are new design components, specified separately from the preserved P1 laws (A11).

- **(E1)** Observation noise is independent of S, X_W's other primitives, A and all existence bits.
- **(E2)** Pre-release bits k ∈ [−35, −1] depend only on A:

    π_pre(e_pre | a) = Π_{c,s} π_pre(e_{c,s,pre} | a_{c,s})

  A may share a cluster factor across symbols. A is independent of (S, X_W).
- **(E3)** Post-release bits k ∈ [0, 34] are conditionally independent across k and symbols, given a cluster scalar θ_c:

    P(E_{c,s}(k) = 1 | θ_c) = p(α_{s,k} + θ_c),  where p(z) = ε + (1 − 2ε)σ(z) and ε ∈ (0, ½)

  In every inherited world, θ_c ≡ 0 (exogenous existence). *[GATE A REVISION 01]* In NS-a, the index may be cluster- or symbol-specific (θ_{c,s}) and is a function of (S_c, V). Its structure is a Gate B obligation (A6). Conditional independence of post-release bits across k and symbols, given the indices, is the proposed form; whether it holds for the Gate B law is part of O1-a.
- **(E4)** Fixed-design metadata (A3), including `family_ok`, is not a function of (S, X_W, A).

**A4.3 Conditioning scope.** Every world except RE is conditioned on its configuration's fixed-design event H (A3).

RE keeps its inherited design (P1 §12.2 option B), unchanged:

- the D1 fixed pre-evaluation masks;
- the greedy, contract-preserving random evaluation-period masks;
- its separate sensitivity estimand ΔL^RE;
- its non-gate role.

RE is **not** conditioned on H. This is **OWNER APPROVED (D02)**: RE retains its independent random-eligibility experiment. How RE's existence patterns are generated for its random eligible set is a Gate B (DGP-SPEC-01) obligation. This amendment does not change RE's estimand.

**A4.4 Selection-world assumptions (NS-b and NS-a only).** Labels F1–F5 are kept for cross-reference. F2 = E2 and F4 = E4. NS-b and NS-a have **separate** assumption sets. NS-b's results never transfer to NS-a by analogy.

- **(F1-b, NS-b)** Under p₀, the whole primitive vectors S, X and A are mutually independent. S ⟂ X is the inherited P1 §12.3 exogeneity of the N1 base; A ⟂ (S, X) holds by E2. Within S, the S_c are independent across clusters (P1 §12.3 draws each cluster's surprise independently). **No cross-cluster independence of X is assumed or imposed.** NS-b inherits φ_v = 0 and ρ_m = 0 from its N1 base, not from this clause.
- **(F1-a, NS-a; declared parent structure, the exact law a Gate B obligation)** The primitives are (S, V, X, A). V is the volatility-state primitives, and X is the remaining price primitives and noise. The declared parent factorization is

    p₀(s, v, x, a) = p₀(s)·p₀(v)·p₀(x | v)·p₀(a)

  It rests on two declared exogeneity assumptions:
  - S ⟂ (V, X), carried over from the P1 §12.3 exogeneity row ("independent of every volatility, innovation, jump, regularizer and mask variable");
  - A ⟂ (S, V, X), by E2.

  V drives the price innovations through p₀(x | v) (D08.4). **p₀(x | v) is never replaced by p₀(x) without proof.** Within S, the S_c are independent across clusters. Whether V is cluster- or symbol-specific, and whether V depends across clusters (for example, through calendar dynamics), is a Gate B obligation. Nothing here assumes or imposes cross-cluster independence of V or X. NS-a keeps ρ_m = 0 from the surprise-independent baseline. Its volatility dynamics are **not** inherited from N1's φ_v = 0; they are a Gate B obligation (D05).
- **(F3)** The selection kernel replaces θ ≡ 0:

  | World | Existence kernel |
  |---|---|
  | NS-b | θ_c = β_S·\|S^rel_c\|, with β_S > 0 |
  | NS-a | **OWNER APPROVED — GATE A SCIENTIFIC DIRECTION (D05, D08.5).** It depends nontrivially on both \|S^rel_c\| and the genuine conditional SD σ_{c,s}. The form, the function h, the coefficients and the index structure are Gate B obligations (A6) |
  | NS-a, superseded | θ_c = β_S·\|S^rel_c\| + β_M·\|ξ^com_c(0)\|. **SUPERSEDED (D05); historical context only, no operative force** |

- **(F5-b, NS-b)** Observed closes are S-free: C = f(X, e). Every S-dependent path is disabled (A6).
- **(F5-a, NS-a) OWNER APPROVED — GATE A SCIENTIFIC DIRECTION (D11).** *[D11 FINAL REVISION: the open κ item is replaced by the approved structural-response isolation.]* C = f(V, X, e): the closes have **no direct S argument**. On the fixed design, e = e\* is a constant of the conditional experiment (Notation).
  - V enters the price-generation law (D08.4), through V → σ(V) → X.
  - κ_NS-a = 0, and every other direct S-dependent price-response channel is disabled, including the immediate and delayed surprise-driven drift terms (m_CPI = m_NFP = 0). κ = 0 alone is not relied on: the full channel checklist is in A6.
  - *[EXOGENEITY CORRECTION 01]* Under F1-a, E1 and E2, **S ⟂ W₀ = (V, X, A)** under p₀. Here V is the volatility state, X the remaining price-generation primitives including the observation noise (E1), with their dependence on V through p₀(x | v) preserved, and A the pre-release observation activity. Independence of S from the joint vector W₀ does not by itself make V, X and A mutually independent. Their further factorization is only that of F1-a and E2, p₀(v)·p₀(x | v)·p₀(a), with any shared-activity structure that E2 permits. The random existence E is **not** part of W₀: under the informative-existence kernel it generally depends on \|S^rel_c\| and on σ_{c,s}, so S and E are generally dependent under p₀. The volatility channel V → σ(V) → X is not itself an effect of S on prices.
  - Under q(· | H), S and V are generally dependent through selection, although the parent model has no direct surprise-to-price channel. The price marginal of NS-a under q generally differs from its parent marginal (B, Lemma B2 template).
  - The structural zero is a property of the parent model, not a Null claim. No intended class is declared for NS-a, and Theorem B1 does not apply to it. The conditional signed-surprise linear result is B3-a.

### A5. Conditional law and estimand (directions OWNER APPROVED — D01, D07; text not frozen)

For every world W other than RE, define the following. This is the parent-model conditional-selection interpretation of D07, and it is not a claim about the real existence mechanism (A1):

  w_W(s, x, a) = P(H | S = s, X_W = x, A = a)

  q_W(s, x, a | H) = p_{0,W}(s, x, a)·w_W(s, x, a) / P_W(H),  with P_W(H) > 0

The estimand of world W in configuration E is:

  ΔL_{W,E}(f, a) = E_{q_W}[D_w(f, a) | H]

This is an unconditional expectation over primitives given H, with no conditioning on computational success (P1 §11.4). RE keeps the P1 §12.2 estimand ΔL^RE.

Structural results (section B):

- **Inherited worlds** (θ ≡ 0; Lemma B0): q_W(s, x | H) = p_{0,W}(s, x). This is the inherited joint law, whatever its S–X or cross-cluster dependence. It needs only E1–E4.
- **NS-b** (Theorem B1): q(s, x | H) = q(s | H)·p₀(x).
- **NS-a**: the general conditional law is

    q(s, v, x, a | H) ∝ p₀(s, v, x, a)·P(H | s, v, x, a)

  Its factorized form under F1-a, q ∝ p₀(s)·p₀(v)·p₀(x | v)·p₀(a)·P(H | ·), and any further reduction (the Lemma B2 template, section B) are **not established**. They depend on the Gate B law (O1-a). The former NS-a result on ξ^com(0) is withdrawn (D05).
- **In every case**, the activity A has posterior q(a | H) ∝ p₀(a)·g(a), which generally differs from p₀(a). A is marginalized by default (A8).

### A6. Worlds (text PENDING; directions D03, D04, D05, D08, D11 OWNER APPROVED)

**NS-b (new, mandatory, intended Null). OWNER APPROVED — GATE A SCIENTIFIC DIRECTION (D03).** NS-b is mandatory. It uses N1's surprise-independent price structure plus surprise-magnitude-dependent existence. It is an **intended Null**, not an analytically VERIFIED NULL. It joins the proposed common truth family K = 480 (A9). The kernel parameter values are not approved.

- Price structure identical to N1:
  - κ = 0 and m_CPI = m_NFP = 0;
  - Gaussian-like innovations;
  - φ_v = 0;
  - no jumps;
  - regimes off (Δv = 0, ρ_r = 1).
- Base S, with the existence kernel F3 and θ_c = β_S·|S^rel_c|.
- Every S-dependent path of P1 §12.5 is disabled (checked against the full price equation):
  - immediate response κ = 0;
  - drift kernel m_CPI = m_NFP = 0, so L_G(c) never enters;
  - no S-dependent volatility (v_c, h(k) and ψ_c are S-free in P1 §12.4);
  - no S-dependent observation noise (E1);
  - no activity mechanism coupling S and X (E2).

  Hence C = f(X, e) (F5-b).
- All 12 SPY tests.
- Truth consequences, binding under P1 §11.5 (frozen truth classification; **OWNER APPROVED, D03**):

  | Truth label | Consequence |
  |---|---|
  | VERIFIED NULL | Proceed, subject to the other requirements |
  | INCONCLUSIVE | Mandatory INCONCLUSIVE; no GO |
  | Contradictory VERIFIED ALTERNATIVE | STOP (global) |

  No post-result relabelling, retuning or truth rerun is allowed.
- The intended Null is a prospective design hypothesis. No algorithmic Null is guaranteed. Five results are kept distinct (B; IR-3), and none is strengthened beyond its stated assumptions:
  1. cluster structural independence (B, consequence 3);
  2. the pooled linear Null (B3);
  3. pooled nonlinear information, which is not excluded (B2);
  4. the finite-sample algorithmic paired-loss Null, which is not established;
  5. Monte Carlo VERIFIED NULL, which is decided only by the frozen truth rule.

**NS-a (new, isolated diagnostic). OWNER APPROVED — GATE A SCIENTIFIC DIRECTION (D04, D05, D08, D11).** *[GATE A REVISION 01 — this definition replaces the superseded common-shock proxy model.]* *[D11 FINAL REVISION — κ_NS-a = 0 and the disabled direct channels are operative requirements; the scientific purpose and the activity–volatility boundary are stated.]*

*Approved scientific requirement (D05, D08).* NS-a depends on a genuine, nonconstant **conditional-volatility** quantity: conditional uncertainty, not a realized shock magnitude. The proxy \|ξ^com_c(0)\| is not used as a substitute (D05). The D08 invariants bind every Gate B specification of NS-a:

1. a genuine conditional standard deviation σ_{c,s} controls the existence mechanism;
2. σ_{c,s} is defined with respect to an explicitly stated pre-release information set, and never retrospectively from the realized post-release outcome;
3. the volatility state is nondegenerate across the relevant calibration population;
4. the same volatility mechanism materially affects the synthetic price-generation law;
5. the existence kernel depends nontrivially on both \|S^rel_c\| and the conditional volatility;
6. the parent law states explicitly how surprises, volatility states, innovations and observation activity relate (F1-a gives the declared structure);
7. the experiment distinguishes structural effects from information induced by conditioning on existence;
8. the complete model specification and the conditional-sampling proofs are Gate B obligations.

*Structural-response isolation — OWNER APPROVED — GATE A SCIENTIFIC DIRECTION (D11).* The primary NS-a diagnostic uses

  **κ_NS-a = 0**

This is an operative structural restriction of NS-a. It is not a proposed value, an open option or a Gate B tuning parameter, and the κ = 2 of N2 and of the superseded draft is not inherited. κ = 0 alone does not remove every direct channel, so each surprise-dependent term of the P1 §12.5 price equation, and of any Gate B extension, is disabled explicitly:

| P1 §12.5 term or mechanism | NS-a under D11 |
|---|---|
| Immediate response 1[k = 0]·κ·σ_base,s·S^rel_c | **Disabled**: κ_NS-a = 0 |
| Surprise-driven drift m_G·w(k)·σ_base,s·λ_s·ρ_r·L_G(c), immediate (k = 0, if 0 ∈ 𝒲) and delayed (k ≥ 1) | **Disabled**: m_CPI = m_NFP = 0, so μ_s(k) ≡ 0 for every k ≥ 0 and L_G(c) never enters |
| Volatility: the NS-a conditional-volatility mechanism, its mapping to asset volatility, the P1 minute profile h(k) and the pre-release information set 𝓕_{c,−1} | **S-free** under p₀ (F1-a). V → σ(V) → X is the approved conditional-volatility channel, not a direct effect of S |
| Jumps and regimes | Off in the baseline (row below); S-free in any case under the P1 §12.3 exogeneity row |
| Regularizers μ_pre,c, ψ_c, u_c | S-free (P1 §12.4) |
| Observation noise | S-free (E1) |
| Pre-release activity | S-free (E2) |
| Any term added at Gate B | Must be S-free. A direct S-dependent price term would reverse D11 and needs separate prospective scientific approval |

Surprise exogeneity relative to volatility states, price innovations and observation activity is kept in the parent model (F1-a, E1, E2), i.e. S ⟂ W₀ = (V, X, A) (F5-a). *[EXOGENEITY CORRECTION 01]* This exogeneity does not extend to the random existence E, which depends on \|S^rel_c\| by design (D08.5). Genuine conditional volatility must still be nonconstant across the relevant population, materially affect price generation, affect post-release existence nontrivially, and be defined on an appropriate pre-release information set (D05, D08). Post-release existence also stays nontrivially dependent on \|S^rel_c\| (D08.5). D11 chooses no volatility law, kernel function, transition process or numerical coefficient.

*Scientific purpose (D11).* NS-a studies:

1. selection-induced surprise–volatility dependence;
2. heteroskedasticity under informative observation;
3. finite-sample predictive-procedure behaviour;
4. inference size and coverage robustness;
5. potential nonlinear or distributional information that the frozen F1 model does not necessarily capture.

NS-a is **not** designed to guarantee positive incremental population linear predictive information for signed surprise variables (B3-a). Its results are diagnostic and do not enter primary candidate selection or confirmation (D04). A future combined κ ≠ 0 structural-response/selection experiment would need separate prospective scientific approval, and is not part of this amendment.

*A separately defined diagnostic world.* NS-a is derived from the surprise-independent baseline (N1's price structure) where appropriate. It does **not** modify frozen N1 or N2.

| Component | NS-a | Status |
|---|---|---|
| Innovations, jumps, regimes, ρ_m, regularizers | Gaussian-like innovations; no jumps; regimes off (Δv = 0, ρ_r = 1); ρ_m = 0; the P1 §12.4 regularizers, as in the baseline | Carried from the superseded draft; text PENDING |
| S-dependent drift kernels | **Explicitly absent**: m_CPI = m_NFP = 0, so L_G(c) never enters, immediately or with delay | **OWNER APPROVED (D11)** |
| Volatility in price generation | The baseline volatility is replaced or extended by the NS-a conditional-volatility mechanism, which must materially affect price generation (D08.4) | Required (D05, D08). The law, scaling, transition structure, mapping to asset volatility and normalization are Gate B obligations |
| Release-minute response κ | **κ_NS-a = 0** (operative). The κ = 2 of N2 and of the superseded draft is not inherited. Together with the disabled drift and the S-free remaining terms (checklist above), every S–price dependence in NS-a is selection-induced | **OWNER APPROVED (D11)**; closes former open decision 13. Gate B may not reverse it |
| Existence kernel | F3 (NS-a row): nontrivial dependence on \|S^rel_c\| and on σ_{c,s} | Required (D08.5). Form, h, coefficients and index structure are Gate B obligations |
| Activity A | E2 retained: pre-release bits depend only on A, and A ⟂ (S, V, X) under p₀ (F1-a). Gate B may specify the activity law within these assumptions, including dependence that E2 already permits (a cluster factor shared across symbols). *[D11 FINAL REVISION — boundary corrected.]* A parent-law coupling between activity and volatility, or other price primitives, would violate the declared F1-a/E2 independence structure. It is therefore **not** a Gate B design choice: it needs a separate prospective amendment to the governing scientific assumptions (D10), with its own proofs (B, consequence 2). Dependence that arises only under q(· \| H), by conditioning within the authorized model, is not such a change | Carried; text PENDING. Changing the parent independence structure is outside Gate B (D10) |
| Tests | All 12 SPY tests; separate diagnostic family K_diag = 36 (A9) | D04 |

For reference only: the baseline already contains a nonconstant pre-release latent volatility state. In P1 §12.4, x_c ~ N(0, σ_x²) with φ_v = 0, v_c = V_max·tanh(x_c/V_max), and the innovation scale is σ_base,s·e^{v_c}·h(k). That state is one admissible candidate for the Gate B specification. **It is not chosen here.**

*Illustrative representation (D08). NOT an approved parameterization.*

  σ_{c,s} = √Var(r^latent_{c,s,0} | 𝓕_{c,−1}, V_c)

  P(E_{c,s,k} = 1 | S_c, V_c) = p(α_{s,k} + β_S·\|S^rel_c\| + β_σ·h(σ_{c,s}))

These expressions illustrate the approved constraints. **Not chosen here** (Gate B obligations within D08):

- the distribution or dynamics of V;
- the mapping from V to asset volatility;
- the volatility normalization;
- the function h;
- the numerical coefficients (β_S, β_σ, α_{s,k} and ε for NS-a);
- cluster- versus symbol-specific volatility structure;
- the content of the pre-release information set 𝓕_{c,−1}, beyond the requirement that it is explicitly stated and pre-release;
- a sampler;
- numerical certification parameters.

*Structural versus selection-induced effects (D08.7, D11).* Under D11 the parent model has no direct surprise-to-price channel. D08.7 is therefore met by design: any dependence between S and prices under q(· | H) is selection-induced, typically through the posterior S–V dependence that conditioning on informative existence creates. The channel V → σ(V) → X is not itself an effect of S. Whether a specified Gate B law has no remaining direct channel is O12. S can then carry information about price-related quantities through V (E, the four-variable example). That information may involve \|S\| without giving a nonzero population linear coefficient on signed S (B3-a, under its stated hypotheses), and it may be nonlinear or distributional. Selection-induced dependence does not by itself imply population linear predictive uplift. The NS-b conditional-independence theorem (B1) and the pooled linear Null (B3) are **not** transferred to NS-a. No intended class is declared, and NS-a is neither an intended Null nor a VERIFIED NULL.

**All existing worlds.** The kernel is θ ≡ 0, i.e. exogenous existence. Their P1 laws are unchanged (A4.1). They gain only the A4.2 extensions. RE is not conditioned on H (A4.3).

**N1.** Its guarantee (P1 §11.3) is unaffected. By Lemma B0, q = p₀ for N1. N1's own inherited assumptions then give S ⟂ (Z, Y): S ⟂ X, κ = 0 and m = 0.

### A7. Status likelihoods (text PENDING; the event H is OWNER APPROVED — D02)

Condition on having passed P0–P4. Define:

- B = {all eight K_end bits exist};
- R = {both references are valid};
- C = {the remaining coverage conditions hold}.

Then:

- P5 = Bᶜ
- P6 = B ∩ Rᶜ
- P7 = B ∩ R ∩ Cᶜ
- valid = B ∩ R ∩ C

Write:

  Q_s(θ) = Π_{k∈K_end} p(α_{s,k} + θ)

Assume E2 and E3 (with F3 in the selection worlds), and that R and C depend only on pre-release bits. Then:

| Event | Likelihood given (θ, A) |
|---|---|
| P5 | 1 − Q_s(θ) |
| P6 | Q_s(θ)·P(Rᶜ \| A) |
| P7 | Q_s(θ)·P(R ∩ Cᶜ \| A) |
| Exact valid pattern e\* | Π_{k=0}^{34} p(α_{s,k} + θ)^{e\*_k} · (1 − p(α_{s,k} + θ))^{1−e\*_k} · π_pre(e\*_pre \| A) |

The four branches P5, P6, P7 and valid sum to one. Each pair's factor is used exactly once.

The A-dependent factors are π_pre(e\*_pre | A), P(Rᶜ | A) and P(R ∩ Cᶜ | A). When A shares a cluster factor across symbols, the A-factors of all of a cluster's pairs must be integrated jointly, not pair by pair.

**NS-a.** If the Gate B kernel gives each pair (c, s) a post-release index θ_{c,s} that is a function of (S_c, V), with bits conditionally independent given it, then the pair-wise algebra above holds with θ replaced by θ_{c,s}. The pair-wise algebra itself is unchanged. Whether the NS-a kernel has that form, and whether a cluster's factors reduce to a single scalar index, are **not established**: they depend on the Gate B law (A8, O1-a).

### A8. Sampling law and certification (PENDING)

*[CORRECTION 01 — M2: the active likelihood, the treatment of activity A, and the source of the remaining primitives are now defined consistently. M4: the certification text is restated as a future requirement.]*

*[GATE A REVISION 01 — D05, D08: the former NS-a sampler proposed the joint common-shock primitive ξ^com_c(0), and its correctness rested on the withdrawn Lemma B2. Everything from "Target" to "Piecewise proposal" below now applies to NS-b only. The revised NS-a sampler is **not established** ("NS-a sampler status").]*

**Scope.** NS-b, under A4.4 (F1-b, F3, F5-b). For inherited worlds, Lemma B0 gives q_W = p_{0,W}, so no selection sampler is needed. This is checked per world, never assumed for an arbitrary inherited world. NS-a: not established (below).

**Target (NS-b).** Per cluster c, the S_c-primitives have conditional density ∝ p₀·L_c(θ_c).

**Active likelihood L_c.** L_c(θ) is the product, over the cluster's conditioned pairs, of the **θ-dependent factors only**:

| Pair | Factor in L_c(θ) |
|---|---|
| Valid pair | Π_{k=0}^{34} p(α_{s,k} + θ)^{e\*_k}·(1 − p(α_{s,k} + θ))^{1−e\*_k} |
| P5 pair | 1 − Q_s(θ) |
| P6 or P7 pair | Q_s(θ) |

The A-factors of A7 are removed **from L_c, from the target normalization and from the envelope alike**. This is valid only because, by E2 and F1-b, they depend on A alone and A ⟂ (S, X). Integrating A then leaves the θ-free constant ∫ p₀(a)·Π[A-factors] da (Theorem B1).

**Activity A** (PENDING choice; default marginalized):

- **Marginalized (default).** A is integrated analytically, as above, and is **not** generated. The simulation provides no posterior activity draws. A is not drawn from p₀(a) as if conditioning did not affect it: the posterior generally differs from the prior and must not be assumed equal.
- **Generated** (only if activity outputs are needed). Draw A from q(A | H) ∝ p₀(a)·Π_{pairs} A-factors:
  - jointly over symbols that share a cluster factor;
  - preserving the exact pre-release pattern conditioning;
  - not from p₀(a), unless the conditioning likelihood is shown to be constant with respect to activity.

**Method: prior-proposal rejection.**

1. Propose, from p₀, the full primitive vector that determines θ_c: (ζ₀, ζ₁, ζ₂) for a CPI cluster, or ζ for an NFP cluster.
2. Accept with probability L_c(θ_c)/M_c.
3. Repeat until acceptance.
4. Draw the **price** primitives X from p₀ on their own streams. This is valid for NS-b by Theorem B1, because the conditioning likelihood does not depend on X and X ⟂ S under p₀. Activity A is handled as above.

The method is exact in real arithmetic. No conditional reconstruction of the S_c-primitives is needed, because the accepted vector is complete.

**Envelope.** Partition θ's compact support into cells I_j = [l_j, u_j]. On each cell, bound every factor at the endpoint that maximises it:

| Factor | Upper bound on I_j |
|---|---|
| Observed one: p(α + θ) | p(α + u_j) |
| Observed zero: 1 − p(α + θ) | 1 − p(α + l_j) |
| P5: 1 − Q(θ) | 1 − Q(l_j) |
| P6 or P7: Q(θ) | Q(u_j) |

M_j is the product of these bounds, and M_c = max_j M_j. No log-concavity is assumed. The envelope is built for exactly the active likelihood L_c defined above.

**Piecewise proposal (optional).** Choose cell j with probability ∝ P₀(Θ ∈ I_j)·M_j. Then draw the primitives from p₀ conditional on Θ ∈ I_j, and accept with probability L/M_j.

This is permitted only where P₀(Θ ∈ I_j) has a certified evaluation and the induced total-variation error bound is documented. Otherwise the global envelope is used.

**NS-a sampler status — NOT ESTABLISHED (D05, D08.8; Gate B obligation O11).**

*Established (real arithmetic, under its stated assumptions):*

- the factor-wise envelope logic: a product of non-negative factors, each monotone in one scalar argument and bounded at the endpoint of its cell that maximizes it, dominates the product on that cell;
- the piecewise proposal weighting P₀(cell)·M_cell, which gives the correct accepted law (D);
- the treatment of NS-b and of the existing worlds wherever the stated assumptions hold (Theorem B1, Lemma B0).

*Not yet established for the revised NS-a:*

- the exact volatility-state parent law;
- the relevant full conditional posterior;
- whether a scalar likelihood reduction remains valid;
- whether the previous factorized likelihood applies;
- whether accepted proposals contain every relevant volatility and price primitive;
- whether unused primitives can be drawn from their priors. In particular, price primitives that depend on V must be drawn from p₀(x | v) at the accepted v, not from p₀(x), unless proved otherwise;
- posterior activity treatment;
- valid finite-precision numerical certification;
- positive joint conditioning probability (O2b);
- operational feasibility.

The general NS-a target is

  q(s, v, x, a | H) ∝ p₀(s, v, x, a)·P(H | s, v, x, a)

with the declared parent factorization p₀(s)·p₀(v)·p₀(x | v)·p₀(a) under F1-a. An additive scalar index, such as the D08 illustration, may be a promising sampler design. It is **not** independently certified for the revised NS-a law. If V depends across clusters, a per-cluster sampler is not valid without proof, and a joint sampler may be needed. Nothing above is presented as completed mathematics.

**Certification — NOT YET IMPLEMENTED OR VERIFIED.**

The real-arithmetic theorem is accepted: factor-wise endpoint bounds dominate L_c on each cell.

A numerical certificate for M_c is a **future requirement**. It needs one of:

- a reviewed, validated interval-arithmetic implementation; or
- a complete directed-rounding and error-bound construction.

Python documents `Decimal.exp()` as correctly rounded with ROUND_HALF_EVEN. Choosing another context rounding mode does **not** make exponential evaluation outward-rounded, so any use of `Decimal.exp()` needs an explicit enclosure argument.

The certificate must cover:

- input-argument enclosures, including cell endpoints and the α_{s,k};
- transcendental evaluation;
- multiplication and division;
- cancellation, notably 1 − Q and 1 − p;
- likelihood normalization;
- overflow and underflow;
- conversion to binary64;
- the runtime acceptance decision.

Dense grids and arbitrary floating-point safety margins are not proofs. A runtime check L > M is only a backstop, not an independent domination certificate; if it fires → STOP-INTEGRITY. **Production sampling is not authorized on an unfinished certificate.** No exact binary64 conditional law is claimed.

Under a Gate C authorization (A12), synthetic test, oracle and benchmark runs are not production sampling. The certification strategy is due at Gate B, the validated implementation at Gate C1, and the validated certificate is required at Gate D.

**Streams.** ("dgp", stage, W, E, w, "select_kernel", cluster_ordinal). Attempts are consumed sequentially within that substream and never shift other clusters or components.

**Cap.** A per-cluster attempt cap N_cap, PROPOSED and fixed before execution. If it is exceeded, world generation fails:

- NS-b and all mandatory streams: global STOP (P1 §12.0(D));
- NS-a: ND-1, predeclared diagnostic infeasibility (A10). This category is approved (D04), and it applies once NS-a's sampler and cap are specified.

No world is replaced.

### A9. Truth, cells and multiplicity (text PENDING; directions D03, D04 OWNER APPROVED)

**Common truth family (D03: proposed K = 480).** NS-b is added: K = 12 × 40 = 480 (was 444).

  t\* = t_{1−0.001/480, 49} ≈ 5.1796 (was ≈ 5.1571)

**NS-a (D04: isolated; proposed K_diag = 36).** A separate diagnostic family: K_diag = 12 × 3 = 36. This is conditional on the proposed NS-a inventory: the 12 SPY tests in each of the configurations D1, D2 and E\*-v2. Replacing the proxy with conditional volatility (D05) changes NS-a's law, not its tests or configurations, so the inventory and K_diag are unchanged.

  t\*_diag = t_{1−0.001/36, 49} ≈ 4.4150

NS-a has its own stages, `truth_nsa` and `diag_nsa`. It is excluded from:

- the common K;
- G1, G2 and G4;
- power scoring;
- candidate eligibility, selection and confirmation.

**Cells:** G1 288 (was 252); global G2 21 (was 18); partial G2 6; G4 108.

Isolation is created by this clause, not by NS-a's non-mandatory status.

(The t\* values were computed with the frozen S2 Student-t function, `t_upper_quantile(0.001/K, 49)`.)

### A10. Failure scope (text PENDING; directions D04, D06 OWNER APPROVED)

*[CORRECTION 01 — B2: the former rule treated all numerical guard events in NS-a as local diagnostic failures. It is replaced by three separate categories. The review's labels D1–D3 are written ND-1 to ND-3 here, to avoid confusion with configurations D1 and D2.]*

**Mandatory and common-family streams.** P1 §12.0(D), §15.2 and G7 are unchanged: any guard, abort or integrity failure → global STOP.

**NS-a failures fall into exactly one of three categories.** The categories ND-1, ND-2 and ND-3 are preserved as **OWNER APPROVED — GATE A SCIENTIFIC DIRECTION (D04, D06)**.

**ND-1 — Predeclared diagnostic infeasibility.** A failure that is diagnostic-specific, prospectively defined, and attributable to the diagnostic design rather than to a shared implementation defect. The only member is an exceeded NS-a sampler-attempt cap. It applies once NS-a's sampler is specified (Gate B) and its cap value fixed (Gate D). No other event is ND-1 unless it is prospectively listed here by amendment.

Required behaviour:

- abort the affected diagnostic stream: stage `truth_nsa` or `diag_nsa` for that configuration;
- preserve complete error and attempt metadata;
- never redraw or replace the failed world;
- never summarize only the completed worlds as though they represented the original unconditional target;
- mark that NS-a configuration FAILED or INCOMPLETE according to its authorized contract.

**ND-2 — Unexplained numerical failure.** Examples:

- an unexpected small-SD event (P1 §6.3);
- a condition-number or eigenvalue problem (P1 §6.6, §12.7(B));
- a solver failure;
- any guard crossing not prospectively classified as ND-1.

Required behaviour:

- record a structured failure;
- **suspend any claim that the primary result is unaffected**;
- determine, by documented investigation, whether the failure is genuinely diagnostic-specific or exposes a shared defect;
- never silently downgrade it to ND-1;
- never resume, or certify affected results, without a documented disposition under the eventual approved protocol.

**ND-3 — Confirmed shared defect or integrity failure.** Examples:

- a shared frozen-code invariant violation (fold leakage, partition or roles, target-access refusal, boundary mismatch);
- an incorrect mathematical implementation;
- provenance or hash corruption;
- a reproducibility failure (G5);
- a stream collision;
- an invalid numerical certificate.

Required behaviour: the inherited global consequence (global STOP) applies. Diagnostic isolation does **not** protect primary evidence from a shared defect.

**Scoring exclusion is not defect isolation.** NS-a stays excluded from:

- the common K;
- G1, G2 and G4;
- power scoring;
- candidate eligibility, selection and confirmation.

That exclusion means NS-a outcomes cannot rescue or alter calibration scores or verdicts. It does **not** mean NS-a cannot reveal a defect that invalidates primary evidence. ND-2 and ND-3 exist precisely for that case.

**Diagnostic timing and admission policy — OWNER APPROVED — GATE A SCIENTIFIC DIRECTION (D06).** *[GATE A REVISION 01: this replaces the former timing recommendation and decision 11.]*

1. **Prospective diagnostic-specification freeze (DSF).** Before the first primary calibration result is observed, the following are frozen as part of the C2 scientific configuration freeze (A12):
   - NS-a's complete methodology: the Gate B law, kernel, sampler, stages, outputs and reporting format;
   - its parameter values and any parameter-selection rules;
   - its diagnostic hypotheses and summaries.

   Executing NS-a later does **not** permit a later adaptive design. No NS-a parameter, hypothesis, summary or reporting choice may be selected after any primary calibration result has been observed.
2. **Execution order.** NS-a (stages `truth_nsa` and `diag_nsa`) is executed only after the primary candidate selection and the confirmatory results are frozen. It must be addressed before any access to real predictive scientific outcomes. Its execution needs an authorization that covers those stages; none is given here.
3. **No influence on the primary calibration.** NS-a outputs and failures are reported in a separate DIAGNOSTIC section with its own stage labels and K_diag. They never enter G1, G2, G4, power scoring, candidate eligibility, selection or confirmation, and they cannot retroactively select a different inference candidate (D04). ND-2 and ND-3 consequences for primary evidence are integrity consequences, not scoring inputs.
4. **Completed versus incomplete or invalid.** These are different outcomes:
   - **Completed diagnostic.** Every NS-a world of both stages, in every configuration, is generated and analysed under the frozen DSF, and no ND-1, open ND-2 or ND-3 event remains. A completed diagnostic permits the process to continue, subject to the other gates, **whether its statistical findings are favorable or unfavorable**. An unfavorable scientific result is reported and limits the robustness claims. It is not an automatic primary calibration gate failure.
   - **Incomplete or invalid diagnostic.** This is any ND-1, any ND-2 without a documented disposition, or any ND-3. No summary of the successful worlds only may replace an incomplete required experiment.
5. **Failure consequences for admission:**
   - **ND-1** blocks real-data admission, pending a separate, explicit owner risk decision. That later decision is **not** an automatic authorization to proceed, and ND-1 is never treated as valid completion;
   - **ND-2** requires investigation and a documented disposition before any reliance on primary results it may affect;
   - **ND-3** keeps its global consequences (global STOP).
6. **Prohibited.** All of the following are prohibited:
   - selecting NS-a parameters after observing primary calibration results;
   - choosing diagnostic hypotheses on the basis of calibration outcomes;
   - skipping an unfavorable diagnostic;
   - repeating the diagnostic to obtain a preferred result;
   - treating ND-1 as valid completion;
   - concealing a shared defect under diagnostic-only status.

   Whether, and under what change control, re-execution after an ND-2 or ND-3 disposition is permitted is not decided here. It falls under the eventual approved protocol.

### A11. DGP extensions under §AF (new PROPOSED parameters; values pending)

- **Window.** Latent log-returns for k = −34…34; C̃(−35) = 100; the pre-release law of P1 §12.5 applied on −34…−1; the AR(1) warm-up starts at −85, with 50 warm-up minutes.
- **Observation noise** *[CORRECTION 01 — B3: the support of the standardized noise is now stated exactly]*. For E = 1:

    C(k) = C̃(k)·exp(η·ε_{c,s}(k))

  The noise ε is defined in three steps:
  1. Z ~ N(0, 1), conditioned on |Z| ≤ c_ε (unstandardized truncation at c_ε);
  2. s(c)² = Var(Z) = 1 − 2c·φ(c)/(2Φ(c) − 1);
  3. ε = Z/s(c_ε), drawn i.i.d.

  Hence Var(ε) = 1 and **|ε| ≤ c_ε/s(c_ε)**, not c_ε. The parameters satisfy η > 0 and c_ε > 0; no values are assigned. Noise is independent of everything else (E1).

  The s(c) formula reproduces P1 §12.7(A)'s constants: c = 4 gives s(4) = 0.99946450180708 (P1: s₄ = 0.999464501807), and c = 6 gives s(6) = 0.99999996354 (P1: s₆ ≈ 0.999999963545).

  Every noise bound uses a = η·c_ε/s(c_ε) *[CORRECTION 02 — B3 residual: log-ratio and simple-return bounds are now stated separately]*:
  - a single close: |log(C/C̃)| ≤ a;
  - a two-close **log-ratio** perturbation: |log((C_j/C_i)/(C̃_j/C̃_i))| = η·|ε_j − ε_i| ≤ 2a;
  - a two-close **simple return** r = C_j/C_i − 1, with latent counterpart r̃ = C̃_j/C̃_i − 1:

      |r − r̃| ≤ (1 + r̃)·(e^{2a} − 1)

    *Derivation.* With δ = η(ε_j − ε_i), r = (1 + r̃)·e^{δ} − 1, so r − r̃ = (1 + r̃)(e^{δ} − 1). Since |δ| ≤ 2a, |e^{δ} − 1| ≤ max(e^{2a} − 1, 1 − e^{−2a}) = e^{2a} − 1. And 1 + r̃ = C̃_j/C̃_i > 0.

    The bound 2a is **not** a simple-return error bound.

  The U\* bias approximation (A12) uses Var(ε) = 1.
- **Pre-release regimes.** {normal, sparse, odd-lot-only}, where odd-lot-only means latent price movement with E = 0. The regime probabilities and the run-length law are pending.

### A12. New proof obligations

*[CORRECTION 01 — M3; CORRECTION 02 — M3 residual: the Gates A–D below are the single authoritative dependency order. They supersede the candidate header ("before DGP-SPEC-01 unless marked otherwise"), the Correction 01 Phase I–III order, and the former IR-6 proposal. The implementation no longer depends on its own benchmark.]*

| ID | Obligation |
|---|---|
| O1 | Lemma B0 and Theorem B1: the whole-event factorizations, within their world scope (inherited worlds; NS-b) |
| O1-a | *[GATE A REVISION 01]* The NS-a conditional-law factorization for the Gate B law. The Lemma B2 template (B) holds only if its hypotheses are verified. The former proxy-based Lemma B2 is withdrawn |
| O2a | Structural positivity of every θ-factor: valid-pattern factors ≥ ε^{35}; P5 factor 1 − Q ≥ 1 − (1 − ε)⁸ > 0; P6/P7 factor Q ≥ ε⁸ > 0 |
| O2b | P(H) > 0 for the **complete** event H, jointly: the A-part (every recorded pre-release pattern, Rᶜ and R ∩ Cᶜ achievable under π_pre), shared cluster factors, and all pairs together. Positive marginal or per-bit probabilities do **not** by themselves prove positive probability of the complete event. For NS-a, this is under its Gate B joint law |
| O3 | Reviewed sampling algorithm and finite-precision certificate (A8) |
| O4 | Conditional-law transfer of P1 §12.7(C)-type results to q(· \| H), uniformly over fixed valid patterns. For NS-a, the transfer must also account for the conditional change of the volatility and price marginals |
| O5 | U\* anti-concentration (irregular gaps, noise) and inverse training-SD and paired-loss moments, with tail exponent > 10. For NS-a, these hold under its conditional volatility law. **Open** |
| O6 | Positive finite closes and the extended exponent guard \|log(C/100)\| ≤ 34·B_pre + 35·B_post + η·c_ε/s(c_ε) ≤ 50. For NS-a, B_pre and B_post must bound the Gate B volatility mapping |
| O7 | The N4 exact slot-multiset floor |
| O8 | The NS-b pooled-linear-null condition (B3), under its stated assumptions |
| O9 | Timestamp-adapter equivalence (A14) |
| O10 | *[GATE A REVISION 01]* The NS-a conditional-volatility DGP. It must give a complete parent law satisfying D08.1–D08.6: the law and dynamics of V; the explicitly stated pre-release information set; nondegeneracy; a material effect on price generation; a nontrivial kernel dependence on \|S\| and σ_{c,s}; and the stated relations among S, V, X and A. *[D11 FINAL REVISION]* It must also give a price-generation equation consistent with D11: κ_NS-a = 0 and no other direct S-dependent term (A6 checklist) |
| O11 | *[GATE A REVISION 01]* The NS-a conditional sampler (A8, "NS-a sampler status"). It covers the full conditional posterior, the completeness of the accepted primitives, drawing price primitives from p₀(x \| v), posterior activity treatment, the envelope for the actual index structure, certification and feasibility |
| O12 | *[GATE A REVISION 01; D11 FINAL REVISION]* D08.7 under D11: show that the specified Gate B law has no direct surprise-to-price channel (κ_NS-a = 0, drift absent, every remaining term S-free, the declared exogeneity), so that every S–price dependence under q(· \| H) is selection-induced. If B3-a is invoked, verify its hypotheses (c) and (d) for the specified surprise law and kernel |

**Gate A — Scientific amendment approval** (this document; owner approval and amendment freeze). **D10 (OWNER APPROVED):** once formally authorized, Gate A freezes the eventual scientific contract. The Gate A scientific directions D01–D11 are approved. The amendment text, its independent review, the owner's approval of the text and the amendment freeze are still outstanding, and the freeze is not authorized. Gate A requires:
- correct scientific scope and complete, internally consistent clauses;
- explicit world scope (A4);
- correct event H (A3), world semantics (A6) and status algebra (A7, C);
- the stated structural assumptions and results: O1, O2a, O8 and the NS-b structural claims;
- the real-arithmetic envelope theorem;
- the NS-a diagnostic policy (A9–A10), including the D06 admission policy and the prospective diagnostic-specification freeze;
- the NS-a scientific invariants D08.1–D08.8 and the D11 structural-response isolation, stated as requirements and not as completed mathematics;
- exact cell accounting (A9, F);
- the pending distribution-dependent obligations, listed as such;
- explicit implementation and execution boundaries.

Gate A does **not** require an implemented sampler or a measured benchmark.

**Gate B — DGP specification and mathematical design** (DGP-SPEC-01 and MATH-01). **D10 (OWNER APPROVED):** Gate B specifies and validates the detailed DGP probability laws and the distribution-dependent proofs. It may choose mathematical details only within the Gate A invariants. Changing an invariant needs another prospective scientific amendment. Gate B requires the following mandatory downstream obligations, each proved or stated explicitly as a blocking obligation:
- complete parent and conditional laws, including the activity and run-length laws, the noise law, the extended window and kernel forms (D1/D2 design law; RE's existence patterns);
- the joint support of H (O2b);
- the NS-a conditional-volatility DGP (O10), within D08 and D11: the exact conditional-volatility law; a price-generation equation consistent with κ_NS-a = 0 and with no other direct S-dependent term; a demonstration that existence depends nontrivially on both \|S\| and conditional volatility; the exogeneity assumptions; and O12. Numerical parameters may be specified only where they do not alter the structural zero restriction of D11;
- the conditional sampler and posterior activity handling (A8; O3 design part; O11 for NS-a);
- U\* anti-concentration, the required inverse training-SD moments and the paired-loss moment conditions (O5), and the conditional-law transfer (O4);
- positive-close and exponent guarantees (O6, at the level of parameter domains);
- N4 exact multiset validity (O7, at the level of domains);
- timestamp-adapter equivalence (O9, specification);
- certified finite-precision evaluation (the proposed numerical-certification strategy, the design part of O3);
- configuration-specific envelopes (the real-arithmetic envelope proof for the specified kernels and index structure);
- parameter **domains**;
- an analytical cost and feasibility assessment.

Sampler feasibility and reproducibility (C3), the frozen scientific configuration (C2) and evidence-covered execution settings (Gate D) remain mandatory downstream obligations at their own gates.

Gate B does **not** require a completed production sampler or a measured benchmark.

**Gate C — Synthetic implementation and verification.** Only after Gate B's scientific and mathematical design approvals, and under a **limited synthetic implementation and benchmark authorization**, which is distinct from a calibration-execution authorization:

1. **C1 — Implementation and oracles.**
   - Implement the synthetic DGP and sampler.
   - Create independent synthetic oracles and validate sampling distributions.
   - Implement and validate the numerical enclosure or certification (the implementation part of O3).
   - Verify deterministic stream behaviour.
   - Run the timestamp-adapter equivalence tests (O9).

   C1 uses parameter domains and test values only.
2. **C2 — Scientific calibration-configuration freeze.**
   - Commit every scientific value: P1 §22 values, the new PROPOSED values of A13 (β_S, ε, α_{s,k}, π_pre, the regime law, η, c_ε, and the NS-a conditional-volatility law and kernel parameters specified at Gate B), the worlds, replication counts, K and the gates.
   - Freeze the NS-a diagnostic specification (DSF, A10 and D06): methodology, parameter values and parameter-selection rules, hypotheses, summaries and reporting. This happens before the first primary calibration result is observed.
   - Run the configuration-validity checks O6 (exponent guard) and O7 (N4 exact multiset).
   - Compute the certified configuration-specific envelopes.
   - Check bindings and hashes.
3. **C3 — Feasibility benchmark.** Measure sampler and pipeline performance on the frozen C2 configuration, using permitted synthetic and structural inputs only: existence patterns and statuses, never outcomes. The benchmark measures the C1 implementation; the implementation never depends on it.

The C1 and C3 runs are not production sampling.

**Gate D — Calibration-execution readiness.** Before any full calibration execution:
- every mandatory mathematical proof obligation is satisfied;
- a validated numerical certificate;
- successful synthetic oracle tests;
- independently measured sampler feasibility (C3);
- the **execution-parameter freeze**: the final attempt-cap value N_cap (its failure semantics are fixed by A8 and A10), worker counts, chunking and resources. These are computational choices that may use the C3 measurements;
- a frozen scientific calibration configuration (C2);
- verified metadata provenance and numerical guards;
- a separate calibration-execution authorization.

**No scientific retuning for feasibility.** C3 may inform only the execution parameters. If the frozen C2 configuration proves infeasible, execution is not authorized. Any scientific change needs a documented amendment and a new C2 freeze, then a new C3, all before any calibration result exists. Replication counts, mandatory worlds and gate requirements are never reduced to improve feasibility. No scientific value is ever changed after calibration outputs exist.

**Gate D execution-evidence requirement** *[CORRECTION 03]*. Before calibration authorization, the final attempt cap and execution settings must be covered by the C3 feasibility and reproducibility evidence. This requires either validation using the final settings, or a reviewed conservative bound establishing applicability, including cap-exhaustion behavior and resource feasibility. Changes outside that coverage require renewed validation before authorization. Worker-count and chunking changes must preserve the deterministic stream and reproduction contract. The final settings and supporting evidence are bound into the execution configuration; A8/A10 failure rules remain unchanged.

For independent proposals with fixed acceptance probability p, the cap-exhaustion probability per sampled cluster is

  P(cap exhausted) = (1 − p)^{N_cap}

Changing N_cap therefore changes the probability, not the rule, of a cap-exhaustion failure: global STOP in mandatory streams, ND-1 in NS-a (A8, A10). This amendment chooses no cap value, probability threshold or new sampler design.

D ≥ 21 is proved and retained. **The full U-3 proposition is not proved.** The U\* noise bias of about 2nη²/T (with Var(ε) = 1) is an unproved approximation.

### A13. Parameter status

β_S, ε, α_{s,k}, π_pre, the regime law, η, c_ε and N_cap are **new PROPOSED** values. So are the NS-a conditional-volatility law and kernel parameters, whose names and forms are a Gate B obligation (illustratively β_σ, h and the law of V; A6). They are fixed in the calibration configuration before execution: the scientific values at C2, and N_cap at Gate D. They are never tuned on AE2 results, real S or outcomes, and NS-a values are never selected after a primary calibration result is observed (A10, D06). No numerical value is approved by D01–D11. *[D11 FINAL REVISION]* κ_NS-a = 0 is an approved structural restriction (D11), not a PROPOSED or tunable value, and no Gate B or C2 value may reintroduce a direct surprise-to-price term in NS-a. The superseded proxy coefficient β_M is withdrawn (D05). Inherited P1 PROPOSED values are unchanged.

### A14. Reproducibility and provenance (text PENDING; the corrected D14 provenance is preserved under D02)

**E\*-v2 design sources** *[CORRECTION 01 — B4]*. All are D14 outputs bound by hash in the D14 result binding. Each is verified by hash, and none is recomputed:

| Role | File | SHA-256 |
|---|---|---|
| `family_ok` | `family_status.csv` | `38f8b9f1e8ec1ed9a8741f9af9449c68a97643b5f095f518dab9cf01b202144e` |
| bar validity and first-failure status | `bar_status_C.csv` | `50cb5cadc2154d50908f95e7b449bc1097db24c50a2f22653b309203e74dfc95` |
| bound panel mask `panel_ok` | `panel_eligibility.csv` | `aa7e7392ab46efc835d1d3213008792354c60cac2a612044a15ed3edd7eec450` |

Validated invariant: panel_ok = family_ok ∧ bar_valid. `family_ok` is never reconstructed by inverting this AND from `panel_ok`. No inventory rerun and no eligibility recomputation.

**Existence binding.**

- File: `existence_C.csv`, SHA-256 `8eda5a7acdc14361c21d76c4d0d08f0636700b227d8376fb14b7cb47f112ceb6`.
- Bound through the D14 result binding `metadata/research/m4v2_inventory_d14_result_binding_v1.json` (SHA-256 `0ed2cb639060448a61d187733020835bf4877b92586f748fa0ac04af280d54ae`, commit `631eeab`).
- It is **not** a member of the eight-file E\*-v2 fingerprint, which is `b2dbf70b3d256050be3a2ce84f4cdc1a0a45d61fed683999fb9c56323cf2a799`.
- Columns: `cluster_id`, `symbol`, `existence` (70 characters of 0/1 over k = −35…34).
- Its rows must equal the design-C bar-valid pairs of `bar_status_C.csv`.

**D1/D2 timestamps (representation-only).**

  τ(p, g) = τ₀ + [2(p + P) + g]·86,400 s,  with τ₀ at 13:30:00Z

Here g = 0 for NFP and 1 for CPI, and (P, V) = (80, 50) for D1 and (27, 33) for D2. Order, folds, completion, regimes and N4 are derived from (p, g) only. Exact equivalence tests are required before use.

**Unchanged.** S1/S2, seeds, and the stage labels of P1 §21.

### A15. Unchanged requirements

- H1 and Holm; both families; design C as the sole confirmatory design.
- S1/S2.
- Every gate threshold, the Wilson rules, the coverage sweep, the selection margin and confirmation.
- The existing world definitions.
- P1 §15 global semantics, except A10.
- The original M4-v1 NO GO.

### A16. Existing statistical and operational dispositions (OWNER APPROVED — GATE A SCIENTIFIC DIRECTION, D09)

*[GATE A REVISION 01: these were "deferred items (PENDING)". They are now approved prospective Gate A directions. No new statistical procedure or selectable candidate is approved.]*

| Item | Approved direction (D09) |
|---|---|
| S2-U3 | **R1:** a genuinely undefined degenerate one-sided lower bound stays undefined (S2 `None`). Report the occurrence counts and the available unconditional coverage or identification bounds. Undefined results are never replaced by fictitious numerical values. The G4 two-sided sweep is unchanged. The former proposal to report coverage conditional on availability is not part of the approved direction. It is reporting-only and PENDING |
| Candidate C | **C1:** Candidate C is diagnostic only, in prospectively specified contexts, and is never selectable. The A/B candidate-selection rules are not changed |
| U-1 | **U1-b:** a byte-identical D14 verification replay may be proposed only under a separate explicit authorization. The original single-use conflict must be formally resolved before any replay. **This decision does not authorize the replay.** No replay is initiated, and its timing is not decided here |
| U-4 | A′/B descriptive-panel contract failures stay isolated from the confirmatory Design C scientific decision when they are legitimately descriptive-specific. Shared integrity defects keep their global consequences. No descriptive failure may silently alter Design C's estimand, gate statistics or candidate selection |
| S2-U1 | Clark–West stays outside the approved inference calibration scope |
| S2-U2 | The existing refusal of unsupported QQQ-family scope is preserved. The confirmatory inference family is not silently expanded |

### A17. Route D (OWNER APPROVED — GATE A SCIENTIFIC DIRECTION, D01)

Route D is a separate, currently **unauthorized** research direction with its own random-design estimand. It is not a fallback after an unfavorable Route B outcome, and its estimand is never substituted for Route B's (D07). Any Route D work needs its own proposal and authorization.

---

## B. Whole-event factorization and pooled analysis

*[CORRECTION 01 — B1: the results are now scoped by world. Lemma B0 covers inherited worlds; Theorem B1 covers NS-b only; Lemma B2 covers NS-a.]* *[GATE A REVISION 01: the proxy-based Lemma B2 has since been withdrawn (below).]*

**Lemma B0 (inherited worlds; θ ≡ 0).** Assume E1–E4 in world W. Then every post-release factor is a constant, so:

  w_W(s, x, a) = K·g(a)

where K is constant and g(a) is the product of the A-factors. If A ⟂ (S, X_W) under p_{0,W} (E2), then:

  q_W(s, x, a | H) = p_{0,W}(s, x)·q(a | H)

So the conditional law of (S, X_W) is the inherited joint law. It may have any S–X dependence (κ, drift kernels) and any cross-cluster dependence (N3's φ_v = 0.8, CD's ρ_m = 0.1). **No S ⟂ X and no cross-cluster independence is needed.** For N1, the inherited S ⟂ X together with κ = 0 and m = 0 then gives S ⟂ (Z, Y), per cluster and jointly (P1 §11.3).

*Proof.* p_{0,W}(s, x, a) = p_{0,W}(s, x)·p₀(a), and w_W = K·g(a); normalize. ∎

**Theorem B1 (NS-b only).** Assume A4.4: F1 (F1-b), E1–E4, F3 with θ_c = β_S·|S^rel_c|, and F5-b. For every conditioned pair, the factor in w is a product of a θ-part and an A-part (A7). Then:

  w(s, x, a) = ℓ(s)·g(a)

and therefore:

  q(s, x, a | H) = q(s | H)·p₀(x)·q(a | H)

where q(s | H) ∝ p₀(s)·ℓ(s), and q(a | H) ∝ p₀(a)·g(a), which generally differs from p₀(a).

*Proof.* Each θ_c depends only on s. So the product over pairs of θ-parts is a function ℓ(s), and the product of A-parts is g(a). By F1, p₀(s, x, a) = p₀(s)·p₀(x)·p₀(a), so:

  q(s, x, a | H) ∝ [p₀(s)·ℓ(s)]·p₀(x)·[p₀(a)·g(a)]

The factor p₀(x) and the constant P(H) = (∫ p₀ℓ)·(∫ p₀g) separate. ∎

*[GATE A REVISION 01 — D05: the proxy-based Lemma B2 is withdrawn. It is replaced by a conditional template whose hypotheses are not verified for any specified NS-a law.]*

**Former Lemma B2 (NS-a, proxy version) — WITHDRAWN (D05); historical context only, no operative force.** It wrote X = (X_A, X_B) with X_A = (ξ^com_c(0))_c, and stated q(s, x_A, x_B, a | H) = q(s, x_A | H)·p₀(x_B)·q(a | H). Its conditioning variable is the superseded proxy, so it says nothing about the revised NS-a.

**Lemma B2 template (NS-a) — CONDITIONAL; NOT VERIFIED FOR ANY SPECIFIED NS-a LAW (Gate B obligation O1-a).** Suppose a Gate B law for NS-a satisfies all three of:

- (i) F1-a: p₀(s, v, x, a) = p₀(s)·p₀(v)·p₀(x | v)·p₀(a);
- (ii) E1–E4, with the pre-release factors depending on A only;
- (iii) every post-release existence factor depends on (s, v) only, and not on x. For example, σ_{c,s} is a function of V, and its pre-release information set adds no price primitive outside V.

Then w(s, v, x, a) = ℓ(s, v)·g(a), and

  q(s, v, x, a | H) = q(s, v | H)·p₀(x | v)·q(a | H),  with q(s, v | H) ∝ p₀(s)·p₀(v)·ℓ(s, v)

*Proof.* As for B1, with ℓ = ℓ(s, v), keeping p₀(x | v) inside the v-integral. ∎

The implication itself is elementary. What is **open** is whether the Gate B law satisfies (i)–(iii). If the template applies:

- S and V are generally dependent under q, through selection, although S ⟂ V under p₀.
- The price law given V is preserved as p₀(x | v). The price marginal q(x | H) = ∫ q(v | H)·p₀(x | v) dv generally differs from p₀(x), so NS-a's conditional price law differs from its parent. This is unlike NS-b (consequence 2).
- Price primitives must be drawn from p₀(x | v) at the accepted v, never from p₀(x).
- A per-cluster sampler additionally needs V_c to be independent across clusters and ℓ to factor by cluster.

If (iii) fails, w depends on x, the template does not apply, and a different factorization and sampler are required. Examples are σ_{c,s} that depends on past prices in 𝓕_{c,−1}, or on primitives outside V.

**Consequences** (items 1–4 apply to NS-b under Theorem B1):

1. S ⟂ X.
2. **The X marginal is preserved exactly.** This requires E2. If pre-release activity depended on X (for example on volatility), then w = ℓ(s)·b(x)·g(a), and q_X ∝ p₀·b ≠ p₀. Independence would survive, but the price law would change. (Codex's binary counterexample: an independent binary state X decides pre-release validity, and conditioning on validity forces X = 1.) The posterior activity distribution generally differs from its prior and must not be assumed equal. Equality is possible when the conditioning likelihood is constant with respect to activity. *[CORRECTION 02 — minor]* A is marginalized by default (A8).
3. **Within a fixed cluster.** Z_c and Y_c are functions of X and the fixed pattern (F5-b). Therefore S_c ⟂ (Z_c, Y_c). It follows that I(S; Y | Z) = 0 and ΔL\* = 0 for that cluster.
4. **Jointly over clusters.** The vector S is independent of (Z_c, Y_c)_c. This needs S ⟂ X, but not cross-cluster independence of X.

**B2. Pooled information under heterogeneous fixed designs** (NS-b). The patterns differ across clusters, so:

- q(s_c | H) differs by cluster;
- the feature–target relation E[Y | Z, cluster] can differ by cluster. For example, chain length changes U\*'s relation to latent volatility, and changes the noise bias.

So for a row drawn at random from the pooled panel, |S| can be informative about Y given Z.

*Two-slot counterexample (to a pooled nonlinear-oracle null).* Take slots J ∈ {1, 2}, each with weight ½:

- S | J = 1 is uniform on {±1}; S | J = 2 is uniform on {±3};
- Z ≡ 0;
- Y | J = 1 ~ N(0, 1); Y | J = 2 ~ N(1, 1);
- S ⟂ Y within each slot.

Then E[Y | Z, S] = 1{|S| = 3}, so the pooled oracle improvement is positive.

**No pooled oracle null is claimed for NS-b.**

**B3. Pooled linear null (a sufficient condition; NS-b only).** Assume Theorem B1 and, in addition:

- p₀ is invariant under S_c ↦ −S_c (a joint sign flip of the CPI pair; base S is a symmetric truncated normal);
- the kernel depends on |S^rel| only, and the status factors depend on θ = β_S·|S^rel| only;
- second moments are finite (all supports are bounded);
- the pooled design of (1, Z, S) has full rank.

Then E_q[S_c | H] = 0 for every cluster. Together with S_c ⟂ (Z_c, Y_c), this gives

  E[S_c] = E[S_c·Z_c] = E[S_c·Y_c] = 0

So the pooled population normal equations for the regressors (1, Z, S) are solved with a zero coefficient on S. That solution is unique under a full-rank design. The two-slot example satisfies the condition: E[S·Y] = 0.

**Algorithmic ΔL ≤ 0 is not established** for the finite-sample procedure with CV-selected λ (P1 §11.2). Frozen truth classification is required.

**B3-a. Signed-surprise linear orthogonality in NS-a (a conditional sufficient condition; D11).** *[D11 FINAL REVISION; EXOGENEITY CORRECTION 01: the primitive vector is W₀ = (V, X, A), and random existence is no longer listed among the independent primitives.]* These are conditional mathematical conclusions, not guarantees for every future NS-a parameterization.

Write W₀ = (V, X, A) for the non-surprise parent primitives of NS-a (Notation; F5-a): the volatility state V, the remaining price-generation primitives X (including the observation noise, with their dependence on V through p₀(x | v) preserved), and the pre-release activity A. The random existence E is **not** a coordinate of W₀. It is generally dependent on S under p₀, and it enters only through the conditioning likelihood P(H | s, w₀), in which every existence bit not fixed by H is integrated out.

*Fixed design and the scope of Z and Y.* The features and targets of the pooled panel use the panel-eligible pairs only (panel_ok = family_ok ∧ bar_valid; A3). Their exact 70-bit patterns are fixed at e\* by H, and the external eligibility metadata is fixed design (E4). Both are constants of the conditional experiment, not random primitive coordinates. The existence bits of bar-invalid pairs are constrained by H only through their P5/P6/P7 status events, so they remain random under q(· | H). Under the frozen panel contract they are not arguments of any feature or target. If a feature or target depended on such residual random existence bits, or on any other existence bit not fixed by H, it would not be a function of W₀ alone. B3-a would then not cover it, unless those bits were added to the argument of g and the sign invariance of their joint conditional law with S were verified separately.

Suppose a Gate B law for NS-a satisfies all of:

- (a) **no direct surprise-to-price response channel** (D11; A6 checklist). For the panel-eligible pairs, every price-only feature Z and every target Y is then a measurable function of W₀ alone, with e\* and the metadata held as constants: Z = g_Z(W₀; e\*) and Y = g_Y(W₀; e\*) (S-free);
- (b) **parent exogeneity:** p₀(s, w₀) = p₀(s)·p₀(w₀) (F1-a, E1, E2). This is S ⟂ W₀ only. It makes no mutual-independence claim among V, X and A beyond F1-a/E2, and no claim that S ⟂ E;
- (c) **joint sign symmetry of the parent surprise vector:** p₀(s) = p₀(−s) under the simultaneous sign flip of every signed surprise coordinate, with the shared CPI/Core CPI coordinates of a cluster flipped together (S_CPI and S_CORE jointly). The P1 base S has this property (B3). It must be **verified** for the surprise law that Gate B specifies for NS-a, and is not asserted here;
- (d) **sign invariance of the likelihood of the complete event H:** P(H | s, w₀) = P(H | −s, w₀), for H including the exact valid patterns and the P5, P6 and P7 status events, with every existence bit not fixed by H integrated out. This holds, for example, when every post-release existence factor depends on s only through \|S^rel_c\|, because the pattern and status likelihoods (A7, C) are functions of those factors and of the A-factors. It must be verified for the Gate B kernel and index structure;
- (e) **finite moments:** E_q[S_j²] < ∞ for every signed coordinate j, E_q[‖Z‖²] < ∞ and E_q[Y²] < ∞;
- (f) **linear-model identification:** the pooled population design of (1, Z, S) has full rank.

The conditioned law is, with P(H) > 0 (O2b),

  q(s, w₀ | H) = p₀(s)·p₀(w₀)·P(H | s, w₀) / P(H)

as a density with respect to a sign-invariant reference measure in s (Lebesgue measure, or counting measure on a sign-symmetric support).

*Claim.* q(s, w₀ | H) = q(−s, w₀ | H).

*Proof.* By (b) the parent density factors as displayed. By (c) p₀(−s) = p₀(s), and by (d) P(H | −s, w₀) = P(H | s, w₀). P(H) does not depend on s. ∎

*Consequence.* Let g be measurable with E_q[\|S_j·g(W₀)\|] < ∞. Changing variables s ↦ −s, which preserves the reference measure, gives E_q[S_j·g(W₀)] = −E_q[S_j·g(W₀)], so

  E_q[S_j·g(W₀)] = 0

For the specific products used here, (e) suffices for integrability. By Cauchy–Schwarz, E_q\|S_j\| ≤ (E_q[S_j²])^{1/2}, E_q\|S_j·Z_l\| ≤ (E_q[S_j²]·E_q[Z_l²])^{1/2} and E_q\|S_j·Y\| ≤ (E_q[S_j²]·E_q[Y²])^{1/2}. Taking g ≡ 1, g = g_{Z_l} and g = g_Y, which are functions of W₀ by (a):

  E_q[S] = 0,  E_q[S·Z] = 0,  E_q[S·Y] = 0

for every signed coordinate and cluster, and hence for the pooled panel, whose row weights are fixed by the design. The same bounds make the Gram matrix of (1, Z, S) and the cross-moments with Y finite. That Gram matrix is then block-diagonal between (1, Z) and S, and the S-component of the right-hand side is zero. The pooled population normal equations are therefore solved with a zero coefficient on S, uniquely under (f). **Under (a)–(f), the population linear coefficient on signed S is zero.**

What B3-a does **not** establish:

- It holds only under (a)–(f). It does not follow for a surprise law without verified sign symmetry, a likelihood of H that is not sign-invariant, any S-dependent volatility or price term, or a feature or target that depends on existence bits not fixed by H.
- Independence of surprise and existence: S and E are generally dependent (Notation).
- Independence of surprise magnitude and volatility after conditioning: \|S\| and V are generally dependent under q(· | H), and \|S\| may also depend on Z and Y. That selection-induced dependence is what NS-a studies (D08.5, D11). It concerns even functions of S and is not a nonzero signed-S linear coefficient.
- Absence of nonlinear predictive information: E[Y | Z, S] may depend on \|S\| (B2, two-slot example; E, four-variable example).
- Absence of distributional information.
- A guaranteed nonpositive finite-sample Ridge improvement with CV-selected λ.
- A VERIFIED NULL classification. NS-a is neither a VERIFIED NULL nor an intended Null, and no truth class is declared (D04).
- Guaranteed inference size or coverage.
- No \|S\| or other feature is added to the frozen F1 model, and S1/S2 are unchanged.
- Selection-induced dependence does not automatically imply population linear predictive uplift. B3-a gives sufficient conditions under which that uplift is absent for signed S. It is not a claim that NS-a carries no information.

## C. P5/P6/P7 likelihoods

The likelihoods are as in A7, and agree with the frozen precedence (P2 §L; `src/research/m4v2_inventory/eligibility.py`).

**Assumptions.**

- Post-release bits are conditionally independent given θ.
- Pre-release bits are independent of post-release bits given (θ, A), and depend only on A.
- R and C are functions of the pre-release bits, with the session anchor non-binding.
- P0–P4 are fixed design (E4).

**Further rules.**

- **P7 must include R.** A plain "coverage failure" probability double-counts P6 patterns. Counterexample: half the pre-release patterns have no valid reference, and the other half have valid references but insufficient coverage. Then P6 and P7 each have probability Q/2, while an unconditional coverage-failure probability of 1 would give P7 probability Q.
- A valid pair uses its exact-pattern likelihood, not P(valid).
- CPI and Core CPI share one bar status per (c, s), counted once.
- SPY and QQQ multiply given θ_c. One draw of S_c serves both symbols. The A-factors of symbols that share an activity factor are integrated jointly.
- **Reason audit flags** *[CORRECTION 01 — minor: the former claim that the flags affect only q(a | H) is withdrawn]*. In the frozen D14 `eligibility.py`, the reason string lists every failing check:
  - a P5 flag lists the missing K_end offsets (e.g. `insufficient_endpoint:5|9`). That is a finer post-release event than P5, and it would change the likelihood of S;
  - P6 and P7 flags carry pre-release information.

  Excluding the flags from H is an explicit prospective design choice, **OWNER APPROVED (D02)**. It is not a consequence of the model.
- **Monotonicity in θ:**
  - P5 decreases;
  - P6 and P7 increase, because the A-factor is constant;
  - exact-one bits increase and exact-zero bits decrease;
  - the product need not be monotone or unimodal.

## D. Sampler and certificate

The sampler is as in A8. The established statements below apply to NS-b, and to any law that satisfies their stated monotonicity and factorization assumptions. The revised NS-a sampler is **not established** (A8, "NS-a sampler status"; O11). Three steps are kept separate:

1. **Real-arithmetic proof (accepted).** Products of non-negative factor bounds give L_c ≤ M_j on each cell, for the active likelihood L_c of A8.
2. **Certified finite-precision evaluation — NOT YET IMPLEMENTED OR VERIFIED.** This is a future requirement (A8). It needs a reviewed validated interval-arithmetic implementation, or a complete directed-rounding and error-bound construction. `Decimal.exp()` is correctly rounded (ROUND_HALF_EVEN), not outward-rounded, under any context rounding mode. The runtime check L > M is a backstop, not a certificate.
3. **Feasibility.** The acceptance probability is A_c = E_{p₀}[L_c]/M_c. With the piecewise proposal, the denominator becomes Σ_j w_j·M_j, where w_j = P₀(Θ ∈ I_j).

**Why other weightings fail.** If cell j is chosen with probability ∝ w_j while acceptance uses L/M_j, the accepted law is ∝ p₀·L/M_{j(θ)}. That is biased unless every M_j is equal.

**Cost risks.**

- Up to 70 post-release bits per two-symbol cluster (35 per symbol).
- P5 factors opposing exact-one factors.
- Posterior mass near support edges, where the prior density vanishes.
- Real patterns that sit in the parent's tails.

No rate is claimed. Feasibility is decided by the Gate C3 benchmark (A12), run under a separate limited synthetic authorization on synthetic and structural inputs only. No AE2 result and no real S is used.

**Withdrawn claims.** Global log-concavity of the likelihood for ε > 0 is withdrawn. Counterexample: ε = 0.01 and L(θ) = p(θ − 8)·p(−θ), which gives L(−20) ≈ 9.90e-3, L(4) ≈ 7.63e-4 and L(28) ≈ 9.90e-3, so L is not even quasi-concave. Any unconditional O(1/n_θ) acceptance-rate claim is also withdrawn.

## E. NS-a isolation and failure semantics

*[GATE A REVISION 01 — D04, D05, D06, D08.]*

- **Variable (D05, D08).** NS-a's existence depends on a genuine, nonconstant conditional standard deviation σ_{c,s}, defined on an explicitly stated pre-release information set (A6). The former proxy |ξ^com_c(0)| is superseded, and has no operative force. It was a realized release-minute shock magnitude, which D08.2 also excludes. The cost of the revised mechanism is acknowledged: NS-a's index may become multidimensional or symbol-specific and coupled to the price law. That is why its sampler and factorization are Gate B obligations (O1-a, O10, O11).
- **Estimand.** ΔL^{NS-a}_E = E_q[D | H] under the joint |S|-and-conditional-volatility kernel, with κ_NS-a = 0 and no other direct surprise-to-price channel (D11). It has no Null guarantee, and it is not designed to guarantee positive incremental population linear predictive information for signed surprises. The scientific purpose is stated in A6 (D11). Under the hypotheses of B3-a, the population linear coefficient on signed S is zero; nonlinear information and finite-sample behaviour are not excluded.

  Codex's four-variable counterexample shows why; U can be read as a volatility state. Let S ∈ {0, 1}, U ∈ {1, 2}, V ∈ {1, 2} and W ∈ {−1, 1} be independent, and let

    P(E = 1 | S, U) = p(b·[S + (U − 1) − 1]),  with b > 0

  The cross-product ratio of the selection probabilities is 4a(1 − a) < 1, where a = p(−b). So conditioning on E = 1 makes S and U dependent. Now let M = e^{tUV} − 1 and Y = e^{tVW} − 1, with t > 0. Then S helps predict Y given M, through V, even though W is structurally independent of S. *[D11 FINAL REVISION]* Here S ∈ {0, 1} plays the role of a surprise magnitude such as \|S\|; the example shows selection-induced information, not a nonzero signed-S linear coefficient under the B3-a hypotheses.
- **Outputs**, all labelled DIAGNOSTIC:
  - truth estimates with t\*_diag;
  - per-test marginal rejection rates for candidates A and B;
  - Holm rejection rates;
  - coverage counts.
- **Scope and failures (D04, D06):** as in A9–A10. The categories are:
  - ND-1, predeclared diagnostic infeasibility; it blocks real-data admission pending a separate owner risk decision;
  - ND-2, unexplained numerical failure; it suspends any claim that the primary result is unaffected, and needs a disposition before reliance;
  - ND-3, shared defect; global STOP.

  Exclusion from scoring is not defect isolation. The timing, the prospective diagnostic-specification freeze and the admission policy are in A10.
- **Rejected alternative (shared scope; D04). Kept for traceability only, with no operative force.** NS-a would join the common family, giving K = 516 and t\* ≈ 5.2005, which shifts every mandatory label threshold. Its guard failures would then STOP the whole calibration.

## F. Calibration accounting

**World counts by stage.**

| Stage | Original unique worlds | + NS-b (mandatory) | + NS-a (isolated) |
|---|---|---|---|
| tune_nb / tune_pn / tune_pw | 30,000 / 30,000 / 15,000 (450,000 / 630,000 / 315,000 runs) | 0 | 0 |
| truth | 740,000 | +60,000 | `truth_nsa` +60,000 |
| select | 240,000 | +30,000 | — |
| cov_select | 18,000 | 0 | — |
| power | 36,000 | 0 | — |
| confirm_size | 240,000 | +30,000 | — |
| confirm_cov | 18,000 | 0 | — |
| re / diag (CD) | 10,000 / 6,000 | 0 | — |
| diag_nsa | — | — | +30,000 (R = 10,000 × 3, PENDING) |
| repro (runs only) | 2,400 | +300 | +300 |
| **Unique worlds** | **1,383,000** | **1,503,000** | **1,593,000** |
| **Pipeline runs** | **2,705,400** | **2,825,700** | **2,916,000** |

**Truth family and cells.**

| Quantity | Original | + NS-b (D03: proposed primary family) | NS-a in common family (rejected alternative, D04; traceability only) |
|---|---|---|---|
| Classified pairs | 37 | 40 | 43 |
| K | 444 | 480 | 516 |
| t\* | ≈ 5.1571 | ≈ 5.1796 | ≈ 5.2005 |
| G1 / global G2 / partial G2 / G4 cells | 252 / 18 / 6 / 108 | 288 / 21 / 6 / 108 | 288 / 21 / 6 / 108 |

The original 37 pairs are 12 × 3 + 1: twelve world types across three configurations, plus RE on D1.

Replacing the NS-a proxy with conditional volatility (D05) changes no world count, run count, K, t\* or cell count above. NS-a's sampler cost under the revised law is unknown. It is assessed analytically at Gate B and measured at C3, and replication counts and gates are never reduced to ease it (A12).

## G. Unresolved proof obligations

- **O1–O12** (with O2 split into O2a and O2b, and the NS-a part of O1 split off as O1-a), in the authoritative Gate A–D order of A12:
  - Gate A: O1, O2a, O8;
  - Gate B: O1-a, O2b, O4, O5, O10, O11 (design), O12, and the design part of O3;
  - Gate C: the implementation part of O3 and of O11 (C1), O9 (C1), O6 and O7 (C2);
  - Gate D: all satisfied.
- **New with Gate A Revision 01** (because the NS-a shock proxy was replaced):
  - O1-a: the NS-a conditional-law factorization (the Lemma B2 template);
  - O10: the complete NS-a conditional-volatility DGP under D08;
  - O11: the NS-a conditional sampler;
  - O12: separating structural from selection-induced effects.

  O2b, O4, O5 and O6 also gain NS-a-specific content (A12).
- **Numerical certification** of the envelope: not yet implemented or verified (A8, D). The strategy is due at Gate B, the validated implementation at Gate C1, and the certificate is required at Gate D.
- **Retained from earlier reviews:**
  - D ≥ 21 (proved);
  - U\* anti-concentration and inverse-SD moments (open);
  - positive closes and the exponent guard, with noise bound η·c_ε/s(c_ε);
  - the N4 exact slot multiset;
  - timestamp equivalence;
  - the `existence_C.csv` binding.
- **Directions approved, details downstream (D09):** S2-U3 (R1), U-1 (U1-b; the replay is not authorized), U-4, S2-U1, S2-U2 and the scope of Candidate C (C1). See A16.

## H. Owner decision sheet

*[GATE A REVISION 01: the Gate A scientific directions are OWNER APPROVED (D01–D10; see the Gate A Research-Owner Decision Record). The former pending decisions are disposed of below, and only the decisions in H.2 remain open. The amendment text itself is not approved.]* *[D11 FINAL REVISION: former open decision 13 (κ in NS-a) is closed by the owner-approved D11 and moved to H.1.]*

**H.1 Disposition of the former decisions 1–13.**

| # | Former choice | Disposition | Approved direction | Latest safe boundary of any remaining detail |
|---|---|---|---|---|
| 1 | Primary architecture | **OWNER APPROVED (D01)** | Route B primary, with the fixed-design conditional law | — |
| 2 | §AF.2 reading | **OWNER APPROVED (D07)** | Parent-model conditioning, q(· \| H) ∝ p₀·P(H \| ·). This is not a claim about the real mechanism or about all selection mechanisms | — |
| 3 | Mandatory selection world | **OWNER APPROVED (D03)** | NS-b mandatory, intended Null, K = 480 | NS-b parameter values: C2 |
| 4 | Joint surprise–move selection | **OWNER APPROVED (D04)** | NS-a is diagnostic, not gated | — |
| 5 | NS-a scope | **OWNER APPROVED (D04)** | Isolated, K_diag = 36, ND-1/ND-2/ND-3. The shared alternative (K = 516) is rejected | — |
| 6 | Event H | **OWNER APPROVED (D02)** | Patterns + P5–P7 statuses; P0–P4 and external eligibility metadata are fixed design; no reason flags; RE not conditioned | D1/D2 design law: Gate B |
| 7 | Kernel family | **Still open (H.2)**, constrained by D03 (NS-b) and D08 (NS-a) | — | Gate B (DGP-SPEC-01) |
| 8 | §AF.2 move-volatility (IR-1) | **OWNER APPROVED (D05, D08): option (2)**, a genuine conditional-volatility mechanism. Option (1), the common-shock proxy, is **rejected** | Requirements D08.1–D08.8 (A6) | Law and form: Gate B |
| 9 | Sampler, certificate and cap | **Still open (H.2)** | Cap failure semantics as in A8 and A10 | Gate B / C1 / D |
| 10 | Route D | **OWNER APPROVED (D01)** | Separate, currently unauthorized direction; not a fallback | Its own authorization |
| 11 | NS-a timing and admission | **OWNER APPROVED (D06)** | A10 policy, including the prospective diagnostic-specification freeze | DSF: C2 |
| 12 | Activity A | **Still open (H.2)** | — | Gate B (DGP-SPEC-01) |
| 13 | Release-minute response κ in NS-a (opened in Gate A Revision 01) | **OWNER APPROVED (D11). CLOSED** | κ_NS-a = 0, with every other direct surprise-dependent price-response channel disabled (A6 checklist). A κ ≠ 0 experiment needs separate prospective scientific approval | Gate B: the price-generation equation consistent with κ = 0 (O10), O12. Gate B may not reverse the structural zero |

**H.2 Decisions still open (PENDING; none adopted here).**

| # | Choice | Current proposal | Constraint from approved directions | Required proof | Latest safe boundary |
|---|---|---|---|---|---|
| 7 | Kernel family | NS-b: bounded logistic with cluster scalar θ_c = β_S·\|S^rel_c\| (A4.4). NS-a: no proposal | NS-b intended Null (D03); NS-a depends nontrivially on \|S\| and σ_{c,s} (D08.5) | O1, O1-a, O3, O11 | Gate B (DGP-SPEC-01) |
| 9 | Sampler, certificate and cap | NS-b: global-envelope rejection; piecewise only with certified weights; the certificate is a future requirement (A8). NS-a: not established | Cap → global STOP (mandatory streams) or ND-1 (NS-a); no scientific retuning for feasibility (A12) | O3, O11, C3 | Gate B (design); Gate C1 (validated implementation); Gate D (certificate, final N_cap value) |
| 12 | Activity A | Marginalized (default; no posterior activity draws). Alternative: generated from q(A \| H) | E2 retained in every world, including NS-a (A6). A parent-law coupling of activity with volatility or other price primitives is outside this decision and needs a separate prospective amendment (A6, D10) | O1, O1-a | Gate B (DGP-SPEC-01) |

The D09 dispositions (S2-U3 R1, Candidate C C1, U-1 U1-b, U-4, S2-U1, S2-U2) are approved directions (A16). These remain PENDING with the amendment text: the timestamp adapter (A14), and the existence binding and B4 provenance sources (A14). D02 preserves the corrected provenance.

## I. Next validation gates

*[CORRECTION 02 — M3 residual: the workflow now follows Gates A–D of A12 and has no cycle.]*

*[GATE A REVISION 01 — D06, D10: steps 1–2 are updated, the DSF is added to C2, and steps 12–13 are added for NS-a and real-data admission.]*

**Gate A — scientific amendment approval:**
1. The owner's Gate A scientific directions D01–D11: **OWNER APPROVED**. They were communicated in the conversation and are pending incorporation into a formally frozen repository artifact. This step covers the former decisions 1–6, 8, 10, 11 and 13 (D11).
2. The amendment draft is revised for the approved directions only (Gate A Revision 01; then the D11 Final Revision, this version).
3. Independent scientific revision review of the revised amendment: the incorporation of D01–D10, the NS-a conditional-volatility requirement, the withdrawn NS-a claims, the preservation of NS-b and K = 480, the D06 policy, the Gate A–D boundaries, the consistency of A10 with P1 §15, and the A9 counts. Completed by Codex: "OWNER DECISION REQUIRED" on κ in NS-a, resolved by D11. Then a final targeted scientific verification of the D11 incorporation, the κ = 0 channel isolation, the NS-a scope, the B3-a qualifications, the activity–volatility boundary, the closure of decision 13, and the preservation of D01–D10, NS-b and the frozen identities. Completed by Codex: D11 correct; one exact correction required (random existence versus fixed design in F5-a and B3-a), applied by Exogeneity Correction 01. Then a final bounded independent check of that correction. ← **next review gate**
4. Owner approval of the amendment text and amendment freeze. **Not authorized here.**

**Gate B — DGP specification and mathematical design** (D10: details only within the Gate A invariants):

5. DGP-SPEC-01: open decisions 7 and 12; the NS-a conditional-volatility DGP within D08, with a price-generation equation consistent with D11 (O10); the A11 functional forms; the D1/D2 design law and RE's existence patterns; parameter domains; the sampler specification (O11 for NS-a); the certification strategy; an analytical cost assessment.
6. MATH-01: O1-a, O2b, O4, O5, O12 and the design part of O3, each proved or stated as a blocking obligation. Then independent review and design approval.

**Gate C — synthetic implementation and verification** (limited synthetic authorization):

7. C1: synthetic DGP, sampler, independent oracles, validated certification (the implementation part of O3), deterministic streams, O9. Orchestration and deterministic gate tests (G5) on synthetic inputs.
8. C2: scientific calibration-configuration freeze, with O6, O7, certified envelopes, K and hashes. It includes the prospective NS-a diagnostic-specification freeze (DSF; A10, D06), before the first primary calibration result is observed.
9. C3: feasibility benchmark of the C1 implementation on the frozen C2 configuration (synthetic and structural inputs only).

**Gate D — calibration-execution readiness:**

10. Execution-parameter freeze (N_cap value, workers, chunking, resources), informed by C3. Every mandatory proof satisfied; validated certificate; verified provenance and guards. The freeze must also satisfy the Gate D execution-evidence requirement (A12):
    - the final settings are covered by the C3 feasibility and reproducibility evidence on the frozen C2 configuration, either by validation with those settings or by a reviewed conservative bound covering cap exhaustion, P = (1 − p)^{N_cap}, and resources;
    - settings outside that coverage need renewed validation;
    - worker count and chunking preserve deterministic streams and reproduction;
    - a cap change cannot silently alter failure behavior, because the A8/A10 rules are unchanged;
    - any scientific parameter change needs prospective change control, a new C2 freeze and a new C3.

    Settings and evidence are bound into the execution configuration.
11. A separate calibration-execution authorisation. **None is authorised here.**

**After the primary calibration (D06; nothing here is authorized):**

12. NS-a diagnostic execution (`truth_nsa`, `diag_nsa`), only after the primary candidate selection and confirmatory results are frozen, under the frozen DSF and an authorization that covers those stages. Its outputs are reported separately and never feed back into the primary calibration (A10).
13. Real-data admission (any access to real predictive scientific outcomes) requires NS-a to have been addressed under A10:
    - a completed diagnostic, favorable or unfavorable, permits continuation subject to the other gates;
    - ND-1 blocks admission pending a separate, explicit owner risk decision, which is not an automatic authorization;
    - ND-2 needs a documented disposition before reliance on affected primary results;
    - ND-3 → global STOP.

    No successful-world-only summary replaces an incomplete diagnostic.

---

## Independent Review Issues — Owner Approval Pending

These issues were raised for review. Annotations above that refer to them are marked **[MATERIALIZATION NOTE]** (from the first materialization) or **[CORRECTION 01]** (from the targeted correction). Correction 01 repaired the operative clauses for IR-3 to IR-6. The sections below now agree with those clauses.

*[GATE A REVISION 01]* The scientific decisions behind IR-1 and IR-4 have been made by the owner's approved Gate A directions (D04, D05, D06, D08). This document makes no scientific decision of its own. The amendment text remains pending owner approval.

### IR-1: Move-volatility compliance — **RESOLVED BY OWNER DIRECTION (D05, D08): GENUINE CONDITIONAL VOLATILITY; THE PROXY IS REJECTED**

*[GATE A REVISION 01]* The owner chose option (2) below, in the form of a genuine, nonconstant conditional-volatility mechanism (A4.4, A6). Option (1), the common-shock proxy, is rejected (D05). The text below up to "Status" is the historical analysis and has no operative force. Under D08.2, the volatility quantity is defined on a pre-release information set, so candidate readings 1, 3 and 4 below are realized post-release quantities and are excluded. Reading 2, the latent volatility state, is compatible in kind, but it is not chosen (Gate B). The example |ℓ_s(0)| in option (2) is likewise a realized post-release outcome and is excluded.

P2 §AF.2 says that "post-release existence increases with the volatility of the move and with |S|".

NS-a uses |ξ^com_c(0)|, the absolute standardized common innovation at the release minute. That is a dimensionless shock magnitude. It differs from four candidate readings of "volatility of the move":

1. the asset's realised release-minute log-return magnitude |ℓ_s(0)|, which also includes κσS^rel, e^{v_c}, h(0), the asset-specific shock ξ^s(0) and u_c;
2. the latent volatility state v_c;
3. realised volatility over post-release minutes;
4. the asset-specific movement.

**It is not established that the proxy satisfies §AF.2.** The proxy is not relabelled as volatility. No literal satisfaction of §AF.2 is claimed.

*[CORRECTION 01 — M1]* There are two mutually exclusive prospective choices (H, decision 8):

1. Amend the operational definition explicitly, to permit the common-shock proxy |ξ^com_c(0)|.
2. Specify a literal volatility- or move-dependent mechanism, for example |ℓ_s(0)|. This makes θ symbol-specific and dependent on X, so it requires additional probability-law and sampling obligations: a multidimensional sampler, and a replacement for Lemma B2.

This choice is **separate** from the decision to make NS-a diagnostic rather than mandatory (H, decision 4). Status: **resolved by owner direction**. The conditional-volatility mechanism is approved (D05, D08), and NS-a is diagnostic (D04). Its law and form are Gate B obligations (O10, O11).

### IR-2: Completeness of the conditioning event H — **VERIFIED; no transcription fix**

The source report's A3 contains all four components:

- exact patterns for V;
- ⋂_{I₅} P5;
- ⋂_{I₆} P6;
- ⋂_{I₇} P7.

The P5 intersection was present in the source, so the omission noted in review must have arisen in a relayed copy. This file reproduces the full expression. No scientific change was made.

The scientific choices about H:

- P0–P4 treated as fixed design (E4): **OWNER APPROVED (D02)**;
- exclusion of the reason flags: **OWNER APPROVED (D02)**;
- the D1/D2 design law: Gate B obligation.

### IR-3: Scope of F1–F5 and cross-cluster independence — **REPAIRED IN THE OPERATIVE CLAUSES (Correction 01, B1)**

The candidate draft's universal F1 asserted that X is "independent across clusters (requires φ_v = 0)". Correction 01 replaced it with the scoped clauses A4.1–A4.4, A5, Lemma B0, Theorem B1 and Lemma B2:

- inherited world laws are preserved, including N3's φ_v = 0.8 and CD's ρ_m = 0.1;
- the §AF extensions are specified separately;
- RE is excluded from H;
- F1, F3 and F5 apply to NS-b and NS-a only.

The scope adoption itself remains **PENDING OWNER APPROVAL** with the rest of the amendment. What each conclusion needs:

| Conclusion | Needs |
|---|---|
| Lemma B0 for inherited worlds (q_W = p_{0,W} in (S, X_W)) | Only A ⟂ (S, X_W) and E1–E4. No S ⟂ X and no cross-cluster independence |
| B1 for NS-b (q(s, x \| H) = q(s \| H)·p₀(x)) | S ⟂ X ⟂ A; w depends on s only through the θ_c; S_c independent across clusters (true under P1 §12.3). No cross-cluster independence of X |
| Per-cluster factorization of q(s \| H), used by the sampler | Independence of the S_c across clusters, and the cluster-wise product form of w |
| NS-a per-cluster sampling | *[GATE A REVISION 01]* **Not established.** The former row (ξ^com_c(0) independent across clusters; φ_v irrelevant) is withdrawn with the proxy (D05). Now that volatility enters the kernel, volatility dynamics are **relevant**. Per-cluster sampling would need, at least, the Lemma B2 template hypotheses, V_c independent across clusters and ℓ factoring by cluster. Otherwise a joint sampler is required (O1-a, O11) |
| Cluster-level structural independence S_c ⟂ (Z_c, Y_c) (NS-b) | S ⟂ X and the price structure free of S (κ = 0, m_G = 0); the fixed design |
| Pooled linear null (B3) | Cluster-level independence plus sign symmetry, E_q[S_c \| H] = 0. No cross-cluster independence of X |
| Pooled nonlinear information (B2) | Depends on the fixed-design slot structure. Not excluded; no claim |
| Finite-sample algorithmic Null | **Not established** for any world |
| Monte Carlo VERIFIED NULL | Determined only by the frozen truth rule (P1 §11.4–§11.5) |

Correction 01 deleted the φ_v = 0 clause from F1. NS-b inherits φ_v = 0 and ρ_m = 0 from its N1 base (F1-b). *[GATE A REVISION 01]* NS-a keeps ρ_m = 0. Its volatility dynamics are a Gate B obligation and are not inherited from φ_v = 0 (F1-a).

### IR-4: Diagnostic isolation of NS-a — **OWNER APPROVED DIRECTION (D04, D06); TEXT PENDING**

**Why an exception is needed.** The inherited rules are:

- P1 §12.0(D): any guard firing in any world of any stream aborts the stream, and calibration STOPs;
- P1 §15.2 and G7: zero aborts in every stream and stage.

Including NS-a's labels in the common K would change t\* for every mandatory label. So isolation needs explicit exceptions.

*[CORRECTION 01 — B2: this section now agrees with the operative A10. The former treatment of all NS-a numerical guard events as local diagnostic infeasibility is withdrawn.]*

**Basis for each proposed exception.**

- **ND-1, predeclared diagnostic infeasibility.** Only an exceeded, approved NS-a sampler-attempt cap, whose role and failure rule are fixed in advance. The basis is infeasibility of the NS-a conditional law, which is a property of the diagnostic design and not of shared code.
  - The affected diagnostic stream aborts.
  - Metadata is kept.
  - No world is redrawn or replaced.
  - Completed worlds are never summarized as the unconditional target.
  - NS-a for that configuration is marked FAILED or INCOMPLETE.
- **ND-2, unexplained numerical failure.** This covers small-SD, condition-number or eigenvalue, solver, and unclassified guard events.
  - There is **no** automatic local treatment. Such an event may expose a shared defect of the frozen procedure.
  - It is recorded in structured form.
  - It **suspends any claim that the primary result is unaffected**, and requires a documented disposition under the eventual approved protocol.
- **ND-3, confirmed shared defect or integrity failure.** The inherited global STOP applies. These are shared computation, numerical implementation or data-integrity defects, never diagnostic infeasibility.
- **Separate truth family (K_diag).** The basis is that NS-a has no intended class, so it must not alter the thresholds for mandatory labels.

**Preventing influence on the primary calibration.**

- NS-a uses distinct stage labels and stream keys.
- Its outputs never enter G1, G2, G4, power scoring, eligibility, selection or confirmation.
- Its K is separate.

This is **exclusion from scoring**. It is not, and cannot be, protection against a shared defect that NS-a reveals (ND-2, ND-3).

**Timing and admission — OWNER APPROVED (D06); operative text in A10.** *[GATE A REVISION 01: this replaces the former recommendation and open decision 11.]*

- NS-a runs only after the primary candidate selection and confirmatory results are frozen (P1 §14 step 9), and it must be addressed before any access to real predictive scientific outcomes. This is compatible with the frozen order, because no primary decision consumes NS-a outputs.
- Its methodology and parameter-selection rules are frozen prospectively at C2, before the first primary calibration result is observed (DSF).
- A completed diagnostic permits continuation whatever its findings, and unfavorable findings are reported and limit robustness claims.
- ND-1 blocks real-data admission pending a separate, explicit owner risk decision.
- ND-2 needs a documented disposition before reliance on potentially affected primary results.
- ND-3 → global STOP.

### IR-5: Sampler certification — **REAL-ARITHMETIC THEOREM ACCEPTED; NUMERICAL CERTIFICATION NOT YET IMPLEMENTED OR VERIFIED**

*[CORRECTION 01 — M4: the operative A8 and D now state certification as a future requirement, in agreement with this section.]*

**Accepted.** The real-arithmetic statement: products of factor-wise endpoint bounds dominate L on each cell, without monotonicity of the product and without log-concavity.

**Not established.** Numerical certification. Python's Decimal context rounding modes (ROUND_CEILING, ROUND_FLOOR) direct the basic arithmetic operations. They do **not** by themselves give directed bounds for transcendental functions. The library documents `Decimal.exp()` as correctly rounded using ROUND_HALF_EVEN, so an enclosure of ±1 ulp rests on that documented correct-rounding property of the implementation. That property must itself be validated, or replaced.

Before implementation, the following is required:

- an explicit validated rounding or error-analysis scheme. It must cover input-argument enclosures, transcendental evaluation, multiplication and division, cancellation (1 − Q, 1 − p), likelihood normalization, overflow and underflow, conversion to binary64, and the runtime acceptance decision;
- for example, a reviewed validated interval library, or a complete written error analysis checked independently;
- at runtime, any computed L > M is a backstop only → STOP-INTEGRITY. It is not a domination certificate.

Production sampling is not authorized on an unfinished certificate.

No exact binary64 conditional law is claimed. The algorithm is exact in real arithmetic. The float realisation differs through floating-point evaluation of the acceptance ratio, and must be described that way.

*[GATE A REVISION 01]* The accepted real-arithmetic theorem covers the NS-b likelihood, and any law that satisfies its stated monotonicity and factorization assumptions. Its application to the revised NS-a law is **not established** (A8, O11).

### IR-6: Order of proof and execution gates — **REPAIRED IN THE OPERATIVE CLAUSES (Correction 01 and Correction 02, M3)**

The candidate draft's A12 wording ("before DGP-SPEC-01 unless marked otherwise") conflicted with the gate sequence in section I. Correction 01 introduced a Phase I–III order. That order still placed the feasibility benchmark before implementation, which is a cycle. Correction 02 replaced it with the authoritative **Gates A–D** of A12, and aligned section I, section G and the decision sheet:

- O1, O2a and O8 at Gate A;
- O2b, O4, O5 and the design part of O3 at Gate B;
- the implementation part of O3 and O9 at Gate C1;
- O6 and O7 at Gate C2;
- the benchmark at Gate C3;
- all obligations satisfied at Gate D.

The implementation never depends on its own benchmark. The table below is kept for traceability only. **A12 governs.**

**Former proposed order (superseded by A12).**

| Stage | Items |
|---|---|
| (i) Amendment-level review, before the amendment freeze | Structural results that need only F1–F5 and A7: O1 (B1), O8 (B3), the status-likelihood algebra (C), the real-arithmetic envelope theorem, and the A9 accounting. O2 at the structural level: which statuses are achievable, given any π_pre with probabilities in (0, 1) |
| (ii) DGP-SPEC-01 | The laws π_pre, the regime and run-length law, noise, the window, kernel forms and parameter ranges |
| (iii) MATH-01, after DGP-SPEC-01 | O3 (certification scheme and error analysis), O4 (uniform transfer), O5 (U\* anti-concentration and inverse-SD moments), and O9 (adapter equivalence proofs and tests) |
| (iv) Calibration configuration freeze | O6 (exponent guard, from parameter values), O7 (N4 exact multiset), certified envelopes for every conditioned cluster, K recomputed, hashes |
| (v) Before calibration execution | The metadata-only sampler benchmark, G5 dry runs, the U-1 replay (if U1-b is chosen), and a separate execution authorisation |

Still open throughout:

- U-3 (O5 and O4);
- the NS-a obligations O1-a and O10–O12, and open decisions 7, 9 and 12 (H.2). Former decision 13 is closed by D11.

*[GATE A REVISION 01]* The following have owner-approved directions:

- S2-U3 (R1), U-1 (U1-b; the replay is not authorized), U-4, S2-U1, S2-U2 and the Candidate C scope (C1) (D09, A16);
- the NS-a diagnostic scope (D04, IR-4);
- the NS-a structural-response isolation, κ_NS-a = 0 (D11, A6).

---

## Approval record (placeholders)

The owner approvals (D01–D11) were communicated in the conversation and are pending incorporation into a formally frozen repository artifact. No approval timestamp, signature or commit identity is recorded.

| Item | Status |
|---|---|
| Route B as primary architecture; Route D separate and unauthorized (D01) | OWNER APPROVED — GATE A SCIENTIFIC DIRECTION |
| Parent-model conditional-selection interpretation of P2 §AF.2 (D07) | OWNER APPROVED — GATE A SCIENTIFIC DIRECTION |
| NS-b mandatory inclusion; intended Null; K = 480 (D03) | OWNER APPROVED — GATE A SCIENTIFIC DIRECTION |
| NS-a diagnostic isolation; K_diag = 36; ND-1/ND-2/ND-3 failure categories and the exceptions to global STOP (A10) (D04) | OWNER APPROVED — GATE A SCIENTIFIC DIRECTION |
| NS-a timing, the prospective diagnostic-specification freeze and the real-data admission policy (D06) | OWNER APPROVED — GATE A SCIENTIFIC DIRECTION |
| §AF.2 move-volatility: genuine conditional volatility; the proxy is rejected (D05, D08 invariants) | OWNER APPROVED — GATE A SCIENTIFIC DIRECTION |
| NS-a conditional-volatility law, kernel form, h, coefficients, index structure, sampler | GATE B OBLIGATION — NOT CHOSEN |
| NS-a structural-response isolation: κ_NS-a = 0 and every other direct surprise-to-price channel disabled; former decision 13 closed (D11) | OWNER APPROVED — GATE A SCIENTIFIC DIRECTION |
| A combined κ ≠ 0 structural-response/selection experiment | NOT AUTHORIZED — needs separate prospective scientific approval |
| Parent-law activity–volatility coupling in NS-a | OUTSIDE GATE B — needs a separate prospective amendment to the governing assumptions (D10) |
| Conditioning event H; exclusion of reason flags; RE not conditioned (D02) | OWNER APPROVED — GATE A SCIENTIFIC DIRECTION |
| World scope of A4 (inherited laws preserved) | PENDING OWNER APPROVAL (with the amendment text) |
| Activity A marginalized vs generated (open decision 12) | PENDING (Gate B) |
| Existing dispositions R1, C1, U1-b, U-4, S2-U1, S2-U2 (D09) | OWNER APPROVED — GATE A SCIENTIFIC DIRECTION; the D14 replay is NOT AUTHORIZED |
| Gate A / Gate B separation (D10) | OWNER APPROVED — GATE A SCIENTIFIC DIRECTION |
| Numerical certification method | FUTURE REQUIREMENT — NOT IMPLEMENTED OR VERIFIED |
| Existence kernel and parameter families (open decision 7) | PENDING (Gate B) |
| Any parameter values | NOT PROPOSED IN THIS DRAFT |
| Methodology amendment text as a whole | PENDING INDEPENDENT REVIEW, OWNER APPROVAL AND FREEZE — NOT APPROVED, NOT FROZEN |
| Calibration execution, NS-a execution, real-data admission | NOT AUTHORIZED |

---

## Correction log — Correction 01 (M4-v2-S3-CLAR-01-DOC-CORRECTION-01)

The review findings and section references come from the Codex document review of candidate SHA-256 `81692ca404b07f59a4f478614d2d9da37543acfa54e17f2535435821aa97a54d`.

| Finding | Old wording (candidate) | New wording (this version) | Clauses changed |
|---|---|---|---|
| **B1** World scope | Universal F1: "S, X and A … each … independent across clusters (X across clusters requires φ_v = 0)"; F5: closes "a function of X and the fixed pattern only" for all worlds; A5: "exogenous worlds: q(s, x \| H) = p₀(s)·p₀(x)" | A4.1 preserves inherited laws, including N3, N4, CD and the S-dependent drift kernels; C = f_W(S, X_W, e). A4.2 gives the §AF extensions (E1–E4) separately. A4.3 excludes RE from H. A4.4 scopes F1, F3 and F5 to NS-b and NS-a. A5 uses q_W = p_{0,W} for inherited worlds (Lemma B0). Theorem B1 is NS-b only; Lemma B2 is NS-a; B3 is NS-b only, with symmetry, moment and full-rank assumptions | Notation; A2; A3; A4; A5; A6; A7; B; IR-3 |
| **B2** NS-a failures | "Local to NS-a: the numerical guards of P1 §6.3, §6.6 and §12.7(B) firing in NS-a worlds … The confirmatory verdict is unaffected" | Three categories: ND-1 (predeclared infeasibility: the approved cap only), ND-2 (unexplained numerical failure: structured record, suspends the primary-unaffected claim, documented disposition), ND-3 (shared defect: global STOP). Scoring exclusion is distinguished from defect isolation. Timing is a recommendation; admission is an owner decision | A10; E; H (decisions 5, 11); IR-4; approval record |
| **B3** Noise support | "ε is i.i.d. standardized TN(0, 1; [−c_ε, c_ε])"; guard term "η·c_ε" | Z ~ N(0, 1) conditioned on \|Z\| ≤ c_ε; s(c)² = 1 − 2cφ(c)/(2Φ(c) − 1); ε = Z/s(c_ε); \|ε\| ≤ c_ε/s(c_ε); guard 34·B_pre + 35·B_post + η·c_ε/s(c_ε) ≤ 50. The formula is checked against P1's s₄ and s₆ | A11; A12 (O6); G |
| **B4** `family_ok` source | "`family_ok` comes from `panel_eligibility.csv`" | `family_ok` from `family_status.csv`; bar validity from `bar_status_C.csv`; `panel_ok` from `panel_eligibility.csv`; invariant panel_ok = family_ok ∧ bar_valid validated, never inverted; D14-bound hashes listed | A3; A14 |
| **M1** Move-volatility | Three options (a)/(b)/(c), where (c) mixed in the mandatory-vs-diagnostic decision | Two mutually exclusive choices (operational proxy amendment vs literal mechanism with its obligations), separate from decision 4. No literal compliance claimed | IR-1; E; H (decision 8) |
| **M2** Activity and sampling marginal | "Draw the remaining primitives from p₀"; L_c "θ-dependent factors … A-factors are θ-free constants"; envelope "P6 or P7: c·Q" | The active L_c is defined explicitly, with A-factors removed consistently from L, normalization and envelope (justified by E2 and F1). A is marginalized by default, or generated from q(A \| H) jointly across symbols. X_B comes from p₀ by B1/B2. Envelope P6/P7: Q(u_j) | A5; A7; A8; B; H (decision 12) |
| **M3** Proof order | "Independent review before DGP-SPEC-01, unless marked otherwise"; single O2 | Authoritative Phase I/II/III order. O2 split into O2a (structural) and O2b (complete-event joint positivity, after DGP-SPEC-01); marginal positivity is not enough. Section I aligned; IR-6 marked superseded | A12; G; I; IR-6 |
| **M4** Certification | "M_c is computed with validated interval arithmetic: Decimal with directed rounding … correctly rounded `exp`, enclosed within ±1 ulp" | Certification is NOT YET IMPLEMENTED OR VERIFIED, and is a future requirement. `Decimal.exp()` is ROUND_HALF_EVEN, not outward-rounded. Required coverage is listed. L > M is a backstop only. No production sampling on an unfinished certificate | A8; D; H (decision 9); IR-5 |
| **Minor 1** Reason flags | "Under F2 they would change only q(a \| H)" | Withdrawn. P5 flags list the missing K_end offsets (post-release) and can change the likelihood of S; exclusion is an explicit design choice | A3; C |
| **Minor 2** Deferred choices | "R1", "C1", "U1-b" undefined in the document | Defined in A16 and kept PENDING; U1-b is not initiated | A16 |

**Retained without change** (independently verified):

- H includes exact valid patterns and the P5, P6 and P7 events.
- P7 requires valid references.
- The CPI/Core CPI status is counted once per pair.
- The NS-b whole-event factorization.
- The pooled-linear-null sufficiency argument, and its distinction from pooled nonlinear information and from algorithmic truth.
- The real-arithmetic envelope theorem and the piecewise weights P₀(I_j)·M_j.
- The critical values: t\* ≈ 5.1571 / 5.1796 / 5.2005, and t\*_diag ≈ 4.4150.
- The world and cell arithmetic.
- The frozen S1/S2 interfaces.
- The original M4-v1 NO GO.

No intended Null was turned into VERIFIED NULL, and no pending owner choice was adopted.

## Correction log — Correction 02 (M4-v2-S3-CLAR-01-FINAL-CORRECTION-02)

This was applied to candidate SHA-256 `679a8afacd9477b5db487a68ff9b22802841318747ec5d88f2e3bf36c55c3dc1`, after the Codex review "TARGETED REVERIFICATION FAILED — SPECIFIC CORRECTIONS REQUIRED". That review recorded B1, B2 and B4 as PASS, M1 as corrected, M2 as corrected (with one wording defect), and M4 as explicitly deferred with a valid gate.

| Finding | Old wording | New wording | Clauses changed |
|---|---|---|---|
| **B3 residual** two-close bound | "any ratio of two closes, i.e. a return: ≤ 2η·c_ε/s(c_ε)" | With a = η·c_ε/s(c_ε): single close \|log(C/C̃)\| ≤ a; two-close log-ratio perturbation ≤ 2a; simple return \|r − r̃\| ≤ (1 + r̃)(e^{2a} − 1), with derivation; "2a is not a simple-return error bound". The exponent guard 34·B_pre + 35·B_post + a ≤ 50 is unchanged | A11 |
| **M3 residual** dependency cycle | Phase III listed "an independently measured sampler feasibility benchmark" as a prerequisite **before implementation**, while section I placed implementation (step 8) before the benchmark (step 10) | Authoritative Gates A–D. A: amendment approval, with no sampler or benchmark. B: DGP specification and mathematical design (laws, domains, O2b, O4, O5, sampler specification, envelope proof, certification strategy, analytical cost). C: C1 implementation and oracles, C2 scientific configuration freeze (O6, O7, envelopes), C3 benchmark of the C1 implementation. D: execution-parameter freeze (N_cap value, workers, chunking), all proofs, validated certificate, separate authorization. No scientific retuning for feasibility; no reduction of replications, worlds or gates | A12; A8 (certification timing); G; H (boundaries of decisions 1–12); I; IR-6 |
| **Minor** activity posterior | "The activity posterior q(a \| H) is never p₀(a)" | "The posterior activity distribution generally differs from its prior and must not be assumed equal. Equality is possible when the conditioning likelihood is constant with respect to activity." The A8 sampling rules are worded consistently ("not from p₀(a), unless the conditioning likelihood is shown to be constant with respect to activity") | B (consequence 2); A8 |

**Unchanged:**

- B1 world scope; B2 categories ND-1 to ND-3; B4 D14 provenance;
- the M1 owner decision; the M2 activity handling; the M4 future-certification requirement;
- H with P5/P6/P7; the NS-b factorization and the pooled linear null under their assumptions; no algorithmic VERIFIED NULL guarantee;
- the real-arithmetic envelope and the piecewise weights;
- K = 480 and the separate NS-a scope;
- frozen H1, Holm, S1/S2 and G1–G8;
- the original M4-v1 NO GO.

No pending owner choice was adopted.

## Revision log — Gate A Revision 01 (M4-v2-S3-CLAR-01-GATE-A-REVISION-01)

This revision was applied to SHA-256 `41b5c5c17441859b8d8fe96753b4ad956abc2528063d226341d847b2e5aa43b4`, which had passed the Codex independent document review and included Correction 03. It incorporates the owner-approved Gate A directions D01–D10. It adopts no other scientific choice.

| Change | Old | New | Clauses |
|---|---|---|---|
| Decision record | Every choice PENDING | The Gate A Research-Owner Decision Record (D01–D10), with no fabricated timestamp, signature or commit; the status-label convention | Header; Decision Record; approval record |
| Architecture and interpretation | Route B recommended; Route D an "optional stress-design proposal" | D01: Route B primary; Route D separate, unauthorized, not a fallback. D07: conditional fixed-design robustness experiment, not a claim about the real mechanism or about all MNAR mechanisms | A1, A5, A17; H |
| Event H | Pending design choice | D02 approved, including reason-flag exclusion, RE excluded, CPI/Core counted once, SPY/QQQ joint. D1/D2 design law: Gate B | A3, A4.3, C; IR-2 |
| NS-b | Mandatory intended Null (pending) | D03 approved. Truth consequences: proceed subject to other requirements / no GO / STOP. The five-way distinction is listed explicitly. The content of B1, B3 and the NS-b sampler is unchanged; the B1 assumption label is clarified as F1 (F1-b) | A6, A9; B |
| **NS-a law** | θ_c = β_S·\|S^rel_c\| + β_M·\|ξ^com_c(0)\| on an N2 base (κ = 2) | **D05, D08:** a genuine, nonconstant conditional-volatility mechanism, defined on a pre-release information set, entering both price generation and existence. Declared parent p₀(s)·p₀(v)·p₀(x \| v)·p₀(a). The baseline is N1's surprise-independent structure, with drift kernels explicitly absent. κ is open decision 13. The D08 expressions are illustrative only. The proxy is SUPERSEDED, with historical context only | A4.4 (F1-a, F3, F5-a), A6, A13, E; IR-1 |
| NS-a mathematics | Lemma B2 (proxy factorization); per-cluster NS-a sampler proposing ξ^com_c(0); "φ_v irrelevant" | Lemma B2 withdrawn. A conditional Lemma B2 template, explicitly unverified. The A8 NS-a sampler status lists what is established and what is not. The IR-3 NS-a row is withdrawn. New obligations O1-a and O10–O12; NS-a content added to O2b, O4, O5 and O6 | A5, A7, A8, B, D, G; IR-3, IR-5 |
| NS-a isolation | Pending; shared alternative K = 516 | D04 approved. K = 516 is kept as a rejected alternative for traceability. ND-1/ND-2/ND-3 preserved | A9, A10, E, F; IR-4 |
| Timing and admission | Recommendation; owner decision 11 open | D06 policy: DSF at C2 before any primary result; NS-a after primary selection and confirmation; completed versus incomplete or invalid; ND-1/ND-2/ND-3 admission consequences; the prohibited actions | A10, A12 (C2); I (steps 12–13); IR-4 |
| Existing dispositions | "Deferred items (PENDING)" | D09 approved directions. The D14 replay is not authorized. The former extra R1 element (coverage conditional on availability) is marked not approved | A16; G |
| Gate A / B | Gate lists | D10 recorded. The Gate B mandatory downstream obligations are listed | A12, G; I |
| Decision sheet | Decisions 1–12 pending | H.1: disposition of decisions 1–12. H.2: still open 7, 9, 12, plus new 13 (κ in NS-a) | H |

**Preserved without change:**

- event H and the P5/P6/P7 algebra;
- the D14/E\*-v2 provenance and hashes (A14);
- Lemma B0, Theorem B1 and B3, with their assumptions;
- the real-arithmetic envelope theorem and the piecewise weights;
- the certification future requirement;
- the noise support and bounds (A11);
- K = 480, t\* ≈ 5.1796, K_diag = 36, t\*_diag ≈ 4.4150, and the world, run and cell counts;
- Gates A–D, including the Correction 03 Gate D execution-evidence requirement and P(cap exhausted) = (1 − p)^{N_cap};
- frozen H1, Holm, S1/S2 and G1–G8;
- the original M4-v1 NO GO.

No Gate B distribution, parameter value, cap, threshold or sampler was chosen.

## Revision log — D11 Final Revision (M4-v2-S3-CLAR-01-D11-FINAL-REVISION)

This revision was applied to SHA-256 `ee875f238b437e06ff8403db321148e2bde0ff23a548a6c017cd66ab2e12d43c`, after the Codex review "M4-v2-S3-CLAR-01 GATE A SCIENTIFIC REVISION — OWNER DECISION REQUIRED". That review verified D01–D09, the genuine conditional-volatility direction, the withdrawal of the obsolete NS-a sampler claims, the preservation of NS-b and the diagnostic timing; the remaining decision was κ in NS-a. This revision incorporates the owner-approved D11 and corrects one wording defect. It adopts no other scientific choice. The Gate A Revision 01 log above is historical; where it describes κ as open decision 13, it is superseded by this revision.

| Change | Old | New | Clauses |
|---|---|---|---|
| Decision record | D01–D10 | D11 added: NS-a structural-response isolation, κ_NS-a = 0, other direct channels disabled, purpose and limits | Header; Decision Record; approval record |
| NS-a price law | κ open (decision 13); "κ is the only possible structural surprise channel"; C = f(S, V, X, e) | κ_NS-a = 0 operative; κ = 2 not inherited; channel checklist against P1 §12.5 (immediate response, immediate and delayed drift, volatility, jumps and regimes, regularizers, noise, activity, Gate B additions); C = f(V, X, e) | A4.4 (F5-a), A6 |
| Scientific purpose | Not stated | D11 purposes 1–5; not designed to guarantee positive incremental population linear predictive information for signed surprises; diagnostic only | A6, E |
| Symmetry analysis | "Any structural surprise channel that remains (κ, if nonzero)" | B3-a: a conditional sign-symmetry and signed-S linear-orthogonality result under hypotheses (a)–(f), with explicit limits (signed S only; \|S\| dependence, nonlinear information and finite-sample Ridge improvement not excluded; not a VERIFIED NULL) | A6, B (B3-a), E |
| Activity–volatility boundary | "Any coupling between activity and volatility would be a further Gate B design change" | A parent-law coupling would violate the declared F1-a/E2 structure; it is outside Gate B and needs a separate prospective amendment (D10). Dependence already permitted by E2, and dependence induced by conditioning on H, are distinguished from such a change | A6; H (decision 12); approval record |
| Obligations | O10 without a price-equation clause; O12 "including κ, if nonzero"; Gate B "open item 13" | O10 requires a price equation consistent with D11; O12 shows the absence of any direct channel and verifies the B3-a hypotheses if invoked; Gate B list restated; numerical parameters may not alter the structural zero | A12, A13 |
| Decision sheet | H.2 decision 13 open | Decision 13 closed in H.1 (D11); H.2 keeps 7, 9 and 12 | H; I (steps 1–3, 5); IR-6 |

**Preserved without change:** D01–D10 and their decision-record rows; NS-b and its truth consequences; Lemma B0, Theorem B1, the Lemma B2 template, B2 and B3; K = 480, t\* ≈ 5.1796, K_diag = 36, t\*_diag ≈ 4.4150 and all counts; the D08 invariants and illustrations; the A8 NS-a sampler status; the D06 policy and ND-1/ND-2/ND-3; A11; A14 provenance; Gates A–D, including the Correction 03 Gate D clause and P(cap exhausted) = (1 − p)^{N_cap}; frozen H1, Holm, S1/S2 and G1–G8; the original M4-v1 NO GO. No volatility law, kernel function, transition process, coefficient, cap or sampler was chosen.

## Correction log — Exogeneity Correction 01 (M4-v2-S3-CLAR-01-EXOGENEITY-CORRECTION-01)

This correction was applied to SHA-256 `4edc93644cede3db7cda8e8c256066962f87fcf9d0af2567f2887aa1313ba338`, after the Codex review "M4-v2-S3-CLAR-01 FINAL GATE A VERIFICATION FAILED — EXACT CORRECTION REQUIRED". That review found D11 scientifically correct and D01–D11 closed as research-owner scientific directions. The only remaining blocker was the inconsistency between the parent random-existence variables and the fixed conditioning design. No owner decision is reopened, and no scientific choice is adopted.

| Finding | Old wording | New wording | Clauses changed |
|---|---|---|---|
| Parent exogeneity | F5-a: "Under F1-a, E1 and E2, S ⟂ (V, X, A, e) under p₀" | S ⟂ W₀ = (V, X, A) under p₀, with X including the observation noise and p₀(x \| v) preserved. S ⟂ W₀ implies no mutual independence among V, X and A beyond F1-a/E2. The random existence E is not part of W₀, and S and E are generally dependent | Notation; A4.4 (F5-a); A6 |
| Random E versus fixed e\* | "E: existence bits"; e in C = f(·, e) undefined | E is the random parent existence process; e\* is the fixed design pattern; H is the complete event (valid patterns and P5/P6/P7). e\* and the metadata are constants of the conditional experiment. Bits not fixed by H remain random under q | Notation; A4.4 (F5-a) |
| B3-a proof | W = (V, X, A, e); p₀(s, w) = p₀(s)·p₀(w); q(s, w \| H) | W₀ = (V, X, A); q(s, w₀ \| H) = p₀(s)·p₀(w₀)·P(H \| s, w₀)/P(H); sign invariance of the complete-H likelihood with unfixed bits integrated out; an explicit integrability condition E_q\|S_j·g(W₀)\| < ∞, with the second moments shown to suffice for S, S·Z and S·Y; Z and Y restricted to panel-eligible pairs with e\* fixed; the limitation for features or targets that depend on unfixed existence bits; the joint CPI/Core CPI flip retained; the list of non-established claims extended | B (B3-a) |

**Unchanged:** D01–D11 and their decision-record rows; NS-b, F1-b, F5-b, Lemma B0, Theorem B1, the Lemma B2 template, B2 and B3; event H with P5/P6/P7; A7, A8 and C; K = 480, K_diag = 36, t\* ≈ 5.1796, t\*_diag ≈ 4.4150 and all counts; κ_NS-a = 0 and the channel checklist; the D06 policy and ND-1/ND-2/ND-3; Gates A–D, including the Correction 03 Gate D clause; frozen H1, Holm, S1/S2 and G1–G8; the original M4-v1 NO GO. The illustrative A6 kernel stays illustrative. No DGP, sampler, volatility law, parameter or world was added.

**DRAFT — AMENDMENT TEXT NOT APPROVED — NOT FROZEN — NO CALIBRATION AUTHORIZATION. GATE A SCIENTIFIC DIRECTIONS D01–D11 OWNER APPROVED. ORIGINAL M4-v1 NO GO PRESERVED.**
