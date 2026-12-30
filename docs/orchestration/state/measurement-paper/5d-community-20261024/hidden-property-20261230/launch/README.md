# The hidden-property test: submit and fetch of its one job

**State:** written and tested on stand-ins, not run (bias-plan, 2026-12-30). It authorizes nothing: each connection needs the director's GO and cov2d's window.
The rules are `HIDDEN-PLAN.md` in `../../missed-event-20261222/readout/other-truths/` and its two addenda. The programs are in `nd-unfolding/hidden_property`; this folder only brings their job to NERSC and brings the logs and tables back.

**What runs:** `hidden_count`, on one m5425 CPU node for at most 1:30, so at most 1.5 node-hours. Planned are 0.8 [E]. In order:
1. the 102 input files into the node's memory, each against its sha256
2. NuWro's particles, eight files side by side, with NuWro's own ROOT
3. the five counts side by side: our simulation, GENIE without and with MEC, NuWro, GiBUU

**Before it can go:** no job named `hidden_…`, `met_…` or `cov2d…` is in the queue. The smooth fits' job doesn't matter.

| File | What it is |
|---|---|
| `mk_hp.py` | writes the four generated files from the smooth fits' approved `launch`. **Its lists `SUBMIT`, `CONNECT` and `FETCH` are all the differences** |
| `submit_remote.sh`, `connect_hp.sh` | generated: the login step and its launcher |
| `connect_hp_fetch.sh`, `code.sha256` | generated: the fetch's launcher, and the 42 files of the clone with their digests at commit `C` |
| `fetch_remote.sh`, `unpack_hp.py` | by hand, from the smooth fits' |
| `files.txt` | the 42 files |

## The submit

- **No argument:** all inputs are named, with their sums, in `inputs.tsv` at commit `C`.
- **A look before the submission:** each input is opened without moving its access time, and none is read. A missing file costs no node time. The job checks every sha256.
- **`C` must be on main,** and the clone holds exactly the 42 files. The programs' 87 tests run there with the job's own Python, about a minute.
- **Room:** 4 GiB and 400 files and folders. The copies of the inputs are only in the node's memory, and the job removes them.

## The fetch

- **Only after the job has left the queue.**
- **Logs in every case.** They hold names, times, memory, sums and sizes, but no count, share or cost.
- **Tables after `DONE` or `STOP`:** if one generator stopped, the others' tables come home. If the job has neither, only the logs come.
- **The folder here is closed before the first byte:** the launcher stops unless `/home/agent/ibu-chi-data/hidden-closed` has its own line in `codex-closed.tsv`, or if less than 20 GB are free.
- **Only `hp_answer.py` opens the tables, once,** after the director's line. Its output goes to a file in the closed folder.

## To run, each connection with its own GO

```
bash connect_hp.sh <sha256 of this file> <cov2d window token> submit [--check-only]
bash connect_hp_fetch.sh <sha256 of this file> <cov2d window token> fetch <hidden-UTC> [--check-only]
python3 -I -B unpack_hp.py <OUT> <hidden-UTC>
```

The second launcher prints `<OUT>`. The last line of `unpack_hp.py`:
- `PASS`: the tables are in `<OUT>/files/<hidden-UTC>/run/tables`. Whether the job ended with `DONE` or `STOP` is in the log above
- `LOGS ONLY`: the job has neither, and no table came
- `STOP`: a check failed. Nobody repairs or repeats it before the director has answered

## More

- **Nothing runs twice:** the login step stops if this job has started in any `hidden-*` folder.
- **Generated files:** `python3 -B mk_hp.py --repo <clone> [--check]`.
- **Tests:** `python3 -B tests/test_hp_launch.py`, about ten seconds; `HP_REAL` runs the programs' tests inside the login step too.
- **Not tested here:** the connection, the clone from GitHub, NERSC's own Python and ROOT, NuWro's library, real Slurm, and the time and memory needed with the real files.
