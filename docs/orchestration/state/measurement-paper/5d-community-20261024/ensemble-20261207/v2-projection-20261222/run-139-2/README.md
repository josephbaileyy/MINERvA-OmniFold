# Control 6 again, with the projection program of #2716 (2026-12-23)

**Pass.** `measure` accepts a replay only from its own code. #2716 changed that code, so version 1's projection was replayed on main
cb7ff0b3d43e12452163be3a506fbefee0b24248. The largest relative difference in the 205 values is 4.4e-16 (limit 1e-9), and the left-out share
differs by 0, both as in `../run-139/`. It took 43 s and 3.9 GB of memory, on OpenBLAS's Zen kernels with one thread.

It reads version 1's files only. The list of empty bins in `../run-139/empty/` doesn't depend on the code's sha256 and stays in use.
`replay.json.txt` is the record as the program wrote it, and `run.txt` is the log.
