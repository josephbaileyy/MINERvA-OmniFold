# COVTOY-S readout: the pre-registered template (DRAFT, slots only, 2026-12-09)

**By** tier3-design, at the director's request. This is the readout's fixed text for COVTOY-S rev 4.1, the declaration
bound by `docs/orchestration/DECISION-20261209d-director-binds-covtoy-s-rev4.md` at sha256
`fc82d0915e2acc4dfc279613062b2f12546f43de886a3140dba59c3c6bdbddc7`. It changes nothing in that declaration. Where the
two differ, the declaration governs.

**It holds no result.** Every `{{slot}}` is filled from the grader mode's output record, never typed. The fill rule:

- Each slot names its source field in `{{…}}`. The field names are this template's, and the mode's record must carry
  them under those names.
- The writer fills a copy beside the record. The template stays as committed.
- A filled readout with an unfilled `{{`, or a value whose record field is missing, is refused by the writer. That
  check, and a test that the verbatim sentences below equal the bound declaration's §7, are committed with the mode.
- Text outside the slots is fixed now. A sentence is chosen from §3's list by the verdict and its reason, never
  written afresh.

## 1. Provenance (filled)

| item | value |
|---|---|
| declaration | COVTOY-S rev 4.1, sha256 `fc82d091…` (DECISION-20261209d) |
| grader mode, construction module | `{{code.mode_sha256}}`, `{{code.construction_sha256}}` (`v2_f2d_covtoy_s.py`) |
| run head | `{{run.head}}`, tree `{{run.tree_state}}` |
| V2-F2D step-5 freeze this run reads | `{{v2f2d.freeze_digest}}` |
| added-draw record (§2), committed before any error | `{{draws.record_path}}`, sha256 `{{draws.record_sha256}}`, commit `{{draws.commit}}` |
| (S) reference and diagnostic freeze (§5.1 step 5) | `{{s.freeze_digest}}` |
| exposure shares read from | `fd/readout/fd_ct_5b_periods.json`, sha256 `{{inputs.periods_json_sha256}}` |
| filled pin manifest | `{{inputs.pin_manifest_sha256}}` |

## 2. Scope, stated before any verdict (fixed text)

These three sentences are printed first and verbatim (declaration §7):

> This test does not test the estimator's response to C_resp or C_PL,5D. Those blocks enter as exact shifts after
> the unfold, so their linearity is assumed, not tested.

> The normalization factor (1 + 0.014 z) scales the toy's unfold and its lateral shifts, as in LL5D. It does not scale
> the two added blocks, C_resp and C_PL,5D, which are added after it in the additive reference's form.

> Transport (GEANT_Neutron, GEANT_Proton) is drawn through the unfold, in the `all` reading.

Then the following, fixed now:

- The band under test at each held-out truth T is C_T^S = C_T^all + C_resp(T) + C_PL,5D(T). The toys are the 300 base
  `all` toys per truth of ENSEMBLE's LL5D class, with the added draws of declaration §2.
- A verdict covers this C_T^S, these toys and these surrogates only.
- Each family is tested at α_S = 0.01 / F_S, with Holm within each per-cell family. If every null holds and every test
  is exact, the union bound puts the chance of any false (S) FAIL at most 0.01. The tests are nominal plug-in tests
  (V2-F2D §4.3), so that figure is not guaranteed.
- `minus2` is not graded (declaration §1).

## 3. Verdict sentences (fixed text, slots for the identifiers and the statistics)

A family's verdict is FAIL over INCONCLUSIVE over PASS (V2-F2D §4.6). Each family prints exactly one of these:

**PASS, per-cell or joint:**
> PASS: no under-coverage detected against the additive reference with C_T^S, for {{truth}}, {{binning}} and branch
> {{branch}}, at α_S = {{alpha_s}} and the 300-toy resolution. It is not a bound.

**FAIL, per-cell:**
> FAIL: under-coverage detected against the additive reference with C_T^S, for {{truth}}, {{binning}} and branch
> {{branch}}. Holm's procedure at α_S = {{alpha_s}} rejects {{n_rejected}} of {{n_tested}} tested bins:
> {{rejected_bins}}.

**FAIL, joint:**
> FAIL: under-coverage detected against the additive reference with C_T^S, for {{truth}}, {{binning}} and branch
> {{branch}}. The joint test rejects: P(Binomial(300, q_used = {{q_used}}) ≤ c_J = {{c_J}}) = {{p_joint}} < α_S =
> {{alpha_s}}.

Every FAIL is followed by this fixed sentence:
> A FAIL is reported as a FAIL. It is not softened, re-binned, re-run or explained away in this readout. Any look at
> its cause is a separate, declared study.

**INCONCLUSIVE.** The sentence names its reason, one line per reason that holds:
> INCONCLUSIVE for {{truth}}, {{binning}} and branch {{branch}} ({{family}}), no bin rejected, because:
- > {{n_ungradable}} tested bin(s) could not be graded (σ_T,m zero or not finite): {{ungradable_bins}}. Their counts are
  > suppressed here and remain in Holm's divisor.
- > no bin is gradable. No reference was drawn and `check_matched` was not called (V2-F2D §4.6's exception).
- > the joint family's conditioning rule failed after its count gate held: {{failed_condition}}. No regularized or
  > reduced substitute is computed.

**Ineligible (joint only, count gate failed):**
> Ineligible: the joint family for {{truth}}, {{binning}} and branch {{branch}} fails its count gate (N − K − 2 =
> {{gate_value}} < 30). It has no verdict and is not in F_S.

**Omitted binning (M224-pub only):**
> Omitted: M224-pub is not graded here, because V2-F2D omitted its optional block {{omitted_block}} (member
> {{omitted_member}}, check {{omitted_check}}).

**K = 0 binning:**
> {{binning}} has K = 0 after support: it has no families, and no matrix, reference or diagnostic was built.

**Over-coverage** is printed per family (the observed fraction against π_used or q_used). It carries no verdict.

## 4. The ledger (filled from the support receipt, before any matrix)

- F_S = {{ledger.F_S}} families; α_S = 0.01 / F_S = {{ledger.alpha_s}}.
- Binnings graded: {{ledger.binnings}}. M224-pub: {{ledger.m224pub_status}}.
- Ineligible joint families (count gate): {{ledger.ineligible}}.
- Branch N: N = {{ledger.N_branchN}} replicas per tune; branch 50: N = 50.

## 5. The table (one block per truth × branch; one row per family)

| binning | K | family | α_S share | p_used / q_used | observed | verdict |
|---|---:|---|---:|---|---|---|
| {{binning}} | {{K}} | per-cell | {{alpha_s}} | p_used: per bin, §6 | rejected {{n_rejected}} / tested {{n_tested}}; ungradable {{n_ungradable}} | {{verdict}} |
| {{binning}} | {{K}} | joint | {{alpha_s}} | q_used = {{q_used}} | c_J = {{c_J}} of 300 | {{verdict}} |

- A row exists for every family in F_S. An ineligible joint family appears as one row, with the verdict "ineligible",
  outside F_S.
- "α_S share" is the same 0.01 / F_S for every family. Holm's step thresholds within a per-cell family appear in §6.
- Rows for INCONCLUSIVE families keep their available entries and mark the rest "not formed", with the reason.

## 6. Per-bin detail and printed-beside quantities (no verdict)

- **Per-cell families:** per gradable bin, π_used,m (`p_used`), the count c_m of 300, Holm's p-value and its step
  threshold, and the estimation-noise tail. Ungradable bins are listed, with their counts suppressed.
- **Joint families:** q_used, c_J, the χ² cut and the joint estimation-noise tail where the diagnostic exists.
  Otherwise "omitted", with the reason (V2-F2D §4.6's printed-beside rule).
- **Per binning:** the recorded residual |Σ e_P g_P| (declaration §3).
- **Described, not tested:** the comparison with V2-F2D's coverage verdicts at the same binning and branch, in the
  `all` reading, which is not V2-F2D's primary one. One line per pair: "{{v2f2d_all_verdict}} (V2-F2D, `all`, C_T^all)
  beside {{s_verdict}} ((S), C_T^S)." No sentence draws a conclusion from the pair.
