# The NERSC steps of science's energy-constants job

**State:** run once and fetched once (job 64027530, eav139, 2026-12-27). Both steps are used up; the launch outputs are in `receipts/`. The result is not in the repository: science, `review` and the director read it.

**What it runs:** science's job `../energy-constants` at M = `87dd0e2c7f4d038c2c7c2cb951b500c986a3e0e6`, unchanged. The job reads which list of energy constants our event files carry; its rules are `RULES.md` and `RULES-ADDITION-1.md` there. One CPU node on m5425, 30 minutes, at most 0.5 node-hours.

| file here | what it does |
|---|---|
| `submit_remote.sh` | the login step: checks, one clone, two empty folders, one held job, read back and released |
| `fetch_remote.sh` | the read-only fetch: one tar on stdout; names, sizes and sums on stderr |
| `connect_constants.sh` | the launcher, made by `mk_connect.py` from factor167-20261227's launcher; the edits are the list in that program |
| `unpack_constants.py` | unpacks inside the closed folder and checks every file against the fetch's log |

## The submit
- **It stops if** this job, C6a (`movedpass`) or the RDX event loop (`rdx_s*`) is queued or running, a job of this name has started in the last 14 days, a `cov2d*` job is unended, or one of the three folders exists. The first rule is there because this job stops with exit 4 if another job moves an access time of the event files.
  A job with another name that reads these files is not noticed here. cov2d rules that out before the token.
- **The three folders**, all new, below `/pscratch/sd/j/josephrb/`: `energy-constants-r1` (empty, for the result), `energy-constants-r1-stage` (Slurm's two files and the job number), `energy-constants-r1-code` (the clone at M).
- **The clone** holds only science's package and the list `ANATUPLE-SHA256.tsv`: 66 files and folders with git's own, measured in the test. More than 150 is a stop.
- **The 2,307 event files** are looked at, not opened: each must be a plain file, ours, at its listed size. The job checks the sizes again. Ownership is checked only here; without it the job could not read a file and leave its access time alone.
- **`sbatch`** gets science's script with its own settings. Added are `--hold`, released after the read-back, `--licenses=scratch`, and `--chdir` to the stage folder.

## The fetch
- **`s.out` is written into `/home/agent/ibu-chi-data/energy-constants-closed/fetch-<UTC>/` from the start.** Only science, `review` and the director read it. It is closed to COVFIX, tune-generator and data-truth.
- **The committed log** has sacct's rows and each file's name, size and sum. No line of the job's own log is in it. The run time and the size of `result.json` can hint at whether the measured events were read. Please conclude nothing from the size: it depends slightly on the answer.
- **Exit codes:** 0, all 10 files; 5, the job stopped early and what exists was sent; 4, nothing sent (the job has not ended, a file that the job does not write, or a file not at its sum); 3, tar failed.

## Steps, each one connect on its own GO, `--check-only` first
1. `bash connect_constants.sh <sha> <token> submit`
2. `bash connect_constants.sh <sha> <token> fetch`, after the job has ended.
3. `python3 -B unpack_constants.py fetch-<UTC> <OUT>/s.err`. It prints names, sizes and sums.

- **If the connection breaks during the submit,** a job may still exist: look for one named `energy_constants` before anything else, on its own GO.
- **A repeat** (allowed once, after exit 2, 3 or 4 without a result) needs a new signature and its own steps: the job script wants an empty `energy-constants-r1`, and these steps stop if a folder exists.

## Tests
- `python3 -B tests/test_constants_launch.py` (8 tests, about 20 s). The login step runs on stand-ins for Slurm's commands and a real clone at M. Science's real job script then runs from that clone in its own local-test mode, with a stand-in for the program that reads the events.
- `tests/faults_constants.py` plants 42 faults; the tests notice all of them.

**Not tested:** the clone from GitHub, Slurm itself, and the reading program, which science's own tests cover.
