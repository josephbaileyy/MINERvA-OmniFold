# The 14 purity-subtracted fits at 139.57 MeV

**State:** written and tested, not run (note-exec, 2026-12-22; the director accepted these 14 as group A of the reruns). It waits for the
director's read, cov2d's fence and its check of the seeds, version 2's windows, a line in the day's NERSC plan, and a GO for each step.

**What runs:** one job on one CPU node of m5425, at most 1 node-hour.

| Lines of `tasks-139.tsv` | What | Products |
|---|---|---|
| 1-9 | nominal pseudo-experiments with background, half split, seeds 73001-73009 | `out/bkg/` (9) |
| 10-13 | the same without background, seeds 73001-73004 | `out/nobkg/` (4) |
| 14 | the real data | `out/data/data.npz` (1) |

**What uses them:** Fig. 2(a) and three statements of Sec. 3.2 of the note: how low the purity result is at high W, that the bias goes away without
background, and how much purity changes the tested integrals on data.

**Who may open the products:** nobody yet.
- **The 13 pseudo-experiments:** after tier3-design's rules for the text are on main (`PURITY-RULES.md`, sha256
  cf4d089367f88fb9259ad0fbb5052cf3b1d6294c6545da4b0049614d1a472424 as sent on 2026-12-22). They need no bound declaration.
- **The data fit:** only its form may be checked. Nobody forms a sum or a ratio from it before "V2-PROJ FIRST NUMBER GO" and the director's OK.
  `integrals-153.txt` fixes the quantities and the formula of that comparison. The driver itself writes the total cross section into the
  product's record and its own output file on scratch. The job's log and the fetch show neither.

The job checks each product's form: names, records, shapes, and that the values are finite. It prints no cross section and combines nothing.

## The lines, against the 135 MeV lists
`tasks-diff.txt` shows every changed argument, old and new; the two old input paths are protected, so it gives their digests instead. The old lines
are in `state/s5c`: `d1-tasks.tsv` lines 0-7, `p3-tasks.tsv` line 0, `d2-tasks.tsv` lines 0-3 and `p1-tasks.tsv` line 13, counted from 0. Besides the
inputs and the output, two things change, both by tier3-design's rules:
1. **New seeds,** 73001-73009, each also its own split key. The old seeds produced the finding, so new ones test it again.
2. **The four fits without background use the half split too.** At 135 MeV they had no split. With the same seed and split key, the signal events drawn
   are the same as in the fit with background; a test checks that the event count agrees.

**Are the seeds unused?** `mk_purity139.py` stops if one lies outside this estimator's development range (1-99999, `state/s5c/contract.json`) or is a
pseudo-experiment seed or split key in a task list under `state/s5c`, `s5e`, `s5n` or `s5p`. **One other use on main:**
`fd/gencmp/receipts/d_SEEDS.txt` lists 73001-73128 as second fallback seeds for a NuWro event generation. That is another program and another random
stream, and those runs are not combined with these.

## What is shared with small139
`../small139-20261222/README.md` explains the producer commit, the environment check, the code copy and what the tests can't cover; the same holds here. The
scripts are small139's with the name changed and the edits listed in `EDITS` of `mk_purity139.py`, so a change of small139's scripts makes `--check` fail here.
- **Producer:** `1a08792570e688c0ff428a5d0c57848559b49531`. None of the 14 fits draws a bootstrap replica, so its KI-113 fix doesn't affect them.
- **Inputs:** the event file and the background file that version 2's central read, hashed in full before the job is submitted. The driver takes no digest for the
  background file, so it hashes that file into each record and `check_purity139.py` compares it. The driver itself stops if the background file was made
  against another event file. The data fit reads only the event file, which holds its purity weights.
- **The code copy:** the same 516 files. With the products and logs, under 600 files on scratch.

## Time
A data fit took 631 s at 135 MeV (`state/s5c/p1/p1_summary.json`, `f2_s42`), on 32 CPUs. The 14 fits of `d1-tasks.tsv` took 901 s in all (job 58860907,
`open-item/OI-210-EAVAIL139-LABEL135-REBUILDS.md`). Expected here: two rounds on eight lanes, about 25 minutes or 0.4 node-hours. The limit is one hour.

## Not in this package
**The background share at high W** ("about 13% of the signal"), which the rules want recomputed. The products' records hold only the totals. It needs the
event file and the background file, both on scratch.

## Steps, each one connect on its own GO, `--check-only` first
1. `bash connect_purity139.sh <sha> <token> submit`: a new scratch folder, the clone, the checks, one held job, read back and released.
2. `bash connect_purity139.sh <sha> <token> fetch <folder name>`: sacct, the job's log, each step's return code, digests and sizes.

**If the connection breaks during the submit** (ssh returns 255, or no `SUBMITTED` line comes back), the job may still have been submitted and
released. Look for a job named `purity139` before anything else, on its own GO. The submit refuses while such a job is queued or running, and
after one has started, because its folder then holds `status/`. **A failed fit** is run again with its own seed, never replaced or dropped; that needs a
new list and the director's OK.

Copying the products home is a separate step and is not in this package.

**Generated files:** `python3 -B mk_purity139.py [--check]`. **Tests:** `python3 -B tests/test_purity139.py`, about 10 s. The login script and the job run for
real on stub Slurm commands, with a real sparse checkout and the real drivers, sampling included; only the inputs and the fit are replaced.
