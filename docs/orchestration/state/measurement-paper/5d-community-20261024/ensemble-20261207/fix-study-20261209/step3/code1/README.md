# PILOT-FB-S code 1: receipts at 8b97b611

**What:** the code of fix study step (iii), PILOT-FB-S, written to `../STEP3-INTERFACE-SPEC.md` (sha256
`e285c049075855dfcdf9fb361356ba69192476881abeaa356b82ea428c7c53fa`, #1937 at `6a900d16`). The governing text is
`../../FIX-STUDY-DECLARATION.md` rev 1.1 §3 and §3.5 (DECISION-20261209f).

**Status:** code delivered for binding. It authorizes no compute. The GO is the limitation-resolver lane's request, and
it comes only after step (ii)'s G0 reads HOLDS (spec §5).

**By:** the tier3-design lane, 2026-12-09.

## The files (all new; the eight bound PILOT-FB files are untouched)

| file | sha256 at 8b97b611 | what |
|---|---|---|
| `nd-unfolding/fb_pilot_s.py` | `72fafe73…` | `place_s`, the role → P map, the prep's INDEX.json fields, the `pfb_s` witnesses, O3, the installs |
| `nd-unfolding/fb_pilot_s_analyze.py` | `add28b22…` | derived from `fb_pilot_analyze.py`: the S root, the INDEX variant check, the products' witness block and z |
| `nd-unfolding/sbatch_pfb_s.sh` | `5f848905…` | derived from `sbatch_pfb.sh`: the S root and stage, the `pfbs_` family, the S entry points |
| `nd-unfolding/pfb_s_smoke_prep.sh` | `bbc4ecec…` | derived from `pfb_smoke_prep.sh`: the S stage and entry points |
| `nd-unfolding/tests/test_fb_pilot_s.py` | `f6f716cb…` | the spec's tests 1-11 (25 tests; one needs LightGBM 4.6.0) |
| `nd-unfolding/tests/fb_pilot_s_derived.py` | `f2c767c9…` | the allowlist: every line in which a derived file differs from its parent |
| `nd-unfolding/tests/fb_pilot_s_mutation.py` | `a61dd527…` | 38 mutants, each with its named test |

The full sha256s, with the bound files', head every receipt below.

## The receipts (`receipts.sh`, from a clean clone at 8b97b611)

| receipt | environment | result |
|---|---|---|
| `tests_lightgbm.txt` | Python 3.12.2, numpy 2.2.6, LightGBM 4.6.0, scikit-learn 1.7.2 (a venv) | S suite 25 OK; the bound suite 83 OK, none skipped |
| `tests_laptop.txt` | Python 3.12.2 (miniconda), numpy 1.26.4, no LightGBM | S suite 25 OK (1 skipped); the bound suite 83 OK (9 skipped) |
| `mutation.txt` | the LightGBM 4.6.0 venv, nice 19, one worker, BLAS threads 1 | 38 of 38 killed by their named tests; the unmutated suite first, 25 tests, none skipped |
| `syntax.txt` | bash 3.2 | `bash -n` on both derived scripts, and a compile of the new Python; the clone stays clean |

The run took 213 s.

The LightGBM venv is Python 3.12.2, while code7's was Python 3.10.20. LightGBM is 4.6.0 in both, which is what O3
compares.

## What was decided for this code

- **The schema** (the compute-director's ruling (a), 2026-12-09). INDEX.json keeps `"schema": "pfb-edges/1"`, so
  the bound analysis's `edges_problems` (`fb_pilot_analyze.py:377-379`) accepts it. It adds
  `"variant": "pfb-s-edges/1"` and `"placement": "simulation"`.
  - `fb_pilot_s_analyze.py` and the S run path both refuse an index without that variant (test 5).
  - The derived analysis also requires every remedy product to carry a `pfb_s` block of that variant, which fails the
    binding otherwise. A failed z witness reads `PREMISE FAILED (z)`, after G2, G3 and identity (test 6).
- **The derived files** (ruling (b)). Each derived file equals its bound parent with only the lines listed in
  `tests/fb_pilot_s_derived.py` changed, and test 8 rebuilds each one byte for byte.
- **The root and family values are proposals:** `ROOT_NAME = "pfbs-20261209"` (root
  `/pscratch/sd/j/josephrb/pfbs-20261209`, stage `…-stage`) and `FAMILY = "pfbs_"` (job name `pfbs_run`). The
  GO fixes them. Changing them is one commit to the two constants, plus the three rebuilt files, and their new
  sha256s go to the compute-director before anything runs.
  - `pfbs_run` is outside the `pfb_*` family, and `pfb_run` is outside `pfbs_*`. The two roots and stages do not
    nest (test 8).
- **The installs.** `fb_pilot_s.main` checks O3, then runs the bound `fb_pilot_probe.main` with `fb_pilot_probe.install`
  rebound. Prep rebinds `fb_pilot_edges.place` (it learns its role and feature from the bound `what` string) and
  `build_edges`. Run rebinds `make_estimators`, `recorded_classifier` and `write_product`, underneath the bound probe's
  own wrappers.
  - The prep builds into `<edges>.partial-<pid>` and renames that directory only once D-STRAD's prep count is 0.
    Otherwise it refuses and removes the partial directory (test 7).

## Found while making these receipts

- **The bound smoke tests need a short TMPDIR.** `test_fb_pilot.Rev3.test_the_smoke_writes_only_under_its_stage` and
  `test_the_job_preflight_spends_no_root` fail when TMPDIR is long. Measured here: they pass at 54 characters and fail
  at 56, whatever the directory's mode, because the smoke's xtrace-derived setup closure comes back empty.
  `receipts.sh` therefore uses `getconf DARWIN_USER_TEMP_DIR` (48 characters) and refuses a longer one. This is a
  property of the bound tests and is recorded here only; no bound file was changed.
- **A mutation mirror must copy every top-level module.** A symlinked module that puts `Path(__file__).resolve().parent`
  on `sys.path` puts the live tree first, so the mirror then imports the live, unmutated files. The first mutation run
  here showed that defect: 27 of 37 mutants survived, all for that reason. `fb_pilot_s_mutation.py` copies every
  top-level `.py` file into the mirror.
