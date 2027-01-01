# The NERSC steps of steps 0 and A

**State:** written and tested, not run (eav139, 2027-01-01). What the job does: `../step-a/README.md`. Before it runs, it needs joseph-codex's and `review`'s readings, cov2d's fence, a merge, and a signed form with one GO for each step.

## The submit
- **It stops if** a job named `stepa_tables` is queued or has started in the last 14 days, a `cov2d*` job is unended, one of its three folders exists, half of the m5425 balance is under 1.5 node-hours, or scratch has under 20 GiB or 3,000 files of room.
- **The three folders**, all new, below `/pscratch/sd/j/josephrb/`: `stepa-t1` (empty, for the tables), `stepa-t1-stage` (Slurm's file and the job number), `stepa-t1-code` (a sparse clone at the commit M that `submit_remote.sh` names, 78 files and folders with git's own, measured in the test; more than 150 is a stop).
- **One job:** regular queue, one whole CPU node, 1.5 hours. It is submitted held, read back, then released. Any failure from `sbatch` on cancels it.
- **It reads 1,835 of our old event files** without moving their access times. The job fails if one moved, also if another job moved it. So no job that opens our event files in the ordinary way may run beside it.

## The fetch
It prints Slurm's record, the job's log, and the sum and name of each table. Of the tables it prints no sizes, and of the counts and the event program's logs only names: sizes and counts would hint at the comparison. **The tables stay on scratch.** Exit codes: 0, all there and the job ended well; 3, something is missing or the job failed, and what exists is printed; 2, nothing printed because the job has not ended.

## Steps, each one connect on its own GO, `--check-only` first
1. `bash connect_stepa.sh <sha> <token> submit`
2. `bash connect_stepa.sh <sha> <token> fetch`, after the job has ended.

- **If the connection breaks during the submit,** a job may still exist: look for one named `stepa_tables` before anything else, on its own GO.
- **One run, no repeat.** Anything else needs the director's new signature.

`connect_stepa.sh` is made by `mk_connect.py` from the launcher of the energy-constants job; its edits are the list in that program.

## Tests
- `python3 -B tests/test_stepa_launch.py` (6 tests, about 10 s), with stand-ins for Slurm's commands and a real clone at M.
- `tests/faults_stepa_launch.py` plants 38 faults, one at a time.

**Not tested:** the clone from GitHub and Slurm itself.
