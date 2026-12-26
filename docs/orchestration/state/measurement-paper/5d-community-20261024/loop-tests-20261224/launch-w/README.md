# The test without W in the first fit: submit and fetch of its one job

**State:** draft, tested on stand-ins, not run (loop-tests, 2026-12-25). It authorizes nothing: each connection needs the director's GO and cov2d's window.
The rules are in `../NOTE-2-w-first-fit.md`, sha256 `bc51091890d15c535640e3766577644f2aca0dbc66e1d94c6ec8df60f3a00579`. The code is in `nd-unfolding/w_first_fit`; this folder only brings its job to NERSC and brings the logs and products back.

**What runs:** `loop_w`, 16 unfolds of simulated truths, eight at once, on one m5425 CPU node. Limit 0:36, so at most 0.6 node-hours.
**When:** after `loop_first` and `loop_trees` have ended with their controls passed. No job of the loop tests may be in the queue, so `loop_nets` must not be waiting or running either.

| File | What it is |
|---|---|
| `mk_loopw.py` | writes the four generated files from the loop tests' reviewed scripts. **Its lists `HEAD`, `TAIL`, `SUBMIT` and `FETCH` are all the differences** |
| `submit_remote.sh` | generated, from `../launch/submit_head.sh` and `submit_tail.sh`: the login step |
| `connect_loopw.sh` | generated, from `../launch/connect_loop_first.sh`: the launcher that submits |
| `connect_loopw_fetch.sh` | generated, from `../copy-home/connect_loop_copy.sh`: the launcher that fetches |
| `code.sha256`, `files.txt` | the 61 files of the clone, with their digests at commit `C` |
| `fetch_remote.sh` | by hand, from `../launch/fetch_remote.sh` (logs) and `../copy-home/copy_remote.sh` (products) |
| `unpack_loopw.py` | by hand, from `../copy-home/unpack_loop.py` |

## What differs from the loop tests' first job

- **Its input is their folder.** The login step takes that folder's name. Before it writes anything, it checks that both jobs have `DONE` and no `STOP` or `FAILED`. Before it submits, it runs the job's own preflight, which checks both records, the list of the six sums and the queue. The job repeats the preflight, then copies the six runs, each only if its bytes carry the listed sum.
- **No shared input is opened.** The job reads the copies that `loop_first` made, and hashes them again.
- **`C` must be on main.** The login step checks it, because `C` is a commit of the branch, not a merge commit.
- **No network library** and no old cluster file.
- **Another room:** 1.5 GiB and 600 files and folders, for the clone (0.8), the products and the copies (at most 0.25) and the logs. By the count in the test, the job ends with at most 482 files and folders.
- **A stop file here:** both launchers refuse if `/home/agent/director-tools/hub/NERSC-STOP` exists. The first job's launcher doesn't look for it.
- **A failed run doesn't end the others:** the job starts nothing more, waits for the runs still going, and then stops. The first job's script leaves at once if no run is left to start.
- **One fetch brings both,** the logs and, if the job ended with `DONE`, the products.

## The fetch

- **Logs in every case:** times, memory, sums, sizes, and the end of the log of a run that did not finish. No shift, error or spread is in them. Which control failed is there; which run failed stays in `controls.json`.
- **Products only after `DONE`:** 22 files and five small ones. Their arrays take at most 245 MB before compression; the script stops above 400 MB. (The note's "about 25 MB" was too low.) Each file is read with O_NOATIME, and each product must carry the sum that the job listed.
- **The folder here is closed before the first byte:** the launcher stops unless `/home/agent/ibu-chi-data/loopw-closed` has its own line in `codex-closed.tsv`. It also stops if less than 20 GB are free on this machine.
- **Only `wf_read.py` opens the products, once,** and only after the one read of the other loop tests.
- **The whole output folder stays out of git:** the repository is public.

## To run, each connection with its own GO

```
bash connect_loopw.sh <sha256 of this file> <cov2d window token> submit <loop139-UTC> [--check-only]
bash connect_loopw_fetch.sh <sha256 of this file> <cov2d window token> fetch <loopw-UTC> [--check-only]
python3 -I -B unpack_loopw.py <OUT> <loopw-UTC>
```

The second launcher prints `<OUT>`. `unpack_loopw.py` shows the logs, because the folder is closed to other programs, then checks and unpacks the products. Its last line:
- `PASS`: the reader's folder is `<OUT>/files/<loopw-UTC>/run`
- `LOGS ONLY`: the job has no `DONE`, and no product came
- `STOP`: a check failed. Nobody repairs or repeats it before the director has answered

## More

- **Every file read at NERSC:** `BOX.md`, first table.
- **Nothing runs twice:** the login step stops if a job of this test has started in any `loopw-*` folder, or is in the queue. The one repeat after a technical failure isn't in this package; it needs its own step and signature.
- **Generated files:** `python3 -B mk_loopw.py --repo <clone> [--check]`. If the code changes, `C` changes there, and perhaps the four test counts; a test compares them.
- **Tests:** `python3 -B tests/test_loopw.py`, about a minute. It uses the stand-ins of `../launch/tests`. One test runs `wf_read.py` on made-up products and on their fetched copy, and compares the two answers.
- **Not tested here:** the connection, the clone from GitHub, NERSC's own Python setup, `dd`, `tar` and `find`, and the real products.
