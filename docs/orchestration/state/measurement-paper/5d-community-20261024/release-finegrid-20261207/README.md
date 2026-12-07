# The fine-grid per-replica set of the five-observable result: usage (DRAFT, 2026-12-07)

**Status:** a draft for a second-family read, then the director, under
[`DECISION-20261207-joseph-fine-grid-replica-release-scope.md`](../../../../DECISION-20261207-joseph-fine-grid-replica-release-scope.md).
- Nothing has been uploaded, and nothing in this folder starts a run or a NERSC contact.
- Publishing the deposit is Joseph's act alone.
- 10,284 of the files are on HPSS tape only. Staging them is a later fenced connect with its own GO.

## 1. What this set is

The five-observable result is reported in 16 cells (R00–R15). Every replica behind its covariance was saved one step
earlier, on the fine five-observable grid, before the sum into the 16 cells. This set is those fine-grid files: one
unfolded cross section per replica, for every ensemble the 16-cell covariance and its closure and coverage tests were
built from.

**What the set does not hold:**
- **No per-event weights.** No replica's per-event weights were ever kept. Every writer saved only the binned result:
  - `nd-unfolding/s5p_numerics.py:214` (data replicas, seeds, universes, laterals);
  - `nd-unfolding/s5p_nullexp.py:352` and `nd-unfolding/s5n_pseudo.py:347-355` (pseudo-data toys);
  - the unfold itself histograms the per-event weights and drops them (`nd-unfolding/s5c_unfold.py:138`).
- **Nothing finer than the fine grid.** A binning whose bins are not unions of fine bins cannot be formed from these
  files.

## 2. The files and where each verified copy is

[`RELEASE-MANIFEST.tsv`](RELEASE-MANIFEST.tsv) has one row per file. Its columns:
- `ensemble`, `set` and `replica_id` say which ensemble the file belongs to, and its place in it;
- `file_name`, `sha256` and `bytes`;
- `location`: either `repo:<path>`, or `hpss:<tar>#<member>`, where the member is the original path without its
  leading `/`;
- `pin`: the committed record line that pins the sha256;
- `bytes_record`: where the size comes from;
- `off_tape`: `yes: in git`, or tape only.

[`RELEASE-TOTALS.tsv`](RELEASE-TOTALS.tsv) gives the totals. Both files are written by
[`make_release_manifest.py`](make_release_manifest.py) from committed records only (§7).

| ensemble | files | bytes | where the verified copy is | what it is; the record |
|---|---:|---:|---|---|
| C_stat set A | 50 | 4,703,135 | b1–b20 in git (`s1/readout/s1_assembly/`); b21–b50 on HPSS `mnv-at-risk-20261111/cstat.tar` | the 50 refit-per-replica data bootstrap replicas with jitter. b1–b20 are also C_seed's seed 42 (`s1_assemble.py:344-347`). Records: `S1-REPORT.md`; `fd/retention-20261110/AT-RISK.md` |
| central (CV) result | 1 | 95,564 | HPSS `mnv-at-risk-20261111/central.tar` | the central data unfold that scales the blocks (`f` at `s1_assemble.py:313`); its sha256 is `s1_assemble.py:49` |
| universes | 175 | 16,814,645 | git, `s1/readout/s1_assembly/` | 38 systematic bands: 36 with 2 universes, one with 3, Flux with 100 (`S1-REPORT.md`) |
| laterals | 10 | 955,693 | git, `s1/readout/s1_assembly/` | 5 lateral bands × 2 endpoints |
| C_seed | 80 | 7,527,539 | git, `s1/readout/s1_assembly/` | estimator seeds 45, 48, 51 and 54 × bootstrap replicas 1–20 (seed 42 is C_stat's b1–b20) |
| C_resp | 12 | 1,064,159 | 11 unfolds in git (`phase1/mp1/s1-receipts/verify/`); the built block `cresp.npz` on HPSS `mnv-at-risk-20261111/s1_cmodel_cresp_tables.tar` | the MP-1 S1 species-response unfolds: 5 species × ±1, plus zero (`nd-unfolding/build_cresp.py:5-11`) |
| C_PL,5D | 38 | 3,898,100 | HPSS `mnv-at-risk-20261111/cpl.tar` | the 5B run-period unfolds: ALL, then PA, PB and PC, each with its CV and 10 bootstrap replicas, plus 4 MC truths (`FD-CT-5B-REPORT.md`) |
| LL5D toys | 1,200 | 421,937,891 | HPSS `mnv-ll5d-unfolds-r2-20261116/toys.tar` | the like-for-like 16-cell coverage toys: 600 per truth (G18, AR23), each a full unfold (`fd/receipts-ll5d/`) |
| LL5D null roles | 454 | 76,233,291 | HPSS `mnv-ll5d-unfolds-r2-20261116/null_roles.tar` | the products that remake the covariance at each truth, 227 per truth |
| LL5D extras | 8 | 1,135,872 | HPSS `mnv-ll5d-unfolds-r2-20261116/extras.tar` | the clip-mean and data-control products |
| closure and coverage (F0, 8,545) | 8,545 | 1,581,514,109 | HPSS `mnv-at-risk-20261111/f0b.tar` | the fake-data products F0 grades: A7 calibration 7,176, A7 power 1,147, A7 f4 80, s5e 120, Stage 0c GiBUU 20, NuWro closure 2 (`FD-F0-DECLARATION.md`) |
| model spread | 7 | 766,271 | the six products on HPSS `mnv-rsn-inputs-20261111/pvl_products.tar`; the built `cmodel_5d.npz` on HPSS `mnv-at-risk-20261111/s1_cmodel_cresp_tables.tar` | the six L-5D-PV generator fake-data unfolds behind C_model,5D (`nd-unfolding/pv-ladder/build_cmodel5d.py:54-60`), and the built matrix (`pv-ladder/BUILD-REPORT.md:94`) |
| **all rows** | **10,580** | **2,116,646,269** | 296 rows in git; 10,284 tape only (2,088,415,316 B) | |
| **distinct files** | **10,578** | **2,116,269,282** | | the two NuWro-closure products are rows in both F0 and the model spread |

**The HPSS copies are verified.** Each archive's record shows its result line. For every member, the bytes re-read
from HPSS equal the committed pin.
- `mnv-at-risk-20261111`: `fd/retention-20261110/hpss-20261111/README.md:10`, "ARCHIVE PASS: all ten groups archived,
  hash-verified and retrieval-checked".
- `mnv-rsn-inputs-20261111`: `fd/referee-sensitivity-20261111/hpss/run-20261112/README.md:7`, "ARCHIVE PASS: all three
  groups archived, hash-verified and every member re-read from HPSS".
- `mnv-ll5d-unfolds-r2-20261116`: `fd/receipts-ll5d/hpss-u/README.md:41`, "Run of 2026-11-16 (the director's go):
  `ARCHIVE PASS`".

None of these records is a tested restore to scratch.

**Left out:** LL5D's 97 access-time sidecar JSON files, which are on the same archive but are not products.

## 3. What a file holds

- **The keys.** I checked the committed files by loading them:
  - each holds `xsec_flat`, 65,856 float64 values;
  - `shape`, which is `[14 16 7 7 6]`;
  - `meta`, a JSON string recording the run.
  - The A7 pseudo-data toys are written with `xtrue_flat` as well (`s5p_nullexp.py:352`).
  - The keys of the other tape-only products were not checked here.
- **The grid** is `nd-unfolding/s5p_stage1_inspect.py:37-43`, with the axes in the order pT, p∥, E_avail, q3, W:

| axis | bins | edges |
|---|---:|---|
| pT (GeV) | 14 | 0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5 |
| p∥ (GeV) | 16 | 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0 |
| E_avail (GeV) | 7 | 0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100 |
| q3 (GeV) | 7 | 0, 0.2, 0.4, 0.6, 0.8, 1.2, 2.0, 100 |
| W (GeV) | 6 | 0, 1.1, 1.4, 1.8, 2.2, 3.0, 100 |

- **The flattening** is C order (`xs.ravel(order="C")`, `s5p_numerics.py:214`).
- **The values are densities.** A bin's content is `x_f × vol_f`, where `vol_f` is the product of the five bin widths,
  the last bins taken to the edge 100 as written (`s5p_stage1_inspect.py:105-111`). A cell is the sum of its fine bins'
  contents (`s1_assemble.py:119-122`).

**The pT edges are not the published ones.** The pT and p∥ axes are this analysis's own 2D grid. It differs from the
published 2D grid at three pT edges: here 0.07, 0.33 and 0.47 GeV; published 0.075, 0.325 and 0.475 GeV
(`state/ibu-chi2-20261123/edges/README.md:1-10`, reading EDGES-CONFIRMED). The p∥ edges are the same. So a projection
onto the published pT bins cannot be formed exactly from these files: the three published bins on each side of those
edges do not line up with fine bins.

## 4. How the 16-cell covariance is built from these files

All of this is in `nd-unfolding/s1_assemble.py`. Write `U` for the 16 × 65,856 matrix whose row c holds `vol_f` where
fine bin f belongs to cell c, and 0 elsewhere (`functional_matrix`, `:119-122`, on the H2 definition's map, `:103-117`).
Write `x(p)` for a file's `xsec_flat` (`:99-100`). Then:
- **C_stat:** `np.cov` with ddof 1 over the 50 vectors `U x(b)`, b = 1…50 (`:316-321`).
- **Each universe band:** MAT `CalcCovMx` over its universes, `U x` mean-centred, divided by N (`mat_cov`, `:125-130`;
  applied at `:323-329`). Flux uses the ν-e + IMD constraint weights (`flux_weights`, `:133`).
- **Each lateral band:** the same over its two endpoints (`:331-341`). Muon_Energy_MINOS is first rescaled per pT bin
  (`x01_scale`, `:152`).
- **C_norm:** `(0.014 f)(0.014 f)^T`, where `f = U x(central)` (`:343`, `:50`, `:313`).
- **C_seed:** `np.cov` with ddof 1 over the five seeds' means of `U x` over bootstrap replicas 1–20 (`:344-352`,
  `seed_block` `:246-248`).
- **C_e** is the sum of those blocks (`:353`).
- **C_total** = C_e + diag(f) C_model diag(f) (`:355-365`). C_model is the fractional C_model,5D from
  `build_cmodel5d.py`, built from the six L-5D-PV products.
- **C_resp:** the sum over the four primary species (proton, meson, em, other) of each species' half-span outer
  product d dᵀ, where d = (U x(+1) − U x(−1)) / 2 (`build_cresp.py:108-114`). The cross-talk species is built but not
  summed.
- **C_PL,5D:** k Σ_P e_P g_P g_Pᵀ over the run periods PA, PB and PC, where g_P is each period's double ratio relative
  to the weighted mean (`nd-unfolding/fd_ct_periods.py:421-426`). It enters as diag(f) P diag(f)
  (`fd_cpl_addition.py:8`, `:186`).
- **The reported 16-cell matrix** is C_e + C_model_abs + C_resp + C_PL,5D (`nd-unfolding/fd_supplement_covariances.py:42-43`).

**To use another binning,** replace `U` by your own matrix: one row per bin of yours, holding `vol_f` for each fine bin
inside it. Each bin must be a union of whole fine bins (§3).
- C_stat, the bands, the laterals, C_norm, C_seed and C_resp then follow from the same lines.
- C_model,5D and C_PL,5D were built on the 16 cells only. At another binning, they have to be rebuilt from their
  products by their builders (`build_cmodel5d.py`; `fd_ct_periods.py`).

## 5. Limits a user must know

1. **The full fine-grid covariance is singular, and coarser ones are often singular or badly conditioned.** The rank of
   each block is at most its number of replicas minus one:
   - C_stat: 49 (50 replicas);
   - C_seed: 4 (5 seeds);
   - the 38 bands: 137 in all (175 universes − 38);
   - the five laterals: 1 each;
   - C_norm: 1.
   
   So C_e has rank at most 49 + 4 + 137 + 5 + 1 = 196 at any binning (**arithmetic**). It is singular for any binning
   with more than 196 bins: the 65,856-bin grid, and also the 224 cells of the 14 × 16 muon grid alone. With fewer
   bins it can still be badly conditioned. A χ² at such a binning needs a stated regularization (for example
   shrinkage) or more replicas. Neither is provided here.
2. **Closure and coverage were tested only at the 16 cells.** F0's grading of the 8,545 products and LL5D's
   like-for-like coverage toys were both graded on R00–R15. No closure or coverage test has been done at any finer
   binning, the fine 2D grid included. A test of a fine-2D projection is version-2 work under the decision above.
   Search: (closure|coverage) within 80 characters of (fine-2D|fine 2D|205 cells|14 x 16|65,856|fine grid|fine-grid), either order (CATALOG.md, OUTCOME*, DECISION-*.md) @ 976e879b: 3 lines, all in the release-scope decision's CATALOG row and DECISION file (:44-46), which say no such test exists. The decision's own search @ 6347ec40 found 0 such tests.
3. **The three pT edges** differ from the published grid (§3).
4. **Low-support bins.** Every partition the 5D work reported passed a support rule: a cell is reported only if its
   expected reco-level signal and its truth-selected weight at data POT are both at least `SUPPORT_MIN` = 1000
   (`s5p_stage1_inspect.py:49`, applied at `:269-276`).
   - That rule was applied to cells, never to single fine bins, and never to a fine-2D projection.
   - Fine bins with little MC support are in these files.
   - A user's binning should be checked against the same rule. The per-bin support numbers are not part of this set.
5. **No per-event weights and no finer binning** (§1).

## 6. What a re-run of the C_model,5D build needs

`build_cmodel5d.py` reads the six L-5D-PV products, which are on HPSS (§2), and P5,
`/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out/5d/k1_p5_rerun.npz` (sha256
`e36f3b25459e068cec9dba941f7b3aea8f48c6e22c931fde7c9d315e7b1e8de2`, 95,311 B).
- P5 is used only for the nominal control (`build_cmodel5d.py:216-219`): tune_v1 must equal P5 bitwise. It is not an
  input to the C_model numbers.
- **P5 is on scratch only.** It has no verified copy on HPSS or CFS, so it is not a release file. It joins the next
  fenced copy package (director's ruling, 2026-12-07).

## 7. How the manifest was made

Run `make_release_manifest.py` from the repository root. It reads committed records only:
- the S1 assembly's `SHA256SUMS`;
- MP-1's `unfold_verify.json`;
- the archives' `SHA256SUMS.<group>` and stat records;
- the retention stat run (`fd/retention-20261110/receipts/session.txt`);
- LL5D's pin list (`hpss_ll5d_u_list.tsv`);
- the pins in `build_cmodel5d.py` and `s1_assemble.py`.

It stops, writing nothing, if any of these fail:
- a repository file's sha256 differs from its pin;
- a tape file has no size record;
- an archive's sha256 differs from the pin of record;
- a count differs from the records: 20 + 30 C_stat, 175 universes, 10 laterals, 80 seeds, 11 C_resp, 38 C_PL,5D,
  1,200 + 454 + 8 LL5D, 8,545 F0 with its six-way split, 6 L-5D-PV;
- an S1 assembly file is in no ensemble.

The sizes of tape files are the sizes their archive records give. They were not re-measured.
