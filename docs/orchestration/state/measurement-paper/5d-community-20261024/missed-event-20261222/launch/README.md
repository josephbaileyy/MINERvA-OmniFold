# The missed-event test's first run: submit and fetch

**State:** written and tested on stand-ins, not run (bias-plan, 2026-12-23). It authorizes nothing: each connection needs the director's GO and cov2d's window.
The rules of the test are in `../DECLARATION.md`. The job script is `nd-unfolding/missed_event/sbatch_met.sh`; this folder only brings it to NERSC and brings its logs back.

**What runs:** the dry job, 8 of the 89 unfolds, on one m5425 CPU node for at most 45 minutes (0.75 node-hours). The main job and Part B get their own submit scripts later.

| File | What it is |
|---|---|
| `submit_head.sh`, `submit_tail.sh` | the login step, by hand: queue, balance and scratch limits; the clone; both test files with the job's Python; one held job, checked, then released |
| `fetch_remote.sh` | the read-only fetch: logs, times, checksums, sizes. It opens no product |
| `run_tests.py` | runs one test file at NERSC and shows with each failure the logs and command errors that the test's clean-up would delete |
| `files.txt`, `inputs.txt`, `fence.txt` | the 41 files of the clone; the six inputs; job names that must not be queued or running |
| `mk_met.py` | writes `code.sha256`, `submit_remote.sh` and `connect_met139.sh` |
| `connect_met139.sh` | the launcher: small139-20261222's, with its name, title and two checksums changed |

- **If a test fails at NERSC,** nothing is submitted, and the output names each failed test with its error, the logs its folder held (the last 60 lines of each) and the error text of a command that failed.
- **Scratch limits:** the submit stops if this run (10 GiB, 500 files) would bring the total above 18.4 TiB or 9,200,000 files. It doesn't know what other lanes have reserved; cov2d's sum does.
- **The fence:** small139 and purity139 read two of the files that the job copies, and the job stops if a file's access time moves while it is copied.
- **Temporary files** of the login step and the job go to the run's own folder: both get `SCRATCH=<that folder>`, from which `setup_salloc_env.sh` sets `TMPDIR`.
- **Generated files:** `python3 -B mk_met.py --repo <clone> [--check]`. **Tests:** `python3 -B tests/test_met_launch.py`, under 3 minutes.
- **Not tested here:** the connection, the clone from GitHub, NERSC's own Python setup, and a real fit.
