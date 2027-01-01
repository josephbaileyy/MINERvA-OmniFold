# The NERSC steps of science's planes job

**State (31 December 2026):** written and tested at home, not reviewed, **not run**. Each step needs its own signed line.

**What it runs:** science's job `../simulated-planes` at M = `3a26466f57245da0eb25ce393237f1bfd2c7fef9`, unchanged. The job reads 12 simulated event files and finds out which scintillator planes the simulation has; its rules are `PLANES-RULES.md` there. No measured event is read. One CPU node on m5425, 6 minutes, at most 0.1 node-hours.

| file here | what it does |
|---|---|
| `submit_remote.sh` | the login step: checks, one clone, two empty folders, one held job, read back and released |
| `fetch_remote.sh` | the read-only fetch: one tar on stdout; names, sizes and sums on stderr |
| `connect_planes.sh` | the launcher, made by `mk_connect.py` from `../energy-constants-launch/connect_constants.sh`; the edits are the list in that program |
| `unpack_planes.py` | unpacks inside the closed folder and checks every file against the fetch's log |

**For the reader:** the files are those of `../energy-constants-launch` (run on 27 December) with few changes. `diff ../energy-constants-launch/submit_remote.sh submit_remote.sh` shows them all, and the same goes for the fetch, the unpacker and the tests. New are the list of other jobs and the limit for scratch.

## The submit
- **Other jobs of ours:** the signed form names the jobs that may be queued or running, by exact name, or says `none`; cov2d confirms the list on the day. The launcher gets it as an argument. Any other job of ours stops the step.
- **Never beside this job,** even if the form named them: `energy_constants…`, `c6a…`, `movedpass…`, `rdx_s…`, `cov2d…` and a second `planes…`. The job stops with exit 4 if another job moves an access time of the event files. A job that is submitted later is seen only by the job itself, and only the first four names; cov2d rules out the rest.
- **It also stops if** a job of this name has started in the last 14 days, a `cov2d*` job is unended, or one of the three folders exists.
- **Scratch:** 2 GiB and 1,000 files must be free, and with them we stay under the director's 18.4 TiB and 9.2 million files.
- **The three folders**, all new, below `/pscratch/sd/j/josephrb/`: `planes-r1` (empty, for the result), `planes-r1-stage` (Slurm's two files and the job number), `planes-r1-code` (the clone at M).
- **The clone** holds only science's package and the list `ANATUPLE-SHA256.tsv`: 54 files and folders with git's own, measured in the test. More than 150 is a stop.
- **The 12 event files** are looked at, not opened: each must be a plain file, ours, at its listed size.
- **`sbatch`** gets science's script with its own settings. Added are `--hold`, released after the read-back, `--licenses=scratch`, and `--chdir` to the stage folder.

## The fetch
- **`s.out` is written into `/home/agent/ibu-chi-data/energy-constants-closed/fetch-<UTC>/` from the start,** the closed folder of the constants check. Only science, `review` and the director read it. It is closed to COVFIX, tune-generator and data-truth.
- **The committed log** has sacct's rows and each file's name, size and sum. No line of the job's own log is in it. Please conclude nothing from the size of `result.json`: it depends slightly on the answer.
- **Exit codes:** 0, all 9 files; 5, the job stopped early and what exists was sent; 4, nothing sent (the job has not ended, a file that the job does not write, or a file not at its sum); 3, tar failed.

## Steps, each one connect on its own GO, `--check-only` first
1. `bash connect_planes.sh <sha> <token> submit <none | name[,name...]>`
2. `bash connect_planes.sh <sha> <token> fetch`, after the job has ended.
3. `python3 -B unpack_planes.py fetch-<UTC> <OUT>/s.err`. It prints names, sizes and sums.

- **If the connection breaks during the submit,** a job may still exist: look for one named `planes` before anything else, on its own GO.
- **A repeat** (never after exit 0) needs a new signature with the cause named, and its own steps: these stop if a folder exists.

## Tests
- `python3 -B tests/test_planes_launch.py` (9 tests, about 10 s). The login step runs on stand-ins for Slurm's commands and a real clone at M. Science's real job script then runs from that clone in its own local-test mode, with a stand-in for the program that reads the events.
- `tests/faults_planes.py` plants 52 faults; the tests notice all of them.

**Not tested:** the clone from GitHub, Slurm itself, and the reading program, which science's own tests cover.
