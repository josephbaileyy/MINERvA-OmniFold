# The missed-event test at the other eight closure truths: submit and fetch of its dry job

**State:** written and tested on stand-ins, not run (bias-plan, 2026-12-28). It authorizes nothing: each connection needs the director's GO and cov2d's window.

**What runs:** `sbatch_mt2.sh dry`, one m5425 CPU node for at most 0:45 (0.75 node-hours). It checks the program on made-up events, copies the inputs, makes 8 runs, checks them, and compares two of them bit for bit with the first test's products. The login step also writes the manifest and both queues, so the main job (206 runs) uses the same folder and code.

| File | What it is |
|---|---|
| `mk_mt2d.py` | makes every generated file. It holds the full list of changes against the larger-tree test's approved scripts, and `C` |
| `submit_head.sh`, `submit_tail.sh`, `submit_public.sh`, `submit_remote.sha256`, `code.sha256`, `ratios.sha256`, `fetch_remote.sh`, `connect_mt2139.sh` | generated, not edited by hand |
| `files.txt`, `inputs.txt`, `fence.txt` | the 56 files of the clone; the five inputs; job names that must not be queued or running |
| `fetch_remote.sh` | the read-only fetch: logs, controls, times, peak memory, digests, sizes. No bias, gain or spread |
| `run_tests.py` | unchanged from the larger-tree test |

- **The script that is sent is not here.** `submit_remote.sh` carries four ratio files that aren't in the public repository. It lies outside it, and the launcher sends it only at the sum in `submit_remote.sha256`. `submit_public.sh` is the same script with one line in place of each file.
- **The four ratio files** go into `/pscratch/sd/j/josephrb/mt2-ratios-20261225`. If that folder exists, it must hold exactly these four, each at its sum.
- **Two products of the first test are read,** in `met139-20261223T064712Z`. This moves their access time; nothing there is changed.
- **Room:** 6 GiB and 500 files.
- **Generated files:** `python3 -B mk_mt2d.py --repo <clone> [--check]`. **Tests:** `python3 -B tests/test_mt2d_launch.py`, under one minute; with `MT2_REAL=1` also the program's 28 tests inside the submit script.
- **Not tested here:** the connection, the clone from GitHub, NERSC's own Python setup, and the real inputs.
