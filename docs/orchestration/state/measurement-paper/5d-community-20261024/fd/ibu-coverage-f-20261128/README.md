# IBUCOV-F: the matched held-out-tune coverage test with binned IBU (code)

The declaration is [`IBUCOV-F-DECLARATION.md`](IBUCOV-F-DECLARATION.md) (#1463). Its §15 holds the director's
amendments:
1. the block arithmetic is reimplemented in numpy, tied by C-RECON-OF at 1e-12;
2. the freeze and the readout run with no thread variable set;
3. rule 1's rate is the lane-share rate (§5's formula printed beside it), and the gate charges actual billing;
4. the binding's details: the laterals' copier, the namespace (`ibucov-f-run1` to BINDING-2; `ibucov-f-run2` from BINDING-3), flat `out/` with `SHA256SUMS-<job>`.

**This directory holds code and the binding package for the pilot.**
- Nothing has connected or run on the cluster.
- Every connect is on the director's GO, after cov2d's ack where the declaration says so.
- The bulk's own drivers and cap come in a later package, after the pilot's reprice.
- Every result goes to the director first, COVFIX-blind. tune-generator's read ban covers `fd/ibu-coverage-f-*/`.

## Files

| file | what |
|---|---|
| `ibucov_f_core.py` | the pure core: MAT CalcCovMx (`wcov`), `universe_block`'s and `assemble`'s arithmetic, X01 by `re2c_rollup.x01`'s formula, C08 remade, C_model carried, the reduced matrix, labels, comparison, C-RECON-OF, C-FLUX |
| `ibucov_f_readout.py` | the readout (local): the fetch verifier, unit checks, IBU blocks, nulls (written before any grade), grades R and F, OmniFold's side (C-OF-E, C-OF-S, C-RECON-OF, C-FLUX, grade R), the grade-R `freeze` and C-OF-R, the pilot check (C-NULLU and the rest) |
| `ibucov_f_unit.py` | the IBU units on the cluster (central, universe with `--miss-map`, lateral, replica with seed), on `ref_c2c1`'s mechanisms and `cov2d_jobs.argv`; the readable set is the staging root plus the original `$UNI` |
| `ibucov_f_jobs.py` | the run table (6 + 1,132), lanes and `limit_of` limits, the held total and cap 56.4, the reprice rule, the fence, the gate from sacct plus the submission log, `submit_ok`, the job script |
| `test_ibucov_f.py` | 60 tests on synthetic data with the real COV2D modules at their pins; reads no committed data |
| `mutants_ibucov_f.py` | 98 mutants |
| `receipts/mutation.txt` | the code PR's run: 90/90 killed, 2026-11-29 01:07:14Z–01:43:25Z, sources unchanged; superseded by `receipts/binding-20261129/mutation-core.txt` on the binding's final sources |
| `receipts/mutation-run1-superseded.txt` | run 1 (88/90); its two survivors were test gaps, now covered |
| `receipts/POSTREAD-CHANGES.md`, `receipts/postread.diff` | every change after the independent read, finding by finding, with its killing test |
| `receipts/tests.txt` | the code PR's suite output; the binding's is `receipts/binding-20261129/tests-core.txt` |
| `reads/grok-20261128/` | the read of the declaration (#1463) |
| `reads/grok-code-20261128/` | the read of this code, run from a directory holding only a `git archive` |

## The binding package (the pilot)

`ibucov_f_connect.sh MODE OUT_DIR M [--check-only]` is one connect per mode, each on its own GO. M is the bound
commit: the local checkout's HEAD, clean, and on origin/main.

**BINDING-2's M `ac6d6257` is superseded from the re-stage on.** Its stage STOPped on 2026-12-01 (a login-node
O_NOATIME read of the protected CFS CV moved its atime; `receipts/connects-20261201/stage-20261201T114703Z/`).
**BINDING-3** (`IBUCOV-F-BINDING-3.md`, M = `558d9543`, the merge of #1612) carries:
- `ibucov_f_remote.py` byte-exact `697e3099`, the helper cov2d's rev 4 (bac9e099) measured;
- `ibucov_f_stage_guard.py`, the on-node wrapper every stage call goes through: an allowlist on each source's
  resolved path (josephrb's pscratch on any host; `/global/cfs/cdirs/m3246/` only on dtn01; anything else refuses,
  realpath/lstat only), then it checks the deploy's helper is `697e3099`, prints a `GUARD host= python= remote_sha=`
  line and runs those bytes;
- the plan split: every CFS source and `$UNI` on dtn01 (bac9e099's dtn rows), every other source on the login node
  (f82440e2);
- `$UNI` staged (171,117,087,867 B): the universe units read the copy, never the protected original;
- `ibucov_f_remap.py` (login, stdlib): G2R's miss map `956531e3` re-pathed to the staged `$UNI`, only `omnifile`
  changed (cov2d's consent and conditions); a universe unit's C-MAP carries the bound, re-pathed and `$UNI` digests;
- the namespace `ibucov-f-run2`, and `drop-run1` to remove the STOP's `ibucov-f-run1` on its own GO.

| mode | what it does | node-h at its limit |
|---|---|---|
| `purge` | the fence; `lstat` (no open) of every declared input; sizes as recorded; each input's last atime and 8-week window | 0 |
| `stage` | the fence; `showquota` (≤ 90 % after staging, `$UNI` included); the deploy clone at M (config and helper sha checked); the copies through the stage guard, O_NOATIME, each at its digest (login: pscratch sources; dtn01: CFS sources and `$UNI`); the map re-path on login | 0 |
| `pilot` | the fence and the gate (`submit_ok` against 56.4, billed); the deploy at M, clean, with the bound unit and config digests; `ibucovf_pilot` (six G18 units, one kind per lane, 00:30:00) submitted and logged | 0.5 held |
| `fetch-pilot` | sacct (COMPLETED, steps, billing); an O_NOATIME tar of the 18 products and the node's `SHA256SUMS-<job>`; the verdict (rules 1–3) | 0 |
| `drop-run1` | the fence; a listing of `ibucov-f-run1`, refused unless it is exactly the STOP's leftovers (`deploy/`, empty `out/`, `jobs/`, `stage/`); `rm -rf` of that one path; `test ! -e` | 0 |

Every gate refuses rather than passes: the helper and config pins, M, a clean tree, the cert (> 30 min), a new
OUT_DIR, the log, the fence on every mode, and each remote step's own checks. Exit codes: 2 usage, 3 a local gate,
4 the cert, 5 the fence or gate, 6 a connect, 7 a remote or local check.

| file | what |
|---|---|
| `ibucov_f_connect.template.sh`, `gen_connect.py` | the driver's source; `gen_connect` fills in the helpers' and config's sha256 to make `ibucov_f_connect.sh` |
| `ibucov_f_remote.py` | runs on NERSC: `stat` and `fetch` from ssh stdin, `stage` from the deploy through the guard; byte-exact `697e3099` |
| `ibucov_f_stage_guard.py` | the stage wrapper (ssh stdin): the dtn01-only CFS rule, the `697e3099` check, then the helper's bytes |
| `ibucov_f_remap.py` | the miss-map re-path (ssh stdin, login) |
| `test_ibucov_f_remap_re2.py` | the re-pathed map against the real `re2_driver.g2r_miss_override` (needs PyROOT: `/opt/homebrew/bin/python3.13`) |
| `ibucov_f_decide.py` | the local decisions: fence, purge, quota, staged, plan, remap-args, remapped, run1-tree, submit, pilot-sbatch, pilot-verdict |
| `make_config.py`, `config.json` | the config built from committed records, each cross-checked; pins the code by digest |
| `test_ibucov_f_connect.py`, `mutants_ibucov_f_connect.py` | 109 tests (the wrapper under `/bin/bash` with a fake ssh); 166 mutants |
| `receipts/binding3-20261201/` | BINDING-3's tests, its three mutation campaigns (core 117/117, GPU 62/62, connect 166/166), pmset windows, the superseded connect attempts, the reviews (`RECEIPT.md`) |
| `reads/grok-bind3-20261201/` | Grok's read of the stage guard and the map re-path (two defects and four test gaps, fixed) |
| `receipts/binding-20261129/` | tests, both mutation runs (the binding's and the core's on the final sources), the frozen OmniFold grade-R record (`freeze/`), the package's sha256 list, `POSTREAD-CHANGES.md` |
| `reads/grok-bind-20261129/`, `reads/grok-bind-delta-20261129/` | the read of the package and the re-read of its fixes |
| `receipts/connects-20261129/` | the first connects at M: purge (rc 0, 19 inputs present) and stage (rc 7, a STOP at the pscratch quota gate before any NERSC write); `RECEIPT.md` and the submission log |
| `receipts/pscratch-survey2-20261130/` | survey version 2 (rc 0): the shared checkout's nd-unfolding and 2d-unfolding to depth 4, with cov2d's protected entries excluded; its code at the approved shas |
| `IBUCOV-F-BINDING-3.md` | the director's binding of M `558d9543` for the re-stage: the read routes and cited rows, the guard's exact criteria, the incident trigger, the connect order (purge, stage; drop-run1 struck), the 2.3 h worst case, the residuals |
| `IBUCOV-F-BINDING-2.md` | the director's binding of one M (`ac6d6257`) for the CPU pilot package and the GPU reproduction (`gpu-bulk/`), terms as BINDING-1 plus amendment 5 |
| `receipts/pscratch-survey-20261130/` | the read-only pscratch size survey (lstat only, rc 0) behind freeing space for the re-stage; its two scripts at their approved shas |

**Thread environment.**
- **The wrapper's local python steps** run with the four thread variables set to 1. That includes the pilot verdict,
  which compares:
  - products by digest;
  - marker and meta fields;
  - the node's own control booleans;
  - two node products with each other, elementwise (C-NULLU, C-X01).

  It runs no BLAS or LAPACK and compares nothing against the frozen OmniFold record or the T2A record.
  `test_pilot_verdict_is_thread_env_independent` shows byte-identical verdict output with the four set to 1 and
  unset.
- **The freeze and the readout,** which do the grading (later package), run with none of the four set and refuse
  otherwise (amendment 2).
- **The node job** sets OMP 64 and MKL/OPENBLAS/NUMEXPR 1, the same as IBUB's job (`ibub_job.sbatch:132`). The
  frozen record is laptop-side OmniFold, so it does not depend on the node's environment.

**The frozen OmniFold grade-R record** is `receipts/binding-20261129/freeze/of_grade_r.json.txt`. It was made from
the bound readout and core with no thread variable set, and two runs were byte-identical (`two-runs.sha256`). It
adds `R3_R`, which the post-read change M4 introduced, beside the smoke run's grade R; the grade R itself is
unchanged. It is stored as `.json.txt` so the results index does not read it.

**Never called:** `re2c_rollup.flux_weights()` and `x01()`. The first opens the protected NuE constraint file and 24
playlist files. `w_flux` and `rep` come from `blocks_g2r_<T>.npz`. A source test and a trapped-module test enforce it.

## A cross-check recorded with the code (OmniFold only, before any IBU unit)

A smoke run of `freeze` on the real inputs, in amendment 2's environment:
- every OmniFold control passes: C-SEEDS, C-IBUB-ID, C-FLUX, C-RECON-OF (C_univ to about 1e-20; C_lat and C_norm
  exactly), C-OF-E and C-OF-S;
- OmniFold's grade-R mean χ²/ndf is 16.743 (AR23) and 25.820 (G18). That matches IBUCOV-P's independently computed
  spread-alone χ²/ndf of 16.74 / 25.82;
- two runs were byte-identical (`0ed7323c…`).

The frozen record that counts was made again at the binding, from the bound code (see the binding package above).

## How to run (later, each step on its own GO)

The freeze and the readout run with none of the four thread variables set:

    env -u OMP_NUM_THREADS -u OPENBLAS_NUM_THREADS -u MKL_NUM_THREADS -u VECLIB_MAXIMUM_THREADS \
        python3 -I -B ibucov_f_readout.py freeze --repo <repo> --blocks-dir /Users/josephbailey/ibucov-data/in --out of_grade_r.json

The tests and the mutation run use `OMP_NUM_THREADS=OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=VECLIB_MAXIMUM_THREADS=1`:
`python3 -I -B test_ibucov_f.py Core NeverReached Unit Jobs Readout OFSide Orchestration`.
