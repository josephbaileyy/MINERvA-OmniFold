# CLOSURE-139, section 7: the five truths that change one to five observables

By tier3-design, 2026-12-25. **In force only once the director has bound it by this file's sha256.** It adds to `DECLARATION.md` (sha256 `534643a6ecf5b1cfacd25fcf76712473ce7ea18cb01b0ef17f06174b0717ea04`), whose bytes stay as they
are. No job for it starts before it is bound. No version 2 number depends on any result here.

**CANNOT AUTHORIZE:** a run, a fetch, a NERSC contact or the opening of a result.

## 1. The truths

All five enter section 7's family under section 4's rule. The generator left out was fixed in section 7's table on 22 December 2026.

| truth | changes the prior by | in | pseudo-experiments | seeds | left out of the model-spread term | printed beside, no trigger |
|---|---|---|---|---|---|---|
| `stage0c_gibuu` | GiBUU over GENIE without MEC | available energy | 20 | 818000–818019 | GiBUU | nothing left out |
| `W1` | NuWro over GENIE without MEC | available energy | 20 | 818100–818119 | NuWro | nothing left out |
| `W2` | GENIE with MEC over GENIE without | available energy, W | 20 | 818200–818219 | GENIE with MEC | nothing left out |
| `W3` | NuWro over GENIE without MEC | p_T, p_∥, available energy | 20 | 818300–818319 | NuWro | nothing left out |
| `closure_nuwro` | NuWro over GENIE without MEC | all five observables | 1, noise-free (N = 0) | – | NuWro | nothing left out |

- **Same as at 135 MeV:** candidate R, five iterations, estimator seed 42, `--bkg-mode negweight-refined`, amplitude 1, the number of pseudo-experiments, and the kind of truth (`eavail_shape` for the first two, `ratio_nd` for W2 and W3).
  The lines come from `docs/orchestration/state/s5e/cand-assess-tasks.tsv` (`3d65e628432f40a2804cc90646d52242c9381e085dc5c3b7bf2d01c3520c3c6a`).
- **Changed:** the two input files (`3fcf34c2…` and `d1ea28f5…`, as in the tilt's lines), the ratio files, the seeds, and the entry program `s5e_candidate139.py`
  (`ed48bd95723bd2908e9af40dc388f9e5a61e455d986e6cfe9110abd52990438b`), because the old one refuses 139.57 MeV ratio files.
- **New seeds,** because the old ones would give nearly the same random draws as at 135 MeV. The package stops if one of them is in a committed task list or outside s5e's range for this estimator, as small139's does.
- **`closure_nuwro` isn't run again.** Its file exists: `ms139_closure_nuwro/L-5D-PV_e_closure_nuwro.npz`, `7a687298c847dbef67f0bd99a9f04614a720e8b6dba2d93e0075411e7dc59a26`, the counterpart of the file graded at 135 MeV.

## 2. The ratio files

| truth | 139.57 MeV file | sha256 | condition |
|---|---|---|---|
| `stage0c_gibuu` | `eavail-ratio-gibuu-over-genie-def139.json`, made by estimators on 24 December | `216ec78db1feecc704982f804af6991dd6e3e41202743f5616b3a3fbe647ce7c` | its control at 135 MeV passed (deviation 0.0) |
| `W1`, `W2`, `W3` | made by limitation-resolver with `f0_ratio139.py` (`48da4af446c0603610368a1440a52a42be171dc7e3e046a087710061c7c6e9b0`) | in section 6's line | W1's control within 2% in each bin; W2's within 1e-12; W3's is reported, without a limit. These are the limits declared with the program |
| `closure_nuwro` | `L-5D-PV/nuwro.json`, used by the run that exists | `87c87d6919d7687aec1ccc52c24be5368000a0bacfc91347000105919debe6b0` | the file's own record must name it |

- **A missed control stops that truth and goes to the director.** Nobody changes the ratio file to make it pass.
- **For W1 and W3, the GENIE sample changed too, not only the pion mass.** Their 135 MeV files were made from another GENIE sample.
- **No difference between a 135 and a 139.57 MeV result is quoted as the effect of the pion mass** (section 5 of the declaration), for W1 and W3 least of all.

## 3. The grade

Section 4 of the declaration, word for word: z per cell and χ² with 16 degrees of freedom. A truth **exceeds the criteria** if any |z| is above 2 or the probability is below 0.01.
- The test is the matrix without the added fluctuation term. The matrix with it stands beside. Both are version 2's, the same files as for the tilt.
- For `closure_nuwro`, N is 0, as at 135 MeV. It has no standard error and no t.
- A result that is larger with the added term than without it is a fault. The reader stops, and it goes to the director.

## 4. What the text may say

**At 135 MeV none of these five exceeded the criteria.** The note's count of ten truths is these five, the four generator cross sections and the tilt.

| result | the text may say |
|---|---|
| all five within, with both matrices | that we repeated all ten tests in the reported version, and how many of the ten exceed the limits, with their names |
| one or more exceed | the same, with each truth that exceeds named, its cells, its largest residual, and with which covariance. If it was within at 135 MeV, the text says so |
| one exceeds without the added term only | that it exceeds the limits only with the uninflated covariance, as for the tilt |
| not read and recalculated by 2026-12-29T18:00Z | nothing new. The present sentence stays: five of the ten were repeated |

- **All five or none.** The text never reports some of them and stays silent about the others.
- `stage0c_gibuu` says nothing about the GiBUU hybrid, and the other way round. Truths of one generator are not counted as separate confirmations.
- **Never from these results:** that the uncertainties cover the truth, that the method is unbiased, or why a bias arises.
- The full result is committed, whatever it shows.

## 5. Reading

- **One read,** after all 80 files exist and have passed their form check, with the director's start. A pseudo-experiment that crashed is rerun with its own seed.
- **Program:** `nd-unfolding/closure139/read_grades.py` with one more read, `shapes`. The two reads it has stay as they are. Before it opens a real file:
  - it grades the committed 135 MeV biases of these five truths with the 135 MeV matrices. For each matrix it must get the verdict and, to three decimals, the largest |z| that the committed 135 MeV readout for that matrix gives.
    If a matrix has no such readout, the verdict must be "within", and the record says so;
  - on made-up files, a planted offset well above the limit is reported in the right cell and none is reported without it; a missing file, a wrong sha256, a 135 MeV file and a wrong ratio file each stop it;
  - someone other than its author has read it.
- **`review` recalculates every grade** with a program of its own. Both must agree before anything is written into the note.

**What its author knows:** I have read the 139.57 MeV grades of the tilt, the prior and the five generator truths. I know no 139.57 MeV result of the five truths here. The result of `closure_nuwro` may already stand in the model-spread study's
readout `cmodel_5d_139.json`, on main since 22 December, as its 135 MeV counterpart does. I haven't opened that file. No limit, truth or generator left out was chosen in this text: they are those of 135 MeV and of section 7.

## 6. The line that opens the reading

The director adds it to `ADDED-LINES.md` when the files exist. `files` is the list of the 80 products and the file of `closure_nuwro`, with their sums; `ratios` is the list of the five ratio files.

`GRADE-SHAPES BOUND <date> without <sha256> with <sha256> shifts <sha256> files <sha256> ratios <sha256>`

The line alone doesn't start the reading.
