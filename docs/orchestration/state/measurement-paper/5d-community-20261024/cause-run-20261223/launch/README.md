# CAUSE-RUN: the launch package

**State (2026-12-23):** written and tested on made-up files, not run. It authorizes nothing: every connection needs the director's GO for the launcher's sha256, a plan line and a window held by cov2d.

**What runs:** one job, or two, each on one m5425 CPU node (the director, 2026-12-23). The program is `nd-unfolding/cause_run/cause_run.py`; the text at its top names every case and every array.

| Form | When | Parts | Unfolds | Limit |
|---|---|---|---|---|
| `all` | the truth table is confirmed before the launch | T, step A, C0, B1 to B5 | 23 | 1:12 (1.2 node-hours) |
| `first` | it isn't | step A, C0, B4 | 11 | 1:00 (1.0) |
| `second` | later, once the table is confirmed | T, C0 again, B1, B2, B3, B5 | 13 | 0:48 (0.8) |

- **Step A, 11 cases:** existing results of our data for the normal and ten changed hadron responses, folded back to reconstructed counts. Nothing is unfolded.
- **Step B:** unfolds of fake data without noise and without background.
- **Definition:** everything is at 139.57 MeV. Only the reconstructed values with the whole recoil at ±4% come from two 135 MeV files. `inputs.json` gives path, sha256 and definition of each file.
- **Each form** has its own folder, launcher, submit and GO. `second` is accepted only after one `first` job that ended with its checks. Every other second submit is refused.

**What is checked at NERSC before the first unfold**

| Where | Check | If it fails |
|---|---|---|
| login step | queue, balance, quota; the code's checksums; the input files on pscratch exist; versions of Python, numpy and LightGBM; the program's tests on made-up files | nothing is submitted |
| job, step 1 | every input's sha256, on its copy in node memory | the job stops |
| job, step 2 | row-by-row match of every changed file with the normal one: every variable but the reconstructed values; for the ±4% pair also without true E_avail and the denominator. The log gives rows and variables | the job stops |
| job, step 2 | a real fit in every arm of the form: 400,000 events, 2 iterations, the full settings, traced like the real unfolds | the job stops |

By my estimate the job's checks take about 5 minutes. What they can't show is the time and memory of a fit with all events; for that, the job starts nothing new after three failed cases.

| File | What it is |
|---|---|
| `launch.json` | the merge commit whose code runs, and each job's form with the sha256 of its truth table (`none` for `first`). Still open |
| `mk_cause.py` | writes the generated files, or checks them (`--check`) |
| `submit_head.sh`, `submit_tail.sh` | the login step: queue, balance, scratch limits, code, Python, tests, then one held job, checked and released |
| `fetch_remote.sh` | `fetch` prints logs, checks, times and sizes, but no sum. `copy` sends the products as a tar |
| `fence.txt` | job names that must not be queued or running: only this job's own (cov2d, 2026-12-23) |
| `code.sha256`, `connect_cause_<form>.sh` | generated once `launch.json` is filled: the code's checksums and the launcher |

**Private, never in the repository:**
- **The truth table.** It comes from our counts. The generated `submit_<form>.sh` contains it, so that file stays in the hub; the launcher pins its sha256.
- **The products.** A box can hold a single event. `copy` puts them into a `final-read` folder of the hub.

**The launcher** is the missed-event test's, with three additions: it refuses while `NERSC-STOP` exists (checked with the window and again right before the connect), it knows the step `copy`, and it reads the login script from the hub.

**If something goes wrong in the job:**
- The ±4% pair is gone from pscratch: the job reads the preserved copy on CFS (cov2d, 2026-12-23: allowed from a batch job). If that fails too, only the cases with the whole recoil are left out.
- A case fails or wouldn't end in time: the others go on. `check.json` says which parts are complete; only complete parts are read. After three failed cases nothing new starts.

**Steps**
1. The program is merged; its merge commit, the form and the table's sha256 go into `launch.json`.
2. `python3 -B mk_cause.py --repo <clone> --private <hub folder> [--truth <table>]`, then commit the public files. It needs numpy, and it has the program read the table once.
3. With the GO: `connect_cause_<form>.sh <its sha256> <window token> submit`, later `fetch <PW name>`, then `copy <PW name>`. Each is its own GO.
4. At home: unpack the tar and run `sha256sum -c log/SHA256SUMS`.

**Tests:** `python3 -B tests/test_cause_launch.py` and `python3 -B nd-unfolding/cause_run/test_cause_run.py`, each under a minute. **Not tested here:** the connection, NERSC's own Python setup, and a real fit.
