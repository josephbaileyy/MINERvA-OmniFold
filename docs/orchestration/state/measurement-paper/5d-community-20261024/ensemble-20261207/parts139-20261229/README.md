# Resamplings of parts of two nominal pseudo-experiments at 139.57 MeV

**State:** written and tested, not run (loop-tests, 2026-12-29). It needs `review`'s read of what differs from boot139-20261226, `cov2d`'s check of the seeds and its fence, a closed folder at home, a merge, and a signed form with one GO for each step.

**Rules:** what the products are for, and how they are read, was fixed before the run and isn't in this public repository. The director has it. The products are opened once, by a program that the director starts.

**What runs:** one job on one CPU node of m5425, at most 6 node-hours, expected about 3.4. Every unfolding uses candidate R, five iterations and estimator seed 42.

| products below `out/` | pseudo-experiment | what changes from one to the next | number |
|---|---|---|---|
| `control/boot_b819001.npz` | 819000 | all three streams resampled: boot139's first product once more | 1 |
| `819000/data/`, `819000/simulation/` | 819000 | only the data with their background, or only the simulation; resampling seeds 819001 to 819100, as in boot139 | 100 + 100 |
| `819200/data/`, `819200/simulation/` | 819200 | the same two, seeds 819201 to 819250 | 50 + 50 |
| `819000/rounding/` | 819000 | nothing resampled; every coordinate moved by at most half its last single-precision digit, seeds 819901 to 819920 | 20 |

These are 65 lines, five products in each except the control. Each line builds its pseudo-experiment again.

## What differs from boot139-20261226
**`CHANGES.md` has every differing line of the scripts, with its reason.** `mk_parts139.py` makes the scripts from boot139's by that same list, so nothing else can differ. boot139 ran as job 64017870.

- **The unfolding programs are the producer commit's,** `1a08792570e688c0ff428a5d0c57848559b49531` (tag `producer-abdc88c5-ki113`), as in boot139. The rounding lines use its `s5p_numerics.py` as it is.
- **Four programs are added to the clone:** `entry_parts.py` (opens inputs without moving their access times, then passes the arguments on), `boot_parts.py` (exchanges the resampling function and writes the varied streams into each record),
  `part_replica.py` (`nd-unfolding/one_program/`) and `noatime139.py` (`nd-unfolding/joint139/`). Login step and job stop unless `git status` shows exactly these four as new and nothing as changed.
- **A control:** the job compares resampling 819001 with boot139's stored product. With all three streams varied, the result must be the same bytes; with a part of them, another result. If the control fails, nothing is packed or sent.
- **One archive:** when everything has passed, the job packs `products.sha256` and the 321 products into `products.tar`, and the fetch sends that file. The single files stay. Deleting them is a step of its own, with its own form.

**What the job prints:** names, sizes, sums and verdicts of the form check. No cross section. Of version 2's central only the shape is used.

## Inputs at NERSC
| file below /pscratch/sd/j/josephrb/ | sha256 |
|---|---|
| `eav139-b1-run2/out/of_inputs_5d_v2.npz` | 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f |
| `eav139-u1a/lane4/out/bkg/bkg_dump.npz` | d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a |
| `ensemble-refree-leg-20261211/main/r1/product/data_b-_j-.npz` | 91a5ae1c6ac21fc493d3b05c6e819797874d82c70584dcbf97763c737c832365 |
| `boot139-20261227T140419Z/out/boot/boot_b819001.npz` | b7169bf114894428525204f07261a94d530be0331eb73acd8b42187710c7fc4b |

The first three are boot139's; the fourth is its first product, with the sum from its committed receipt.

## Files, room and time
- **Files:** about 1,150 files and folders in the job's folder, about 530 of them in the clone. More than 700 in the clone stops the login step.
- **Room:** about 0.9 GiB: 0.75 for the clone and twice about 60 MB for the products.
- **Time:** in job 64017870 a line of five took 1,418 to 1,470 s with eight side by side. 64 such lines are eight rounds, about 3.3 hours, and the control adds a few minutes. The rounding lines run in double precision; their time hasn't been measured on this kind of node.
- **The time limit of 6 hours is about 1.8 times what is expected.** It is the director's cap in node-hours. If the job is cut short, nothing is fetched and this package can't start it again.

## Are the seeds unused?
`mk_parts139.py` stops if a new seed lies outside this estimator's range (800000-819999), or in a range that a task list under `state/s5c`, `s5e`, `s5n` or `s5p`, small139, shapes139 or boot139 gives to a pseudo-experiment, a resampling or a rounding shift. The pseudo-experiment 819000 and
its resampling seeds are boot139's on purpose. The director named the free range for the rounding seeds; `cov2d` checks all new ones before the form.

## Steps, each one connect on its own GO, `--check-only` first
1. `bash connect_parts139.sh <sha> <token> submit`
2. `bash connect_parts139.sh <sha> <token> fetch <folder name>`, after the job has ended. Then `python3 -B unpack139.py fetch-<UTC> <OUT>/s.err`.

The fetch brings the log into the committed folder and the archive into `/home/agent/ibu-chi-data/parts139-closed/fetch-<UTC>/`, a folder that must exist, ours and with mode 700. It sends no product unless the job has ended, its own check passed all 321 and the control,
and each product and the archive is still at its sum; the exit code is 4 then.

- **If the connection breaks during the submit,** a job may still exist: look for one named `parts139` before anything else, on its own GO.
- **A product that is missing** can't be made with this package as it stands: the login step stops once a job of this name has started, and the fetch sends nothing below 321. It needs a new form.
- **A stopped line can leave a temporary file.** The job's check names it as EXTRA; it is never sent.
- **If a step crashes after it has written all its products,** the job ends with code 1 although all 321 pass; the archive is still made and sent.

## Tests
`python3 -B tests/test_parts139.py` (23 tests, about half a minute in one process): login step, job, fetch and unpacking run for real, on stub Slurm commands and a real sparse clone, with the real entry program and drivers. From made-up events they build both
pseudo-experiments, their resamplings and the rounding shifts with the real code; only the events and the fit are replaced. The control's stored product comes from the producer commit's plain `s5e_candidate.py`, without this package's programs. The producer commit's own import guard starts
`entry_parts.py` for both kinds of line. `tests/faults_parts139.py` puts 34 faults in; the tests notice all of them.
**Not tested:** the fit, the clone from GitHub, conda, LightGBM, ROOT and `srun`. boot139 ran with the same ones.
