# PILOT-FB-S code 2: the stage copy pair, receipts at 29f9d24c

**What:** this adds the two derived files that `../STEP3-INTERFACE-SPEC-ERRATUM-2.md` adds to the spec's §2 (#1955
at `5498e5d6`; the compute-director accepted it on 2026-12-10):
- `pfb_s_copy_remote.py`, from `pfb_copy_remote.py`;
- `pfb_s_copy_launch.sh`, from `pfb_copy_launch.sh`.

Both parents are at `20194483`. PILOT-FB-S's job requires the stage to hold RS1's A0 products and the σ receipt,
copied there by this pair (`sbatch_pfb_s.sh:16-18`).

**Status:** delivered for the limitation-resolver's delta read. It authorizes no compute. The copy connect runs only
under the step (iii) GO.

**By:** the tier3-design lane, 2026-12-10.

## The allowed changes, and nothing else

Each derived file equals its parent with only the lines in `tests/fb_pilot_s_derived.py` (`COPY_REMOTE_S`,
`COPY_LAUNCH_S`) changed. Test 8 rebuilds each file byte for byte. The erratum's four changes are:

| # | change | where (parent line) |
|---|---|---|
| 1 | `STAGE_DECLARED` → `/pscratch/sd/j/josephrb/pfbs-20261209-stage` | remote :48 |
| 2 | the fence gains `pfbs_`, **beside** `pfb_` | remote :79 |
| 3 | `S="$HERE/pfb_s_copy_remote.py"; SHA=686006bb…`, the derived remote's sha256 | launcher :18 |
| 4 | usage and docs text: the header, the usage lines, the file names | remote :2, :9, :10, :516; launcher :2, :4, :11 |

These stay the parent's, and tests check them:
- the bootstrap `BOOT`. Its compile label still reads `pfb_copy_remote.py`, and that label is cosmetic.
- RS1's A0 source and its 21 pins;
- the σ receipt and its sha256;
- the sacct fence command, `HOME`, the deploy prefix, the manifest schema and `TERMINAL`.

## The files

| file | sha256 at 29f9d24c | what |
|---|---|---|
| `nd-unfolding/pfb_s_copy_remote.py` | `686006bbaf09a2f332f6f5a3fa14e9db0719cb8811af72ccdddc4f30d9351568` | derived remote (changes 1, 2, 4) |
| `nd-unfolding/pfb_s_copy_launch.sh` | `d94edf6e6e41d874b35db20e8b93b04004726a3aa2a63453f0ec7480e85b44f5` | derived launcher (changes 3, 4) |
| `nd-unfolding/tests/fb_pilot_s_derived.py` | `b4a9ee80…` | two tables, the parent's and the derived remote's sha256 |
| `nd-unfolding/tests/test_fb_pilot_s.py` | `ca5b7bce…` | T8/T9 extended; T12, three tests (suite: 28) |
| `nd-unfolding/tests/fb_pilot_s_mutation.py` | `644319e0…` | 11 new mutants (49 in all) |
| `nd-unfolding/tests/s1_neither_inventory.tsv` | `457bf2d9…` | the derived launcher's row (OUT-OF-SCOPE, like its parent) |
| `nd-unfolding/tests/test_uq_remediation.py` | `3321b1d1…` | S1 ratchet: OUT-OF-SCOPE 126, NEITHER 334, total 354 (`CLASSIFIED_AFTER_A4C` = 4) |

**T12, which shows that each allowed change acts:**
- **The stage:** it is `fb_pilot_s_analyze.STAGE_DECLARED`, and it is the stage the S job and smoke name. The
  derived `smoke_binding` accepts an S smoke receipt and refuses a receipt naming the plain stage (exit 2).
  `verify_problems` flags a manifest naming the plain stage.
- **The fence:** with a stub sacct, the fence reads `pfbs_run` RUNNING as not clear, COMPLETED as clear, and
  `pfb_run` PENDING as not clear. Every parent family still matches. `pfbsx_run` does not match.
- **The launcher:**
  - it refuses the parent's bytes placed at `pfb_s_copy_remote.py` (exit 8, before ssh starts);
  - with the derived bytes, it sends exactly those bytes over ssh's stdin, with `BOOT SHA deploy`;
  - a decoy `pfb_copy_remote.py` beside it is never read;
  - the unchanged bootstrap refuses the parent's bytes (exit 10) and runs the derived bytes.

**Mutants (12. in the harness):**
- each allowed change reverted: the stage; the fence without `pfbs_`; the fence with `pfb_` *replaced* by `pfbs_`;
  the remote's usage; the launcher's sha pin; the launcher's remote path; the launcher's usage;
- one line outside the allowlist in the remote (RUNNING made terminal; another A0 source);
- one line outside the allowlist in the launcher (host keys unchecked; the capture check removed).

All are killed by their named tests.

## The receipts (`receipts.sh`, from a clean clone at 29f9d24c)

`receipts.sh` is code1's script with the copy pair added: the two derived files, the parents, and the parents'
own `tests/test_pfb_copy.py`.

| receipt | environment | result |
|---|---|---|
| `tests_lightgbm.txt` | Python 3.12.2, numpy 2.2.6, LightGBM 4.6.0, scikit-learn 1.7.2 (a venv) | S 28 OK; bound 83 OK; `test_pfb_copy` 25 OK; none skipped |
| `tests_laptop.txt` | Python 3.12.2 (miniconda), no LightGBM | S 28 OK (1 skipped); bound 83 OK (9 skipped); `test_pfb_copy` 25 OK |
| `mutation.txt` | the LightGBM 4.6.0 venv, nice 19, one worker, BLAS threads 1 | 49 of 49 killed by their named tests; the unmutated suite first, 28 tests, none skipped |
| `syntax.txt` | bash 3.2 | `bash -n` on the three derived scripts; the new Python compiles; the derived remote parses as Python 3.6; the clone stays clean |

The run took 252 s.

## If the GO changes the root or the family

`COPY_REMOTE_S_SHA256` in `tests/fb_pilot_s_derived.py` must then be recomputed with the rebuilt remote. T12 fails
until it is. The sha256s of all five derived files go to the compute-director before anything runs.
