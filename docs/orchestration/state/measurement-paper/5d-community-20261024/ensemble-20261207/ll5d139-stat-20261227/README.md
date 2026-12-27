# 1,950 more statistical replicas per tune, for the joint test of the 205 muon bins at 139.57 MeV

**State:** the package is written and tested on made-up files. Nothing has run. This folder authorizes nothing: each step needs the director's signature and its own window of cov2d.

**Why:** the coverage test at 139.57 MeV has 50 statistical replicas per tune. That is enough for sixteen cells, not for the 205 muon bins, where a covariance from 50 replicas can't be inverted.
The test at 135 MeV had 2,000 per tune. Joseph decided on 26 December 2026 that it is repeated at 139.57 MeV. The declaration, bound by the director on 27 December before any reading of the
muon bins' joint coverage, is `joint205-proposal-20261226/DECLARATION-JOINT205-139-DRAFT.md` in the lanes' shared folder, sha256 `0bb1f357185b1023174090a7a974bfca2f218a4f1ce985a5434a2c87e0738f50`.
The program that reads the result comes in a pull request of its own.

**What runs:** replicas 51 to 2,000 at each of the two tunes, with the main run's own command, inputs, settings and code, and replicas 1 to 4 again as controls. That is 3,908 unfoldings.

**The controls** must equal the main run's replicas bit for bit, product and side file, but for the job's own fields. If one differs, old and new replicas aren't mixed, and nothing of this run is used. The
main run used GPU nodes and this one uses CPU nodes. Whether both give the same bits is shown first by the controls of the repeated blocks (`../ll5d139-own-20261227`), then by this trial's eight.

## How a new replica runs

LL5D's writer takes many replicas in one call, reads its inputs once and unfolds them in order. A call here has ten, or four in the trial. It leaves two files per replica and eight per call.

The writer knows 50 replicas. Its own amendment A2 (`ens_ll5d_b.py`) opens 51 to 2,000 for one call, and only if the call's arguments are those of the same tune's replica 1, but for the numbers and the
output folder. `nd-unfolding/ensemble/ll5d139/stat139.py` passes that reference, and takes it only at the sum that the main run's roster has for replica 1. So a new replica can't run with other arguments
than the 50 old ones. The rule that gives each number its seeds is the writer's and unchanged.

`stat139.py list` makes the list of all calls from the main run's job table alone. The login makes it on scratch and compares it with the sha256 in the script.

## Steps

| Step | What | Nodes, time limit | Node-hours at most | Starts only after |
|---|---|---|---|---|
| `trial` | hashes the inputs once, then 8 calls of 4 replicas: 2 with the controls, 6 with new ones | 1 CPU, 1:45 | 1.75 | review, cov2d's fence and the signature |
| `all` | the other 388 calls, eight side by side | 49 CPU, 3:30 | 171.5 | a good trial whose slowest call took 1,150 s per replica at most |
| `parts` | parts of `all` that ended before they made their folder, for example because a protected job was in the queue | 1 CPU each, 3:30 | 3.5 each | `all` was submitted |
| `again` | up to 8 calls that passed every check and then crashed as Python ended (KNOWN_ISSUES 132) | 1 CPU, 3:30 | 3.5 | all 49 parts have a record. Once |

**The limit is 200 node-hours on m5425,** with the repeated blocks' 14.75 (the director, 26 December). `trial` and `all` make 188 with them. The login adds up what the jobs `ll5d139_own_*` and
`ll5d139_stat_*` used, from `sacct`, and refuses a step that could pass 200. I expect about 150 in all (estimate, from 1,071 s per unfolding in the main run).

If a call takes longer than 1,150 s per replica in the trial, `all` is refused and the director is asked: ten would take 11,500 s, and a part ends at 12,600 s.

**A part that passes its time limit leaves a folder without a record.** This package has no step for it. The log goes to the director first.

**Room on scratch, as the login asks for it and as cov2d reserves it:** `trial` 5 GiB and 3,500 files, `all` 10 GiB and 14,000 files, `parts` 256 MiB and 300 files each, `again` 1 GiB and 500 files.
The limits are 18.5 TiB and 9,200,000 files, with 30,000 kept spare. Each part counts its own files and fails above its cap. The trial shows the real numbers.

A call counts only if every check of `class_stat139.check_call` passes, on the node right after the call and again at home. All of a node's calls start together, so one that fails doesn't stop
another. No program here prints a cross section or a coverage.

## What the jobs read

- The main run's input files, by its own lists (`../ll5d139-launch-20261223/inputs`).
- In the main run's folder, `ll5d139-main-20261226T094923Z`: the 20 files in `main-reads139.txt`, for the controls. The jobs also look whether `first/launch-run.json` is there. These files are opened in the normal
  way, so their access times can move. Nothing compares those times, and nothing is written there.

## Commands

The sha256 of `connect_stat139.sh` and the commit M are in the signed form. The table's sha256 is the main run's.

    connect_stat139.sh <sha> <token> login trial <M> 0a4f41762a11d5e14485d5b866e47c87fc5d24e922c41f4d73fdcd70bc009f20
    connect_stat139.sh <sha> <token> fetch logs ll5d139-stat-<UTC>
    connect_stat139.sh <sha> <token> login all <M> 0a4f41762a11d5e14485d5b866e47c87fc5d24e922c41f4d73fdcd70bc009f20 ll5d139-stat-<UTC>
    connect_stat139.sh <sha> <token> fetch logs ll5d139-stat-<UTC>
    connect_stat139.sh <sha> <token> fetch products ll5d139-stat-<UTC>

`parts` takes numbers after the folder, as in `3,41`; `again` takes names of calls, as in `stat-g18-63-72`.

Submits and logs land in `/Users/josephbailey/lr-data/ll5d139-stat`, which stays open. The tar of the products lands in `/home/agent/lr-data/ll5d139-stat-products`. That folder must be there with mode 700 and stand
on both closed lists before the first `fetch products`. The launcher checks the first and can't check the second.

At home, `unpack_stat139.py` unpacks the tar, 10 GB at most, and `class_stat139.py` writes the class verdict of the 3,900 new replicas and a flat folder with them. The 50 old ones per tune stay the main run's.

## Files

| File | What |
|---|---|
| `login_stat139.sh`, `job_stat139.sh`, `fetch_stat139.sh` | the scripts of `../ll5d139-own-20261227` with this package's steps |
| `connect_stat139.sh`, `mk_launch_stat139.py` | the launcher, made from the main run's `connect139.sh`; the header, the two scripts and the output folders differ |
| `main-reads139.txt`, `mk_main_reads139.py` | the files of the main run's folder that the jobs open, and the program that makes the list |
| `sparse_stat139.txt` | what the checkout on scratch holds besides the main run's lists |
| `unpack_stat139.py` | unpacks the products at home |
| `../../../../../../../nd-unfolding/ensemble/ll5d139/{stat139,drive_stat139,class_stat139}.py` | the list and the runner, the node's driver, the check |

Tests, all on made-up files: `python3 -B` with `nd-unfolding/tests/test_stat139.py` (all 3,908 replicas, one fault at a time) and `tests/test_scripts_stat139.py` (the scripts, with stand-ins for Slurm and for the
unfolding; it also runs the first file). Together about three minutes.
