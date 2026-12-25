# The loop tests: their products copied home for the one read

**State:** written and tested on made-up files, not run (loop-tests, 2026-12-25). It authorizes nothing: the copy needs a line in the NERSC plan, the director's GO and cov2d's window.

| File | What it is |
|---|---|
| `copy_remote.sh` | sent to NERSC. It checks the three jobs' marks and lists and hashes every file; only if all pass, it writes one tar to stdout. It writes nothing there |
| `connect_loop_copy.sh` | the launcher, written by `mk_copy.py` from the missed-event test's: another header, output folder and arguments |
| `unpack_loop.py` | here: checks the whole tar against NERSC's log and each product against the pinned lists, then unpacks it and checks every file again |

**What is copied:** the products (86 at most) and the small files that `lp_read.py` reads: `manifest.json`, `rates.json`, `prep/NO-D` if test D stopped, and each job's list and end mark. At most 1.5 GB; about 0.9 GiB is expected. The copies of the inputs and the logs stay at NERSC.

- **When:** after all three jobs have ended, their fetches have been read, and the director has ruled on any failed control or lost run. The copy goes on if a job ended with STOP or FAILED, because the declaration has rules for lost runs. It then shows that mark in its log.
- **What binds the files:** the GO names the sha256 of the three lists `log-first`, `log-trees` and `log-nets/SHA256SUMS`, and the number of products, all from the fetches. The sha256 of every file is compared at both ends.
- **The folder here is closed before the first byte:** the launcher stops unless `/home/agent/ibu-chi-data/loop139-closed` has its own line in `codex-closed.tsv`.
- **Room here:** the launcher stops unless 30 GB are free on this machine right before the copy (the director, 2026-12-25).
- **Only `lp_read.py` opens the products, once.** The programs here show names, sizes and checksums.

**To run,** in this order:

```
bash connect_loop_copy.sh <sha256 of this file> <cov2d window token> results <PW name> <sha256 first> <sha256 trees> <sha256 nets> <number of products> [--check-only]
python3 -I -B unpack_loop.py <OUT> <PW name> <sha256 first> <sha256 trees> <sha256 nets> <number of products>
```

The launcher prints `<OUT>`. The reader's run folder is then `<OUT>/files/<PW name>/run`. If either program stops, nobody repairs or repeats it before the director has answered. If the copy did not end well, `unpack_loop.py` shows the last lines of NERSC's log, because the folder is closed to other programs. **The whole `<OUT>` folder stays out of git:** the repository is public.

- **Generated file:** `python3 -B mk_copy.py --repo <clone> [--check]`. **Tests:** `python3 -B tests/test_loop_copy.py`, half a minute. One test runs `lp_read.py` on made-up products and on their copy, and compares the two answers.
- **Derived from** `missed-event-20261222/copy-home`.
- **Not tested here:** the connection, NERSC's own `dd`, `tar` and `find`, and the real size.
