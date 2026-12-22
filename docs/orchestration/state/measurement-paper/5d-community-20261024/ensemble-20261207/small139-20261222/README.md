# Two reruns at 139.57 MeV: rounding repeats and closure runs

**State:** written and tested, not run (note-exec, 2026-12-22, the director's order DIR-RULING RERUN139-A-1222). An
independent Claude reader found no blocking or major fault and nine minor ones; PR #2642 has the report and the answers. The director read the
three scripts before the fixes for those nine. It waits for the director's read of the fixes, cov2d's fence, room for files on scratch, and a GO
for each step. All NERSC connections are on hold until Joseph decides how they go on (2026-12-22). The job doesn't wait for the closure runs'
declaration; only opening their products does.

**What runs:** one job on one CPU node of m5425, at most 2.5 node-hours (the cap for both is 3).

| Lines of `tasks-139.tsv` | What | Products |
|---|---|---|
| 1-3 | the 20 rounding repeats of the real-data unfolding, jitter seeds 1-20 | `out/num/` (20) |
| 4 | a control: the same unfolding with no jitter, which should reproduce v2's central | `out/control/` (1) |
| 5-12 | nominal closure, 40 pseudo-experiments | `out/closure/nominal/` (40) |
| 13-16 | hidden q3 closure at amplitude 0.3, 20 pseudo-experiments | `out/closure/q3/` (20) |

**Who may open the products:** nobody yet.
- Rounding repeats: they are not summed over an axis or projected, and stay unread until the director says what they are for.
- Closure runs: `docs/orchestration/state/v2-20261130/closure139-20261222/DECLARATION.md` (tier3-design, PR #2647) says who may open which products and
  when. It binds `tasks-139.tsv` by its sha256, so a changed list goes back to the director.

The job checks each product's form: names, records, shapes, and that the values are finite. It prints no cross section. **It prints one comparison
of contents:** in how many cells the control differs from v2's central, and the largest relative difference. If they aren't equal, the director
is told before anyone uses the rounding repeats; the job doesn't count as failed for it. The fetch opens no product.

## The lines, against the 135 MeV lists
`tasks-diff.txt` shows every changed argument, old and new; the two old input paths are protected, so it gives their digests instead. Lines 1-3 come from `state/s5p/s2-num-tasks.tsv` (lines 1-3 counted from 0),
lines 5-16 from `state/s5e/cand-assess-tasks.tsv` (0-7 and 12-15). They change the two input paths, the two digests and the output folder.
Two changes go beyond the director's first list. The director approved both (SMALL139-1222):
1. **New closure seeds** (tier3-design's request, 2026-12-22): nominal 816000-816039 instead of 800000-800039, hidden q3 817000-817019 instead
   of 802000-802019. Its reason: the old seeds would give nearly the same random draws as at 135 MeV.
   `SEEDS` in `mk_small139.py` is the only place that sets them.
2. **The control line:** the old control line cut to its unjittered data unfolding (`--pairs=-:-`). It costs about 11 minutes on one of eight lanes.

**Are the new seeds unused?** `mk_small139.py` stops if one lies outside s5e's range for this estimator (800000-819999) or in a range that a task
list under `state/s5c`, `s5e`, `s5n` or `s5p` gives to `--pseudo-seed(s)`. A search of all of main at ca88e6b9 on 2026-12-22 for numbers
816000-817999 found only file sizes, event indices, energies and process numbers. The highest seed in use there is 809030 (BV96). **Not
covered:** files on the search tool's protected list, which it only counts, and scratch folders that were never committed.

## Producer: `1a08792570e688c0ff428a5d0c57848559b49531`
It is the commit v2 used for its statistical replicas at 139.57 (tag `producer-abdc88c5-ki113`): `abdc88c5`, which made v2's central, plus the KI-113
fix. The fix changed three files, `s5c_pseudo.py`, `s5c_unfold.py` and `s5n_pseudo.py`.
- **Rounding repeats:** the fix concerns bootstrap replicas, and these lines draw none (every pair is `-:<jitter>`). So the code path is the central's.
  The control tests that directly.
- **Closure runs:** they also draw no replica. They run the same estimator files as v2's statistical replicas, so the closure tests the code that v2 uses.
- **What it lacks:** main's KI-117 fix for temporary file names. The products are therefore counted by their exact expected names, never by a
  listing; anything else under `out/` is reported as EXTRA.

## Environment
The job stops before the first step unless it finds Python 3.11.14, NumPy 1.26.4 and LightGBM 4.6.0. v2's central ran with those: they are in its
`run.json`, sha256 30f564ee..., printed in `../refree-leg-20261210/receipts/fetch-submit-20261211T182158Z/s.out`. That record gives no ROOT version, so
the job doesn't check one.

## Inputs
The two files v2's central read, with digests from `../inputs-139-20261211/inputs-139.json`, plus the central itself for the control. The login step hashes
all three in full before the job is submitted. Each driver hashes its two inputs again, and `check139.py` hashes the central again.

## The code copy
One sparse clone for both runs, used by no other package. Measured locally: 516 files and folders, 737 MB, nearly all of it git's own data. The login step
stops above 700. With 81 products and the job's own files, the total is under 750.

## Time
Both numbers come from the 135 MeV runs on the same kind of node, eight lanes of 32 CPUs.
- A jittered data unfolding took 648 s (median, `state/s5p/stage2/stage2_receipt.json`), so the longest line, seven of them, needs about 1.3 h.
- The first half of the closure assessment, 32 lines, took 2.26 h in all (`state/s5e/campaign-state.json`, job 58891652). This job has 12 of them.

Expected: about 1.7 h, for 34 minutes a closure line and the 16 lines placed in order on eight lanes, plus the start and the final check. If the job hits its limit, the finished products stay, but the final check does not run.

## Steps, each one connect on its own GO, `--check-only` first
1. `bash connect_small139.sh <sha> <token> submit`: a new scratch folder, the clone, the checks, one held job, read back and released.
2. `bash connect_small139.sh <sha> <token> fetch <folder name>`: sacct, the job's log, each step's return code, digests and sizes.

**If the connection breaks during the submit** (ssh returns 255, or no `SUBMITTED` line comes back), the job may still have been submitted and
released. Look for a job named `small139` before anything else, on its own GO. The submit refuses while such a job is queued or running, and
after one has started, because its folder then holds `status/`.

Copying the products home is a separate step and is not in this package.

**A known false alarm:** at 135 MeV one step wrote all its products and then crashed while Python shut down (`state/s5e/campaign-state.json`, exit 129). The
job would report that step as failed and its products as passing.

**Generated files:** `python3 -B mk_small139.py [--check]`. **Tests:** `python3 -B tests/test_small139.py`, about 20 s. The login script and the job run for
real on stub Slurm commands, with a real sparse checkout and the real drivers; only the inputs and the fit are replaced. **Not tested:** the fit itself, which
needs LightGBM and ROOT; the clone from GitHub; the import guard around the drivers, conda, the import of LightGBM and ROOT, and `srun`, which
are stubs in the tests; and whether eight steps of 56 GB fit the node's Slurm memory.
