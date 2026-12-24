# Mutant run 3 at a49b0895 — 97/97 killed

- Command: `python3 -I -B mutants_s3_fetch.py <scratch>/mutants-run3.json` at a49b08958aecc6335b2c6f5a56d0d9ca2572f2f8
  (nice 19, threads 1, `timeout 900`, one process, no NERSC). ops gave its OK for this head at about 23:54Z, with no other slot
  run live. The run script checked that HEAD = ls-remote = a49b0895 and the tree was clean before it started.
- Result: rc 0. Started 2026-12-17T23:55:10Z, ended 2026-12-18T00:02:24Z (7m14s). Baseline `test_s3_fetch.py` rc 0, 86 tests,
  none failed. Mutants: 97/97 killed (fetch 30, unpack 24, connect 37, make 6), including G_MODE_WORLD_WRITE, which the
  director asked for. The runner's clone was clean afterwards. Records: `log.txt`, and `mutants.txt` (the runner's JSON
  record, kept as text).
- One refused attempt came first, at 23:54:57Z (`log-refused-attempt.txt`). The runner refused to overwrite run 2's output
  file in the scratch dir and exited rc 2 before the baseline, so nothing ran. The script was pointed at a fresh output
  file and started again 13 s later, under the same START.
