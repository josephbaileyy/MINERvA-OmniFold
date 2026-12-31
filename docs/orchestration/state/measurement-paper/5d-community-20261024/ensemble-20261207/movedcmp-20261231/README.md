# The counting pass's comparison again: launch package

**State (31 December 2026):** written and tested at home, not reviewed, **not run**. Every step at NERSC has its own signed line.

**Why:** the first run of the counting pass (`movedpass-20261226`, run period 1L, job 64282472) read the event files and stopped in its comparison. None of the ten shifted muon versions was found in version 2's saved files. The likely cause is
the comparison itself: it rounded the new rows to 32 bits, and those ten saved files hold 64 bits. The corrected comparison (`nd-unfolding/moved_pass/check_moved.py` at the frozen commit) compares them unrounded, without tolerance.

**What runs:** only that comparison, on the file `1L.root` that the first run left on scratch. No event file is read, nothing is compiled, and the protected flux file isn't touched.

## The job
- 34 CPUs and 60 GB of one shared CPU node on m5425, at most 30 minutes, so at most 0.07 node-hours. The first comparison took 105 s.
- **Memory:** the first job had 29 GB, and Slurm recorded a peak of 30,380,904 KiB, which is almost that limit. So it is probably cached file data and not a need. ibu-chi measured the largest step with made-up files of the real size: 7.4 GB. 60 GB is far more than enough, and Slurm's peak may lie near the limit again.
- **Read on scratch:** 188 files (`files.tsv`). Version 2's 187 saved files only with O_NOATIME and at their pinned sums; `1L.root` in the ordinary way, at the sum that the first run wrote down.
- **Written:** one new folder `/pscratch/sd/j/josephrb/movedcmp-<UTC>`. Nothing is deleted.

## Steps, each one connect on its own GO, inside cov2d's window
1. **submit:** queue, balance, room; every input file there with the recorded size, none opened; one held job, read back, then released.
2. **fetch,** after the job has ended: text only. Logs, time and memory, the comparison's report.

**Good end:** `comparison: rc 0`, `MOVEDCMP rc=0`, and the fetch ends with `rc=0`, which it does only if Slurm says COMPLETED 0:0.
**If the shifted rows still differ,** that is the result. It goes to the director, and the comparison isn't changed a second time to make it pass (director, 31 December). The report's entry `apart` then says whether the coordinates or the weights
differ, and between which limits saved over new weight lies. The other run periods wait until this comparison is good.

## Checks
`mk_movedcmp.py` makes the login step and the launcher from the first package's generator. `tests/test_movedcmp.py` runs the first package's tests with this package's edits: login step, job, fetch and launcher on made-up files with stub Slurm commands
and a real clone. `tests/mutants.py` plants 24 faults; on 31 December each one was found. Not tested before the real run: Slurm itself.
