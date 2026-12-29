# inputs2d-20261226: the 2D run's input files

One CPU job makes the 24 event files, and the weights of eight detector variations, that the new 2D unfolding needs and that don't exist yet. The director approved the list, the price and
the limit of 2 node-hours on 26 December 2026. **Done on 27 December 2026: the files are made, and the director has released them for the 2D run. This package isn't run again.**

## Result

- Job 64007637 on m5425: all 34 tasks done, exit code 0, 15 minutes, 0.25 node-hours. The logins' output is in `receipts/`.
- `table.txt` is the first look, made by `read_records.py`. The 21 files of the whole exposure each got 2,801 events on top, as many as the central file has, and the three run periods got 2,801 together. No
  background event came on top.
- `products.tsv` lists the 72 files for the 2D run with size and sha256: 24 event files, their 24 background files, 16 detector weights, and 8 records of the check of the 175 variations' weights.
  The sums are those that the tasks recorded. The central file was made again only as a test and isn't kept.
- They lie in `/pscratch/sd/j/josephrb/inputs2d-20261227T112133Z/out`, 21.0 GiB. NERSC may delete them from 21 February 2027.

## Why

2,801 of 32.8 million simulated events have no true value for q3 or W. In 2D they count, but the files of the shifted versions leave them out. The programs in `nd-unfolding/one_program/` make those
files again from the event-loop files, with pT and p∥ only. A new file counts only if every event that the old file has comes out the same.

## What the job does

`job.sh` starts `run_inputs.py` once, on one whole node. That starts `two_variable_inputs.py` 34 times:

| tasks | number | makes |
|---|---|---|
| shifted muon versions | 10 | an event file and a background file each |
| detector-response versions | 11 | the same |
| run periods | 3 | the same |
| detector variations | 1 | new weight files for all eight, from the 171 GB event-loop file |
| check of the other 167 weight variations | 7 | a small record each |
| check of the eight new ones | 1 | a small record |
| the central file, as a test | 1 | a record only. The new file must be the same as today's; it lies in the node's memory |

1. **LOOK:** all 25 event-loop files are there. 15 have a recorded size and must have it. For the ten shifted ones no record of the size exists, so it is printed.
2. **TRIAL:** one task of each kind, at most 30 minutes, with the detector task beside it.
3. **PLAN:** from the trial's memory and time, how many tasks fit side by side, and whether all end in time. If not, the job stops here.
4. **REST.** After 110 minutes the job stops itself. What is finished stays.

A task that fails, or whose record names another input sum, stops everything. There is no automatic second try.

**One submission instead of two.** The director approved 0.5 node-hours for a trial and 1.5 for the job. Both are in this one job, with the same total and the trial's own 30-minute stop. That saves a
login, a queue wait and a second look at the files.

## Limits

- **Node-hours:** at most 2.0 on m5425 (`TL=02:00:00`, one node). Expected: about 1.
- **Files:** about 110 new ones and a clone of fewer than 1,200. The login step wants room for 1,500 files.
- **Space:** it wants 60 GiB free. The event files together can't be larger than today's, 57 GiB; with two variables instead of five, about 25 are expected.
- **It deletes nothing** but its own folder in the node's memory, and writes only into its new folder `/pscratch/sd/j/josephrb/inputs2d-<UTC>`.

## What it reads, and how

- 415 files on scratch (`files.tsv`) and ten event-loop files in the project space. cov2d checked all of the paths on 26 December: none is protected.
- **Protected files lie beside the 171 GB file and directly in the scratch folder.** So the job and the login step name every path in full; no wildcard, `find` or `ls` there. Whether such a job has
  already run comes from Slurm's record of the last 14 days, not from a look at folder names.
- **The login step doesn't look at the project space.**
- **Access times:** the running coverage test fails if the access time of one of its inputs moves, and 352 of these files are among them. `one_task.py` therefore opens every file that Python reads with
  `O_NOATIME`, without a fallback. ROOT opens the 25 event-loop files itself. Their access times can move; nobody watches them (cov2d).

## Files

- `run_inputs.py`, `one_task.py`, `job.sh`, `cone.txt`: written by hand.
- `mk_inputs2d.py` makes the others: `files.tsv`, `universes.txt`, `detector.txt`, `submit_tail.sh`, `submit_remote.sh`, `connect_inputs2d.sh`. `--check` compares them. The login scripts come from
  feat139's package, the launcher from the REF-G1 replay's.
- `fetch_remote.sh` brings text only: Slurm's record, logs, and the small records with counts, sums and mean ratios of simulated weights. No cross section. The event files stay at NERSC.
- `read_records.py`: the first look at the fetched output, at home. For each of the 24 files it prints how many events came on top of today's file, beside the central file's 2,801 and the median of
  the 21 files of the whole exposure, and the background events on top. The director sees this table before the 2D run uses the files.
- **The code** is the frozen commit 7c060733c3e07ee1f801f61995858e85e8222f13 of this package's own branch, so it's on main once the package is. It holds only the program, its list of files, and their tests, byte for byte
  those of 4f4a28f0 on `lane/one-program-20261226`. The job doesn't need that branch's change to
  `s5c_unfold.py`. One test did; since the commit after it, that test leaves out this part where the change is missing.

## Tests

- `tests/test_inputs2d.py`: 17 tests. Login step, job and fetch run for real on this machine, with stand-ins for Slurm and for the 34 tasks. One test starts the real program in the real clone.
- `tests/test_read_records.py`: 2 tests on a made-up fetch output.
- `tests/mutants.py`: 44 planted faults, each must be found by the test named for it (`tests/mutants.txt`).
- **What they can't show:** memory and time of the real files. The trial measures both. Before the first signature the job also runs once in review's closed box.
- **Reader:** `review`.
