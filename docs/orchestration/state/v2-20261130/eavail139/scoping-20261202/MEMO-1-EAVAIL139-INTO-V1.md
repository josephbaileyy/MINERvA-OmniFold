# MEMO 1 (2026-12-02): moving the note's printed numbers to 139.57 MeV for v1, the products, cost and critical path

**By** ibu-chi, for the director. **Read-only scoping: no runs, no connects.** It authorizes nothing. Each run below
needs its own binding, the director's GO and cov2d's ack.

**The scope change** (Joseph, 2026-12-02, verbatim via the director): "yes nothing should be v2 only especially not
if it lands before Ben and I put out the paper". The posting window is about 12/15. So EAVAIL139 moves from v2 into
v1, and every printed truth-E_avail number in the note has to move to 139.57.

**Measured at** main `277d9d5e`. The product map came from a codex-school read (gpt-6.2-sol, high effort) of a clean
checkout, kept in `receipts/codex-products-report.txt`. I spot-checked its cost figures against the ledgers myself
(§6). Paths below are relative to `docs/orchestration/state/` unless they start with `docs/` or `nd-unfolding/`.

## 0. Summary

- **The headline result needs about 16 CPU node-h if the inflation factors are reused, or about 89 if they are
  rebuilt.** The headline result is the 16-cell cross section, its reported covariance, the 3D/4D central values,
  EVW5D and the Stage G comparisons.
  - Rebuilding everything except LL5D costs ≈ 15.8 node-h measured or expected (§2).
  - The reported covariance is `V_stat+syst^infl + V_prior + V_resp + C_run`
    (`docs/analysis-note/sec5_multidim.tex:44-51`).
  - Its inflation factors (φ = 1.09, 1.29, 2.98; `values_fived16.tex:3936-3938`) come from LL5D's
    pseudo-experiments (`nd-unfolding/b5d/b5d_build.py:402-462`). Rebuilding LL5D adds ≈ 73.4 CPU node-h and an
    ≈ 18.5 h chain of measured walls, before queue wait.
  - The m3246 CPU balance is about 141 node-h, so both options fit in node-h. Only the cheaper one fits the
    calendar under a 3-day NERSC slip (§4).
- **The validation studies printed on an E_avail axis can't all be rebuilt by 12/15.** They test the estimator rather
  than report the measurement. They are the joint test (O1, 207.9 node-h), ENS1 (≈ 72), PRR and Tier 3 (≈ 13.4), the
  GBDT studies, V_Z and the purity maps (unpriced). The plan labels them as on the 135 MeV definition. That is the
  same split #622 §6(b) proposed, now applied to v1.
- **The constraint is the calendar, not node-h.** The constraints are bindings (design, review and mutants), cov2d's
  one-connect-at-a-time ack queue, NERSC's health and queue waits. LL5D's AR23 gate job, with a 31 h time limit,
  pended about 40 h, from its 11-10T07:51Z launch to 11-11T23:40Z, across a maintenance
  (`…/receipts-ll5d/gate-2-ar23/README.md:60,69-72`).
- **My recommendation: Option R.**
  - Rebuild the measurement chain (§2, rows 1-13).
  - Reuse LL5D's 135 MeV φ on the new C_e, with a stated rule (§3).
  - Label the §5 studies.
  - Rebuild LL5D only if NERSC is healthy and its result lands before the note freeze.
  - With no slip, this lands numbers by about 12/07. With a 3-day slip, by about 12/10.

## 1. What the bindings give the downstream products

- **Binding 1** (BOUND at `bc4d7023`; the submit is gated on NERSC health). It produces:
  - A1: the patched `of_inputs_5d_v2.npz`, with MCgen and the truth denominator;
  - A2: the bank copy with patched truth coordinates;
  - A3: the detector dump.
  - It is one exclusive CPU job, about 2.3 node-h expected with a cap of 6 (`EAVAIL139-BINDING-1.md`).
- **Binding 2** (not yet written). A4 means re-dumping the lateral endpoints from the CFS active-universe omnifiles
  (538.45 GB), through cov2d's `remote.py` stage. The dumps must first reproduce the recorded 135 MeV shas, and are
  then patched.
  - Measured analogue: 9 dumps at 0.430 node-h (`s5p/diag/meter-measure-batch1-report-20260930T1947Z.json:186`).
  - The CFS stage has no measured wall for this volume. The search is in §7.
- **Inputs outside A1-A4.** These must each be dumped at 139.57, with main's dump code
  (`--eavail-pion-mass-mev 139.57`), and each needs cov2d's fence check against the 36 protected paths:
  - MP-1's zero and shifted loops, for C_resp;
  - the 5B period merges;
  - W2b, for CT-3b;
  - the raw generator samples, for A9.

## 2. Products to rebuild for the measurement (Option R and Option F)

<!-- absence-ok: a legend defining the table's U marker; each U row's search is in section 7 -->
The columns are cost, wall and dependency. Cost: **M** is measured, from the cited job; **D** is derived from
measured figures; **U** is unmeasured. All of these ran on CPU. "Login" means a NERSC login node, which needs NERSC
up but no node-h.

| # | product | last producing job(s) | CPU node-h | wall | needs | where |
|---|---|---|---:|---|---|---|
| 1 | Binding 1 (A1-A3) | — | 2.3 expected, cap 6 | 1.7-2.3 h, 4.6 h at half rate | — | compute |
| 2 | Binding 2 (A4) | `58939604_0-8` | **M** 0.430 + stage **U** | 710 s mean per dump (**D**) | CFS stage | DTN + compute |
| 3 | F1 held-out ratios (F1a, F1b′, F1c) | `60415571`, `60436278`, `60439400` | **M** 1.024 | 377 + 1,116 + 2,193 s | A1, GENIE v3 conversion | compute |
| 4 | S1: pilot, P1, P2, seed (`s1/LEDGER.tsv:2-5`) | `60232432`, `60233152-54` | **M** 6.042 | 7,232 s longest, run concurrently | 1, H2 | compute |
| 5 | Set A and the (e) CV, 50 replicas; O5's seed-matched CV | `58904837` | **M** ≤ 2.593 (whole allocation) | 638-667 s per unfold | 1 | compute |
| 6 | A7 lateral unfolds (10) | `58946332_0-9` | **M** 0.336 | 967 s mean (**D**) | 2 | compute |
| 7 | C_resp: MP-1 dumps and 11 unfolds | `60045768-70`, `60046417-21` | **M** 0.894 | ≤ 369 s + ≤ 722 s | MP-1 loops at 139.57 | compute, then login |
| 8 | C_model: PV prep, J1, J5 (`pv-ladder/LEDGER.tsv:2-8`) | `60201984`, `60202786`, `60206336` | **M** 0.553 | 318 + 861 s | 1, A9 | compute, then login |
| 9 | C_PL,5D: 5B jobs A and B, then the readers | `60537730`, `60549044` | **M** 0.896 | 2,078 + 1,149 s | 5B merges at 139.57 | compute, then login |
| 10 | RE-1: 3D P3, 4D P4 and figure operands (`re1/run2/ledger.tsv`) | `60129317`, `60129318`, `60144049`, `60144186` | **M** 0.534 | 428 + 913 s | own 3D/4D dumps, A9 | compute |
| 11 | EVW5D unbinned release | `62000819` | **M** 0.216 | 776 s | 1, 5 | compute |
| 12 | A9 generator grids: GENIE CV and +MEC, Tune v1, NuWro re-flattened, GiBUU, the GENCMP arms | login builds | 0 | 15-140 s per build | raw samples | login |
| 13 | Login and local chain: S1 assembly, C_e, C_resp, C_model, the 5B readers, the data product, Stage G, G-DIAG and follow-ups, the flux bootstrap, values macros, CSVs, figures, check_sec4 rebinding | — | 0 | hours | 3-12 | login, local |
| 14 | **LL5D** (Option F only): vi → calibration → AR23 and G18 gates → pilot → 10 bulk shards → null → readout, then V_F | `61075015` … `61272425` | **D** 73.44 (+1.25 if the crash-check is replayed) | **D** ≈ 18 h 05 min chain | 1, 3, 4 | compute |

**Totals.**
- Rows 1-13: ≈ **15.8 CPU node-h**. That is 2.3 + 0.430 + 1.024 + 6.042 + 2.593 + 0.336 + 0.894 + 0.553 + 0.896 +
  0.534 + 0.216, with Set A at its whole allocation.
- With row 14 (Option F): ≈ **89.3**.
- Joseph's O2 = YES (1B stage 2, 5.489 node-h measured as run) adds ≈ 5.5 to either option.

**What the GPU could do.** No step in rows 1-14 has a measured GPU route, and each move needs a reproduction test
(`DECISION-20261130b`). Inside this window I don't recommend a move: the CPU balance covers either option. Delta's
CPU allocation is a fallback only if NERSC stays down. Using it would need data staging, an environment and a
reproduction test, none of which exist.

**What rows 4 and 5 leave open.** S1's seed job (1.825) checked that the seed term is zero
(`sec5_multidim.tex:44`). Skipping it saves about 1.8 node-h, but it is the control that makes the zero printable.
I'd keep it.

## 3. LL5D: rebuild it (Option F) or reuse its φ (Option R)

- **What φ is.** Each φ is a ratio: the pseudo-experiment variance over the reference variance in one eigenvalue
  band, averaged over the two held-out tunes (`sec5_multidim.tex:49`). The truth shift moves 0.646 % of the
  denominator's weight across fine E_avail bins (#622 §7.2), and changes no reco quantity. So a ratio of two variances
  of the same estimator should move far less than the cells' 0.42 σ coherent shift. That is argued, not measured.
- **Option R's rule** (for the director, then Joseph):
  - V_F is built from the 139.57 C_e with the 135 MeV φ.
  - The note says the factors come from the 135 MeV LL5D study.
  - LL5D's own coverage numbers (`sec5_multidim.tex:119-127`) are printed as that study's, labelled with the 135 MeV
    definition.
- **Option F** rebuilds LL5D end to end with the new F1 ratios, A1-A3 and S1. It costs 73.4 node-h, and its measured
  chain alone is about 18 h. In November the AR23 gate pended about 40 h across a maintenance (§0).
- **A middle course: run Option F after Option R.** Publish with Option R, then run LL5D if the calendar allows, and
  swap φ in only if it lands before the freeze. Swapping φ means regenerating rows 13's V_F and values, a login and
  local step of hours.

## 4. The critical path to about 12/15, and the slips

**What I assumed:**
- The note's numbers must freeze by about 12/11 to leave reads, text and Ben's paper integration. That date is mine
  and needs confirming.
- Queue waits are hours per job when NERSC is healthy.
- Bindings reuse each product's existing launcher, with new input paths and shas, so their design and review takes
  days, not code rounds.

| stage | content | no slip | 1-day slip | 3-day slip |
|---|---|---|---|---|
| a | Binding 1 submit and fetch, C-NULL, C-SIZE, the check mode | 12-02 – 12-03 | 12-03 – 12-04 | 12-05 – 12-06 |
| b | Binding 2 and the downstream binding (rows 3-12), designed in parallel from 12-02 with no NERSC; then binding 2 runs | bound 12-03; runs 12-03 | runs 12-04 | runs 12-06 |
| c | Rows 3-11 on compute, about 2 h of wall when run concurrently | 12-04 | 12-05 | 12-07 |
| d | Rows 12-13 on login and locally: assembly, values, figures, check_sec4 | 12-05 – 12-07 | 12-06 – 12-08 | 12-08 – 12-10 |
| e | Note text (Joseph's wording through rewrite-helper), records, independent reads, build gates | 12-08 – 12-11 | 12-09 – 12-12 | 12-11 – 12-14 |
| **R lands** | Option R's numbers frozen | **≈ 12-07** | **≈ 12-08** | **≈ 12-10** |
| f | Option F: LL5D from 12-04 (it needs row 3), about 18 h plus queue, then V_F and the values again | lands ≈ 12-06 | ≈ 12-07 | ≈ 12-09 – 12-10 |

**What fits and what doesn't:**
- **No slip:** both options fit, and Option F keeps about 4 days of buffer.
- **1-day slip:** both still fit, with about 3 days of buffer.
- **3-day slip:**
  - Option R fits with about 1 day of buffer.
  - Option F lands at the 12/11 freeze, leaving no room for a STOP, a re-submit or a second queue wait. I wouldn't
    count on it.
- **Doesn't fit under any slip:** rebuilding the §5 studies, as a set.
  - O1 alone is 207.9 node-h, more than the balance.
  - ENS1 is ≈ 72 node-h with shards of 6.5 h.

## 5. Studies to label as on the 135 MeV definition (not rebuilt)

**The labelled set.** These characterize the estimator. They don't report the measurement.
- **The joint test and F0/F0b** (O1, 207.9 + 6.9 node-h): `sec5_multidim.tex:145-148`, `appA_methods.tex:205-259`,
  `values_inference.tex`. The declaration already allows these at 135 while O1 is deferred.
- **The closure, deformation, injection and GBDT studies; rounding and ENS1 (≈ 74.7); A3 R16; V_Z and the purity
  maps (unpriced):** `sec5_multidim.tex:79-88,113-116`, `appB_negweight.tex:98-107`,
  `appC_supplementary.tex:64-69,224-290`.
- **PRR, Tier 3 and the noise-free IBU** (≈ 13.4): `sec5_multidim.tex:95-105`.

**Cheap studies to re-run if the director wants fewer labels.** They total ≈ 6.1 node-h and are each under an hour of
wall:
- CT-3b with W2b, 0.61;
- REF-G1, 0.225;
- RPD and Fig. 5's right panel, 1.885;
- GENCMP X's V1 and BOOT, 3.41.

They need their own patched inputs (MP-1, W2b, the playlist variants). I'd add them to the downstream binding only
if NERSC is healthy.

**What the labels leave mixed.** Some sentences tie a 139.57 headline to a 135 study: LL5D's coverage counts,
F0b's grade and the joint rejection. Each needs a short qualifier, through rewrite-helper. For the 139.57 central
values, the label isn't optional.

## 6. Spot-checks I made against the records

- **S1:** jobs `60232432` and `60233152-54` are 0.20056, 2.00889, 2.00722 and 1.82500 node-h, with walls of 722,
  7,232, 7,226 and 6,570 s (`…/s1/LEDGER.tsv:2-5`).
- **RE-1 run 2:** 0.1189, 0.2536, 0.0569 and 0.1042 node-h, with walls of 428, 913, 205 and 375 s. The 2D job (0.9067)
  and the timed-out figure job aren't needed (`2d-closeout/stageF/methods/re1/run2/ledger.tsv`).
- **EVW5D:** `62000819`, 776 s, 0.2156 node-h (`…/fd/evw5d-20261125/receipts/attempt2/README.md:7-8`).
- **LL5D:**
  - The AR23 gate's wall was 10:27:09, after it pended from 11-10T07:51Z to 11-11T23:40Z (`…/gate-2-ar23/README.md:60,71-75`).
  - The 10 bulk shards ran 4:44:38-5:16:34 each, and nine ended FAILED with usable products, as the bulk receipt
    records (`…/receipts-ll5d/bulk/run/sacct-bulk-utc.txt`).
  - The pilot took 1,831 s.
- **φ = 1.09, 1.29, 2.98** (`docs/analysis-note/values_fived16.tex:3936-3938`). V_F is assembled from the LL5D toys
  and C_e (`nd-unfolding/b5d/b5d_build.py:402-462`). The phase-1 chain ran 643 s on login
  (`…/fd/receipts-vf/p1/P1-RUN-RECEIPT.md:24-28`).

## 7. What this memo cannot price, with its searches

<!-- absence-ok: scoping statement; each item names the search behind it -->
- **The CFS stage wall for 538 GB** through `remote.py`. Search: `git grep -n -E 'remote\.py|stage.*(GB/s|wall)'
  -- docs/orchestration/state/v2-20261130 docs/orchestration/state/measurement-paper/5d-community-20261024/fd` at
  `277d9d5e`, which found the route but no measured stage of this size.
- **The purity CVs, V_Z's upstream rebuild and the 3D/4D injection jobs.** The codex read's searches G3 and G4 are in
  `receipts/codex-products-report.txt` §G.
- **Queue waits,** which no record predicts.

## 8. Decisions this needs

- **The director:**
  - Option R or Option F, and the freeze date (12/11 assumed);
  - whether the §5 cheap studies go into the downstream binding;
  - the order of NERSC windows against IBUCOV-F, PG and LR, since each of our connects waits for cov2d's ack queue.
- **Joseph's**, if the director routes them: the note's definition sentence for 139.57 (`sec2_method.tex:54-62`) and
  the §5 labels' wording, through rewrite-helper.
