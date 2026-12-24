# CAUSE-RUN: the launch package

**State (2026-12-23):** program merged (#2840), launcher generated from its merge commit, tested on made-up files, not run. It authorizes nothing: every connection needs the director's GO for the launcher's sha256, a plan line and a window held by cov2d.

**What runs:** one job on one m5425 CPU node: step A, the control C0 and B4, for at most 1:00 (1.0 node-hour). The program is `nd-unfolding/cause_run/cause_run.py`; the text at its top names every case and every array. This job is its form `first`.

**Not in this round:** the parts with a new truth (B1, B2, B3, B5) and a second job (the director, 2026-12-23). The program and the login step still know the forms `all` and `second`, but `mk_cause.py` writes a launcher for `first` only.

- **Step A, 11 cases:** existing results of our data for the normal and ten changed hadron responses, folded back to reconstructed counts. Nothing is unfolded.
- **C0 and B4, 11 unfolds** of fake data without noise and without background: the normal response, eight particle changes and the whole recoil at ±4%.
- **Definition:** everything is at 139.57 MeV. Only the reconstructed values with the whole recoil at ±4% come from two 135 MeV files. `inputs.json` gives path, sha256 and definition of each file.
- **Read by** science's rules, `T1g-RULES.md`, sha256 `41ee50bfe5ee16ff1e9d056cf8823ceff2b1feda5469c800bc8ce8d5ded05726`, fixed before the job.
- **One submit.** While a `cause-*` folder with a job number exists, the login step refuses another.

**What is checked at NERSC before the first unfold**

| Where | Check | If it fails |
|---|---|---|
| login step | queue, balance, quota; the code's checksums; the input files on pscratch exist; versions of Python, numpy and LightGBM; the program's tests on made-up files | nothing is submitted |
| job, step 1 | every input's sha256, on its copy in node memory | the job stops |
| job, step 2 | row-by-row match of every changed file with the normal one: every variable but the reconstructed values; for the ±4% pair also without true E_avail and the denominator. The log gives rows and variables | the job stops |
| job, step 2 | a real fit in the arm that the job uses: 400,000 events, 2 iterations, the full settings, traced like the real unfolds | the job stops |

By my estimate the job's checks take about 5 minutes. With the copying of the inputs they may take 23.5 minutes if every case is still to start and five iterations take 900 s, or 16.5 minutes at 1100 s (`review`, 2026-12-23). What they can't show is the time and memory of a fit with all events; for that, the job starts nothing new after three failed cases.

| File | What it is |
|---|---|
| `launch.json` | the merge commit whose code runs, and the one job, without a truth table |
| `mk_cause.py` | writes the generated files, or checks them (`--check`) |
| `submit_head.sh`, `submit_tail.sh` | the login step: queue, balance, scratch limits, code, Python, tests, then one held job, checked and released |
| `fetch_remote.sh` | `fetch` prints logs, checks, times and sizes, but no sum. `copy` sends the products as a tar |
| `fence.txt` | job names that must not be queued or running: only this job's own (cov2d, 2026-12-23) |
| `code.sha256`, `connect_cause_first.sh` | generated: the code's checksums and the launcher |

**Private, never in the repository:**
- **The login script** `submit_first.sh` lies in the hub, because this place was made for one with a truth table. It holds none; the launcher pins its sha256.
- **The products.** A box can hold a single event. `copy` puts them into a `final-read` folder of the hub.

**The launcher** is the missed-event test's, with three additions: it refuses while `NERSC-STOP` exists (checked with the window and again right before the connect), it knows the step `copy`, and it reads the login script from the hub.

**If something goes wrong in the job:**
- The ±4% pair is gone from pscratch: the job reads the preserved copy on CFS (cov2d, 2026-12-23: allowed from a batch job). If that fails too, only the cases with the whole recoil are left out.
- A case fails or wouldn't end in time: the others go on. `check.json` says which parts are complete; only complete parts are read. After three failed cases nothing new starts.

**Steps**
1. Done: the program is merged (#2840), and its merge commit is in `launch.json`.
2. Done: `python3 -B mk_cause.py --repo <clone> --private <hub folder>`, then the public files are committed. `--check` compares them instead. It needs numpy.
3. With the GO: `connect_cause_first.sh <its sha256> <window token> submit`, later `fetch <PW name>`, then `copy <PW name>`. Each is its own GO.
4. At home: unpack the tar and run `sha256sum -c log/SHA256SUMS`.

**Tests:** `python3 -B tests/test_cause_launch.py` and `python3 -B nd-unfolding/cause_run/test_cause_run.py`, each under a minute. **Not tested here:** the connection, NERSC's own Python setup, and a real fit.
