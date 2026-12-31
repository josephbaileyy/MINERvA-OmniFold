# The NERSC steps of science's second reading of the event files' energy fields

**State:** written and tested, not run (eav139, 2026-12-31). It needs `review`'s reading, cov2d's fence, a merge, and a signed form with one GO for each step.

**What it runs:** science's job `../energy-constants-2` at the commit M that `submit_remote.sh` names, unchanged. One CPU node on m5425, 30 minutes, at most 0.5 node-hours. Its rules were bound by the director before the run (sha256 `478a5da60e74880648f139c00eb09b6468d100d26bb65c65e518ca30a2362a47`, as in the job script) and aren't in this repository.

These steps are those of `../energy-constants-launch` with other names. What differs:

| file | what is new against the first job's |
|---|---|
| `submit_remote.sh` | commit, sums and folder names; the first job's result has to be there at its sum before anything is submitted; more jobs that it refuses to run beside |
| `fetch_remote.sh` | folder names; 9 files instead of 10, because this job writes one file fewer |
| `connect_compare.sh` | made by `mk_connect.py` from the first job's launcher; its edits are the list in that program |
| `unpack_compare.py` | the shorter list of files |

## The submit
- **It stops if** a job that reads the event files is queued or running: this one, the first one (`energy_*`), `c6a`, `planes`, `movedpass`, `rdx_s*`; or any job with `cov` in its name, because the director wants this job kept apart from coverage runs. Another job that moves an access time of these files would end this one with exit 4. A reader under any other name isn't noticed here: cov2d rules that out before the token, and also that no such job starts before this one has ended.
- **It also stops if** a job of this name has started in the last 14 days, a `cov2d*` job is unended, or one of the three folders exists.
- **The first job's result**, `energy-constants-r1/out/result.json` on scratch, has to be at sha256 `804a7950d334a904bd700c0dff7b5ed1e115c32fa6354891d8a20aef4373b6cd`. The fetch of 27 December printed the same sum there. Only the sum is taken and nothing of the file is printed. The job checks it once more.
- **The three folders**, all new, below `/pscratch/sd/j/josephrb/`: `energy-constants-r2` (empty, for the result), `energy-constants-r2-stage` (Slurm's two files and the job number), `energy-constants-r2-code` (the clone at M).
- **The clone** holds only science's package and the list `ANATUPLE-SHA256.tsv`: 66 files and folders with git's own, measured in the test. More than 150 is a stop.
- **The 2,307 event files** are looked at, not opened: each must be a plain file, ours, at its listed size.
- **`sbatch`** gets science's script with its own settings. Added are `--hold`, released after the read-back, `--licenses=scratch`, and `--chdir` to the stage folder.

## The fetch
- **`s.out` is written into `/home/agent/ibu-chi-data/energy-constants-closed/fetch-<UTC>/` from the start**, the first job's closed folder. Only science, `review` and the director read it.
- **The committed log** has sacct's rows and each file's name, size and sum. No line of the job's own log is in it.
- **Exit codes:** 0, all 9 files; 5, the job stopped early and what exists was sent; 4, nothing sent (the job has not ended, a file that the job does not write, or a file not at its sum); 3, tar failed.

## Steps, each one connect on its own GO, `--check-only` first
1. `bash connect_compare.sh <sha> <token> submit`
2. `bash connect_compare.sh <sha> <token> fetch`, after the job has ended.
3. `python3 -B unpack_compare.py fetch-<UTC> <OUT>/s.err`. It prints names, sizes and sums.

- **If the connection breaks during the submit,** a job may still exist: look for one named `energy_compare` before anything else, on its own GO.
- **There is one result and no repeat.** Anything else needs the director's new signature.

## Tests
- `python3 -B tests/test_compare_launch.py` (9 tests, about 30 s). The login step runs on stand-ins for Slurm's commands and a real clone at M. Science's real job script then runs from that clone in its own local-test mode, with a stand-in for the program that reads the events.
- `tests/faults_compare.py` plants 49 faults, one at a time; the pull request says how many the tests notice.

**Not tested:** the clone from GitHub, Slurm itself, and the reading program, which science's own tests cover.
