# The missed-event test: its results copied home for the one final read

**State:** written and tested on made-up files, not run (bias-plan, 2026-12-23). It authorizes nothing: the copy needs a line in the day's NERSC plan, the director's GO and cov2d's window.
The director allowed the final read at home on 2026-12-23, on copies, under the conditions below. The rules of the test are in `../DECLARATION.md`.

| File | What it is |
|---|---|
| `copy_remote.sh` | sent to NERSC. It checks the three jobs' receipts and hashes every file; only if all pass, it writes one tar to stdout. It writes nothing there. The files' access times stay as they are; those of the folders `runs/` and `partb/` may move |
| `connect_met139_copy.sh` | the launcher, written by `mk_copy.py` from the first run's: another header, output folder, script and arguments, and three gates more |
| `unpack_met.py` | at home: checks the whole tar against NERSC's log and each product against the pinned lists, then unpacks it and checks every file again |

**What is copied:** 98 files: the 89 products, Part B's one, and the eight receipts that `met_read.py` reads (`DONE` and `SHA256SUMS` of each job, `controls.json` of the dry and main jobs).
At most 3 GB. The staged inputs and the task logs stay at NERSC.

**The director's conditions, and what holds them:**
- **After both jobs have ended and the director has ruled on their controls.** The script stops unless all three jobs have `DONE` and none has `STOP` or `FAILED`. The ruling itself is in the GO.
- **The folder at home is closed before the first byte.** The launcher stops unless `/home/agent/ibu-chi-data/met139-closed` has its own line in `codex-closed.tsv` (`if-there`: with `must`, no ordinary Codex run would start while
  the folder doesn't exist), or if the folder is a link. It can't see the guard for
  Claude lanes: ops says when that is in.
- **The sha256 are compared at both ends.** The GO names the digests of two lists, `log-main/SHA256SUMS` and `log-partb/SHA256SUMS`, as the jobs' END fetches print them. They bind the 90 products.
  The digests of the other files are those that NERSC logs during the copy.
- **Only `met_read.py` opens the files, and only once.** The programs here hash the files and show names, sizes and digests.

**To run,** in this order:

```
bash connect_met139_copy.sh <sha256 of this file> <cov2d window token> results <PW name> <sha256 of log-main/SHA256SUMS> <sha256 of log-partb/SHA256SUMS> [--check-only]
python3 -I -B unpack_met.py <OUT> <PW name> <sha256 of log-main/SHA256SUMS> <sha256 of log-partb/SHA256SUMS>
```

`<OUT>` is `/home/agent/ibu-chi-data/met139-closed/results-<UTC>`, which the launcher prints. The run folder for the reader is then `<OUT>/files/<PW name>/run`. If either program stops,
nobody repairs or repeats it before the director has answered. **The whole `<OUT>` folder stays out of git:** the repository is public. Only copies of the log `s.err` and of the small `.txt`
files may go in, as receipts in another folder.

- **Generated file:** `python3 -B mk_copy.py --repo <clone> [--check]`. **Tests:** `python3 -B tests/test_met_copy.py`, under a minute. One test runs `met_read.py` on its own made-up products and on
  their copy, and compares the two answers.
- **Not tested here:** the connection, NERSC's own `dd`, `tar` and `find`, and the real size.
