# The pass over the event files for the other eleven run periods: launch package

**State (1 January 2027):** written and tested at home, not reviewed, **not run**. Approved in kind by the director on 1 January, inside the 12 node-hours of plan line 62. Every step at NERSC has its own signed line.

**Why a package of its own:** the first one (`movedpass-20261226`) has run for 1L, and its login step refuses a second job. Its comparison was corrected afterwards (#3178), and the corrected one passed on 1L (job 64291980). This package takes the first one's
generator, and changes the code commit, the size of the job and the list of run periods. What the pass is for, what the comparison can show and what not: `../movedpass-20261226/README.md`.
**No unfolding of real data uses these files before the test of the counting rule has passed and the final estimator is fixed** (the director, 26 December).

**What runs:** commit `2b54440c83decf44d3d4530afe8725c6cf58b378`, with `check_moved.py` at sum `bfd2c35453d59cac72c2c5e5156feb035b12b5a2af7164b0d4c6cc10bb85bb43`.
1. `run_moved.py` once for each of the eleven periods, side by side, each in its own folder `work/<period>`: private copy of the flux file, build, pass, comparison of this period. **A period that fails stops only itself.** The others run to their end.
2. Only if all eleven passed: `check_moved.py` once more on all twelve periods, with 1L's file from the first run. Only this shows that the saved files have no row left over. If a period failed, this comparison isn't made, and the director decides what follows.

## The job: 56 CPUs and 104 GB of one shared CPU node on m5425, at most 4:00 h, so at most 0.9 node-hours
- **Time:** 1L took 306 s for 1,056,661 entries, and its comparison 62 to 105 s. By the number of entries the largest period, 1M, needs about 80 minutes, and the whole job about 1.5 hours or 0.4 node-hours. Not known: how much eleven passes side by side slow each other down. The limit leaves a factor of about 2.5.
- **Memory:** 1L's pass took 1.2 GB. The comparison's largest step took 7.4 GB with made-up files of the real size. Eleven of them at once would need about 95 GB. The shared queue allows 1,905 MB for each CPU, so the memory sets the number of CPUs.
- **One job for all periods:** they fit into one, so a second job after the outage is needed only if no gap of 4 hours without another reader of the event files is found before it.

| run period | event files | size in TB | entries | expected minutes |
|---|---|---|---|---|
| 1A | 41 | 0.71 | 7,601,356 | 37 |
| 1B | 11 | 0.24 | 2,050,050 | 10 |
| 1C | 21 | 0.45 | 3,914,293 | 19 |
| 1D | 61 | 1.32 | 11,360,928 | 55 |
| 1E | 51 | 1.10 | 9,498,175 | 46 |
| 1F | 71 | 1.52 | 12,905,280 | 62 |
| 1G | 61 | 1.27 | 10,935,664 | 53 |
| 1M | 98 | 1.93 | 16,317,862 | 79 |
| 1N | 31 | 1.10 | 9,333,464 | 45 |
| 1O | 16 | 0.33 | 2,767,183 | 13 |
| 1P | 21 | 0.44 | 3,649,448 | 18 |
| together | 483 | 10.41 | 90,333,703 | |

Sizes: October's record of the files (`docs/orchestration/state/2d-closeout/preservation-20261014/outputs/mc_stat_post_read.tsv`). Entries: November's pass. The program reads only the columns it needs.

## Files
- **Read on scratch:** 671 files (`files.tsv`). The 483 event files in the ordinary way; version 2's 187 saved files only with O_NOATIME and at their pinned sums; `1L.root` of the first run in the ordinary way, at the sum that run wrote down.
- **The protected flux file** is copied by each of the eleven passes with O_NOATIME, without a fallback. Each writes down the original's times before and after, and fails if they differ.
- **Written:** one new folder `/pscratch/sd/j/josephrb/movedrest-<UTC>`. The login step asks for 5 GiB and 3,000 files of room; the job prints its real size. Nothing is deleted.
- **Never beside another reader of the event files** (C6a, planes, run D). The login step doesn't check this; the fence must.

## Steps, each one connect on its own GO, inside cov2d's window
1. **submit:** queue, balance, room; every input file there with the recorded size, none opened; one held job, read back, then released.
2. **fetch,** after the job has ended: text only. Logs, time and memory, the comparisons' counts, sums. The ROOT files stay on scratch.

**Good end:** eleven lines `period <name>: rc 0`, `comparison of all 12 periods: rc 0`, `MOVEDREST rc=0`, and the fetch ends with `rc=0`, which it does only if Slurm says COMPLETED 0:0.
Anything else: nothing is started again, and the comparison isn't changed; the output goes to cov2d and the director first. The fetch then still prints everything that is there. Once a job has started, the login step refuses a second one.

## Checks
`mk_movedrest.py` makes the login step and the launcher from the first package's generator. `tests/test_movedrest.py` runs the first package's tests with this package's edits, and three of its own: a failing period, a failing comparison of all twelve, 1L's file.
`tests/mutants.py` plants 38 faults; on 1 January each one was found. Not tested before the real run: Slurm itself, and eleven real passes side by side.
