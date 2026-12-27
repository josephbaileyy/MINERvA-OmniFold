# 100 resamplings of one nominal pseudo-experiment at 139.57 MeV

**State:** written and tested, not run (note-exec, 2026-12-26). It needs `review`'s read of what differs from shapes139-20261225, one line run in `review`'s closed box, cov2d's fence, a merge, and a signed form with one GO for each step.

**Rules:** `docs/orchestration/state/v2-20261130/closure139-20261222/SECOND-PART.md`. It fixes the pseudo-experiment, the seeds, what makes the run valid, and the reading. The products are opened by
`nd-unfolding/closure139/read_second_part.py` only, once, after the director starts it.

**What runs:** one job on one CPU node of m5425, at most 2.5 node-hours, expected about 1.3. It makes the nominal pseudo-experiment of seed 819000 and unfolds 100 resamplings of it, seeds 819001 to 819100, with candidate R, five iterations and estimator
seed 42. 20 lines of five; the products are `out/boot/boot_b819001.npz` to `boot_b819100.npz`. Each line builds the same pseudo-experiment again; the reading program stops unless all 100 agree on it.

## What differs from shapes139-20261225
**`CHANGES.md` has every differing line of the scripts, with its reason.** `mk_boot139.py` makes the scripts from shapes139's by that same list, so nothing else can differ. shapes139 itself was made from small139-20261222, which ran as job 63727618;
its own `CHANGES.md` has those lines. `tasks-diff.txt` shows each task line against its 135 MeV line (`k5_b1` to `k5_b96` of `state/s5e/cand-dev-tasks.tsv`): only the inputs, their sums, the seeds, the output folder and the entry program change.

- **The program is the plain `s5e_candidate.py` of the producer commit** `1a08792570e688c0ff428a5d0c57848559b49531` (tag `producer-abdc88c5-ki113`), which has the fix of KNOWN_ISSUES 113. There is no ratio file, so nothing is kept out of this public
  repository, and the submit script lies here.
- **Two programs are added to the clone, not four:** `entry139.py`, which opens the inputs without moving their access times and then runs `s5e_candidate.py` with the arguments unchanged, and `noatime139.py` (`nd-unfolding/joint139/`). Login step and job both stop
  unless `git status` shows exactly these two as new and nothing as changed.
- **New for this estimator at 139.57 MeV: the driver's resampling mode** (`--bootstrap-seeds`). It ran at 135 MeV in this form, before the fix. `check139.py` asks each product's record for the pseudo-experiment, its own resampling seed and `s5e_candidate.py`.

**What the job prints:** names, sizes, sums and verdicts of the form check. No cross section. Of version 2's central only the shape is used.

## Inputs at NERSC, all three small139's
| file below /pscratch/sd/j/josephrb/ | sha256 |
|---|---|
| `eav139-b1-run2/out/of_inputs_5d_v2.npz` | 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f |
| `eav139-u1a/lane4/out/bkg/bkg_dump.npz` | d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a |
| `ensemble-refree-leg-20261211/main/r1/product/data_b-_j-.npz` | 91a5ae1c6ac21fc493d3b05c6e819797874d82c70584dcbf97763c737c832365 |

## Files, room and time
- **Files:** about 730 files and folders in the job's folder, about 530 of them in the clone. More than 700 in the clone stops the login step.
- **Room:** about 0.75 GiB, nearly all of it the clone.
- **Time:** in job 63727618 a line of five nominal pseudo-experiments took 1,516 to 1,567 s with eight side by side. 20 lines are three rounds, about 78 minutes. A resampling's own time hasn't been measured for this estimator at 139.57 MeV on this kind of node.

## Are the seeds unused?
The generator `mk_boot139.py` stops if one lies outside s5e's range for this estimator (800000-819999), or in a range that a task list under `state/s5c`, `s5e`, `s5n` or `s5p`, small139 or shapes139 gives to a pseudo-experiment or a resampling. SECOND-PART.md, section 4, has the wider
search and cov2d's answer.

## Steps, each one connect on its own GO, `--check-only` first
1. `bash connect_boot139.sh <sha> <token> submit`
2. `bash connect_boot139.sh <sha> <token> fetch <folder name>`, after the job has ended. Then `python3 -B unpack139.py fetch-<UTC> <OUT>/s.err`.

The fetch brings the log into the committed folder and the 100 products as one tar into `/home/agent/ibu-chi-data/boot139-closed/fetch-<UTC>/`, a folder that must exist, ours and with mode 700. It sends no product unless the job has ended, its own check passed all 100,
and each is still at its sum; the exit code is 4 then.

- **If the connection breaks during the submit,** a job may still exist: look for one named `boot139` before anything else, on its own GO.
- **A resampling that left no file** is run again by the rules of SECOND-PART.md, section 5. This package can't do that as it stands: the login step stops once a job of this name has started, and the fetch sends nothing below 100. It needs a new form.
- **A stopped line can leave a temporary file** (`boot_b<seed>.npz.partial-<number>.npz`). The job's check names it as EXTRA; it is never sent.
- **A known false alarm:** at 135 MeV one step wrote all its products and then crashed while Python shut down. The job then ends with code 1 although all 100 pass; the fetch still sends them.

## Tests
`python3 -B tests/test_boot139.py` (20 tests, about two minutes in one process): login step, job, fetch and unpacking run for real, on stub Slurm commands and a real sparse clone, with the real entry program and drivers. From made-up events they build the
pseudo-experiment and its 100 resamplings with the real code; only the events and the fit are replaced. The producer commit's own import guard starts `entry139.py`. `tests/faults_boot139.py` puts 21 faults in; the tests notice all of them.
**Not tested:** the fit, the clone from GitHub, conda, LightGBM, ROOT and `srun`. small139 ran with the same ones.
