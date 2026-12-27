# The larger-tree test (step 1): submit and fetch of its dry job

**State:** written and tested on stand-ins, not run (bias-plan, 2026-12-24). It authorizes nothing: each connection needs the director's GO and cov2d's window.

**What runs:** `sbatch_lt.sh dry`, one m5425 CPU node for at most 2:15 (2.25 node-hours). It copies the five inputs, makes 18 runs at truths that are already used, checks them, and measures time and memory. No development truth is unfolded. The login step also writes the manifest and the four queues, so the later jobs run from the same folder and code.

| File | What it is |
|---|---|
| `mk_ltd.py` | makes every generated file. It holds the full list of changes against the sizes job's approved scripts, and `C` |
| `submit_head.sh`, `submit_tail.sh`, `submit_remote.sh`, `code.sha256`, `connect_lt139.sh` | generated, not edited by hand |
| `files.txt`, `inputs.txt`, `fence.txt` | the 56 files of the clone (the sizes job's 46, the strengths and the draw, the program and texts of the rule's check); the five inputs; job names that must not be queued or running |
| `fetch_remote.sh` | the read-only fetch: logs, controls, times, peak memory, digests, sizes. No bias, gain or spread |
| `run_tests.py` | unchanged |

- **`C`** must be a commit on main that has the programs, `strengths.json`, `draw.json` and the texts in `../blind-rule/`.
- **Room:** 6 GiB and 400 files.
- **Generated files:** `python3 -B mk_ltd.py --repo <clone> [--check]`. **Tests:** `python3 -B tests/test_ltd_launch.py`, under one minute.
- **Not tested here:** the connection, the clone from GitHub, NERSC's own Python setup, and the real inputs.
