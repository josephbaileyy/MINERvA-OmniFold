# The larger-tree test (step 1): submit and fetch of its sizes job

**State:** written and tested on stand-ins, not run (bias-plan, 2026-12-24). It authorizes nothing: each connection needs the director's GO and cov2d's window.
The rules of the test are in `../DECLARATION.md`. The job script is `nd-unfolding/larger_trees/sbatch_lt.sh`; this folder only brings it to NERSC and brings its results back.

**What runs:** the strengths of the six shape changes, from the true values of the simulated events. No unfolding. One m5425 CPU node for at most 15 minutes (0.25 node-hours). The dry job and the main jobs get their own scripts, after the strengths and the draw are on main.

| File | What it is |
|---|---|
| `submit_head.sh`, `submit_tail.sh` | the login step, by hand: queue, balance and scratch limits; the clone; two test files with the job's Python; one held job, checked, then released |
| `fetch_remote.sh` | the read-only fetch: logs, `strengths.json`, sizes |
| `run_tests.py` | the missed-event test's, unchanged: shows each failed test with its error |
| `files.txt`, `inputs.txt`, `fence.txt` | the 46 files of the clone; the event file; job names that must not be queued or running |
| `mk_lt.py` | writes `code.sha256`, `submit_remote.sh` and `connect_lt139.sh` |
| `connect_lt139.sh` | the launcher: small139-20261222's, with its name, title and two checksums changed |

- **`C` in `submit_head.sh`** is the merge commit of #2881, which put the test's programs on main.
- **Changed against the missed-event test's scripts:** names, limit (0:15), the cap checked against the balance (8.25 node-hours), room (4 GiB, 500 files), one input instead of six, the two test files, no manifest and no queues.
- **Cutting `strengths.json` out of the fetch's output:** the text between its two marker lines, without the last line break. Its sha256 must be the printed one.
- **Generated files:** `python3 -B mk_lt.py --repo <clone> [--check]`. **Tests:** `python3 -B tests/test_lt_launch.py`, under one minute.
- **Not tested here:** the connection, the clone from GitHub, NERSC's own Python setup, and the real event file.
