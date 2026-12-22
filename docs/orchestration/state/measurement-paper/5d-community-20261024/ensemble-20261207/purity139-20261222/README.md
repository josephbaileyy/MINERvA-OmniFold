# The 14 purity-subtracted fits at 139.57 MeV

**State:** written and tested, not run (note-exec, 2026-12-22; the director accepted these 14 as group A of the reruns). An independent Claude reader found
no blocking or major fault and six minor ones, all fixed; PR #2686 has the report and the answers. It waits for the director's read of the fixes, cov2d's fence, version 2's windows, a line in the day's NERSC plan, and a GO for each step.

**What runs:** one job on one CPU node of m5425, at most 1 node-hour.

| Lines of `tasks-139.tsv` | What | Products |
|---|---|---|
| 1-9 | nominal pseudo-experiments with background, half split, seeds 73001-73009 | `out/bkg/` (9) |
| 10-13 | the same without background, seeds 73001-73004 | `out/nobkg/` (4) |
| 14 | the real data | `out/data/data.npz` (1) |
| after the check | the background share at high W, from simulation only | `out/background_share.json` |

**What uses them:** Fig. 2(a) and four statements of Sec. 3.2 of the note: how low the purity result is at high W, how large the background is there, that
the bias goes away without background, and how much purity changes the tested integrals on data.

**Who may open the products:** nobody yet.
- **The 13 pseudo-experiments and the background share:** by tier3-design's rules, which were fixed before any result:
  `docs/orchestration/state/v2-20261130/purity139-20261222/RULES.md`, sha256 `2af27cfb8d6ca23d15fdcd6d1482f97822eaf704543951a1382881bb6ff9d61e`. A test stops
  if that file changes. These fits need no bound declaration.
- **The data fit:** only its form may be checked. Nobody forms a sum or a ratio from it before "V2-PROJ FIRST NUMBER GO" and the director's OK.
  `integrals-153.txt` fixes the quantities and the formula of that comparison. The driver itself writes the total cross section into the
  product's record and its own output file on scratch. The job's log and the fetch show neither.

The job checks each product's form: names, records, shapes, that the values are finite, none is negative and not all are zero, and that each fit without background
has as many signal events as its partner. It prints no cross section and combines nothing.

## The lines, against the 135 MeV lists
`tasks-diff.txt` shows every changed argument, old and new; the two old input paths are protected, so it gives their digests instead. The old lines
are in `state/s5c`: `d1-tasks.tsv` lines 0-7, `p3-tasks.tsv` line 0, `d2-tasks.tsv` lines 0-3 and `p1-tasks.tsv` line 13, counted from 0. Besides the
inputs and the output, two things change, both by tier3-design's rules:
1. **New seeds,** 73001-73009, each also its own split key. The old seeds produced the finding, so new ones test it again.
2. **The four fits without background use the half split too.** At 135 MeV they had no split. With the same seed and split key, the signal events drawn
   are the same as in the fit with background; a test checks that the event count agrees.

**Are the seeds unused?** `mk_purity139.py` stops if one lies outside this estimator's development range (1-99999, `state/s5c/contract.json`) or is a
pseudo-experiment seed or split key in a task list under `state/s5c`, `s5e`, `s5n` or `s5p`. **One other use on main:**
`docs/orchestration/state/measurement-paper/5d-community-20261024/fd/gencmp/receipts/d_SEEDS.txt` lists 73001-73128 as second fallback seeds for a NuWro event generation. That is another program and another random
stream, and those runs are not combined with these.

**cov2d's check** (2026-12-22): it found no clash in its own studies' files on main. It didn't open protected files or check other lanes' studies.

## The background share at high W
`background_share.py` computes the number behind Sec. 3.2's "about 13% of the signal", by the formula in RULES.md section 2: the summed `bkg_w` of the background
events over the summed `w_reco` of the signal events, for reconstructed W in [3, 100) GeV and the other four reconstructed variables inside the grid. At
135 MeV, `OUTCOME-20260925-s5c-purity-background-bias-at-high-W.md` section 2 gives 13%; no script for it was found. If the result is
outside 12% to 14%, tier3-design checks the definition with the director before the note prints it (the director, 2026-12-22).
- **Simulation only:** it loads nine arrays of the event file (the grid's edges, `MCreco`, `pass_reco`, `w_reco`) and two of the background file. It never loads
  the data columns; a test makes every other column unreadable.
- **It can't change the fits' verdicts:** it runs after their check, for 10 minutes at most, and its failure leaves the job's exit status as it was. The log says `BACKGROUND-SHARE pass`
  or `fail`. The fetch prints the file's digest, or the error output if there is no file.

## What is shared with small139
`../small139-20261222/README.md` explains the producer commit, the environment check, the code copy and what the tests can't cover; the same holds here. The
scripts are small139's with the name changed and the edits listed in `EDITS` of `mk_purity139.py`, so a change of small139's scripts makes `--check` fail here.
- **Producer:** `1a08792570e688c0ff428a5d0c57848559b49531`. None of the 14 fits draws a bootstrap replica, so its KI-113 fix doesn't affect them.
- **Inputs:** the event file and the background file that version 2's central read, hashed in full before the job is submitted. The driver takes no digest for the
  background file, so it hashes that file into each record and `check_purity139.py` compares it. The driver itself stops if the background file was made
  against another event file. The data fit reads only the event file, which holds its purity weights.
- **The code copy:** the same 516 files and folders. With the products, the logs and the job's own files, about 610 on scratch.

## Time
A data fit took 631 s at 135 MeV (`state/s5c/p1/p1_summary.json`, `f2_s42`), on 32 CPUs. The 14 fits of `d1-tasks.tsv` took 901 s in all (job 58860907,
`docs/orchestration/state/v2-20261130/eavail139/open-item/OI-210-EAVAIL139-LABEL135-REBUILDS.md`). Expected here: two rounds on eight lanes, about 25 minutes or 0.4 node-hours. The background share adds the
time to hash and read the two files (not measured); it is stopped after 10 minutes. The limit is one hour.

## Steps, each one connect on its own GO, `--check-only` first
1. `bash connect_purity139.sh <sha> <token> submit`: a new scratch folder, the clone, the checks, one held job, read back and released.
2. `bash connect_purity139.sh <sha> <token> fetch <folder name>`: sacct, the job's log, each step's return code, digests and sizes.

**If the connection breaks during the submit** (ssh returns 255, or no `SUBMITTED` line comes back), the job may still have been submitted and
released. The login step can go on for up to 16 minutes after its start (`timeout -k 60 900`), so wait until then; then look for
a job named `purity139` before anything else, on its own GO. The submit refuses while such a job is queued or running, and
after one has started, because its folder then holds `status/`. **A failed fit** is run again with its own seed, never replaced or dropped; that needs a
new list and the director's OK.

Copying the products home is a separate step and is not in this package.

**Generated files:** `python3 -B mk_purity139.py [--check]`. **Tests:** `python3 -B tests/test_purity139.py`, about 10 s. The login script and the job run for
real on stub Slurm commands, with a real sparse checkout and the real drivers, sampling included. **Replaced in the tests:** the inputs, the fit, the import guard
around the drivers, conda, the version check of NumPy, LightGBM and ROOT, `srun`, and the clone from GitHub. Nothing tests the memory a fit needs.
