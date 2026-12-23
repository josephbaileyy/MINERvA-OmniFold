# CAUSE-RUN: the launch package

**State (2026-12-23):** written and tested on made-up files, not run. It authorizes nothing: every connection needs the director's GO for the launcher's sha256, a plan line and a window held by cov2d.

**What runs:** one job on one m5425 CPU node, at most 1:12 (1.2 node-hours). The program is `nd-unfolding/cause_run/cause_run.py`; the text at its top names every case and every array.
- **Step A, 11 cases:** existing results of our data for the normal and ten changed hadron responses, folded back to reconstructed counts. Nothing is unfolded.
- **Step B, 23 unfolds:** fake data without noise and without background. Without a truth table only 11 of them run (C0 and B4).
- **Definition:** everything is at 139.57 MeV. Only the reconstructed values with the whole recoil at ±4% come from two 135 MeV files, after a row-by-row comparison. `inputs.json` gives path, sha256 and definition of each file.

| File | What it is |
|---|---|
| `launch.json` | the merge commit whose code runs, and the truth table's sha256 (`none`: a run without a table). Still open |
| `mk_cause.py` | writes the generated files, or checks them (`--check`) |
| `submit_head.sh`, `submit_tail.sh` | the login step: queue, balance, scratch limits, code, Python, tests, then one held job, checked and released |
| `fetch_remote.sh` | `fetch` prints logs, checks, times and sizes, but no sum. `copy` sends the products as a tar |
| `fence.txt` | job names that must not be queued or running. cov2d decides them |
| `code.sha256`, `connect_cause.sh` | generated once `launch.json` is filled: the code's checksums and the launcher |

**Private, never in the repository:**
- **The truth table.** It comes from our counts. The generated `submit_remote.sh` contains it, so that file stays in the hub; the launcher pins its sha256.
- **The products.** A box can hold a single event. `copy` puts them into a `final-read` folder of the hub.

**The launcher** is the missed-event test's, with three additions: it refuses while `NERSC-STOP` exists (checked with the window and again right before the connect), it knows the step `copy`, and it reads the login script from the hub.

**If something goes wrong in the job:**
- An input with another sha256: the job stops before any case starts.
- The ±4% pair is gone from pscratch: the job reads the preserved copy on CFS (cov2d, 2026-12-23: allowed from a batch job). If that fails too, only those four cases are left out.
- A case fails or wouldn't end in time: the others go on. `check.json` says which parts are complete; only complete parts are read.
- A second submit is refused as long as an earlier run's `job.jobid` exists.

**Steps**
1. The program is merged; its merge commit and the table's sha256 go into `launch.json`.
2. `python3 -B mk_cause.py --repo <clone> --private <hub folder> [--truth <table>]`, then commit the two public files.
3. With the GO: `connect_cause.sh <its sha256> <window token> submit`, later `fetch <PW name>`, then `copy <PW name>`. Each is its own GO.
4. At home: unpack the tar and run `sha256sum -c log/SHA256SUMS`.

**Tests:** `python3 -B tests/test_cause_launch.py` and `python3 -B nd-unfolding/cause_run/test_cause_run.py`, each about half a minute. **Not tested here:** the connection, NERSC's own Python setup, and a real fit.
