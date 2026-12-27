# The larger-tree test (step 1): submit and fetch of its main job A and of the rule's own check

**State:** written and tested on stand-ins, not run (bias-plan, 2026-12-24). It authorizes nothing: each connection needs the director's GO and cov2d's window.

**What runs:** two m5425 CPU nodes, one connection, in the dry job's folder and with its unchanged code.

| Job | Runs | Limit | Folder |
|---|---|---|---|
| `lt_mainA` (`sbatch_lt.sh mainA`) | the 32 further runs of step 1 | 2:30 | `run/`, with the dry job's copied inputs |
| `lt_rule` (`sbatch_rule.sh`) | the 80 runs of the rule's own check | 2:00 | `rule/`, new, with its own copy of the inputs |

| File | What it is |
|---|---|
| `mk_ltm.py` | makes the two generated files. It holds the full list of changes against the dry job's `submit_head.sh` |
| `submit_body.sh` | the rest of the login step, by hand |
| `submit_remote.sh`, `connect_lt139.sh` | generated, not edited by hand |
| `fetch_remote.sh` | the read-only fetch of both jobs: logs, controls, times, peak memory, digests, sizes. No bias, gain, ratio or spread |

- **Before it submits:** exactly one finished dry job whose controls passed; its sent files and its code unchanged; the check's 23 tests with NERSC's Python; the check's manifest and queue written.
- **If it stops before the first `sbatch`,** it sets the check's folder aside and can be run again. **After the first `sbatch`,** it cancels both jobs by name and leaves the folder, so a second try needs someone to look first.
- **Room:** 5 GiB and 1,100 files, on top of the dry job's. This leaves room for one repeat of each job.
- **Generated files:** `python3 -B mk_ltm.py [--check]`, after the dry job's package holds its commit. **Tests:** `python3 -B tests/test_ltm_launch.py`, about one minute.
- **Not tested here:** the connection, NERSC's own Python setup, Slurm, and the real inputs.
