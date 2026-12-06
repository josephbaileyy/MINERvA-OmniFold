IBUCOV-F rev 4.4 targeted run (2026-12-06), test-only change at 67e466a0 (parent M6 6eff18d0).
Kills the 3 survivors of the Delta gate array 25018620 (minerva-lib, acc2ffb3): b-merge-jobmap-off,
t-bulk-qos-arg, t-gpu-qos-any. test_ibucovf_bulk.py 7141f877 -> 381d7e6b (rev44-tests.diff); runner
mutants_ibucovf_bulk.py f2565daa; no code byte changed. Director GO for the edits and the run.
Laptop, one lane, nice 10, BLAS/OMP threads 1, load1 11.40 at start.
  suite-stdout.txt    python3 -I -B test_ibucovf_bulk.py: Ran 86 tests, OK (rc 0)
  mutants-stdout.txt  python3 -I -B mutants_ibucovf_bulk.py b-merge-jobmap-off t-bulk-qos-arg t-gpu-qos-any: 3/3 killed (rc 0)
  run-log.txt         start, load, free space, rcs and end times
