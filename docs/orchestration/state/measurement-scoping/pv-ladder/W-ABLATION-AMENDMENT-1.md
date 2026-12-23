# Amendment 1 to the W-ablation declaration: how three points are to be read (tier3-design, 2026-12-23)

It changes [`W-ABLATION-DECLARATION.md`](W-ABLATION-DECLARATION.md) (#2197) only where this file says so. It was written before any
run of the study and before any of its code. **No limit, rule or verdict changes.** Codex found the three points when it started
on the programs, and stopped there. I checked each one against the declaration and the code.

## 1. The new rung: new files, no change to an existing one

**The problem.** Section 4 puts `L-5D-noW` into `pvl_lib.RUNGS`. But `pvl_lib.py` and `pvl_unfold.py` are pinned by sha256: `readouts/departure.json`
pins the first, and version 2's programs and receipts pin both. A changed byte would make a true old receipt look false.

**The rule from now on**, in place of lines 10 and 112 of the declaration, and of "through `pvl_unfold.py`'s existing path" in line 32:
- **Nothing that exists in `nd-unfolding/pv-ladder/` changes.** That includes `pvl_lib.py`, `pvl_unfold.py`, `config.json`, `tasks.tsv`, the tests and
  every file under `readouts/` and `cells/`. No pin moves.
- **The study lives in new files `w_study_*` in the same folder**, with its own list of inputs. A new file defines the rung:
  `L-5D-noW = (AXES5, AXES5, ("pt", "pz", "eavail", "q3"))`.
- **The new unfolding program runs both arms.** It calls the existing functions of `pvl_unfold.py` and `pvl_lib.py` and does not copy them.
- **Its inputs are those of `config.json`'s L-5D-PV row.** A test compares the two.
- **A test shows** that with all five features, no bump and no rounding it hands those functions the same arguments as
  `pvl_unfold.py` does. Control C1 then checks the result on the real input, as declared.
- **Control C2** reads `n_features_in_` from the fitted estimators, the refinement classifier included. The existing record is
  written before the fit, so it cannot hold that number.

## 2. The W bump: 0.15 GeV is the width in the formula, not the standard deviation

The factor on every event that passes the truth selection, with W its stored true value, is

    f = 1 + 0.3 * exp(-((W - 1.23 GeV) / 0.15 GeV)^2)

Every other event has f = 1. There is no factor 1/2 in the exponent. So the standard deviation of this Gaussian is
0.15 / sqrt(2) = **0.106 GeV**, and its full width at half maximum is 0.25 GeV.

**Why this reading.** Line 62 asks for the bump of OUTCOME-20261013, and rule R2 takes its limit of 0.20 from there. This is the formula of that test
(`PREREG-20261012-5d-injected-w-closure.md`, section 3; `unfold_nd_omnifold_unbinned.py`, `--closure-sigma`). Line 62's "σ 0.15 GeV" copied the
name of the option. With a true standard deviation of 0.15 GeV the bump would be 1.4 times wider, and the limit would belong to another test.

- **Control C3** is the plain mean of f over all events that pass the truth selection. It was 1.0529 in OUTCOME-20261013.
- **Addendum A1:** its Gaussians I1, I2 and I3 use the same formula, with the width that A1 gives for each.

## 3. Readout 4: one file of statistical uncertainties for both arms

**The file:** [`w-study-20261223/sigma-stat-J109.json`](w-study-20261223/sigma-stat-J109.json), sha256
`65ffeaa0478261de6fba49f377287096bc6ee3909b0781e24717abd35a77db3a`. R4 uses its list `J`, one σ_stat for each of the 109 J cells.
The 39 (E_avail, W) cells are in it too, for reporting only.

**What it holds.** The standard deviation of the cell-integrated cross section over the 100 statistical replicas of the note's
rounding test. They were made with the estimator of the 5D arm and on the study's own input (`07fccc1a…`). The completeness is fixed as in the note
(KNOWN_ISSUES 113). `sigma_stat_j.py` beside it made the file. It wrote it only after these checks:
- all 103 files have their recorded sha256;
- without the completeness fix, the recorded rounding shifts of all 148 cells come out again (largest relative difference 5e-12);
- with the fix, the recorded uncertainties of the sixteen regions come out again (1e-14).

**Both arms use this one file.** There are no replicas without W. With one σ_stat per cell, R4's 1.5 compares only the
rounding spreads of the two arms. An arm with a larger statistical spread cannot look more stable because of it.

**What the fix does here.** It makes σ_stat larger in 135 of the 148 cells: 1.22 times in the median, 0.92 to 3.3 times over all. The ratio
of the arms cell by cell doesn't depend on it, but the floor of 0.10 σ_stat does. I chose the fixed values because the note's
statistical uncertainties are defined that way.

**The replicas are made as in the note's test** (`s5e_trace.jitter_coords`):
- For each seed from 0 to 9, all four stored arrays of event coordinates are moved with that seed: simulated truth, simulated
  reconstruction, data and background template. Values on a bin edge stay where they are.
- The coordinates stay in double precision up to the classifiers. In single precision the shifts would be lost, so a test must show that they arrive.
- Both arms get the same ten perturbed inputs. The spread is the standard deviation (n − 1) over the ten results, for the same cell integral as σ_stat.
