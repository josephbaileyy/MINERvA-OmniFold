# ENSEMBLE: per-event weights for every unfolding of the five-observable result, and union-grid histograms for every pseudo-experiment (design declaration, 2026-12-07)

**By** `ibu-chi-squared-issue` (Claude Opus 5.5), under the director's assignment of 2026-12-07 (step A: paper only)
and its addition of the same evening (Joseph: "why can't we do pseudo experiments on their pt edges?").

**STATUS: DRAFT FOR BINDING.** This declaration fixes a design. It runs nothing.

**MEASURES:** nothing on NERSC. Two laptop receipts back it:
- `receipts/f32/`: the float32 effect on the 16 cells;
- `receipts/arith/`: the storage and compute arithmetic, marked EST.

**CANNOT AUTHORIZE:**
- any NERSC connect, submission, copy or deletion;
- the choice of N, which is Joseph's;
- any change to a bound declaration, a bound tool or a reported number.

Each step in §7 and §8 is a separate fenced package with its own GO.

Everything cited is at origin/main `54d8374f`. `P=/pscratch/sd/j/josephrb`. "EST" means arithmetic on recorded inputs,
not a measurement.

## 0. What is new, in one paragraph

EVW5D wrote the per-event weights of ONE unfolding, the central result (`fd/evw5d-20261125/`). It did so by running
the producer, `s5p_numerics.main`, under two pass-through wrappers. The wrappers sit on `omnifold_nn_core.omnifold_loop`
and `s5c_unfold.unfold` (`nd-unfolding/ess_e/ess_capture.py:265-279`).

This declaration extends that capture to two sets:
- **(A)** Every data unfolding that enters the result's uncertainty. Each gets one weight column over the 32,849,103
  MC rows.
- **(B)** Every pseudo-experiment of the closure set and of the like-for-like test, rerun. A pseudo-experiment
  stores **no** per-event weights. It writes, beside its unchanged product, one extra histogram on a **union muon grid**
  that holds both our pT edges and MINERvA's, for the unfolded result and for its truth.

Our estimator, its fine grid and its per-cell completeness are not changed. Each row keeps its own fine cell's
correction, exactly as in `proj5d-published-20261207/proj5d_published.py`. Closure on the published edges then
measures the within-cell approximation that the proj5d README states as a caveat.

## 1. The unfoldings, by class

"Capture unchanged" asks whether `ess_capture`'s wrappers fire unchanged for that producer. The call path for each
producer is cited:
- `s5p_numerics.unfold_one` calls `(unfold_fn or s5c_unfold.unfold)`, looked up at call time (`s5p_numerics.py:112-116`).
- `s5p_universe` and `s5p_nullexp` call `s5p_numerics.unfold_one` (`s5p_universe.py:200,227`; `s5p_nullexp.py:342`).
- `ll5d_b` goes through `fd_1b_mc`, which calls `s5c_unfold.unfold` (`fd_1b_mc.py:367`).
- `s5n_pseudo` calls it directly (`s5n_pseudo.py:422`).
- `pv-ladder/pvl_unfold.py` calls `onc.omnifold_loop` directly (`:58`) and never calls `s5c_unfold.unfold`.

`evw5d.py` hard-codes the central result's argv (`ess_capture.py:280-284`). Every class below therefore needs ONE
change to the driver: the argv comes from the product's recorded producer line instead. The capture's code is
unchanged.

### (A) Data unfoldings: one per-event weight column each

| class | count | producer, recorded line | existing product | capture unchanged? |
|---|---|---|---|---|
| central | 1 | `s5p_numerics`, `state/s5p/s2-num-tasks.tsv:2` | EVW5D attempt 2 `weights.npz` (deposit) | done (EVW5D) |
| statistical replicas, set A | N (Joseph: 500 or 1,000) | `s5p_numerics --pairs b:j`; b1–b50 exist | `$P/s5p-20260926/runs/s2/num/data/data_b{1..50}_j{101..150}.npz` | yes, argv only |
| estimator-seed (jitter) products | 80 | `s5p_numerics` (the S1 seed class, `S1-REPORT.md:136`) | S1's | yes, argv only |
| universes | 175 | `s5p_universe` (100 flux, 67 interaction-model in 33 bands, 8 detector) | S1's, per S1-DECLARATION | yes; the universe's own `w_prior` is not stored (§3) |
| laterals | 10 | `s5p_numerics` on the lateral dumps, `state/s5p/s3-latunfold-tasks.tsv` | `$P/s5p-20260926/runs/s3/latunf/` | yes, **after the re-dump of §8** |
| C_resp | 11 | `s5p_numerics` on `mp1/s1/lateral/lat_<species>_{m1,p1}`, `lat_zero` (product names `mp1s1_<x>_b-_j-.npz`) | `$P/measurement-paper/phase1/mp1/s1/unf/` | yes, argv only |
| run periods (C_PL) | 34 | `s5p_numerics` on the fd-ct-5b per-period dumps (names `5b_P<x>_b<k>_j-.npz`) | `$P/fd-ct-5b-20261030/unf/{ALL,PA,PB,PC}/` | yes, argv only |

**Rows that an unfolding's MC lacks.** The lateral dumps lack the 2,801 truth-sentinel rows (`state/s5p/campaign-state.json:247`),
and each run period's MC is a subset of the rows. Each column is therefore keyed by (input npz sha256, `entry`), as
EVW5D's is (EVW5D-DECLARATION §2). A row absent from an unfolding's MC carries 0. The column's row set is recorded by
the sha256 of its sorted `entry` keys, and C-KEY checks it.

The producer of the seed, C_resp and C_PL products is inferred from the product filename pattern. C-BIND (§5)
confirms it from each product's own `meta` before any column is accepted.
<!-- absence-ok: an inference stated as such, confirmed by a declared control before use -->

### (B) Fake-data and pseudo-experiment unfoldings: union-grid histograms only, no per-event weights

| class | count | writer, schema | saved products (the rerun control's reference) |
|---|---|---|---|
| F0 row 1: s5e assessment | 120 | `s5n_pseudo`, `s5n-unfold/1` | HPSS f0b group (`fd/retention-20261110/hpss-20261111/manifests/SHA256SUMS.f0b`, 8,545 lines) |
| F0 row 2: Stage 0c GiBUU | 20 | `s5n_pseudo`, `s5n-unfold/1` | same |
| F0 row 3: closure at NuWro and its floor | 2 | `pvl_unfold`, `pvl-unfold/1` | same |
| F0 row 4: A7 `f4` | 80 | `s5p_nullexp` (expectation mode) | same |
| F0 rows 5–6: A7 calibration and power | 7,176 + 1,147 | `s5p_nullexp` (Poisson) | same |
| model spread (C_model's generator unfolds) | 6 | `pvl_unfold` | HPSS `mnv-rsn-inputs-20261111` pvl_products (`stat.pvl_products.tsv:13-18`) |
| LL5D like-for-like | 454 null roles + 1,200 toys + 8 extras | `ll5d_b`, `ll5d-b/1` | HPSS, LL5D `$U` (`fd/receipts-ll5d/hpss-u/`, 1,759 files with the 97 sidecars) |
| optional: N replicas at each held-out tune (G18, AR23) | 2N | `ll5d_b --role stat` (set A's streams at d~_T) | none; new |

The 8,545 are F0's (`FD-F0-DECLARATION.md:64-82`: 120 + 20 + 2 + 80 + 7,176 + 1,147). The writer identities are F0's
control 2 (`:224-235`). The held-out-tune replicas are the input that tier3-design's N-replica coverage branch needs.
Fine-grid outputs plus the union histogram serve that; per-event columns do not.

**The `pvl_unfold` classes** (row 3 and the model spread, 8 products) need a capture variant on `onc.omnifold_loop`
alone, as `fd_1b_mc.Capture` does (`fd_1b_mc.py:353-369`).

## 2. Input inventory

Every input below has a copy off scratch, so no input is at purge risk alone. A copy on scratch is read only through
a copy on the project disk (CFS) or a re-staged one, never from a cov2d-protected scratch original. Each row's pin
is checked by the job before use, and the read paths are tested against the 36 `cov2d_protected_paths`.

| input | used by | pin | off-scratch copy (record) |
|---|---|---|---|
| `of_inputs_5d.npz` | every class | `07fccc1a…` | HPSS `mnv-at-risk-20261111` shared_inputs (`retention-20261110/hpss-20261111/manifests/SHA256SUMS.shared_inputs`) |
| `s5c-20260924/runs/p2/bkg_dump.npz` | every class | `2addac8f…` | same |
| `bank_sweep_5d_bkgaware/` | universes, nullexp, ll5d_b | `cv.npz` per tier3_inputs; bank per cfs-set3 | CFS `/global/cfs/cdirs/m3246/josephrb/bank-sweep-5d-bkgaware-20261207/` (`cov2d-purge-audit-20261206/cfs-set3/`) |
| `s5p-20260926/bank_detector/` (33 files) | detector universes, nullexp, ll5d_b | `s1/PRESERVE-INVENTORY.sha256:702-` | HPSS (S1-PRESERVE-REPORT.md:24) |
| lateral omnifiles, 10 `active_*.root`, 539 GB | the §8 re-dump | `stageB/diagnostics/copy/` SHA256SUMS | CFS `/global/cfs/cdirs/m3246/josephrb/2d-closeout-stageC-inputs-20261012/active_universe_5d_standard_merged/` (commit bb255f03) |
| lateral dumps, 20 npz | laterals | `s3-latunfold-tasks.tsv` `--expect-*-sha256` | **none: removed 2026-09-27** (`campaign-state.json:295`); re-dumped by §8 |
| C_resp species dumps, 22 npz | C_resp | `fd/receipts-ct/preserve/INVENTORY.sha256` | HPSS (FD-CT-PRESERVE-REPORT.md) |
| fd-ct-5b per-period dumps and merged files | run periods | cov2d's listing | **being copied by cov2d** (director's ruling of 2026-12-07, up to 40 GB) |
| A7 hypothesis ratios (`ratios/nullsF/rho-*-F.npz`, 4) | nullexp | tier3_inputs | HPSS (SHA256SUMS.tier3_inputs) |
| other A7 hypothesis and alternative ratio files | nullexp | each product's meta digest | **to confirm file by file at binding**; I expect them in git under `nd-unfolding/` (the A7 recovery diffed `ratios`, `campaign-state.json:567`) |
| pv-ladder prep (36) | pvl_unfold | `SHA256SUMS.pvl_prep` | HPSS `mnv-rsn-inputs-20261111` |
| LL5D `pins.json` | ll5d_b | `5adcd576…` | in git: `fd/receipts-1b/stage2/pins.json` (equal; hashed 2026-12-07) |
| LL5D `flux_universes.npz` | ll5d_b | `cdc3da78…` | cov2d protected-HPSS (`protected-hpss-20261206T171351Z/hpss-stdout.txt:77`) |
| `fd-f1-20261027/f1b3/prep` | ll5d_b (the tunes' truths) | `fd/receipts-f1/run/cluster/preserve/INVENTORY.sha256` | cov2d protected HPSS stream |
| NuE flux constraint | universes, ll5d_b | `e38ad7d2…` | cov2d-protected path; read only by the cov2d route |
| stat products b1–b20 / b21–b50 / central | C-BIND reference | Stage-0 INVENTORY / SHA256SUMS.cstat / .central | HPSS (STAGE0-PRESERVE-REPORT.md; mnv-at-risk cstat, central) |
| lateral unfolds `runs/s3/latunf/` | C-BIND reference | their meta | routed to cov2d (director, 2026-12-07) |

<!-- absence-ok: "none" rows cite the removal record or the copy in progress; the to-confirm row is declared open -->

## 3. Output format

**Data unfoldings (A).**
- One file of kinematic columns, stored once: `entry`, the five truth coordinates, `fine_index`, `reco_partner`
  and the CV `w_prior`. That is EVW5D's layout, 1.2154 GB (EST, from the attempt-2 member sizes).
- One weight column per unfolding: `w_unfolded` = `wpush · w_truth`, the expression the driver histograms
  (`s5c_unfold.py:138`). A universe's `w_prior` is not stored, because it is the bank's. Plain `np.savez`, uncompressed,
  as attempt 2 (`receipts/f32/f32-console.txt`: stored = raw for every member).
- **float64, recommended.** The measured effect of a float32 round trip of `w_unfolded` (`receipts/f32/`):
  - per row, at most 5.96e-8 relative;
  - the 16 cells, at most 3.08e-11 relative;
  - the 10,694 non-zero fine cells, at most 5.50e-8 relative.
  Every one is far below any uncertainty. But float32 would fail EVW5D's C-F tolerance of 1e-14, so C-F would need a
  looser tolerance and a stated reason. float64 keeps C-F exactly as bound, at twice the bytes.
- **Size** (`receipts/arith/arith-console.txt`): a column is 0.2628 GB in float64 or 0.1314 GB in float32.

| N | columns | float64 | float32 |
|---|---|---|---|
| 50 (today's set) | 361 | 96.1 GB | 48.6 GB |
| 500 | 811 | 214.3 GB | 107.8 GB |
| 1,000 | 1,311 | 345.7 GB | 173.5 GB |

The column count is N + 311. tier3-design's message gave 761 columns at N = 500; N + 311 gives 811. Its N = 50
figure, 361, agrees.

**Pseudo-experiments (B), and every data unfolding too: the union-grid histogram.**
- **The grid:**
  - pT edges {0, 0.07, 0.075, 0.15, 0.25, 0.325, 0.33, 0.4, 0.47, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5}, which
    is 17 bins;
  - our p∥ edges, 16 bins, which are also the published ones;
  - **the three hadronic axes kept** on their fine edges (7 × 7 × 6).
  That is 79,968 cells, 0.64 MB in float64.
- Keeping the hadronic axes costs 13.1 GB over all 10,207 pseudo-experiment products, for the unfolded result and the
  truth together. Any later projection can then be made from it, the published (pT, p∥) grid among them.
- **Per row:** the contribution is φ_f · w_unfolded,r, with φ_f = xsec_flat_f · volume_f / Σ_{r′∈f} w_unfolded,r′ over
  the unfolding's own good rows in fine cell f. Each row thus carries its own fine cell's correction, and the
  histogram is the per-row sum divided by the union cell's volume.
- **The truth histogram** is made in the same way from the experiment's truth rows, with xtrue_flat in place of
  xsec_flat.
- It is written as an extra member, `union_xsec` and, for pseudo-experiments, `union_xtrue`, in a SIDE file next to
  the product. The product file stays byte-for-byte the writer's.

## 4. Compute and the job plan

**The account** (director, 2026-12-07): the GPU account, `m3246_g`. The CPU account had 86.4 node-h at the 12-05 read,
against about 264 CPU node-h for the pseudo-experiment rerun. The allocation year ends about 2027-01-19. Joseph has
said node-hours should not drive choices, so the plan is sized for completeness.

**Rates of record:**
- **Data unfold, on a GPU node's CPUs, packed 4 × 32:** 0.028559 GPU node-h, 411.25 s median, seconds_unfold only
  (`state/gpu-timing-20261023/REPORT.md:22`; K-T1 bitwise for all 16 products, `:30`). The step wall is 507–528 s
  (tier3-design, from the same report).
- **Pseudo-experiment, recorded on CPU only:**
  - A7 `s5p_nullexp`: 207.899 CPU node-h for 8,323 kept products, which is 0.0250 each, timeout waste included
    (`campaign-state.json:531`). The recovery phase B gave 0.0232 with no time-limit kill (`:583`).
  - LL5D `ll5d_b`: 50.357 node-h of sacct elapsed for 1,649 products, which is 0.0305
    (`fd/receipts-ll5d/bulk/run/sacct-bulk-utc.txt`). The toy's median seconds_unfold is 890.4 s (n = 1,198,
    the bulk lane outs), 0.0309 at 8 per node.
  - **No GPU-account rate for these writers is on record.** The pilot (§6) measures it.
- **Writing per-event weights has never been timed** (tier3-design). The pilot measures that too.

**EST totals, GPU node-h at the data rate** (`receipts/arith/`):
- (A): 810 capture unfolds at N = 500 = 23.1; 1,310 at N = 1,000 = 37.4.
- Held-out-tune replicas: 2N unfolds = 28.6 or 57.1.
- (B): 10,207 reruns ≈ 291.5. This is an assumption to be replaced by the pilot's measured rate.

**The job plan** is fixed after the pilot, from its measured rates:
- array jobs, one GPU node per task, 4 lanes × 32 CPUs;
- each task's wall is set to the pilot's measured per-unfold time × items, × 1.25, under the queue's limit;
- a cap on concurrent tasks set by the director;
- one array per class, so a class's FAIL stops that class only.

**At the submit gate:**
- `iris`, read on a login node in the connect, with the remaining `m3246_g` node-h printed against the job's reserved
  node-h;
- `myquota` for scratch, against the output size;
- the go is refused if either is short.

## 5. Controls

| control | what | on FAIL |
|---|---|---|
| **C-BIND** | Every existing product in (A), the 50 stat replicas, the 80 seed products, 175 universes, 10 laterals, 11 C_resp and 34 C_PL, is re-made under the capture. Its `xsec_flat` and `shape` must equal the saved product's bit for bit, dtype included (EVW5D's C-BIND). The argv comes from the product's own meta, and the driver refuses where the meta and the task table disagree. | that product's column is not accepted; its class stops, reported unrepaired; no rerun with changed code |
| **C-RERUN** (new, for B) | A rerun pseudo-experiment with the same seed reproduces its saved product's non-meta arrays, `xsec_flat` and `xtrue_flat` among them, **bitwise**. Its meta must be equal after removing exactly the per-run fields (`slurm_job`, `slurm_step`, `seconds_load`, `seconds_unfold`, `refinement.seconds`, `peak_rss_kib`). Precedents: the A7 recovery criterion, 16/16 bitwise (`campaign-state.json:579`); the LL5D rc-129 rerun (`fd/receipts-ll5d/bulk/README.md:89-92`); GPU-timing K-T1 for the data unit. The tolerance is zero; a non-bitwise rerun is a FAIL, not a tolerance to choose. | as C-BIND, per class |
| **C-DRIFT** | C-BIND, C-RERUN and C-F are run on the account and node type the campaign uses (the GPU account's nodes, packed as the arrays will be), and on the weights **in the precision stored**. In float64 the tests stay bitwise (C-BIND, C-RERUN) and ≤ 1e-14 (C-F). If float32 is chosen instead, C-F becomes: the stored column, re-histogrammed, reproduces the saved `xsec_flat` to ≤ 1e-6 relative per non-zero fine cell and the 16 cells to ≤ 1e-9 relative. Those bounds are about 18× and 30× the measured float32 effect (5.50e-8 and 3.08e-11, `receipts/f32/`). | the column is not accepted |
| **C-F** | The per-row machinery reproduces `xsec_flat` from the stored column to ≤ 1e-14 relative (EVW5D's, unchanged; float64 storage). | the column is not accepted |
| **C-KEY** | The column's row set equals the producer's MC rows, by the sha256 of its sorted `entry` keys. | the column is not accepted |
| **C-ROW** | Every weight column carries in its header the row count and the sha256 of the shared `entry` column it was written against (the kinematics file's). Both are checked on every read; a column that does not match is refused. | the read is refused |
| **C-UNION** | Each of the three shifted pT edges splits one of our pT bins into two union slivers: [0.07, 0.075)+[0.075, 0.15), [0.25, 0.325)+[0.325, 0.33) and [0.47, 0.475)+[0.475, 0.55). The control has two parts. (a) For every such pair, and for every unsplit bin, the union histogram × cell volume, summed over the pair and over the hadronic axes as stored, must equal the same unfolding's fine-grid `xsec_flat · volume` summed over the same hadronic cells, to ≤ 1e-12 relative per (pT, p∥) bin. This covers the unfolded result and, for B, the truth against `xtrue_flat`. (b) The published-grid projection made from the union histogram equals the projection made directly from the per-row sum, to ≤ 1e-12, for the pilot's data replica. Reproducing the fine grid is part (a) only; part (b) is what tests the sums at the shifted edges. | the side file is not accepted |
| **C-COMPLETE** | As EVW5D: `accepted()` requires every declared unfolding of a class to have its done marker, column or side file, and controls. A class with a missing item is reported incomplete, never filled by substitution. | the class is incomplete |
| C-PINS, C-FILE, C-SELF, C-FLOW | EVW5D's, unchanged | as EVW5D |

## 6. The pilot: its own small binding

**Three members, each on the GPU account:**
1. **One existing data replica:** `data_b21_j121`, whose reference is on HPSS (cstat). It runs under the capture with
   C-DRIFT, C-BIND, C-F, C-KEY, C-ROW and C-UNION (a) and (b).
2. **One `s5p_nullexp` product:** one A7 calibration seed from F0 row 5, with C-DRIFT, C-RERUN and C-UNION (a).
3. **One `ll5d_b` toy:** `ll5d_ar23_toy_all_4761060`, whose seconds_unfold of record is 918.171 s. It runs with
   C-DRIFT, C-RERUN and C-UNION (a).

**What it measures:**
- each writer's GPU-account time per unfold, both seconds_unfold and the step's elapsed;
- the time to write a weight column;
- the peak RSS.

**The job:** one node, three lanes, wall 1 h. That is about 3 × 0.03 node-h of work, against the records' 8–26 min per
A7 product and 918 s for the toy.

**The verdict:** PASS only if every control passes. A FAIL stops the campaign before any array, reported unrepaired.

## 7. Later fenced packages, each with its own GO

1. **The arrays:** (A) by class, then (B) by class. Each comes after the pilot's PASS, with the rates re-derived from
   it.
2. **Verification:** a second reader re-derives the 16 cells and the published-grid projection from the stored
   columns and the union files, by its own code.
3. **The copy:** to CFS (`/global/cfs/cdirs/m3246/josephrb/`), through `remote.py stage` on a dtn or compute node,
   never a login × CFS read. Then to HPSS by streamed `tar | hsi put`, each with its manifest and a retrieval check.
4. **The read-set fence:** every job's reads are tested against the 36 `cov2d_protected_paths` before its connect, and
   its END goes to cov2d.

## 8. The lateral re-dump: its own small step, before the lateral class

**Why it is needed.** The ten lateral-endpoint dumps were removed by a recorded cleanup on 2026-09-27
(`state/s5p/campaign-state.json:295`, also `:263`). The record says "reproducible from the committed omnifiles with
s3-latdump-tasks.tsv".
- They were not moved or tarred: the A7 HPSS manifest (`state/s5p/archive/SHA256SUMS-s5p-archive-20261006.txt`, 10,612
  lines) has no `lateral/` entry.
- The directory was empty on 10-30 (`fd/receipts-1b/stage1/cluster-reads.out:12`) and on 11-29
  (`ibu-coverage-f-20261128/receipts/pscratch-survey-20261130/…/raw.tsv:2797`).

Search: `git grep -lF s5p-20260926/lateral` over origin/main, with every hit read.

**The source.** The CFS copy of the 10 `active_*.root` files. The dump is `s5p_input_dumps.py lateral`, with the
`state/s5p/s3-latdump-tasks.tsv` arguments and the omnifile path changed to the CFS copy. `--cv-npz` is
`of_inputs_5d.npz`, `07fccc1a`.

**The binding test.**
- **(i)** The dump's own alignment check against the CV npz must pass.
- **(ii)** Each re-dump is re-unfolded by `s5p_numerics` at the latunf code and argv, with `--expect-*-sha256` set to
  the re-dump's new digests. Its `xsec_flat` and `shape` must equal the saved `runs/s3/latunf` product bitwise.
- The re-dump's own sha256 cannot equal the committed digests. `s5p_input_dumps.py` writes wall `seconds` and the
  omnifile path into the meta (`:139`, `:179-182`), and `np.savez_compressed` stamps zip times. So (ii) is the binding,
  and the latunf products' `input_npz_sha256` will differ, as declared.

**Cost.** The lateral pilot dump took 12 min (`campaign-state.json:247`), so 10 dumps ≈ 2.0 task-h EST. That is
≈ 0.5 node-h at A7's 32-CPU shape. The 10 re-unfolds are ≈ 0.29 GPU node-h at the data rate. Scratch needs ≈ 12 GB.

The re-unfolds in (ii) are the lateral class's C-BIND, so the class's capture run can be the same run.

## 9. Record conflict, corrected by erratum

`FD-1B-DECLARATION.md:99` says of the lateral dumps: "Re-dumping would need new event loops".
`state/s5p/campaign-state.json:295` says the dumps are "reproducible from the committed omnifiles", and those
omnifiles survive on CFS (§2). This PR adds `FD-1B-DECLARATION-ERRATUM-1.md` for that sentence. The bound declaration
is not edited.

## 10. Decisions this leaves, with defaults

| decision | whose | default if no answer |
|---|---|---|
| N = 500 or 1,000 | Joseph | 1,000 ("size for completeness") |
| float64 or float32 columns | director | float64 (C-F unchanged) |
| hadronic axes kept in the union histogram | director | kept |
| held-out-tune replicas (2N) in this campaign | director | yes, fine-grid plus union only |
| the 80 seed products as a class | director | included |

## Receipts

- `receipts/f32/`: `f32_effect.py`, `f32-console.txt`, `f32-rc.txt` (rc 0), `SHA256SUMS`. It was run on the laptop
  on the EVW5D deposit copy's `weights.npz`, `constants.npz` and `constants.json`, checked against their pins.
- `receipts/arith/`: `arith.py`, `arith-console.txt`.
