# EAVAIL139-V1 DECLARATION (draft r4, 2026-12-02): v1's truth E_avail at 139.57 MeV, Option R

**By** ibu-chi, on the director's GO (2026-12-02, ruling 3). **It authorizes nothing.** Each run needs its own
binding, the director's GO and cov2d's ack.

**r4 history.** r4 answers round 3 of the scoped verification of r3 (`591c14fb…`), both families.
`reads-r3/DISPOSITIONS.txt` maps each item. Every DISPOSITIONS path here is in the committed tree, beside this file.
**Round 4, the last read** (both families, on 55dac041), is answered here too. `reads-r4/DISPOSITIONS.txt` maps every
item and lists what is left open for the director's ruling. There is no round 5.

**r3 history.** r3 answers the round-2 scoped verification of r2 (`256a9e26…`): Grok, 0 OPEN, 4 PARTLY, 1 new MAJOR;
codex-school2, 0 OPEN, 14 PARTLY, 7 new MAJOR. `reads-r2/DISPOSITIONS.txt` maps each item to its section here.

**r2 history.** r2 answers the two-family read of r1b (`bca16b27…`):
- Grok 1.0.92 (grok-4.7, high): NOT READY, 9 MAJOR;
- codex-school (gpt-6.2-sol, high): NOT READY, 12 MAJOR.
Every finding is accommodated. `reads-r1b/DISPOSITIONS.txt` (beside this file) maps each one to its section here.

**Authority:**
- **Joseph, 2026-12-02,** verbatim through the director: "yes nothing should be v2 only especially not if it lands
  before Ben and I put out the paper".
  - This supersedes item 2 of `DECISION-20261130-joseph-eavail-139-for-v2.md` ("v1 is unchanged").
  - The decision record is the director's to write, not this declaration's.
- **The director's rulings on PR #1629's memo 1 (2026-12-02):**
  - (1) Option R first. Option F after it, only on a healthy NERSC.
  - (2) The labelled-as-135 list, and the add-ins after the core, in a fixed order.
  - (5) The NERSC order.
  - Also the C-SIZE rule in §4.
- **Carried by citation:**
  - #622 (`ASSESSMENT-20261031-eavail-charged-pion-mass-switch-pricing.md`);
  - `v2-20261130/eavail139/EAVAIL139-DECLARATION.md` §1-§3;
  - `EAVAIL139-BINDING-1.md`;
  - memo 1 (`scoping-20261202/MEMO-1-EAVAIL139-INTO-V1.md`), whose cost table is corrected in §2 below.

**Two definitions used throughout:**
- **The freeze instant** is the UTC time the director records as the v1 numbers freeze, which is Joseph's date.
  Until it is recorded, no swap, add-in or late product may replace a frozen one.
- **"Printed truth-E_avail item"** means any number, figure, table cell, caption or sentence in the note whose value
  depends on truth E_avail, directly or through a generator prediction converted with the E_avail constant.

## 1. What changes for v1

- **v1's printed measurement on truth E_avail becomes 139.57 MeV.** The definition is main's since #1569
  (`CVUniverse.h:364`).
- **Each printed truth-E_avail item, or each separable clause of one (§5's clause rule), gets exactly one disposition
  in §5's table:** REBUILD, LABEL-135, or WITHHOLD.
  - **The fail-closed default:** an item that isn't in the table blocks the build, until the director assigns it
    (§4, C-PUBLISH).
- **Unchanged:** reco E_avail, the data, the weights and the 2D result (#622 §2).
- **The pinned commit `dbf6dcb2`** (the v2 declaration's §8) becomes the 135 MeV **pre-switch reference**. O5 and
  C-SIZE measure against it.

## 2. The Option R chain, with its barriers

The inputs are binding 1's outputs (A1-A3) and binding 2's (A4).
- **Launchers:** each step reuses its existing launcher with new input paths and shas. Any changed byte goes to the
  director before it runs.
- **Costs:** **M** is measured and **D** is derived. Where the scope of a figure needs saying, it is stated.
- **Account:** every step is CPU, on m3246.

<!-- absence-ok: the table names unmeasured costs (the tenth A4 dump and the CFS stage); memo 1 §7 carries their search -->
| order | step | product | needs (barrier) | node-h (cap) | wall (scope) |
|---|---|---|---|---:|---|
| 0 | binding 1, as bound | A1-A3 | — | 2.3 expected (6) | 1.7-2.3 h; 4.6 h at half rate |
| 1 | binding 2 | A4: all **10** lateral endpoints, re-dumped at 135 to reproduce their recorded shas (C-NULL), then patched | the CFS stage through `remote.py` (697e3099), **on compute only** (not DTN): the compute × CFS row of cov2d's table (bac9e099), as binding 1 records (`EAVAIL139-BINDING-1.md:23-26`). login × CFS is banned | M 0.430 for 9 historical dumps; the tenth and the stage unmeasured (cap 2.18, #622 A4) | 710 s mean per dump (D) |
| 2a | the downstream binding | the S1 pilot | 0 | M 0.201 (0.5) | 722 s |
| 2b | ″ | S1 P1, P2 and seed | **the 2a pilot admitted** (its G3/G4 rules, `s1/LEDGER.tsv:2`) | M 5.841 (15.0) | 7,232 and 7,226 s for P1 and P2, concurrently; 6,570 s for the seed job, which started an hour later and ended after them (`s1/LEDGER.tsv:3-5`) |
| 2c | ″ | Set A and the (e) CV: 50 replicas | 0 | M ≤ 2.593 (whole historical allocation, including other work) (4.0) | 638-667 s per unfold |
| 2c′ | ″ | **O5's seed-matched 139.57 CV** (seed 42, the (e) settings), made once and reused by C-SIZE and the headline | 0 | D 0.25-0.5 (#622 §7.8) (1.0) | 692.9 s unfold (#622 §7.8) |
| 2d | ″ | A7: 10 lateral unfolds | 1 | M 0.336 (1.25) | 967 s mean (D) |
| 2e | ″ | MP-1: dumps at 139.57 (jobs `60045768-70`) and unfolds (`60046417`, `60046419`, `60046421`) | MP-1 loops fenced by cov2d | M 0.894 (2.0) | ≤ 369 s, then ≤ 722 s |
| 2f | ″ | 5B job A | 5B merges fenced | M 0.577 (1.0) | 2,078 s |
| 2g | ″ | **the pooled ALL-vs-MP-1-zero control** (`fd/LEDGER.tsv:49-53`) | 2e, 2f | 0 | login |
| 2h | ″ | 5B job B | **2g passes** | M 0.319 (1.5) | 1,149 s |
| 2i | ″ | RE-1: 3D P3, 4D P4 and the figure operands | own dumps; **3 done** | M 0.534 (6.0) | 428 + 913 + 205 + 375 s |
| 2j | ″ | EVW5D | 2c | M 0.216 (0.5) | 776 s |
| 3 | login | A9 generator grids, including NuWro re-flattened and the GENCMP arms | raw samples fenced | 0 | 15-140 s per build |
| 2k | the downstream binding | PV: prep, J1, J5 | **3 done** | M 0.553 (1.0) | 318 + 861 + 811 s |
| 4 | login, local | S1 assembly; C_e; V_F by §3; C_resp; C_model; the 5B readers and C_PL,5D; the data product; Stage G and its diagnostics; the flux bootstrap; H2's support, purity and stability readout (§5 row H2) | every step above | 0 | hours |
| 5 | local | the values macros under C-PUBLISH; supplemental CSVs; figures; check_sec4 rebinding; EVW5D checks | 4 | 0 | hours |

<!-- absence-ok: scoping statement of what the core total includes; memo 1 §7 carries the stage search -->
**The core total is ≈ 15.0-15.3 node-h measured or expected,** with a cap of 41.93 (the sum of the per-step caps in the table: 6 + 2.18 + 0.5 + 15.0 + 4.0 + 1.0 + 1.25 + 2.0 + 1.0 + 1.5 + 6.0 + 0.5 + 1.0).
- It is 2.3 + 0.430 + 0.201 + 5.841 + 2.593 + (0.25-0.5) + 0.336 + 0.894 + 0.896 + 0.534 + 0.216 + 0.553.
- It excludes the tenth A4 dump and the stage, which are unmeasured.
- Set A's 2.593 is a whole historical allocation, so the true charge is at most that.

**C-FLUXW, the flux-universe weights (the director, 2026-12-02).**
- **The finding:** tier3-design found that the unified-throw driver draws flux universes uniformly
  (`unified_throw_cov.py:16,719`), ignoring our ν-e (FHC+RHC) + IMD constraint weights. minerva-lib is now auditing
  the adopted products read-only.
- **The audit's finding** (minerva-lib, both families agree; the director, 2026-12-02): the adopted C_e and V_F chain
  already applies the ν-e + IMD weights. The weights enter as covariance weights on the universe vectors in
  `s1_assemble.py:13-14,125-144`, CONSTRAINT_SHA256 `e38ad7d2…`, and in `b5d_build.py:286,362`. S1 draws no universes,
  so the uniform-draw omission is confined to the fine-grid V_Z/V_EW family (`unified_throw_cov.py:719,1047`).
- **The requirement:** Option R's C_e is assembled by `s1_assemble.py` at its pinned sha, with the constraint file at
  `e38ad7d2…`. The downstream binding cites minerva-lib's audit by its commit (`fluxwgt-audit-20261202/`).
  - The check recomputes the C_e flux block independently, as the weighted covariance of the bank universes'
    cell vectors with the pinned normalized weights, and compares it with the assembled one.
  - Universe index u ↔ weight index u is pinned by the bank's universe list.
  - **The pass predicate:** max_ij |C_recomputed − C_assembled|_ij ≤ 1e-12 · max_ij |C_assembled|_ij, over the whole
    flux block. Anything else, or a missing operand, is a STOP.
- **The weight source:** if it is `SetNuEConstraint` (`runEventLoopOmniFold.cpp:1698`), its read of cov2d's NuE file
  is under cov2d's terms and fence, named in the binding.

**F1 has left the core.** F1's ratios (F1a, F1b′, F1c; M 1.024) feed only LL5D and the F1 grade. Under Option R the
grade is LABEL-135 (§5), so F1 is a precondition of Option F instead. F1 runs only after order 3, because it needs the
matched nominal grid: A9's GENIE v3 conversion at 139.57.

## 3. The φ rule (Option R)

- **The pinned trigger record** is `docs/orchestration/state/ben-b-20261124/blocks5d-20261124/record/blocks5d.json`,
  sha256 `c465768b490acc96515c5340585b8ff1f14735254f269af605ffaf182ae521f9`, field `fluctuation.trigger`:
  - R1 ACTIVE, φ = 1.0912132646494956;
  - R2 ACTIVE, φ = 1.29239214321498;
  - R3 ACTIVE, φ = 2.977418559678081.
  These are used at full precision. The note prints them to two decimals: 1.09, 1.29, 2.98.
- **The construction:**
  - The bands are the descending eigenvalue ranks 1-4, 5-8 and 9-16 **of the 139.57 C_e**.
  - V_F is the first return value of `b5d_build.py`'s `fluctuation_block(C_e, trig)` (`:223-233`), which returns
    (V_F, L).
  - `trig` maps the integer band index to the record's entry: {0: trigger["R1"], 1: trigger["R2"], 2: trigger["R3"]},
    each with its `active`, `phi` and `state` as recorded.
  - The output, the full inflated block L C_e Lᵀ, **replaces C_e** in the reported sum
    (`sec5_multidim.tex:46`).
- **The Option R path is its own invocation.** It does not run the stock B5D build, which re-derives the trigger
  from the LL5D toys (`b5d_build.py:444-451`).
- **C-PHI checks it:**
  - the record's sha;
  - the three states;
  - the band ranks;
  - that the returned V_F equals the block that the check recomputes independently from C_e_139.57 and the
    converted record trigger, bit for bit.
  - **C-PHI is Option R's control.** Option F has its own, C-PHI-F (below).
- **The note's wording:**
  - The note says the factors come from the pseudo-experiment study on the 135 MeV definition, applied to the
    139.57 MeV covariance.
  - The values generator's assert of the two-decimal triple (`make_values_fived16.py:779`) stays as it is for
    Option R.
- **Option F** (an LL5D rebuild: F1 after order 3, then LL5D; ≈ 73.4 + 1.0 node-h D) runs only after the core, only
  on a healthy NERSC.
  - **The cost's scope:** 73.4 is the derived producing chain. It excludes queue wait (the AR23 gate pended about
    40 h) and the 1.25 node-h crash-check rerun.
  - **It has two stages and a single decision.**
  - **F-a, the candidate.** All of this is built in a separate namespace, and none of it is printed:
    1. **PASS records** for each LL5D stage the November run declared:
       - vi, calibration, the AR23 and G18 gates, pilot, bulk, null and readout;
       - for both tunes and both transport readings;
       - under the November declaration's own criteria and code, at the commit of the binding that bound each stage:

         | stages | governing text | bound by, at |
         |---|---|---|
         | the design | `LL5D-DECLARATION.md` (sha256 `6748d418…`) | `LL5D-BINDING-1.md`, M `1acdee66…` |
         | vi, calibration, the clipping gate, the AR23 and G18 gates | amendment A1a, with addenda A1a.1 and A1a.2 | `LL5D-BINDING-2.md`, M_A1a `e92e9467…`, and its addenda |
         | pilot, bulk, walls, clipcheck, null and readout | amendment A1b, with addendum A1b.1 | `LL5D-BINDING-3.md`, M_A1b `585ccb84…`, and its addendum |

         The Option F binding pins each addendum's binding commit, from its receipt. A stage with no recorded binding
         commit is a STOP before any F job;
       - with complete toy and null manifests, whose shas are in the receipt.
    2. **Any job that ended non-zero** is covered by a director ruling recorded before F-b, as November's rc-8 and
       rc-129 lanes were (`receipts-ll5d/bulk/README.md:49-99`).
    <!-- absence-ok: UNRESOLVED and UNMEASURED name b5d_build.py's band states (:209-219), not a missing study -->
    3. **The candidate B5D build.** The stock `b5d_build.py` refuses the candidate's inputs: it checks its
       `COMMITTED` pin table (`:43-53`: the 135 `fd_data_product_cpl_C_e.csv`, the S1 assembly record, the HPSS
       toy list and the November null receipts, plus the B5D declaration and its amendments A1 and A2), runs
       `check_ll5d_pins` (`:258`, called at `:360`), pins the 1,654 toy products through `manifest_pins`, which reads the
       HPSS toy list (`:245-251`), compares each null receipt's `products_sha256` (`:369-371`), and reads the pinned
       135 C_e (`:447`).
       - So F-a uses a reviewed variant whose diff from `b5d_build.py` at its pinned sha changes **only** those pin
         values and input paths, at exactly these sites (`:43-53`, `:245-251`, `:369-371`, `:447`): to the 139.57 `C_e`,
         F's null receipts and F's toy manifest.
       - Every check stays.
       - Its sha goes to the director before it runs, and a committed diff check confirms the diff's scope.
    4. **The B5D build passes C-PSD and C-FIN, and returns a usable block:**
       - V_F is not None and is finite;
       - at least one band is ACTIVE;
       - every band's state is one of `b5d_build.py`'s ACTIVE, RESOLVED-INACTIVE, UNRESOLVED or UNMEASURED
         (`:209-219`), handled by its declared rules unchanged.
       If every band is UNRESOLVED or UNMEASURED, B5D returns V_F = None, and Option F is not admissible.
    5. **C-PHI-F:** the F trigger record's sha is pinned, and V_F equals the **first return value** of
       fluctuation_block(C_e_139.57, F's converted trigger), which returns (V_F, L), bit for bit, recomputed
       independently.
    6. **A full candidate re-run:** order 4 in full (V_F, the data product, Stage G and every covariance consumer),
       then order 5, including:
       - the rewritten attribution sentence;
       - the values generator's triple assert changed by a reviewed commit, with its sha sent to the director;
       - every C-PUBLISH and claim-review check passing on the candidate build.
  - **F-b, the activation.** Only after F-a is complete does the director record one decision: activate, or not.
    - The candidate replaces the Option R set only on a recorded **affirmative activation**, timestamped **before the
      freeze instant**. A recorded "not activate", or no record, leaves Option R.
    - If F-a is incomplete at the freeze instant, or any condition fails, Option R stays.

**Missing or unruled evidence leaves the complete Option R set in force.**

## 4. Controls, fixed before any number is read

**Every control is fail-closed.** A failure is a STOP, reported to the director, never corrected silently. A control
whose operands are missing has failed; it hasn't passed.

### C-NULL

- **The manifest.** Before binding, a manifest lists every 135 MeV reference **independently recorded** by an
  earlier run, by file sha256:
  - `of_inputs_5d.npz` `07fccc1a…`;
  - the bank's `cv.npz` `072643e1…`;
  - the detector dump's recorded shas;
  - the lateral dump shas in `s5p/s3-latunfold-tasks.tsv`;
  - MP-1's and 5B's recorded dump shas from their receipts.
- **The test.** With the shift set to zero, the new path's output equals each reference **byte for byte**. There is
  no tolerance, which tightens the v2 declaration's "or its declared tolerance".
- **What fails it:**
  - a reference with no independent record;
  - two outputs of the same new path agreeing with each other, which does not count;
  - binding 1's target-mass `check` mode, which is a different test and does not satisfy C-NULL.

### C-EXACT

- **Applies to:** every file whose dump applies the scalar patch `MC_eavail − 0.00457 × MC_npip`. That covers binding
  1's inputs, binding 2's laterals, MP-1's loops, 5B's merges, RE-1's 3D/4D inputs and any add-in input.
- **The one reference is the CV population MP-2 scanned:** the 32,849,103 MCgen rows of A1's pre-patch
  `of_inputs_5d.npz` `07fccc1a…`, each joined to its MAT particle list (C1-C3). MP-2's count covers exactly those lists:
  0 of 34,858,834 π± with stored E ≤ 139.57 MeV (#622 §7.5).
- **The count transfers to a file only by containment in that population.** The test uses the 7-tuple (`MC`, `MC_pz`,
  `MC_eavail`, `MC_q3`, `MC_W`, `MC_npip`, `w_truth`) of each truth tree, `mc_signal_reco` and `mc_truth_denom`,
  NaN-aware.
  - **The event key:** where a tree carries (`mc_run`, `mc_subrun`, `mc_nthEvtInFile`), MP-2's join key
    (`eid.pack_identity`, `mp2_s1_dump.py:261`) is added to the tuple, per playlist, and matched against S1's
    stored keys. A tree without those branches is matched on the 7-tuple alone, and its receipt says "tuple
    identity". Which branches each tree carries is fixed in the binding, before any run.
  - **Binding 1's A1** (`of_inputs_5d_v2.npz`). Its pre-patch file `07fccc1a…` is the population itself, row for row
    (MP-2's C1, `s1_receipt.json` `controls.C1_admission`). C1 is **not** replayed on the patched file, because its
    E_avail column has changed. The patched file is tied to the pre-patch one row by row instead:
    - every array other than the truth E_avail column, and MCgen's other four columns, equals pre-patch A1's byte for
      byte;
    - **the pion count of each row** is recovered from the file pair: n̂(i) = round((E_pre(i) − E_post(i)) / 0.00457).
      Then `shifted32(E_pre, n̂)` (`eavail139_patch.py:790`) must equal E_post bitwise. And the sha256 of n̂ as
      little-endian int64 must equal the receipt's `npip_as_read.signal` sha (`npip_record`, `:778-781`): the MC_npip
      column the patch tool read from the source omnifile, row-aligned by its own C-NULL (`:8-10`).
  - **A2** (the bank's `cv.npz`, which carries no pion count, #622 §7.7):
    - its MCgen is tied to A1's row for row: through MP-2's `cast`, it equals A1's MCgen bitwise on all 32,849,103
      rows, sentinel rows included, with MCreco, pass_reco, pass_truth and measured equal
      (`s5p_universe.check_alignment`'s fields, `:64-80`). This runs on the pre-patch pair and on the patched pair;
    - its MCgen E_avail column and `td_ea` take the same n̂ test against their pre-patch values, each recomputed with
      the patch tool's own shift for that array's dtype (`shifted32`, or `eavail_pion_mass.shift_eavail_gev`). The n̂ shas must equal
      the receipt's `npip_as_read` signal and truth_denom shas;
    - the `td_*` rows are the source omnifile's `mc_truth_denom` rows, reproduced bitwise at 135 by the patch tool's
      C-NULL. That tree's 7-tuple multiset equals `mc_signal_reco`'s (#622 §7.5, `step0b.json`), so MP-2's count
      covers them.
  - **A3** (the 33 detector-bank files). The weight files are copied unchanged and checked by sha. Each
    `{tag}_denom_nd` is a histogram, so it is tested at histogram level, not per row. Its identity is the patch tool's C-NULL, which
    reproduced every stored 135 histogram bitwise from the source tree, plus one more check: A3's receipt
    `npip_as_read.truth_denom` sha and count must equal A2's. That is labelled a histogram-level identity.
  - **A missing receipt field is a STOP.**
  - **the laterals:** each endpoint's multiset equals the CV omnifile's;
  - **MP-1:** each of the 12 per-playlist loops equals the CV population's sub-multiset for that playlist, as
    MP-2's per-playlist offsets define it (`s1_receipt.json` `playlists`). The 12 together equal the CV;
  - **5B:** ALL equals the CV multiset, and the three period products PA, PB and PC partition it;
  - **RE-1's 3D/4D inputs and the add-in inputs:** each multiset is a sub-multiset of the CV population. Where the
    producer recorded its population, the file must also equal that record. That is an extra check, never a
    substitute.
- **There is one outcome.** A file that is not contained in the CV population is a STOP, whatever its producer
  recorded. Matching another producer's population doesn't establish that MP-2 scanned its lists.
- **Each of these is a STOP:**
  - a file whose identity fails;
  - a missing branch;
  - an empty scan;
  - any π± with stored E ≤ 139.57 MeV found anywhere.
- **No bound-and-continue path exists.** The recovery is a direct 139.57 event-loop re-dump from main's code, bound
  separately, with its own identity check.

### C-SIZE

**The references are pinned:**
- `step0.json` `c284a6b3092610f297e0e511cdfd0dc1ba59b19183eea5ab26df959b6897895e` (prior);
- `step0b.json` `d0ea2797fc1f8db4757acb0dab543e4df1a4f0a52586329493fa7bfbd3253877` (first order);
- the 135 central product `data_b-_j-.npz` `fb5cc679…`;
- the 135 matrix C_total + C_resp: `fd/data-product/fd_data_product_C_total_plus_C_resp.csv`, sha256 `20a4b9d8…`
  (`fd_data_product.json` `b79556f0…`), as #622 used;
- the H2 map: the committed definition `b6790761…` and `fine_map` `930326a3…` (#622 §7), kept as bound.

All 16 cells R00-R15 are evaluated, in the committed cell order. The operands must be finite and the σ positive. A
missing cell is a breach.

**Prior level.** For each cell, r_c = (P139_c − P135_c)/P135_c, where P135_c > 0 is the 135 prior-level cell
integral. The test is |r_c − r0_c| ≤ 1e-12, with r0_c from `step0.json`'s `truth_denom.cells_rel_change`. This is an absolute test on the relative
shift. Five cells (R01, R05, R09, R13 and R14) store small non-zero residuals, |r0| from 1.7e-16 to 1.3e-15. They
are tested against those stored values like every other cell, not skipped.

**Unfolded.** The terms:
- Δ_first,c is the signed first-order relative change, `step0b.json`'s `a_unfolded_cells_rel_change`, as a fraction.
- Δ_exact,c = (f139_c − f135_c)/f135_c, where:
  - f135 is the pinned 135 central;
  - f139 is O5's seed-matched CV (2c′): seed 42, the same estimator settings and the same H2 map.
- s_c = √((C_total + C_resp)_cc) / f135_c, from the pinned 135 matrix.

The rules:
- **If |Δ_first,c| > 0.05 s_c:** sign(Δ_exact,c) = sign(Δ_first,c), and |Δ_exact,c − Δ_first,c| ≤
  max(0.5 |Δ_first,c|, 0.05 s_c).
- **Otherwise:** |Δ_exact,c| ≤ 0.1 s_c.

**Who runs it, and when:** a committed checker, run locally on the fetched products, with its output committed.
- The prior part runs on binding 1's outputs.
- The unfolded part runs on O5's CV, before any order-5 step.
- O5's CV is mandatory. If it is missing at order 5, that is a breach.

**What a breach does:**
- **It is a STOP and a report, not a gate on 139.57,** which stays Joseph's decision.
- **It BLOCKS v1 inclusion** of the 139.57 numbers until the director has ruled on its cause (the director,
  2026-12-02).

**The printed `\fvval{eav-cellmax}`** uses the reported 139.57 covariance. That is a separate scale from s_c, and it
is stated in the values generator.

### C-ZERO-SEED

- **The roster** is the recorded seeds 45, 48, 51 and 54 × b 1-20 (`s1/LEDGER.tsv:5`). All 80 outputs must be present.
- **The test has two parts:**
  - G5's declared checks (`S1-DECLARATION.md:184`);
  - **equality:** for every b, each of the four seeds' 16-cell vectors equals the seed-42 vector with the same b,
    bit for bit.
  Together these are the five training seeds the note says agree (`sec5_multidim.tex:44`). The zero seed term is
  printed only if both parts pass.

### C-PHI

Defined in §3.

### C-PUBLISH, which replaces r1's C-LINK

- **The disposition manifest.** A committed manifest maps every pin key of `make_values_fived16.py` (both arms:
  `READOUTS` at `:30-192` and `NOPL_READOUTS` at `:196`, keyed by (arm, key), since the two arms reuse key names) and of `make_values_landed.py`, and every hand-typed truth-E_avail literal and caption in the note, to §5's disposition.
- **The rules for each disposition:**
  - **REBUILD:** the key points to a committed 139.57 receipt.
  - **LABEL-135:** the key keeps its 135 pin byte for byte. Changing it needs that add-in's GO.
  - **WITHHOLD:** the sentence and its macros leave the build.
- **What a generator run must not do:** write a REBUILD key from a 135 receipt, or a LABEL-135 key from a 139.57
  receipt. The manifest check fails the build if it does.
- **The generators' hard asserts encode historical outcomes:** the 19 % response increase (`:758`), the quadrant
  verdicts, the H2 stability range and cells (`:1028-1033`), and the φ triple (`:779`). A trip is a **claim review**:
  a STOP to the director, with the claim's text reviewed before any edit. Asserts are never edited to pass.
- **Figures and released arrays:** each figure sidecar and released array is checked against **its own** binning and
  operands, by its disposition:
  - **Binning:** a product on the 16-cell H2 binning (the supplemental CSVs, the data product) is checked for the
    committed H2 cell order. 3D P3, 4D P4 and the Ascencio super-cells are checked against the binning their own producers
    record. **EVW5D's release is unbinned,** so it has no binning check. Its event arrays are checked by sha against
    EVW5D's 139.57 receipt (2j).
  - **Error bars:** a product carries a covariance when it prints or plots **any** uncertainty. Its σ (sidecar or
    array) must equal √diag of the matrix its caption or text attributes them to, to |Δσ| ≤ 1e-12·σ. For example, the
    headline figure's bars (`sec5_multidim.tex:16`, "the reported covariance") must equal the 139.57 reported matrix,
    by its sha. A product's "own operand" is admissible only where its caption names that operand.
  - **Covariance**, by disposition. For REBUILD, it is checked against the 139.57 reported
    matrix's sha, or that product's own 139.57 covariance operand. For LABEL-135, it is checked against the pinned 135
    matrix or operand sha it was made from.
  - **A central-value-only product** (the 3D and 4D figures, `sec4_higherdim.tex:14`) has no covariance check. Its
    central operand's sha is checked by its disposition.
  - **A retained historical figure** (LABEL-135) keeps its bytes, checked by its sha.
- **The WITHHOLD path in the generator:** the values generator reads `xk` and checks it against `cr`
  (`make_values_fived16.py:626,660,916`). Order 5 adds a reviewed WITHHOLD switch, with its sha sent to the director,
  that skips `xk` and the verdict macros **whenever the manifest's disposition of X is WITHHOLD**.
  - That holds whatever add-in 4's state is: pending, failed, declined, or finished after the freeze.
  - The switch turns off only when the manifest records X as REBUILD, before the freeze instant.
  - The core build doesn't depend on X.
- **The hand-typed literals** are each re-derived from a named REBUILD receipt, and their check is added to
  `check_sec4_receipts.py`. They include the 3D spectrum numbers, the 0.141 % and 3.7 % anchors, the MEC gap and FSI
  numbers (`sec4_higherdim.tex:17-27`), and the Ascencio 9.2 % and 6.0 % (`:41`).

## 5. Dispositions of every printed truth-E_avail item

- **REBUILD** items come from §2's chain.
- **LABEL-135** items keep their 135 operands and print with a qualifier, worded by Joseph through rewrite-helper,
  that names both definitions.
- **WITHHOLD** items leave the note until their matched rebuild exists.

**The mixed-evidence rule.** A sentence whose evidence would mix the two definitions is **WITHHELD**, with no
qualifier exception. Changing that needs an amendment of this declaration. An example is a verdict resting on a
rebuilt difference and a 135 scan.

**The clause rule.** A caption or sentence holding separable clauses takes each clause's own disposition, with the
LABEL-135 qualifier placed in its clause. The paragraph `sec5_multidim.tex:9` and the headline caption `:16` are split this way:
- the cell values and the caption's error-bar clause are REBUILD;
- the "too small at both held-out tunes" sentence of `:9` and the caption's undercoverage clause are LABEL-135,
  under the LL5D row.
If the clauses can't be separated, the item is WITHHELD.

| item | note sites | disposition |
|---|---|---|
| the 16-cell result f, the reported covariance and its blocks (C_e, V_F by §3, C_model, C_resp, C_PL,5D), per-cell σ, correlations, groups | `sec5_multidim.tex:9-51`, except two LL5D clauses: the sentence of `:9` "The reported uncertainties are too small for the deviations seen at both held-out tunes …", and the undercoverage clause of `:16`; `appC_supplementary.tex:105-179` | REBUILD (2a-2h, 2k, 4) |
| **H2** support, merge and omitted-box counts, regions, purity and stability | `sec4_higherdim.tex:65-102`; `appA_methods.tex:189`; `make_values_fived16.py:997-1033` | REBUILD. **The 135 physical boxes and cell order are kept as bound.** Support, purity and stability are re-measured at 139.57 by the H2 readout (order 4: `s5p_stage1_inspect.py`, `h2_definition_describe.py`). O5 and C-SIZE use the same boxes. A change in the stability range is a C-PUBLISH claim review |
| Stage G comparisons, G-DIAG and follow-ups, the flux bootstrap, generator residuals, quadrant **differences** | `sec5_multidim.tex:57-61,130-143`; `appC_supplementary.tex:183-218` | REBUILD (3, 4) |
| the quadrant **verdict** sentence ("All four differences meet … and the scan over cross-covariances") | `sec5_multidim.tex:59`; `appA_methods.tex:320` | WITHHOLD until add-in 4 (GENCMP X) is rebuilt; then REBUILD |
| 3D P3, 4D P4: the spectrum numbers, the 2D anchor (0.141 %, 3.7 %), the mode decomposition, MEC/FSI numbers and figures | `sec4_higherdim.tex:14-30`; `appC_supplementary.tex:82-101` | REBUILD (2i, 3, 5), with the literals under C-PUBLISH |
| the 4D-vs-Ascencio central values (9.2 %, 6.0 %) | `sec4_higherdim.tex:41` | REBUILD from P4 at 139.57 with the historical super-cell recipe (`compare_ascencio_fullcov.py`'s central part), against Ascencio's published values on THEIR open-list definition. The printed sentence has **no** definition qualifier today: the disclosure (CLAIMS row "L7 / Ascencio") is printed only in the records, `records_r04_higherdim.tex:356`. So the sentence **gains** one, in Joseph's wording through rewrite-helper, stating that the two analyses define true E_avail differently. Rewrite-helper's relay of that wording counts as Joseph's approval (the director, 2026-12-02), and the disposition names the relay message with its UTC time when it arrives. Until a relay is recorded, the sentence is WITHHELD; if none exists by the freeze instant, it stays WITHHELD. It stays until the Ascencio declaration's result replaces it |
| EVW5D unbinned release | `main_note.tex:64`; `appD_reproducibility.tex:25-28` | REBUILD (2j) |
| `eav-cellmax` and the definition sentence | `sec2_method.tex:54-64` | REBUILD from O5 and C-SIZE; wording per §6 |
| purity maps, the (E_avail, W) excess map and q3 projection; V_Z and its seed and projected-covariance companions | `sec4_higherdim.tex:32-38,43-63`; `appC_supplementary.tex:64-69`; `appA_methods.tex:193-203,319`; `values.tex:182-222` | LABEL-135 |
| deterministic-purity coverage (51 of 153, `paper_fig_coverage`) | `appA_methods.tex:170-181,314` | LABEL-135 |
| signal-only closure and injection (3D, 4D, 5D); background-inclusive closure; the generator-sized E_avail change; withheld generator-derived shapes; the hidden q3 deformation | `sec5_multidim.tex:79-88`; `appA_methods.tex:301-306` | LABEL-135 |
| GBDT model dependence, background residual, prior response | `appB_negweight.tex:98-107`; `appC_supplementary.tex:224-226,264-282` | LABEL-135 |
| rounding, ENS1, paired rounding and bootstrap containment, A3 R16, valid-region rescoring | `sec5_multidim.tex:113-116`; `appA_methods.tex:203,317-318`; `appC_supplementary.tex:286-290,368` | LABEL-135 |
| PRR, Tier 3, the noise-free IBU, GBDT model-dependence diagnostics | `sec5_multidim.tex:95-105`; `appA_methods.tex:310`; `appC_supplementary.tex:233-253` | LABEL-135. The qualifier names the covariance vintage that scored them |
| the 3D classifier-family result (0.7 %-1.4 %) | `sec5_multidim.tex:110-111`; `appA_methods.tex:311` | LABEL-135 |
| reporting-resolution study (two joint grids, the E_avail-W plane) | `appA_methods.tex:308` | LABEL-135 |
| the truth-migration sentences beside the control-corner figure ("migration in the muon momenta …"; the median same-bin probability 0.58-0.61) | `appC_supplementary.tex:73` | LABEL-135. The reco-only figure and its Pearson sentence are kept |
| supplementary purity projections | `appC_supplementary.tex:255-260` | LABEL-135 |
| the joint test, power, coarse and target/shift checks; F0/F0b grade (O1) | `sec5_multidim.tex:93,145-148`; `appA_methods.tex:205-259,309,321-323`; `values_inference.tex` | LABEL-135. The F0b qualifier names the covariance vintage that scored it |
| F1 held-out bias grades (Poisson and noise-free) | `appA_methods.tex:135,159,309`; `values_fived16.tex` `f1-*` | LABEL-135 (F1 is rebuilt only for Option F) |
| LL5D coverage counts, the headline "too small at both tunes", REGRADE and REGRADE-VF conclusions (the bias-versus-scatter split; the about-two-thirds and about-half reductions) | `sec5_multidim.tex`: the "too small … at both held-out tunes" sentence of `:9`, the undercoverage clause of `:16`, and `:119-127`; `appA_methods.tex:159,316` | LABEL-135. The qualifier names **the 135 MeV draws and the covariance vintage that scored them**, so the matrix in those sentences can't be read as the 139.57 reported covariance |
| 1B: the first entry-gate stop and the staged stop | `appA_methods.tex:315`; `make_values_fived16.py:73-75` | LABEL-135. O2 (1B stage 2 at 139.57) replaces the first only if it lands before the freeze instant |
| **add-in 1:** CT-3b species and W2b closure scores | `appA_methods.tex:307` | LABEL-135, then REBUILD if it lands before the freeze |
| **add-in 2:** REF-G1, five-iteration IBU vs OmniFold on data | `sec5_multidim.tex:72,107-108`; `appA_methods.tex:312` | LABEL-135, then REBUILD if it lands before the freeze |
| **add-in 3:** RPD and Fig. 5's unfolded right-panel points | `sec5_multidim.tex:65`; `sec3_twod.tex:90-97` | LABEL-135, then REBUILD if it lands before the freeze |
| **add-in 4:** GENCMP X's matched cross-covariance scan | `sec5_multidim.tex:59` | WITHHOLD (see the verdict row), then REBUILD if it lands before the freeze |

**The add-ins' order** (ruling 2) is 1 → 4. Each runs on its own GO, after the core.

**Add-in walls,** correcting memo 1's "each under an hour":
- RPD's job B ran 1:38:11;
- GENCMP X's BOOT ran 2:55:23.

**O2's slot** in the order is the director's.

**Coverage of this table.** The binding author runs a final sweep of the built note for truth-E_avail items not in
this table. Anything it finds goes to the director under C-PUBLISH's fail-closed default.

## 6. Note text and records

**The definition:**
- Eq. (1) (`sec2_method.tex:54`) moves to 139.57.
- The sentence at `:60` states 139.57, with the v1 → 139.57 size from O5.
- `\fvval{eav-cellmax}` changes producer and meaning.
- The comment lines at `:63-64` are rewritten.
- All of this is Joseph's wording, through rewrite-helper.

**Other note sites:**
- `appD_reproducibility.tex:133`;
- `primer_body.tex:164-167`;
- the records `records_r02_method.tex:85-86` and `records_r04_higherdim.tex:59,69`, kept as history with a pointer;
- every LABEL-135 qualifier in §5.

**Records:**
- `docs/EAVAIL_DEFINITION.md` §1 and §3;
- UD-002 and `DECISION-20261101-joseph-eavail-keep-135.md`, marked superseded by the director's record;
- OI-30;
- the claim-to-evidence and fact ledgers;
- the data product and deposit, which stay HELD under Joseph's 12-01 decision.

## 7. Sequence and NERSC order (ruling 5)

1. r4 goes to the director, committed by sha. Then round 4, the LAST verification read (the director, 2026-12-02). A real
   blocker left after round 4 goes to the director to rule. There is no round 5.
2. Binding 1's submit, LAST in tonight's queue.
3. Binding 2.
4. The downstream binding (§2 order 2), bound after cov2d's fences. Its jobs run concurrently within the barriers in
   §2's table.
5. Login and local orders 3-5, then the note text, then the reads and build gates.
6. The add-ins 1-4, then O2 if the director slots it, then Option F. Each runs only on a healthy NERSC, and each
   replaces a disposition only before the freeze instant.

The Ascencio pre-pass and unified throw come after step 4. IBUCOV-F's pilot slots in by cov2d's sequencing.

## 8. CANNOT AUTHORIZE

- any run, connect or note edit;
- the freeze instant, or the note's wording (Joseph's);
- the decision record superseding v1's 135 (the director's);
- Option F's φ swap, except under §3;
- assigning a disposition not in §5 (the director's);
- O1, or rebuilding any LABEL-135 study other than the add-ins on their own GO.
