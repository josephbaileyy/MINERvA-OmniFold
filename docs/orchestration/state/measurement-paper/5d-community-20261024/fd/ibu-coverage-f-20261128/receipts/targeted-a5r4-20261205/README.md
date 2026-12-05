# IBUCOV-F amendment 5 rev 4: targeted mutation run (115 bulk + 4 GPU), with the solo rerun

**By** tier3-design, 2026-12-05. This is the first of the two targeted runs the director set as binding condition (1) for amendment 5. **It did not meet the condition:** 2 mutants SURVIVED and 2 were BROKEN. Rev 4.2 answers all four (tests only); its own targeted run is in `../targeted-a5r42-20261205/`.

- **What ran:**
  - every bulk mutant new or changed since `57baea6b` (115, [`a5r4-names-bulk.txt`](a5r4-names-bulk.txt)), dealt round-robin into five shards A–E of 23;
  - the 4 new GPU mutants ([`a5r4-names-gpu.txt`](a5r4-names-gpu.txt)) as shard G;
  - the runner was [`run_a5r4_targeted.sh`](run_a5r4_targeted.sh) (nice 10, BLAS/OMP threads 1).
- **Where:** a separate clean checkout (`~/ibucovf-M4`) detached at `3e3f6827ffdff5c59cf83fb1f59ced93a45b3398`. Pinned files (sha256 at that head):
  - `mutants_ibucovf_bulk.py` `6527d2ff0f3d936f3cc90cd858e03e31e0196bc2d1614e2c77110f4cf545f675`
  - `test_ibucovf_bulk.py` `758235138ffccf881995500a61cf976a44617e367432884e3c4b9b08f37dae18`
  - `mutants_ibucovf_gpu.py` `d8b20f6baffe01a049ed5479a68e99faded766265aad823c839a7b040b8b62a1`
  - `test_ibucovf_gpu.py` `228a64df31ccdf2d5741f308ca832076c88bf492277b20995ea4cd5aaf810187`
  - `ibucovf_bulk.py` `505a2fb016a0da3c3ff8163ff3271098b4864a8df557b4621506fad609401b16`
  - `ibucovf_bulk_connect.template.sh` `a65645a791cb88c9d51ee5f52e3ac6f58ef34b77e90ca0dd981733bfd352cc6c`
- **Rule:** a mutant counts as killed only if every test ran and none was skipped. An import, setup, timeout (3600 s) or mirror failure is BROKEN, not killed. Each shard first runs the unmutated suite as a baseline.
- **Result** (every baseline passed; bulk 77 tests and GPU 93 tests, none skipped):
  - G: 4/4 killed (02:44:37Z to 02:57:05Z).
  - A, C, D: 23/23 killed each.
  - B: 21/23. `t-cancel-confirm` SURVIVED; `b-read-regular` BROKEN (ran -1 of 77).
  - E: 21/23. `t-committed-sd-off` SURVIVED; `t-log-check-off` BROKEN (ran -1 of 77).
  - The shards ran 03:03Z to 10:17Z, most of it at load 30–60 from other work.
- **The solo rerun** of the BROKEN pair ([`run_a5r4_rerun.sh`](run_a5r4_rerun.sh); it refuses unless the 1-min load is under 8 and no other runner is live) started at load 3.4:
  - [`mutation-a5r4-R.txt`](mutation-a5r4-R.txt): baseline passed, then both BROKEN again, each at exactly the 3600 s timeout (10:57:07Z to 12:57:08Z).
  - So the cause is not load. Both mutants turn the FIFO-ledger refusal into a hang in `test_fifo_log_refuses`, and the suite had no per-call wall.
- **Not counted:** BROKEN mutants are never counted as killed.
- The logs are copied verbatim (`mutation-a5r4-{A,B,C,D,E,G,R}.txt`). [`SHA256SUMS`](SHA256SUMS) covers every file here except itself and this README.

It is CITABLE FOR "the rev-4 tests kill 111 of these 115 bulk mutants and all 4 GPU ones at 3e3f6827, with 2 survivors and 2 hangs", and NOT CITABLE FOR the binding gate alone, which also needs rev 4.2's run.
