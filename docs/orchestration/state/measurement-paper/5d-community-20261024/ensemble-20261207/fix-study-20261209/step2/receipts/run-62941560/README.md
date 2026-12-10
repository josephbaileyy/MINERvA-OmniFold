# Step (ii) run: job 62941560 (fs2_div, QOS debug), the receipt

**What ran.** Job 62941560 ran at M `6e6986db` inside cov2d window `ACK-COV2D-FS2DEBUG-20261210T021537Z`. It was
registered by cov2d at 02:20:09Z and ran 2026-12-10 02:20:53–02:38:00Z, COMPLETED 0:0, 00:17:07 of 00:20:00
(`fetch-stderr-sacct.txt`). The connect log is `../submit-62941560-connect-log.txt`. The fetch was one ssh inside
cov2d window `ACK-COV2D-FS2FETCH-20261210T024801Z` (`FETCH.txt`).

**Integrity.**
- `log/DONE` reads 5 tasks ended, rc 0, analyze_rc 0, pin `6e6986db…`. There is no `log/FAILED`.
- `read/fs2-read.json` hashes to its `log/READ-SHA256SUMS` entry (`553e716c…`).
- The traces in `runs/` stay on pscratch, recorded by `log/SHA256SUMS`.

**The reading, as `read/fs2-read.json` writes it** (declaration §1.3, §2.3; Amendment A1):
- `G0.status` = `HOLDS`: `a_reproduces_rs1` true for both bases against RS1's pinned base `fd9f4b35…`;
  `b_repeat_bitwise` true, `b_files_differing` empty.
- `G1.status` = `READ`. `G1.reading` (bin space, primary) = `INPUT-CROSSING-FIRST`, and `G1.reading_declared` =
  `INPUT-CROSSING-FIRST`.
- Each of `fs2_j1`–`fs2_j3`: `first_bin_space` = `first_declared` = INPUT-CROSSING-FIRST at iteration 0, role `ref`,
  where `refinement`. `J.pass` is true for each pair.
