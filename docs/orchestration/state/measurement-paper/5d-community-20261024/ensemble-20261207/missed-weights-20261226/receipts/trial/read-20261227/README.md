# Reading of the trial of version 2's variations with the missed events' own weights

Job 63991705, fetched once on 27 December 2026. The fetched files hold new results, so they stay on our machine; here are only their checksums and the output of the check.
limitation-resolver ran `unpack.py` and `check_runs.py` from commit 343fab0aa6789f7f1c11b5fa94b270173be7d5c9, on the director's order; ens-build repeats it.

- `check.txt`, `check.json`: the output and verdict of `check_runs.py`. A first call stopped before reading any result, because the clone lacked `copyhome-20261222/files.tsv`.
- `sacct.txt`: the job's time and memory from Slurm's table.
- `unpack.txt`, `fetch-SHA256SUMS.txt`, `read-SHA256SUMS.txt`: checksums of the unpacked and the fetched files.

In the four starting shapes the side file differs from version 2's by at most 6.0e-8 (relative), in the same filled cells. The cause isn't traced. The rules compare the cross
sections, which are identical bit for bit.
