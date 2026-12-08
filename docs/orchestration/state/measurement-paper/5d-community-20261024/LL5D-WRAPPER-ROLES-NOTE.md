# Note for the `ll5d_b` ensemble wrapper's author: roles, truths, seeds, references (2026-12-07)

**By** the five-observable lane (tier3-design), at the director's ruling of 2026-12-07. This note is input to
limitation-resolver's wrapper. It binds nothing. The binding texts are ENSEMBLE-DECLARATION.md §3 and §5 (ibu-chi),
`LL5D-AMENDMENT-A2-STAT2000.md` (ids above 50), and the V2-F2D declaration (what the grader needs). Every line cited
is at main `371679058`. The `ll5d.STAT_SEED`, `TOY_SEEDS` and `NULL_SEED` values are named by their constant, under this
lane's seed-census rule.

## 1. The roster, per held-out truth (`ll5d_b.items`, `nd-unfolding/ll5d_b.py:89-96`)

| role | items | count per truth | writes `xtrue_flat`? | other arrays | needed by the grader |
|---|---|---:|---|---|---|
| `central` | `T` | 1 | yes (`:251`) | — | yes: X̂_T, and the C_T stat-free blocks' centre |
| `seed` | `T` (estimator seed 45) | 1 | yes | — | yes: `remade`'s seed check |
| `block` | S1's 175 universes, `ll5d.layout("all")[2]` | 175 | yes | — | yes: the band blocks of C_T |
| `stat` | ids 1-50 (1-2,000 under A2) | 50 (2,000) | **no** (`:259`) | — | yes: C_stat(T) |
| `toy` | `<reading>_<seed>`, reading `minus2` or `all`, seed in `ll5d.TOY_SEEDS[truth]` | 600 | yes, the nature's own truth (`:273`) | the nature record's arrays, among them `clip_reco_fine`, `clip_truth_wt_fine` and `clip_tdw_fine` | yes: closure and coverage |
| `clipmean` | `minus2`, `all` | 2 | yes | — | no |
| `control` | four procedure controls, on the data truth only | 4 (data) | **no** (`:223-231`) | — | no |

- The V2-F2D manifest's 454 null roles are 2 × (central 1 + seed 1 + block 175 + stat 50). Its 1,200 toys are 2 × 600.
- The 8 LL5D extras (clipmeans and controls) are not graded. Rerunning them is your package's call.
- **Side files:** `union_xsec` for every role; `union_xtrue` only for the roles whose product has `xtrue_flat`. The
  grader needs `union_xtrue` for toys only.

## 2. Seeds and what they drive (`ll5d.py:80-82`; `fd_1b_mc.py:69-70`, `:340-349`)

- **Toys.** The item's seed drives the nature's draw (`toys.draw_for_seed`) and the pseudo-data's Poisson stream with
  set A's MC and template streams (`mc.toy_experiment`, `ll5d_b.py:263-268`). Both readings use the same 300 seeds,
  so they are correlated by construction.
- **Estimator seed.** 42 (`toys.ESTIMATOR_SEED`) for every unfold. The `seed` role uses 45 (`mc.SEED_CHECK`).
- **Stat.** One Poisson realization of T at `ll5d.STAT_SEED[truth]`; jitter at 100 + b; bootstrap at b, b + 10,000,000
  and b + 20,000,000 (A2 §3).
- **Null seeds** (`ll5d.NULL_SEED`) drive no unfold. They belong to the grader.

## 3. The same-seed references

- Each saved product is a row of `release-finegrid-20261207/RELEASE-MANIFEST.tsv`, ensembles "LL5D toys" and "LL5D
  null roles", with file name, sha256 and bytes. The V2-F2D `INPUTS.tsv` gives the same rows with roles HELDOUT-TOY
  and HELDOUT-NULL.
- They are on tape in `mnv-ll5d-unfolds-r2-20261116`, members of `toys.tar` and `null_roles.tar`.

## 4. Where the arguments are (`fd/receipts-ll5d/`)

- **The meta holds no argv.** It holds the truth, role, item, config, iterations, estimator seed, threads, the input,
  background, pins and flux-table sha256s, and the code digests (`ll5d_b.py:315-321`). Reconstruct the argv from the
  launcher and cross-check it against those fields.
- **The launchers:** `pilot-r2/` (the 13 pilot items, `ll5d_b.PILOT`); `bulk/package/launch-ll5d.sh` with the pinned
  partition `bulk/package/bulk-lanes.tsv` (the other 1,649 items, 80 lanes); and `bulk/rerun129/package/` (the
  items of the one lane that crashed with rc 129, rerun). The `WORLD=(…)` array in each script is the shared part of
  the argv, for example `bulk/rerun129/package/sbatch-ll5d-rerun129.sh:32-46`.
- 13 + 1,649 = 1,662, LL5D's product count.

## 5. Traps found in the code

- **An existing product is skipped** (`run_unfold`, "an existing product is kept (resumable)", `ll5d_b.py:308-311`).
  So each call's out directory must be new and empty, or a rerun or a retry silently does nothing. A2 §2 writes each
  call to its own new directory and moves the products that pass into the ensemble's directory.
- **A moved atime gives a nonzero exit with good products** (`ll5d.ATIME_RC`, `ll5d_b.py:324-329`). Nine of the ten bulk
  jobs ended FAILED 8:0 for that declared reason (`bulk/README.md`). Do not read the exit code alone.
- **Meta fields that can differ on a rerun** without a change of product: `slurm_job`, `seconds_unfold`,
  `peak_rss_kib` and `refinement.seconds`. LL5D's rc-129 rerun allowed exactly those four
  (`fd/receipts-ll5d/bulk/rerun129/package/compare_rerun.py:16-25`, `:37`). A2 §4 (rev 4.2) now cites one list, bound
  in the inputs revision's pre-pilot pin manifest, which carries ENSEMBLE §5's six per-run fields, a superset of these
  four. `threads` and
  `numpy_version` are compared, so the rerun must use the recorded thread count and environment.
- **The arguments.** The archived argv writes to LL5D's own directory, and its `--manifest` path is under a deploy
  directory marked for removal. Replace exactly three arguments (A2 §2): `--items` with the call's items, `--out` with
  a new empty directory for that call, and `--manifest` with the wrapper's own deploy copy, keeping
  `--expect-manifest-sha256` unchanged. Writing into LL5D's directory would skip every saved
  item and change the digest its readout checks (`ll5d_b.py:468-478`).
- **Under A3** (`LL5D-AMENDMENT-A3-NEWPINS.md`, staged inputs under new pins), the reference argv is the id-1 rerun's
  as staged, and only `--items` and `--out` are replaced; the manifest and its digest are A3's (A2 §2).
- **Editing `ll5d_b.py` changes `code_sha256`** in every product (`code_digests`, `:333-340`), so no rerun's meta would
  equal its saved product's. A2 uses an attribute override for that reason.
- **The toy products carry extra arrays** besides `xsec_flat` and `xtrue_flat`. C-RERUN (the interface's rule that a
  rerun reproduces its saved product) as written compares
  `xsec_flat` and `xtrue_flat`. Compare the extra arrays too, or say why not.
