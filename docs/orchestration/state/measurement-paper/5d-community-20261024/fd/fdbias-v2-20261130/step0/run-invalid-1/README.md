# Step 0, launch attempt 1: INVALID (wrong interpreter), 2026-11-30

The bound code (`fdbias_step0.py` sha256 `39e0ea93…`) was launched once under `env -i` with
`PATH=/usr/bin:/bin:/Users/josephbailey/miniconda3/bin`. `/usr/bin` came first, so macOS's system Python 3.9.6, which
has no numpy, ran it in place of miniconda's 3.12.2. It exited rc 1 at `import numpy` (`fdbias_step0.py:35`, the
traceback in `stderr.txt`). That is before C-BLIND and C-PIN. No input was opened, no number was computed, stdout is
empty and no `fdbias_step0.json` exists. `env.txt`'s first line is the same mis-ordered PATH failing to import numpy.

This is a launch error, not a step-0 STOP. The director was told, and a relaunch with miniconda's python3 named by
absolute path waits for the director's word.

`SHA256SUMS` was written by the launch line with stderr merged, so its first line is shasum's own "No such file" for the
absent `fdbias_step0.json`; the other lines check OK.
