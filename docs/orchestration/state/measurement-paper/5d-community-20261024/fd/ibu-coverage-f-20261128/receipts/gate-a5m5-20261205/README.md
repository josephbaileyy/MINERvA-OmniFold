# IBUCOV-F amendment 5: the pre-submit mutation gate at M5 (IN PROGRESS)

**By** tier3-design, 2026-12-05/06. **Status: IN PROGRESS.** The resumed shards' logs and the final count are added in a later commit. Until then this records the scripts, the names, the first pass and the stop.

- **Scope** (the director's narrowed gate):
  - Bulk: the 51 mutants in no targeted set ([`a5-remainder-bulk.txt`](a5-remainder-bulk.txt)).
  - GPU: the 15 mutants in `ibucovf_gpu.py` code changed after M'''' that rev 4's targeted run did not cover ([`a5-remainder-gpu.txt`](a5-remainder-gpu.txt)).
  - Both ran at M5 `025b0f6936a5dc35421409d3f7abe461cbd0f426` in the clean checkout `~/ibucovf-M5`, nice 10, BLAS/OMP threads 1.
- **First pass:** [`run_a5_m5_gate.sh`](run_a5_m5_gate.sh), sha256 `090e8f1a…`; 3 bulk shards and 1 GPU shard.
  - GPU: `end 2026-12-05T21:36:48Z: 15/15 killed` ([`mutation-a5m5-pass1-G.txt`](mutation-a5m5-pass1-G.txt)).
  - Bulk: 21 of 51 killed, 7 in each shard ([`mutation-a5m5-pass1-A.txt`](mutation-a5m5-pass1-A.txt), `-B`, `-C`). None survived and none was BROKEN.
- **Stop at the 25 GB floor:** the disk watch printed `DISK LOW: 24 GB free at 2026-12-05T23:22:40Z` ([`disk-watch-pass1.txt`](disk-watch-pass1.txt)).
  - The three bulk runners and their test children were stopped by kill -TERM on their pids at 23:25:38Z. The mutant each shard was running then has no result, and is in the resumed set.
  - The stopped runs left three temp copies of 680 KB each, kept as the director asked: `$TMPDIR/tmp0zvs52ge`, `tmpgp7aq3wh` and `tmpqk1er33u`.
  - The gate's own footprint was those 3 × 680 KB, so the drop in free space came from elsewhere on the machine.
- **Resume** (the director's option (a) and GO): [`resume_a5_m5_gate.sh`](resume_a5_m5_gate.sh), sha256 `08b57f7732c6ec1b50c2fce1013bd1a59ef78b08ebe203dd800a4f1030d2cc0a`. Its diff against `run_a5_m5_gate.sh` is [`resume-vs-gate.diff`](resume-vs-gate.diff).
  - It runs the 30 bulk mutants not yet killed ([`a5m5-left-bulk.txt`](a5m5-left-bulk.txt), sha256 `918864b7…`).
  - It refuses unless there are exactly 30 names, each one in the 51, and none already killed.
  - It waits until free space is at least 27 GB, the 1-minute load is under 12 and no mutation runner is live. Then it launches 3 shards and stops them by pid if free space falls under 25 GB.
  - It started at `2026-12-06T00:30:41Z` (free 28 GB, load 5.97; 10 mutants per shard).
- **Rev 4.3 and option A1:** the director kept this M5 gate for rev 4.3 on one condition: every gate anchor must occur exactly once, unchanged, at M6. See [`../targeted-a5r43-20261205/`](../targeted-a5r43-20261205/), where the result is 66/66 OK and the negative control is flagged RERUN.
- [`SHA256SUMS`](SHA256SUMS) covers every file here except itself and this README.

It is NOT YET CITABLE for the gate's result. The bulk submit stays gated until this receipt reads 66/66 killed with 0 SURVIVED or BROKEN.
