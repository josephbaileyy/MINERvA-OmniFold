# IBUCOV-F: the matched held-out-tune coverage test with binned IBU (code)

The declaration is [`IBUCOV-F-DECLARATION.md`](IBUCOV-F-DECLARATION.md) (#1463). Its §15 holds the director's two
amendments of 2026-11-28:
1. the block arithmetic is reimplemented in numpy, tied by C-RECON-OF at 1e-12;
2. the freeze and the readout run with no thread variable set.

**This directory holds code only.**
- Nothing has connected or run on the cluster.
- The binding package (config, the pilot, the fence with `ibucovf_`, the purge check, the re-stage, each launch driver
  with its sha) comes next, to the director before any connect.
- Every result goes to the director first, COVFIX-blind. tune-generator's read ban covers `fd/ibu-coverage-f-*/`.

## Files

| file | what |
|---|---|
| `ibucov_f_core.py` | the pure core: MAT CalcCovMx (`wcov`), `universe_block`'s and `assemble`'s arithmetic, X01 by `re2c_rollup.x01`'s formula, C08 remade, C_model carried, the reduced matrix, labels, comparison, C-RECON-OF, C-FLUX |
| `ibucov_f_readout.py` | the readout (local): the fetch verifier, unit checks, IBU blocks, nulls (written before any grade), grades R and F, OmniFold's side (C-OF-E, C-OF-S, C-RECON-OF, C-FLUX, grade R), the grade-R `freeze` and C-OF-R, the pilot check (C-NULLU and the rest) |
| `ibucov_f_unit.py` | the IBU units on the cluster (central, universe with `--miss-map`, lateral, replica with seed), on `ref_c2c1`'s mechanisms and `cov2d_jobs.argv`; the readable set is the staging root plus the original `$UNI` |
| `ibucov_f_jobs.py` | the run table (6 + 1,132), lanes and `limit_of` limits, the held total and cap 56.4, the reprice rule, the fence, the gate from sacct plus the submission log, `submit_ok`, the job script |
| `test_ibucov_f.py` | 59 tests on synthetic data with the real COV2D modules at their pins; reads no committed data |
| `mutants_ibucov_f.py` | 90 mutants |
| `receipts/mutation.txt` | **90/90 killed** on the final sources, 2026-11-29 01:07:14Z–01:43:25Z, sources unchanged |
| `receipts/mutation-run1-superseded.txt` | run 1 (88/90); its two survivors were test gaps, now covered |
| `receipts/POSTREAD-CHANGES.md`, `receipts/postread.diff` | every change after the independent read, finding by finding, with its killing test |
| `receipts/tests.txt` | the final suite's output |
| `reads/grok-20261128/` | the read of the declaration (#1463) |
| `reads/grok-code-20261128/` | the read of this code, run from a directory holding only a `git archive` |

**Never called:** `re2c_rollup.flux_weights()` and `x01()`. The first opens the protected NuE constraint file and 24
playlist files. `w_flux` and `rep` come from `blocks_g2r_<T>.npz`. A source test and a trapped-module test enforce it.

## A cross-check recorded with the code (OmniFold only, before any IBU unit)

A smoke run of `freeze` on the real inputs, in amendment 2's environment:
- every OmniFold control passes: C-SEEDS, C-IBUB-ID, C-FLUX, C-RECON-OF (C_univ to about 1e-20; C_lat and C_norm
  exactly), C-OF-E and C-OF-S;
- OmniFold's grade-R mean χ²/ndf is 16.743 (AR23) and 25.820 (G18). That matches IBUCOV-P's independently computed
  spread-alone χ²/ndf of 16.74 / 25.82;
- two runs were byte-identical (`0ed7323c…`).

The frozen record that counts is made again at the binding, from the bound code, and its sha256 is committed before
the pilot's GO.

## How to run (later, each step on its own GO)

The freeze and the readout run with none of the four thread variables set:

    env -u OMP_NUM_THREADS -u OPENBLAS_NUM_THREADS -u MKL_NUM_THREADS -u VECLIB_MAXIMUM_THREADS \
        python3 -I -B ibucov_f_readout.py freeze --repo <repo> --blocks-dir /Users/josephbailey/ibucov-data/in --out of_grade_r.json

The tests and the mutation run use `OMP_NUM_THREADS=OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=VECLIB_MAXIMUM_THREADS=1`:
`python3 -I -B test_ibucov_f.py Core NeverReached Unit Jobs Readout OFSide Orchestration`.
