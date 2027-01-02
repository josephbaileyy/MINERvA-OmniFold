# The NERSC steps of steps 0 and A

**State:** the first job (`stepa_tables`, 64335518, folders `stepa-t1*`) stopped on 1 January 2027 at an empty new file. This is the second one, with its own name and folders; tested, not run. What the job does and what changed: `../step-a/README.md`. Before it runs, it needs `review`'s reading, cov2d's fence, a merge, and a signed form with one GO for each step.

## The submit
- **It stops if** a job named `stepa_tables2` is queued or has started in the last 14 days, a `cov2d*` job is unended by the queue or by the accounting, one of its three folders exists, half of the m5425 balance is under 3.5 node-hours, or scratch has under 20 GiB or 3,000 files of room.
- **The three folders**, all new, below `/pscratch/sd/j/josephrb/`: `stepa-t2` (empty, for the tables), `stepa-t2-stage` (Slurm's file and the job number), `stepa-t2-code` (a sparse clone at the commit M that `submit_remote.sh` names, for example 79 to 91 files and folders with git's own, depending on git; more than 150 is a stop).
- **One job:** regular queue, one whole CPU node, 3.5 hours. It is submitted held, read back, then released. Any failure from `sbatch` on cancels it.
- **It reads 1,835 of our old event files** without moving their access times. The job fails if one moved, also if another job moved it. So no job that opens our event files in the ordinary way may run beside it.

## The fetch
It prints Slurm's record, the job's log, and the sum and name of each table. **Of the log** it prints only lines in the fixed forms that `job.sh` writes (the list `FORMS` in `fetch_remote.sh`), and lines that tell of a failure in other words with a # for every run of digits. Four of the forms end in free text, which is printed as it stands: `BUILD|` (the compiler), `slurmstepd: error:`, `COLUMNS` (names of columns) and the line on the protected flux file. None of them carries what the event program says about events. So this isn't a filter for all free text. **The tables** it checks first: exactly the 1,921 names of the pinned `files.tsv`, without the old data files of step 0 that the job named in `no-exposure` because they have no exposure (any other name there is a fault), each a plain file with the size and the sum that the job wrote down, and no other file. If `tables` or a folder in it is a link, it stops there and lists nothing from behind it. For that it reads about 12 GiB once (estimate). If one thing is wrong, it says which table, and prints no list. Of the tables it prints no sizes, and of the counts and the event program's logs only names: sizes and counts would hint at the comparison. **The tables stay on scratch.** Exit codes: 0, all there and the job ended well; 3, something is missing or the job failed, and what exists is printed; 2, nothing printed because the job has not ended.

## Steps, each one connect on its own GO, `--check-only` first
1. `bash connect_stepa.sh <sha> <token> submit`
2. `bash connect_stepa.sh <sha> <token> fetch`, after the job has ended.

- **If the connection breaks during the submit,** a job may still exist: look for one named `stepa_tables2` before anything else, on its own GO.
- **One run, no repeat.** Anything else needs the director's new signature.

`connect_stepa.sh` is made by `mk_connect.py` from the launcher of the energy-constants job; its edits are the list in that program.

## Tests
- `python3 -B tests/test_stepa_launch.py` (6 tests, about 10 s), with stand-ins for Slurm's commands and a real clone at M.
- `tests/faults_stepa_launch.py` plants 68 faults, one at a time.

**Not tested:** the clone from GitHub and Slurm itself.
