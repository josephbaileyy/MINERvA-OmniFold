# Reading of the full job of version 2's variations with the missed events' own weights

Job 63997134 (four parts, 172 runs), fetched once on 27 December 2026. The fetched files hold new results, so they stay on our machine; here are only their checksums and the output of the check.
limitation-resolver ran `unpack.py` and `check_runs.py` from commit 343fab0aa6789f7f1c11b5fa94b270173be7d5c9 on the director's order; ens-build runs the same check separately.

- `check.txt`, `check.json`: the output and verdict of `check_runs.py`.
- `sacct.txt`: each part's time and the largest memory, from Slurm's table.
- `unpack.txt`, `fetch-SHA256SUMS.txt`, `read-SHA256SUMS.txt`: checksums of the unpacked and the fetched files.

NormDISCC_0 and NormDISCC_1 have the same cross section. That was already so in version 2: the match found that neither changes the missed events' weights, and both have the same truth weights.
