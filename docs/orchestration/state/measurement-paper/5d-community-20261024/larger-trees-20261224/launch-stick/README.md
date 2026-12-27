# The measuring stick's first round: submit, job and fetch

**State:** written and tested on stand-ins, not run (bias-plan, 2026-12-26). It authorizes nothing: each connection needs the director's GO and cov2d's window.

**What runs:** `sbatch_stick.sh`, one m5425 CPU node for at most one hour (1.0 node-hour, the director, 26 December; the declaration of 24 December said 0.5). `stick.py fit` makes binned fits without noise on three grids at eleven used truths, then `stick.py read` applies the declaration's rule (`../DECLARATION-stick.md`, draft 5). No unfolding, simulated data only, 135 MeV. **It decides nothing** about the final estimator.

| File | What it is |
|---|---|
| `mk_stick.py` | makes every generated file. It holds the full list of changes against the sizes job's approved scripts, and `C` |
| `submit_head.sh`, `submit_tail.sh`, `submit_remote.sh`, `run_tests.py`, `code.sha256`, `connect_stick135.sh` | generated, not edited by hand |
| `sbatch_stick.sh` | the job. It is sent with the submit, so `C` only has to hold `nd-unfolding/stick_fit` |
| `files.txt`, `inputs.txt`, `records.sha256`, `fence.txt` | the 57 files of the clone; the sixteen files of FD-PRR; the committed sha256 of five of them; job names that must not be queued or running |
| `fetch_remote.sh` | the read-only fetch: logs, receipts, the tables, and the fitted cells in base64 |

- **Inputs:** `/pscratch/sd/j/josephrb/fd-prr-20261108`, read where they are, never written. **NERSC may delete them from 4 January 2027.** Reading them moves their access time, on purpose: the folder isn't protected.
- **Checked before use:** the study's `stage.json` and queues against the sha256 in its committed receipts, and every staged file against `stage.json`. No receipt holds the sha256 of `stage-a4.json`. `prr_ibu.rho_copies` compares its four entries with the committed ratio files instead, and the job writes the file's size and sha256 to `run/log/stage.txt`.
- **`files.txt`** was made by recording every repository file that `test_stick.py` opens, plus `setup_salloc_env.sh`.
- **Room:** 2 GiB and 400 files. Nothing is copied.
- **Generated files:** `python3 -B mk_stick.py --repo <clone> [--check]`. **Tests:** `python3 -B tests/test_stick_launch.py`, under two minutes.
- **Not tested here:** the connection, the clone from GitHub, NERSC's own Python setup, the real inputs, and how long the long fits take there. The tables are made at the end. A job that hits its limit keeps the fits it had finished (`run/fit/parts/`), and the fetch prints them.
