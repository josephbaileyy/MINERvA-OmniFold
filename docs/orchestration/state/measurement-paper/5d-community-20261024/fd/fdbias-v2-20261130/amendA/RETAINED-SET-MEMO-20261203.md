# FDBIAS Amendment A: the retained-set memo (2026-12-03; for a two-family read, then the director's ruling)

**By** limitation-resolver, at the director's request of 2026-12-03: "For each option (which truths and families are
retained, given A0-L run-2's 11 classifications and GiBUU's EMPTY-WITHOUT-ADAPTERS), give the consequences for A0-N's
inventory, A3's price and the failure rule, plus your recommendation." **This memo binds nothing.** The retained set is
the director's decision.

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
| NuWro | closure_nuwro | UNKNOWN-NOT-COMMITTED | closure; sums name `ratios/L-5D-PV/nuwro.json`, pin `38e47eb6…`, no committed path |
| GiBUU | stage0c_gibuu | ADAPTER-I | eavail_shape / s5n-eavail-ratio/1 |
| GiBUU | A7_gibuu | ADAPTER-II | f4 / s5p-fine-ratio/1 |

- **Family status:** GENIE and NuWro HAS-NATIVE-MEMBER; **GiBUU EMPTY-WITHOUT-ADAPTERS**.
- **closure_nuwro's ratio** is resolved by name: `nd-unfolding/pv-ladder/prep-SHA256SUMS:25` lists
  `./ratios/L-5D-PV/nuwro.json` at `38e47eb6…`, and line 28 lists `tune_v1.json` at `13bb1eae…` (the closure floor, not
  a member; rev 2 §7). Its bytes are not in git, so A0-L could not schema-check it.
- **The adapters:** the bound A0-L package v2.2 (DECISION-20261203, #1644) binds `fdbias_core.py` `d8d32027…`, which
  pins both adapter files: `adapter_i.py` `7b6aa375…` (W1, stage0c_gibuu) and `adapter_ii.py` `02eeff6a…` (the five A7
  truths). The adapters README says "The director binds (i) and (ii) separately, by their own files and shas". Neither
  is enabled by a binding yet.

**The bound rules that constrain the choice:**
- **Rev 2 §7, the failure rule:** "if a family loses every member, the amendment stops"; a partial loss gives the
  survivors equal shares, records the loss, and "the director rules before A3 on whether the reduced family still
  stands for its V_prior row".
- **The build-set amendment (b1), §3** (bound 2026-12-02, `00e934e5…`): the same-law check "covers **all 11 build
  truths**. closure_nuwro's artifact is resolved at A0-L and its production vector materialised by A0-N before the
  partition is signed. A missing or invalid vector for any truth stops." The only passing partition is {nominal,
  A7_mnvtune} plus nine singletons.
- **(b1) §4:** §3 runs first, on all 11. If it cannot be completed, stop. Later A0 failures follow §2's slot rule. If
  both pair members fail, the amendment stops.
- **(b1) §2, the slot coefficients:** a_k = 1/(S·m) for a member of a slot with m retained members in a family with S
  retained slots. Intact: GENIE S = 4 (the pair at 1/8 each, the others at 1/4), NuWro S = 4 (1/4 each), GiBUU S = 2
  (1/2 each).

**Consequence that shapes every option.** (b1) §3 needs an applied truth-side vector for all 11 truths, so A7_mnvtune
needs adapter (ii) and closure_nuwro needs its artifact. That holds even to sign the partition. An option that drops
adapter (ii) or closure_nuwro *before* §3 cannot complete §3, and under (b1) §4.2 that stops the amendment. The only
way round is a new amendment to (b1), which is not proposed here.

## 2. The options

Prices are rev 2 §8's, per truth, in CPU-equivalent node-h at LL5D's measured rate:
- at N = 300: 18.904 node-h per truth, plus a prepass of 1.197 per truth;
- at N = 100: 6.385 per truth, plus a prepass of 0.646.

The bulk runs on m3246_g at A2's measured GPU cost per item, so these CPU figures scale the GPU price; they are not
it. (b1) §3's operands are applied truth-side multiplier vectors from the bound dispatch, not A0-N products, so §3
adds no products. A0-N's inventory is rev 2 §7's products per truth:
- row 1: nominal 40, and W1, W2, W3 20 each;
- row 2: Stage 0c 20;
- row 3: the closure, 1;
- row 4: 16 per A7 truth.

| option | retained | adapters enabled | §3 (all-11 partition) | families after A0-L | A0-N inventory (products) | A3 bulk at N = 300 (N = 100) | prepass at N = 300 (N = 100) |
|---|---|---|---|---|---|---|---|
| **R1, all 11** | all 11 | (i) and (ii) | completes, if closure_nuwro's artifact is committed | GENIE S = 4 (pair m = 2), NuWro S = 4, GiBUU S = 2 | 201 (row 1 100, row 2 20, row 3 1, row 4 80) | 207.94 (70.23) | 13.17 (7.11) |
| **R2, all but closure_nuwro** | 10 | (i) and (ii) | **cannot complete** without closure_nuwro's vector, so it stops under (b1) §4.2, unless closure_nuwro is materialised for §3 and then excluded | GENIE S = 4, NuWro S = 3, GiBUU S = 2 | 200 for the retained set (§3 still needs closure_nuwro's applied vector, from its ratio, not a product) | 189.04 (63.85) | 11.97 (6.46) |
| **R3, no A7 (adapter (i) only)** | nominal, W2, W3, W1, stage0c_gibuu, closure_nuwro | (i) only | **cannot complete**: A7_mnvtune's vector needs adapter (ii). Running (ii) only for §3 and then excluding the A7 truths is a choice, not an A0 failure | GENIE S = 2 (nominal as a lone survivor), NuWro S = 3, GiBUU S = 1 (one member) | 121 for the retained set (§3 still needs the A7 truths' applied vectors, through adapter (ii)) | 113.42 (38.31) | 7.18 (3.88) |
| **R4, natives only** | nominal, W2, W3 | none | cannot complete | **GiBUU empty, so the amendment stops** (rev 2 §7) | n/a | n/a | n/a |

### What each option costs beyond price

- **R1.** It needs three things before A0-N:
  - (a) the director binds `adapter_i.py` and `adapter_ii.py` by sha (the files are already pinned by the bound core);
  - (b) closure_nuwro's `nuwro.json` (`38e47eb6…`) committed, so A0-L can schema-check it. Its bytes are not in git.
    Getting them is a small fetch from wherever the pv-ladder prep lives. That is its own package: cov2d's fence and a
    GO, or a local source if one exists, to be checked before any fetch.
  - (c) A0-L re-run, or a bound one-truth check, for closure_nuwro's verdict.

  The failure rule then applies only to genuine A0-N feasibility failures, with no planned loss.
- **R2.** It keeps (b1)'s partition reachable only if closure_nuwro is still materialised for §3. So it saves no fetch:
  the same artifact is needed, and dropping the member afterwards is a choice, which rev 2's failure rule does not
  cover. It loses NuWro's one deterministic-ratio member, and NuWro's slots go from 4 to 3. It saves 18.90 node-h
  (CPU-equivalent) at N = 300.
- **R3.** It removes every A7 truth by choice:
  - GiBUU's V_prior row would rest on one member (stage0c_gibuu, a_k = 1);
  - GENIE's row would rest on nominal plus W2, with the pair split, so nominal becomes a lone survivor whose
    "pre-release evidence must stand without the lost member" ((b1) §3);
  - §3 still needs adapter (ii) to run, so it saves no adapter binding, only the A7 bulk (94.5 node-h CPU-equivalent at
    N = 300).
  - Rev 2 §7 then puts both reduced families (GENIE and GiBUU) before the director before A3.
- **R4.** Infeasible under the bound text.

## 3. Recommendation

**R1, all 11 truths, with adapters (i) and (ii) bound, after closure_nuwro's artifact is committed.** Reasons:
1. It is the only option under which (b1) §3 completes as bound, with no amendment to (b1) and no planned exclusion.
2. R2 and R3 save bulk cost but need the same §3 inputs (adapter (ii) and closure_nuwro's vector). Their exclusions
   would be choices made after A0-L, and rev 2's failure rule covers only failures.
3. The bulk runs on m3246_g (A-P1), where the m3246_g balance last reported by the director (about 23,032) is far above
   any of these figures. The CPU balance (about 141.6 node-h at the last report) is not the binding constraint. Both
   balances are re-read by the bound balance package before A3's binding, so this memo does not rely on them.
4. Feasibility is still tested, not assumed. A0-N's agree-or-FAIL rule and rev 2 §7's failure rule apply to every
   retained truth, and a family that loses members still goes to the director before A3.

**What R1 sets in motion, in order** (each its own package and ruling; nothing runs from this memo):
1. The director binds `adapter_i.py` `7b6aa375…` and `adapter_ii.py` `02eeff6a…`.
2. A closure_nuwro artifact package: locate `ratios/L-5D-PV/nuwro.json` (`38e47eb6…`), with a local search first and a
   fenced fetch only if needed, then commit it and re-check A0-L for closure_nuwro.
3. The A0-N package (pre-release, legacy products): 201 products, the comparison and alignment rules of rev 2 §7, and
   follow-up F5.
4. After EAVAIL139's products: the production A0-N pass on 139.57 inputs, (b1) §3's partition record, and the slot
   manifest, all before the written release.

## 4. Open points for the readers

- Whether "the retained set" may lawfully exclude a truth by choice after A0-L (R2, R3), given that rev 2 §7 speaks of
  losses and (b1) §3 requires all 11 for the partition.
- Whether closure_nuwro's artifact can be resolved without a NERSC fetch, and whether its UNKNOWN-NOT-COMMITTED verdict
  changes once it is committed.
- Whether the CPU-equivalent prices are the right comparison basis, given that A3's GPU price comes only from A2's
  record.
