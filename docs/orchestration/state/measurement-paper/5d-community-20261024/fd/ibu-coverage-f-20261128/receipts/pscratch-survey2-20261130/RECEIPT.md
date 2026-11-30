# Read-only pscratch size survey, version 2: the shared checkout's nd-unfolding and 2d-unfolding (2026-11-30)

Why: Joseph approved a deeper survey of the shared checkout before any decision on `r4slim` and `theirs_inputs`,
which are on hold. This is the follow-on to `../pscratch-survey-20261130/`. Nothing was removed.

## Code (director-approved bytes, 2026-11-30)

| File | sha256 |
|---|---|
| `code/pscratch_survey.py` | 3cb893c04beee15de2fb8132831cbe0b85fa9de716f0800c2855582f5b8733cd |
| `code/pscratch_survey.sh` | 2c8df5ba487cc8400f834d5edc93178e6d3514dd528cfd0431893b38065c8be6 |
| `code/test_pscratch_survey.py` | 511273d08433a2f60464f54929e5e19ee0f1f1875d19e9f652bd7aaca3f417c2 |

`code/v1-v2-py.diff` and `code/v1-v2-sh.diff` are the changes from version 1 (9ca2f1fc / 572becca).

**Arguments.** Version 2 takes `--depth D --expand-gib G ROOT...`. Each root must be a normalized path under
`/pscratch/sd/j/josephrb`; the check runs both locally and in the walker.

**What it prints, as built.** It prints a row for:

- each root (depth 0);
- every directory down to depth D;
- below D, every child of a printed directory whose own apparent size exceeds G GiB. This is slightly broader
  than "every child over G GiB".

Each row gives apparent bytes (the st_size of every non-directory entry beneath), the entry count, the newest
mtime and that entry's path.

**cov2d's protected entries are hardcoded, and printed first.**

- EXCLUDED, never listed (each is lstat'ed only by its parent's listing and reported as an `EXCL` row with no
  size):
  - `nd-unfolding/bank_sweep_5d_bkgaware`
  - `2d-unfolding/baseline_flux`
- PROTECTED, lstat'ed only and never candidates:
  - `nd-unfolding/of_inputs_5d.npz`
  - `2d-unfolding/runEventLoopOmniFold_MEFHC_universes_full.root`
  - `2d-unfolding/minerva_paper_anc/cov_ptpl_minerva_inclusive_6GeV.root`

**Unchanged from version 1.** One ssh at `env -i … nice -n 19 ionice -c 3`; scandir and lstat only; no file
opened, no symlink followed, nothing written on NERSC.

**Tests.** `code/test_pscratch_survey.py` passed 10/10 on a fake tree, under a Python audit hook that records
every `os.scandir` and `open`. Nothing beneath either excluded directory was listed, and no file was opened.

## The run

One run, under ACK-COV2D-PSSURVEY2-20261130T044218Z and the director's GO. cov2d compared the hardcoded
exclusion with `cov2d_protected_paths` at main ed7f5f1e and found the sets equal.

- Command: `pscratch_survey.sh <OUT> 4 100 /pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding /pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding`
- OUT: `pscratch-survey2-20261130T044312Z/`. The wrapper's stdout is `stdout.txt`.
- Window: 2026-11-30T04:43:12Z to 04:43:19Z, rc 0.
- END line: 752 rows, 0 errors, 3 s. `raw.err` and `sorted.err` are empty.
- Both excluded directories appear as `EXCL 1 … dir` and were not descended.
- `raw.tsv` sha256 cdd48e2844d36d8b5912f5ddc3efb710119308d2b8e8f8e44e7fa0a3b5dfd0f3;
  `sorted.txt` sha256 9fbc1db00c8c1353595ac6055b837f245ac6cef2871688ea3ba45df30f694d06.

`SHA256SUMS` lists every file in this directory.
