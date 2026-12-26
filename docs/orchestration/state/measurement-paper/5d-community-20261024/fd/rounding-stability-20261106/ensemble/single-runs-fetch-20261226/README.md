# Fetch of ENS1's single runs (single-runs-fetch-20261226)

By estimators, 26 December 2026. **State: not run.** It needs the director's signed GO and a cov2d window.

**What for.** The director asked where the 96 single runs of ENS1's stage 2 lie, and where the comparison run F and the average lie among them. The rules for reading them were written before anyone opened a run: `RULES.md`, sha256 `779f81fa7deaa30aba0741962e38470a11946d5a2b5ea08e3157e9b13842de47`. They change no rule and no verdict. ENS1's outcome stays as recorded (`docs/orchestration/OUTCOME-20261109-ens1-stab-pass-bias-worse.md`).

**What comes home.** 1,649 files from `/pscratch/sd/j/josephrb/ens1-a1-20261108`: 17 truths with 96 single runs each, and the 17 comparison runs of FD-STAB (`refs/`). `FILES.sha256` lists them. Its checksums are the committed ones of `../receipts/stage2-a1/post/runs-SHA256SUMS` and `../../../receipts-stab-a1r/full/SHA256SUMS`; a test compares them. The files haven't been used since November, and NERSC deletes scratch files that are unused for 8 weeks.

**How.** One read-only connection, no job. `fetch_runs.sh` checks every file against the list it carries. If one is missing or different, it stops and sends nothing. Then it sends one tar.

**Where it goes.** `/home/agent/estimators-data/ens1-runs/fetch-<time>/s.out`, a closed folder. The tar is never committed; its sha256 and the launcher's small logs are.

| file | what it is |
|---|---|
| `mk_fetch.py` | makes both scripts from C4's (`../../../../ensemble-20261207/c4-dev-20261224/connect_products.sh` and `fetch_products.sh`) by the replacements it lists; `--check` compares |
| `connect_runs.sh` | the launcher; one gate more than C4's (the hub's NERSC-STOP file), and no submit |
| `fetch_runs.sh` | the script that is sent, with the list inside |
| `FILES.sha256` | the list |
| `tests/test_fetch_runs.py` | 16 tests on made-up files, with a stand-in for ssh. Run by hand: `python3 -B tests/test_fetch_runs.py`. No hosted check runs them. |
