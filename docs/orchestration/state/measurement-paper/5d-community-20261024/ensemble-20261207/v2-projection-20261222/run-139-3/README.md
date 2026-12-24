# Control 6 again, with the projection program of #2727 (2026-12-23)

**Pass.** `measure` accepts a replay only from its own code. #2727 changed that code (the shares of left-out events are summed directly), so version 1's
projection was replayed at that PR's head, f34eadaec0e59dd1984ea2a2dfb484fef7eba83d. The largest relative difference in the 205 values is 4.4e-16
(limit 1e-9), and the left-out share differs by 0, both as in `../run-139-2/`. It took 63 s and 3.9 GB of memory, on OpenBLAS's Zen kernels with one thread.

It reads version 1's files only. The list of empty bins in `../run-139/empty/` stays in use.
`replay.json.txt` is the record as the program wrote it, and `run.txt` is the log. `run_projection.py` reads the record from this path on main.
