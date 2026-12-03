# FDBIAS Amendment A: the retained-set memo (draft 2, 2026-12-03; for the director's ruling)

**By** limitation-resolver, at the director's request of 2026-12-03: "For each option (which truths and families are
retained, given A0-L run-2's 11 classifications and GiBUU's EMPTY-WITHOUT-ADAPTERS), give the consequences for A0-N's
inventory, A3's price and the failure rule, plus your recommendation." **This memo binds nothing.** The retained set is
the director's decision.

**Draft 2** answers the two-family read of draft 1 (`reads/retained-1/`; codex-school and agy both NEEDS CHANGES, both
ITEM 2 CORRECT, ITEM 3 COMPLETE and ITEM 4 SUPPORTED). `reads/retained-1/DISPOSITIONS.md` maps each finding to its
change.

## 1. The inputs (all on main)

**A0-L run-2** (`amendA/a0l/run-2/a0l.json`, record b179fb3f; A0-L HELD, "no retained set is bound"):

| family | truth | A0-L verdict | model / schema |
|---|---|---|---|
| GENIE | nominal | NATIVE | nominal |
| GENIE | W2 | NATIVE | ratio_nd / s5e-shape-ratio/1 |
| GENIE | A7_mnvtune | ADAPTER-II | f4 / s5p-coarse-ratio/1 |
| GENIE | A7_genie_mec | ADAPTER-II | f4 / s5p-fine-ratio/1 |
| GENIE | A7_genie_cv | ADAPTER-II | f4 / s5p-fine-ratio/1 |
| NuWro | W3 | NATIVE | ratio_nd / s5e-shape-ratio/1 |
| NuWro | W1 | ADAPTER-I | eavail_shape / s5n-eavail-ratio/1 |
| NuWro | A7_nuwro | ADAPTER-II | f4 / s5p-fine-ratio/1 |
| NuWro | closure_nuwro | UNKNOWN-NOT-COMMITTED | closure; sums name `ratios/L-5D-PV/nuwro.json`, pin `38e47eb6…`; no committed manifest path, no schema recorded |
| GiBUU | stage0c_gibuu | ADAPTER-I | eavail_shape / s5n-eavail-ratio/1 |
| GiBUU | A7_gibuu | ADAPTER-II | f4 / s5p-fine-ratio/1 |

- **Family status:** GENIE and NuWro HAS-NATIVE-MEMBER; **GiBUU EMPTY-WITHOUT-ADAPTERS**.
- **closure_nuwro.** The truth is sourced from the legacy deterministic closure (`L-5D-PV_e_closure_nuwro.npz`,
  `fff9030e…`, the single A0-N comparison product). Amendment A's production member at that ratio uses nuisance-drawn
  LL5D toys, with N_k > 0 (rev 2 §2). Its ratio file is named in `nd-unfolding/pv-ladder/prep-SHA256SUMS:25` as
  `./ratios/L-5D-PV/nuwro.json` at `38e47eb6…`; line 28's `tune_v1.json` at `13bb1eae…` is the floor, not a member. A0-L
  run-2 found no committed manifest path for it at the checked head and recorded no schema. Its source, its size and
  whether a loader supports it are open.
- **The adapters:** the bound A0-L package v2.2 (DECISION-20261203, #1644) binds `fdbias_core.py` `d8d32027…`, which
  pins both adapter files: `adapter_i.py` `7b6aa375…` (W1, stage0c_gibuu) and `adapter_ii.py` `02eeff6a…` (the five A7
  truths, through `s5p_truths` `40b6506d…`). The adapters README says "The director binds (i) and (ii) separately, by
  their own files and shas". Neither is enabled by a binding yet. Neither covers closure_nuwro.

**The bound rules that constrain the choice:**
- **Rev 2 §7, the failure rule:** "if a family loses every member, the amendment stops"; a partial loss gives the
  survivors equal shares, records the loss, and "the director rules before A3 on whether the reduced family still
  stands for its V_prior row".
- **The build-set amendment (b1), §3** (bound 2026-12-02, `00e934e5…`): the same-law check "covers **all 11 build
  truths**. closure_nuwro's artifact is resolved at A0-L and its production vector materialised by A0-N before the
  partition is signed. A missing or invalid vector for any truth stops." Its operands are each truth's applied
  truth-side multiplier from the bound production dispatch, compared exactly on the aligned production rows. The only
  passing partition is {nominal, A7_mnvtune} plus nine singletons.
- **(b1) §4, items 1–4:** §3 runs first, on all 11. If it cannot be completed, stop. Later A0 feasibility failures
  follow §2's slot rule. If both pair members fail, the amendment stops.
- **(b1) §2, the slot coefficients:** a_k = 1/(S·m) for a member of a slot with m retained members in a family with S
  retained slots. Intact: GENIE S = 4 (the pair at 1/8 each, the others at 1/4), NuWro S = 4 (1/4 each), GiBUU S = 2
  (1/2 each).

**Consequence that shapes every option.** (b1) §3 needs an applied vector for all 11 truths, so it needs adapters (i)
and (ii) and a usable closure_nuwro dispatch. That holds even to sign the partition. An option that drops any of them
*before* §3 cannot complete §3, and under (b1) §4 item 2 that stops the amendment. The only way round is a new amendment
to (b1), which is not proposed here.

## 2. The options

Prices are rev 2 §8's, per truth, in CPU-equivalent node-h at LL5D's measured rate:
- at N = 300: (2N + 4) × 0.031298 = 18.904 per truth, plus a prepass of 1.197 per truth;
- at N = 100: 6.385 per truth, plus a prepass of 0.646.

The bulk runs on m3246_g at A2's measured GPU cost per item. These CPU-equivalent figures only compare the options; they
are not the GPU price, and they do not show affordability. The pilot (3 items per truth) also scales with the retained
count. (b1) §3's operands are applied vectors, not A0-N products, so §3 adds no products. A0-N's inventory is rev 2
§7's products per truth:
- row 1: nominal 40, and W1, W2, W3 20 each;
- row 2: Stage 0c 20;
- row 3: the closure, 1;
- row 4: 16 per A7 truth.

| option | retained | needed for §3 regardless | §3 (all-11 partition) | hypothetical retained slots, recordable only after §3 passes | A0-N products, retained members | A3 bulk at N = 300 (N = 100) | prepass at N = 300 (N = 100) |
|---|---|---|---|---|---|---|---|
| **R1, all 11** | all 11 | adapters (i), (ii); closure dispatch | can complete, if the closure dispatch is usable and the all-11 comparison passes | GENIE S = 4 (pair m = 2), NuWro S = 4, GiBUU S = 2 | 100 + 20 + 1 + 80 = 201 | 207.94 (70.23) | 13.17 (7.11) |
| **R2, all but closure_nuwro** | 10 | the same as R1 | can complete only with closure_nuwro's vector; the exclusion afterwards is a choice | GENIE S = 4, NuWro S = 3, GiBUU S = 2 | 100 + 20 + 0 + 80 = 200 | 189.04 (63.85) | 11.97 (6.46) |
| **R3, no A7** | nominal, W2, W3, W1, stage0c_gibuu, closure_nuwro | the same as R1 (A7_mnvtune needs adapter (ii)) | can complete only with all five A7 vectors; the exclusion afterwards is a choice | GENIE S = 2 (nominal a lone survivor), NuWro S = 3, GiBUU S = 1 | 100 + 20 + 1 + 0 = 121 | 113.42 (38.31) | 7.18 (3.88) |
| **R4, natives only** | nominal, W2, W3 | the same as R1 | cannot complete | **GiBUU empty, so the amendment stops** (rev 2 §7) | n/a | n/a | n/a |

### What each option costs beyond price

- **R1.** Its prerequisites are in §3 below. The failure rule then applies only to genuine feasibility failures, with no
  planned loss.
- **R2.** It saves no work before §3: the same closure dispatch is needed. Dropping the member afterwards is a choice,
  which rev 2 §7 does not cover (it speaks of failing truths and losses), and (b1) limits post-partition exclusions to
  "A0 feasibility failures after the partition". It loses NuWro's closure member, and NuWro's slots go from 4 to 3. It
  saves 18.90 node-h of bulk (CPU-equivalent) at N = 300.
- **R3.** It removes every A7 truth by choice, and needs adapter (ii) anyway for §3. It reduces **all three**
  families:
  - GiBUU's V_prior row would rest on one member (stage0c_gibuu, a_k = 1);
  - GENIE's row would rest on nominal plus W2. The pair is split, so nominal is a lone survivor whose "pre-release
    evidence must stand without the lost member" ((b1) §3);
  - NuWro would lose A7_nuwro.

  If such reductions arose from genuine failures, rev 2 §7 would put each reduced family before the director before A3.
  As choices, they have no authority. R3 saves only the A7 bulk (94.5 node-h CPU-equivalent at N = 300).
- **R4.** Infeasible under the bound text.

**The lawful attrition contingency (all options).** A smaller set can arise lawfully only from genuine A0 feasibility
failures *after* a successful §3 partition. In that case:
- the exclusion record and the slot manifest follow (b1) §3–§4;
- each reduced family goes to the director under rev 2 §7;
- losing both nominal-law pair members stops the amendment.

If R1's prerequisites cannot be met, the disposition is **stop or defer**, not a reduced set by choice.

## 3. Recommendation

**R1, all 11 truths, with adapters (i) and (ii) bound and a usable closure_nuwro dispatch, as the conditional path
through the bound amendment.** Reasons:
1. It is the only option under which (b1) §3 can complete as bound, with no amendment to (b1) and no planned
   exclusion. Both readers agree (ITEM 3, COMPLETE).
2. R2 and R3 need the same §3 inputs as R1. Their exclusions would be choices made after A0-L, which neither rev 2's
   failure rule nor (b1) covers.
3. Feasibility is still tested, not assumed: A0-N's agree-or-FAIL rule, (b1) §3's exact comparison, and rev 2 §7's
   failure rule.

**What R1 depends on, in order** (each its own package, read and ruling; nothing runs from this memo):
1. **The adapters.** The director binds `adapter_i.py` `7b6aa375…` and `adapter_ii.py` `02eeff6a…` (with
   `s5p_truths` `40b6506d…` checked, as the core requires).
2. **The closure_nuwro dispatch.**
   - Locate `ratios/L-5D-PV/nuwro.json` (`38e47eb6…`). Search locally first. If a NERSC fetch is needed, it goes
     through cov2d's protected-path check, full read-set fence and fresh ack, and the director's GO.
   - Commit it and hash-check it.
   - Update and bind the affected manifest and pins (ratio manifest, `CODE_PINS`).
   - Obtain a supported schema and production-dispatch verdict through an authorized check: an A0-L re-run, which
     needs the director's GO naming the launcher sha, or a bound one-truth check.
   - Neither existing adapter covers it. A closure that cannot produce a valid vector stops §3.
3. **A0-N (pre-release, legacy products).**
   - 201 products, with rev 2 §7's comparison and alignment rules and follow-up F5.
   - The adapters README's A0-N items: the four fine-ρ npz files on pscratch, each read once and checked, and NuWro's
     zero-ρ coverage check.
   - All under cov2d's protected-path check, full read-set fence and fresh ack, and the director's GO.
4. **A1, and its C-REPLAY** on LL5D's held-out G18/AR23 captures, with its own code read. This is a pre-release step
   (rev 2 §7). F3's C-SIGN disposition goes in A1's package.
5. **Before the written release:**
   - align the 139.57 inputs: same-convention products, or a bound mapping from legacy F0;
   - complete and sign the all-11 partition, with the pair's pre-release parity evidence;
   - then resolve any feasibility losses, with the exclusion record;
   - commit the slot manifest, with the legacy weight table;
   - run the retained-set production A0-N replay of the pinned vectors and the surviving pair divisors.

   The written release cites rev 2's sha, step 0's GO, the production A0-N pass, the partition record, the exclusion
   record and the slot manifest.
6. **After the release, before the bulk:**
   - A2 gates the GPU run and prices it (on 139.57 inputs);
   - F-CLIP;
   - the bound balance package re-reads m3246 and m3246_g. The director's last CPU figure is the m3246 project
     remainder, 108.2 node-h, shared by every lane (receipt in #1641). CPU still matters for the prepass and any CPU
     fallback;
   - A3's binding: F2, F6, F7, the reserved cap and the retry cap;
   - the intact pair's exact pilot parity at seed 4,812,099.

   N = 100 needs the director's funding ruling and a fundable V3.
7. **Later:** the frozen candidate still faces (b1)'s GENIE directional hold before V3 is unsealed.

## 4. Open points for the director

- Whether to start R1's prerequisites now (items 1–3 are pre-release steps under rev 2 §7), or defer them until
  EAVAIL139's products exist.
- If closure_nuwro's dispatch proves impossible, the disposition (stop, or a new amendment to (b1)) is the director's.
