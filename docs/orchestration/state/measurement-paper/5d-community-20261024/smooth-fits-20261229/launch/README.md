# The smooth fits' first test: submit and fetch of its one job

**State:** written and tested on stand-ins, not run (bias-plan, 2026-12-29). It authorizes nothing: each connection needs the director's GO and cov2d's window.
The rules are `RULES-candidate-10.md`, section 2, in `../../larger-trees-20261224/second-round/`. The program is `nd-unfolding/smooth_fits`; this folder only brings its job to NERSC and brings the logs and products back.

**What runs:** `smooth_first`, on one m5425 CPU node for at most 2:00, so at most 2 node-hours. In order:
1. the made-up fits, alone, with 32 threads
2. the first run, alone and timed
3. the other ten runs and the two extra fits, four at once
4. the controls
5. loop-tests' gradient control, if time is left

**Before it can go:** all three jobs of the loop tests have ended with `DONE`, and no job named `loop_…`, `smooth_…`, `met_…` or `cov2d…` is in the queue.

| File | What it is |
|---|---|
| `mk_sf.py` | writes the four generated files from the loop tests' approved `launch-w`. **Its lists `SUBMIT`, `CONNECT` and `FETCH` are all the differences** |
| `submit_remote.sh`, `connect_sf.sh` | generated: the login step and its launcher |
| `connect_sf_fetch.sh`, `code.sha256` | generated: the fetch's launcher, and the 60 files of the clone with their digests at commit `C` |
| `fetch_remote.sh`, `unpack_sf.py` | by hand, from `launch-w`'s |
| `files.txt` | the 60 files |

## The submit

- **Its input is the loop tests' folder.** The login step takes that folder's name and writes nothing there.
- **The program's preflight** runs before the submission: the code's pins, the loop tests' stage record, their 86 products and the cluster file. So a folder that lacks something costs no node time. The job repeats these checks and also hashes the inputs.
- **`C` must be on main,** and the clone holds exactly the 60 files. The program's 47 tests run there with the job's own Python.
- **Room:** 25 GiB and 600 files and folders. Nearly all of it is ten audit files, at most 2.3 GB each by my count [E].

## The fetch

- **Only after the job has left the queue.** `DONE` is written before the gradient control, whose log still grows. A fetch before that costs a connection: `unpack_sf.py` then stops.
- **Logs in every case.** They hold status, times, memory, sums and sizes, but no cross section, factor or gain.
- **Products after `DONE` or `STOP`:** the reading also needs the folder of a stopped job, to write "no result". If the job has neither, only the logs come.
- **The audit files stay at NERSC.** The job's list has their sums, and `sf_read.py` needs no more. They must stay until the gradient control has passed.
- **Size:** at most 800 MB, by estimate about 400 [E]. The two extra fits keep one factor for each event.
- **The folder here is closed before the first byte:** the launcher stops unless `/home/agent/ibu-chi-data/smooth-closed` has its own line in `codex-closed.tsv`, or if less than 20 GB are free.
- **Only `sf_read.py` opens the products, once.** The files come home read-only, except `job.log`: the reading adds its controls there. It prints its whole page, so its output goes to a file in the closed folder, and `--out` lies there too.

## The gradient control

It needs the audit files, so it runs at the end of the job, after `DONE` is written. If it fails or time runs out, the job's result stands. Then the control needs a step of its own, which isn't in this package. Slurm may show such a job as `TIMEOUT`, `OUT_OF_MEMORY` or failed although it has `DONE`; only `DONE` and `STOP` count.

## To run, each connection with its own GO

```
bash connect_sf.sh <sha256 of this file> <cov2d window token> submit <loop139-UTC> [--check-only]
bash connect_sf_fetch.sh <sha256 of this file> <cov2d window token> fetch <smooth-UTC> [--check-only]
python3 -I -B unpack_sf.py <OUT> <smooth-UTC>
```

The second launcher prints `<OUT>`. The last line of `unpack_sf.py`:
- `PASS`: the reader's folder is `<OUT>/files/<smooth-UTC>/run`. Whether the job ended with `DONE` or `STOP` is in the log above
- `LOGS ONLY`: the job has neither, and no product came
- `STOP`: a check failed. Nobody repairs or repeats it before the director has answered

## More

- **Nothing runs twice:** the login step stops if this job has started in any `smooth-*` folder.
- **Generated files:** `python3 -B mk_sf.py --repo <clone> [--check]`.
- **Tests:** `python3 -B tests/test_sf_launch.py`, about ten seconds; `SF_REAL` runs the program's tests inside the login step too.
- **What is read at NERSC:** in the loop tests' folder `log-*`, `stage.json`, `rates.json`, `manifest.json`, `queues`, `prep`, the products, and in the job their copies of the inputs. No shared input and no protected folder.
- **Not tested here:** the connection, the clone from GitHub, NERSC's own Python, real Slurm, 32 threads, and the real products and events.
