# IBUCOV-F amendment 5: the pre-submit mutation gate at M5 (COMPLETE: 66/66 killed)

**By** tier3-design, 2026-12-05/06. **Status: COMPLETE.** All 66 gate mutants are killed (51 bulk, 15 GPU), with 0 SURVIVED and 0 BROKEN in the final count. See **Gate verdict** at the end.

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

## Gate verdict (2026-12-06): 66/66 killed

- **The laptop resume did not finish.** It printed `DISK LOW: 23 GB free at 2026-12-06T00:46:41Z; stopping the shards` and `resume rc=5`. Its three shard logs (`mut-a5m5r-{A,B,C}.txt`) were empty, so it has no results. The director then moved the 30 to Delta.
- **Bulk, 51:**
  - Laptop, 21 killed: the first pass above, at M5, 7 per shard.
  - Delta, 30 (the names in `a5m5-left-bulk.txt`, `918864b7`):
    - Run at M5 `025b0f69` with runner `46945df3`. Delta's staged copies: test file `0235151c` (= M5), `ibucovf_bulk.py` `f24548fe`, connect template `3061f85a`.
    - minerva-lib's array job 25018620, 15 tasks × 2 names, all COMPLETED 0:0.
    - Fetch committed before reading at `209283d6`. The 15 gitignored `runner.out` files were then force-added at `acc2ffb3f1abecedc928a95b2db36ca8dbb27bc2` (branch `lane/delta-probe-20261206`), byte-identical to the SHA256SUMS committed at the fetch. tier3-design re-hashed all 15: 0 mismatches.
    - Each task's baseline: `baseline suite passes (Bulk, BulkRev2, BulkDriver, 83 tests, none skipped)`, the laptop's M5 line.
    - Result: 27 killed, 3 SURVIVED (`b-merge-jobmap-off`, `t-bulk-qos-arg`, `t-gpu-qos-any`), 0 BROKEN.
  - Delta counts under the director's rule: a clean Delta baseline of the same suite, plus a cross-platform control. Pilot job 25017838 (minerva-lib, `d006f70e`) re-killed 3 laptop-killed mutants: `b-smoke-out`, `b-staged-size-off`, `b-steps-touch`, `3/3 killed`.
  - The 3 survivors are missing assertions; none is equivalent (analysis accepted by the director). Rev 4.4 adds test-only assertions:
    - Test file `7141f877` → `381d7e6b`, at `67e466a0e243b58ddb6c43bc0323bcc08bf4b48f` (parent M6 `6eff18d0`). No code byte changed.
    - Run on the laptop, runner `f2565daa`: suite `Ran 86 tests … OK` and `end 2026-12-06T08:36:37Z: 3/3 killed`.
    - See [`../targeted-r44-20261206/`](../targeted-r44-20261206/).
  - tier3-design checked the sets: laptop 21 ∪ Delta 30 = `a5-remainder-bulk.txt` (51), with no overlap.
- **GPU, 15:** `15/15 killed`, laptop first pass. The killed set equals `a5-remainder-gpu.txt`.
- **Binding** (director): the code bound for the bulk stays M6 `6eff18d0`, with the deploy unchanged and no redeploy. Test `381d7e6b` is the suite the 3 survivors were killed against. The earlier kills stand, because adding tests can only kill more. The director's rebinding note records this.

The bulk submit's mutation gate is satisfied.
