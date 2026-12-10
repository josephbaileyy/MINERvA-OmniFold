# PILOT-FB-S code 3: the staged inputs, receipts at 5557aef7

**What:** `../STEP3-INTERFACE-SPEC-ERRATUM-3.md` (#1955 at `84ed7531`; the compute-director accepted it on
2026-12-10) allows one more change in three derived files. They read the inputs from the ensemble stage's copies:
- `/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/of_inputs_5d.npz`;
- `/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/bkg_dump.npz`.

Before this, they named the two originals that the cov2d lane protects, as their parents do. Doc text that names
the inputs changes to match. This README adds to `../code2/README.md`, which is not edited.

**Status:** delivered for the limitation-resolver's delta read of the new commits. It authorizes no compute.

**By:** the tier3-design lane, 2026-12-10.

## The change

Each derived file still equals its parent with only the lines in `tests/fb_pilot_s_derived.py` changed. Test 8
rebuilds each file byte for byte. The new rows are:

| file | derived line | parent line | change |
|---|---|---|---|
| `sbatch_pfb_s.sh` | 197, 198 | 196, 197 | `NPZ=`, `BKG=` → the staged copies |
| `pfb_s_smoke_prep.sh` | 153, 154 | 153, 154 | `NPZ=`, `BKG=` → the staged copies |
| `fb_pilot_s_analyze.py` | 72, 73 | 71, 72 | `NPZ =`, `BKG =` → the staged copies |
| `fb_pilot_s_analyze.py` | 25 (docstring) | 24 | "of_inputs_5d.npz and bkg_dump.npz" → "the staged of_inputs_5d.npz and bkg_dump.npz" |

What stays the same:
- **The digest pins:** `--expect-npz-sha256 07fccc1a…` and `--expect-bkg-sha256 2addac8f…` are unchanged, so the
  inputs are the same data. Step (ii)'s connect log (`../../step2/receipts/submit-62939335-connect-log.txt`, lines
  12-18) hashed the staged copies at exactly these digests.
- **The bound files and the copy pair:** no bound file changes, and the copy pair's bytes are unchanged.

**No new copy of a protected path.** `tests/fb_pilot_s_derived.py` reads the two originals from the bound parent's
own lines (`sbatch_pfb.sh` :196-197) at import. It refuses if those lines are not `NPZ=` and `BKG=`. The test and
the mutants use those values, so no file in these commits spells either original.

## The files

| file | sha256 at 5557aef7 | what |
|---|---|---|
| `nd-unfolding/sbatch_pfb_s.sh` | `fc13560691759bf5c8088fcaecf9dd620751020fa8d0ded7d8173003d74cffa0` | derived job |
| `nd-unfolding/pfb_s_smoke_prep.sh` | `c5ecb66b08c1a669f996cfb8dcf98009cda031c083a3363262a54eef3319e967` | derived smoke |
| `nd-unfolding/fb_pilot_s_analyze.py` | `47b72e400a9ff2323ded0b5a0007dfcaf18056a3a71fe49e50016e4dd0ec8a4f` | derived analysis |
| `nd-unfolding/pfb_s_copy_remote.py` | `686006bbaf09a2f332f6f5a3fa14e9db0719cb8811af72ccdddc4f30d9351568` | unchanged since code 2 |
| `nd-unfolding/pfb_s_copy_launch.sh` | `d94edf6e6e41d874b35db20e8b93b04004726a3aa2a63453f0ec7480e85b44f5` | unchanged since code 2 |
| `nd-unfolding/tests/fb_pilot_s_derived.py` | `9da9e6b6…` | the new rows; the originals read from the bound parent |
| `nd-unfolding/tests/test_fb_pilot_s.py` | `1f4337f9…` | one new T12 test (suite: 29) |
| `nd-unfolding/tests/fb_pilot_s_mutation.py` | `849bb1f4…` | 4 new mutants (53 in all) |

**The new test** (`T12CopyDerived.test_no_s_file_names_cov2d_originals_and_the_inputs_are_the_staged_copies`):
- **No original is named:** no S file names either original, as a full path or as its path below
  `/pscratch/sd/j/josephrb`. The S files are `fb_pilot_s.py` and every derived file; the test also checks that this
  list covers every `fb_pilot_s*.py` and `pfb_s_*` file in `nd-unfolding/`. The forbidden strings are built from
  the bound analysis's `NPZ`/`BKG`, and the test checks that these are the originals the bound job names.
- **The staged copies are named:** the job and the smoke name the staged copies, with the unchanged pins.
- **The analysis uses them:** the derived analysis's `NPZ`/`BKG`, and the defaults of its `g4_failing`, are the
  staged copies.

**Mutants (12b. in the harness), each killed by the new test:**
- each of the three files reverted to an original: the job's npz, the smoke's bkg, the analysis's npz;
- the job's npz pin changed by one hex digit.

## The receipts (`receipts.sh`, from a clean clone at 5557aef7)

`receipts.sh` is `../code2/receipts.sh` with only its header comment changed.

| receipt | environment | result |
|---|---|---|
| `tests_lightgbm.txt` | Python 3.12.2, numpy 2.2.6, LightGBM 4.6.0, scikit-learn 1.7.2 (a venv) | S 29 OK; bound 83 OK; `test_pfb_copy` 25 OK; none skipped |
| `tests_laptop.txt` | Python 3.12.2 (miniconda), numpy 1.26.4, no LightGBM | S 29 OK (1 skipped); bound 83 OK (9 skipped); `test_pfb_copy` 25 OK |
| `mutation.txt` | the LightGBM 4.6.0 venv, nice 19, one worker, BLAS threads 1 | 53 of 53 killed by their named tests; the unmutated suite first, 29 tests, none skipped |
| `syntax.txt` | bash 3.2 | `bash -n` on the three derived scripts; the new Python compiles; the derived remote parses as Python 3.6; the clone stays clean |

The run took 275 s.
