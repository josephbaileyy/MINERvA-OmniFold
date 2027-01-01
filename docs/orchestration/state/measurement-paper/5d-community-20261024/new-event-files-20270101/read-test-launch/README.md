# The NERSC steps of the reading test

**State:** the second submit and the fetch ran on 1 January 2027 and ended well (`receipts/submit-20270101T113331Z`, `receipts/fetch-20270101T135220Z`). What the job does and what it found: `../read-test/README.md`. Another run needs a new signature.

## The first submit, 1 January 2027
It stopped itself with exit code 2 after 56 seconds (`receipts/submit-20270101T105554Z`): the held job 64311244 did not show 64 CPUs, and was cancelled before it ran. The job had asked for 120 GB, which is 1,920 MB for each CPU. The shared queue gives at most 1,905, so Slurm very probably raised the number of CPUs. Now it asks for 116 GB, and the login step prints what it reads back. The folders have new names, because `newread-p1`, `newread-p1-stage` and `newread-p1-code` exist on scratch and nothing is deleted without its own form.

## The submit
- **It stops if** a job named `newread` is queued or has started in the last 14 days, a `cov2d*` job is unended, one of its three folders exists, half of the m5425 balance is under 0.5 node-hours, or scratch has under 5 GiB or 2,000 files of room.
- **The three folders**, all new, below `/pscratch/sd/j/josephrb/`: `newread-p2` (empty, for the results), `newread-p2-stage` (Slurm's file and the job number), `newread-p2-code` (a sparse clone at the commit M that `submit_remote.sh` names, 76 files and folders with git's own, measured in the test; more than 150 is a stop).
- **One job:** shared queue, 64 CPUs, 116 GB, 2 hours. It is submitted held, read back, then released. Any failure from `sbatch` on cancels it.
- It can run beside jobs that read our old event files: it opens none of them.

## The fetch
It prints text only: Slurm's record, the job's log, the verdict, the times and the lists of columns. Of the event program's own logs it prints names and sizes. Exit codes: 0, all there and the job ended well; 3, something is missing or the job failed, and what exists is printed; 2, nothing printed because the job has not ended.

## Steps, each one connect on its own GO, `--check-only` first
1. `bash connect_newread.sh <sha> <token> submit`
2. `bash connect_newread.sh <sha> <token> fetch`, after the job has ended.

- **If the connection breaks during the submit,** a job may still exist: look for one named `newread` before anything else, on its own GO.
- **One run, no repeat.** Anything else needs the director's new signature. If the verdict is "NOT REACHED", a test from NERSC's nodes for data transfer needs its own package.

`connect_newread.sh` is made by `mk_connect.py` from the launcher of the energy-constants job; its edits are the list in that program.

## Tests
- `python3 -B tests/test_newread_launch.py` (6 tests, about 10 s), with stand-ins for Slurm's commands and a real clone at M.
- `tests/faults_newread_launch.py` plants 40 faults, one at a time.

**Not tested:** the clone from GitHub and Slurm itself.
