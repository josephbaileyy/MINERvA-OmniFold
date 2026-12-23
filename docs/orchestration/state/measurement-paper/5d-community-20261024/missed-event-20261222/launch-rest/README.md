# The missed-event test after its first run: submit and fetch for the main job and Part B

**State:** written and tested on stand-ins, not run (bias-plan, 2026-12-23). It authorizes nothing: each connection needs the director's GO and cov2d's window.
The rules of the test are in `../DECLARATION.md`. The job script is the one of the first run, `nd-unfolding/missed_event/sbatch_met.sh`, unchanged.

**What runs:** one job for each call, on one m5425 CPU node. The main job has the other 81 unfolds, at most 3 hours, and needs a good first run. Part B has no unfold, at most 1 hour,
and doesn't need one. Both work in the first run's folder and its clone. The two may be in the queue at the same time.

| File | What it is |
|---|---|
| `submit_remote.sh` | the login step: queue, balance and scratch limits; the first run's folder, clone and records; the job's Python; one held job, checked, then released |
| `fetch_remote.sh` | the read-only fetch: logs, times, checksums, sizes. It opens no product |
| `connect_met139_rest.sh` | the launcher, written by `mk_rest.py` from the first run's: name, title, usage, two checksums, and two arguments for both steps |

- **Nothing is submitted twice:** the submit stops if this job has a job number or a log folder in any `met139-*` folder. That also holds after a job that this script cancelled
  or that refused at its start: nobody deletes the job number file, and the director decides what happens next.
- **Scratch:** each submit asks for the room of both jobs together, 8 GiB and 700 files. By the code, the main job makes about 450 files and Part B under 30; the first run's sizes
  must confirm the figures before a form is written. The limits are 18.4 TiB and 9,200,000 files.
- **Not repeated here:** the two test files run at NERSC in the first run's submit. This one stops unless that submit got past them (it writes `job.jobid` only then), and it checks that the clone still holds exactly those files and that the Python is the same.
- **Generated file:** `python3 -B mk_rest.py --repo <clone> [--check]`. **Tests:** `python3 -B tests/test_met_rest.py`, under a minute; they use the first run's stand-ins in `../launch/tests/`.
- **If a control fails,** the fetch gives the number of failures, not the names: they stay in `controls.json` until the director rules, as in the first run.
- **Not tested here:** the connection, NERSC's own Python setup, and a real fit.
