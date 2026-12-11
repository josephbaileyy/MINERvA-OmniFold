# The refree leg's measurement readout (ENSEMBLE §6, 2026-12-11)

This is the readout that ENSEMBLE-DECLARATION.md §6 asks of the reference-free pilot leg under "What it measures":
each writer's GPU-account seconds_unfold and step elapsed, the time to write a column and a side file, and the peak
RSS. The leg's verdict is separate. The director ruled the submit PASS on 2026-12-11
(`../refree-leg-20261210/receipts/submit-verdict-20261211.txt`, merged in #2069). The director confirmed that §6 :694
is this readout's scope.

Status: **readout COMPLETE (2026-12-11).** All 8 RUN records are read, each with verdict PASS. The pilot leg is the last step
that §7 item 5 names for the wrapper's reference-free mode, after its tests and a read.

## Results (`readout.txt`, at 7d99ca39)

All 8 members use writer `s5p_numerics` at float32: r1–r4 in main 63016699 and repeat 63016700.
- r1 is the 139 central (`data_b-_j-`) and r2 a 139 set-A replica (`data_b1_j101`), both in the reproduction mode.
- r3 and r4 are `data_b51_j151` on 139 and 135, in the reference-free mode.

| quantity | min | mean | max |
|---|---|---|---|
| seconds_unfold | 684.078 | 698.874 | 720.823 |
| seconds_producer | 702.029 | 716.866 | 738.846 |
| step elapsed (sacct ElapsedRaw, s) | 755 | 774.875 | 792 |
| seconds_write_column | 0.295 | 0.302 | 0.318 |
| seconds_write_side (the `.union.npz` side file) | 0.005 | 0.005 | 0.006 |

- **Peak RSS:** the largest run.json `peak_rss_kib` is 24262328 KiB (repeat r3), and the largest sacct step MaxRSS is
  24733404K (repeat r4). Both are within the 56G step limit. r1, the central, peaks lower (17327628 and 17448396 KiB).
- **Mode:** reference-free members average 700.361 s of seconds_unfold; reproduction members average 697.387 s.
- **Against pilot-c:** pilot-c's m1-float32 (the same writer and dtype, on 135, in the reproduction mode) measured
  seconds_unfold of 693.575 s (main) and 715.065 s (repeat). Column writes took 0.3005 s and 0.3010 s, and side-file
  writes 0.0051 s and 0.0052 s. The refree mean over pilot-c's mean is 0.9923.

So the reference-free mode costs the same as the reproduction mode, within the spread between runs, and the same as
pilot-c's measured m1-float32. §7 item 1 re-derives the arrays' rates from the pilot's measurements; these are
the reference-free members' measurements.

## How it is read

    python3 readout_refree.py <refree submit fetch s.out> <pilot-c submit fetch s.out>

`readout.txt` is that command at commit 7d99ca39 on a clean tree, from the repo root. Its inputs are:
- `../refree-leg-20261210/receipts/fetch-submit-20261211T182158Z/s.out` (sha256 04c918f9…, cov2d's OUT, committed
  unread);
- `../pilot-c-run-20261209/submit-fetch-20261210T093229Z/s.out` (sha256 fdfef4ea…).

The script fails closed: exit 2, with nothing on stdout. This is the director's rule of 2026-12-11: never a partial
table. It refuses when:
- any run.json lacks a field, or has a field of the wrong type (a number that is not finite, negative or a bool);
- the verdict is not PASS;
- there are not exactly the 8 RUN records main/r1–r4 and repeat/r1–r4, each once;
- any `== FILE` body does not match the sha256 and byte count in its header;
- a record's sacct step is missing, not COMPLETED 0:0, not named after the attempt, or in the other pass's job;
- pilot-c's main or repeat m1-float32 record fails the same checks.

It builds the whole table before it prints anything.

## Evidence

- `test_readout_refree.py`: 13 tests, each running the real script as a subprocess. Every refusal case asserts rc 2
  and an empty stdout. These cover each missing field in two records, 7, 6 and 9 records, a duplicate, a body/header
  mismatch, bad values, NaN, sacct missing/failed/renamed/no MaxRSS, and the wrong job. One test runs the script on
  the two committed fetch OUTs. Its expected values come from a separate parse of the s.out, not from this script.
  `tests-at-head.txt` records the result at 7d99ca39.
- Five mutants, checked in a scratch copy before commit, were each killed by the synthetic tests:
  - the exact-8 check removed;
  - one field dropped from the required set;
  - the verdict check removed;
  - a line printed before the checks;
  - the sha256 check removed.
