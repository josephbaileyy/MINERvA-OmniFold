# Four of the five physics truths at 139.57 MeV

**State:** written and tested, not run (eav139, 2026-12-25; the director's ruling REPEATS-V2-1225). It needs `review`'s read of what differs from small139-20261222, cov2d's fence, a merge, and a signed form with one GO for each step.

**Rules:** tier3-design's FIVE-SHAPES.md, sha256 `caa829232487076b50c05734c242093cf17309f9c1a30bd42e192c0ade5c12eb`, bound by the director on 2026-12-25. It fixes the truths, seeds, ratio files, grade and reading.
Nobody opens a product before the director starts the reading.

**What runs:** one job on one CPU node of m5425, at most 2.5 node-hours (the cap is 3), expected about 1. 80 pseudo-experiments, unfolded with candidate R, five iterations, estimator seed 42:

| truth | lines of `tasks-139.tsv` | kind | seeds | products |
|---|---|---|---|---|
| `stage0c_gibuu` | 1-4 | `eavail_shape` | 818000-818019 | `out/shapes/stage0c_gibuu/` |
| `W1` | 5-8 | `eavail_shape` | 818100-818119 | `out/shapes/W1/` |
| `W2` | 9-12 | `ratio_nd` | 818200-818219 | `out/shapes/W2/` |
| `W3` | 13-16 | `ratio_nd` | 818300-818319 | `out/shapes/W3/` |

The fifth truth, `closure_nuwro`, exists already. This package neither runs nor opens it.

## What differs from small139-20261222
**`CHANGES.md` has every differing line of the scripts, with its reason.** `mk_shapes139.py` makes the scripts from small139's by that same list, so nothing else can differ. `tasks-diff.txt` shows each task line against its 135 MeV line:
only the inputs, their sums, the ratio file, the seeds, the output folder and the entry program change. Four things need more than a line:

1. **The producer commit lacks the program that the rules name.** `1a08792570e688c0ff428a5d0c57848559b49531` (tag `producer-abdc88c5-ki113`) stays, so every estimator file is small139's and version 2's: `code.sha256` begins with
   small139's list, unchanged. It has no `s5e_candidate139.py` and no `ratio_guard139.py`; both are on main. The login step copies them, with the next two programs, into the clone at their usual place. Login step and job both stop unless
   `git status` shows exactly those four files as new and nothing as changed.
2. **The inputs are opened without moving their access times,** because the coverage test watches them (cov2d, 2026-12-25). In the login step `dd` does that. In the runs it's `entry139.py`: it calls `noatime139.install()`
   (`nd-unfolding/joint139/`), then `s5e_candidate139.main()` with the arguments unchanged. The products' records don't name these two programs, so the job prints their sums. If a file can't be opened this way, the step stops.
3. **The four ratio files aren't in this repository, which is public.** `ratios.sha256` has their sums. The script that the launcher sends carries them, so it lies in `/home/agent/director-tools/hub/shapes139-20261225/submit_remote.sh`, and the launcher pins its
   sum. `submit_public.sh` is the same script with one line in place of each ratio file. `mk_shapes139.py --check` compares both where the ratio files are at hand; elsewhere it says that it didn't check the real one.
4. **The fetch brings logs and results in one step.** The log goes into the committed folder. The 80 products go as one tar into `/home/agent/ibu-chi-data/shapes139-closed/fetch-<UTC>/`, and only if the job has ended, its own check passed all
   80, and each is still at its sum. Otherwise no product is sent and the exit code is 4. The closed folder must exist, ours and with mode 700. `unpack139.py` unpacks the tar there and shows no content.

**What the job prints:** names, sizes, sums and verdicts of the form check. No cross section and no bias. small139's control line is gone, so of version 2's central only the shape is used.

## Inputs at NERSC, all three small139's
| file below /pscratch/sd/j/josephrb/ | sha256 |
|---|---|
| `eav139-b1-run2/out/of_inputs_5d_v2.npz` | 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f |
| `eav139-u1a/lane4/out/bkg/bkg_dump.npz` | d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a |
| `ensemble-refree-leg-20261211/main/r1/product/data_b-_j-.npz` | 91a5ae1c6ac21fc493d3b05c6e819797874d82c70584dcbf97763c737c832365 |

## Files, room and time
- **Files:** about 711 files and folders in the job's folder: about 535 in the clone (small139's had 525 at NERSC; the four programs and their folders add 10) and 176 beside it. More than 700 in the clone stops the login step.
- **Room:** about 0.75 GiB, nearly all of it the clone.
- **Time:** in job 63727618 a line of five pseudo-experiments took 1,516 to 1,748 s with eight side by side, and about 11 GB. 16 lines are two rounds, so about an hour.

## Are the seeds unused?
`mk_shapes139.py` stops if one lies outside s5e's range for this estimator (800000-819999) or in a range that a task list under `state/s5c`, `s5e`, `s5n` or `s5p` gives to `--pseudo-seed(s)`. A search of `docs/orchestration/state` and `nd-unfolding`
for 818000-818399 written as a seed found none; the numbers occur there only as energies, decimals and process numbers.
Search: repo_grep_safe.sh -E '(seed|_s|:|=)[ "=:\t]{0,3}818[0-3][0-9]{2}([^0-9]|$)' @ 77b87bfe2830a40c3c82c91ccb68fff219aa4745. **Not covered:** the search tool's protected list and files that were never committed.

## Steps, each one connect on its own GO, `--check-only` first
1. `bash connect_shapes139.sh <sha> <token> submit`
2. `bash connect_shapes139.sh <sha> <token> fetch <folder name>`, after the job has ended. Then `python3 -B unpack139.py fetch-<UTC> <OUT>/s.err`.

- **If the connection breaks during the submit,** a job may still exist: look for one named `shapes139` before anything else, on its own GO.
- **A crashed pseudo-experiment** is rerun with its own seed (the rules). This package can't do that as it stands: the login step stops once a job of this name has started, and the fetch sends nothing below 80. It needs a new form.
- **A known false alarm:** at 135 MeV one step wrote all its products and then crashed while Python shut down. The job then ends with code 1 although all 80 pass; the fetch still sends them.

## Tests
`python3 -B tests/test_shapes139.py` (21 tests, about 15 s): login step, job, fetch and unpacking run for real, on stub Slurm commands and a real sparse clone, with the real entry program and drivers; only the events and the fit are replaced. The
producer commit's own import guard starts `entry139.py`. Where the four real ratio files are at hand, one test sends them through the real code. `tests/faults_shapes139.py` puts 29 faults in; the tests notice all of them.
**Not tested:** the fit, the clone from GitHub, conda, LightGBM, ROOT and `srun`. small139 ran with the same ones.
