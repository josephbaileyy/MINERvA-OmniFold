# DECISION 2026-12-05: IBUCOV-F binding 3, amendment 5 (the GPU bulk package, premium QOS) is bound; M5 is named

**Signed** by the director, 2026-12-05. Joseph may veto it at any time.

**Builds on:**
- DECISION-20261130c, which makes this the director's;
- DECISION-20261204-ibucovf-binding3-amendment4-bound: M⁗, the tolerance rule, and the premium-QOS ruling for the
  bulk;
- DECISION-20261124:38–42: an iris read before each GPU binding, and a GPU ledger line.

## What is bound

`IBUCOV-F-BINDING-3-AMENDMENT-5.md`, sha256 `e0109876d7858e7eb6501561d4aff3beb4c4ed9a8f570b67b4f5fa744a470f7d`, at
rev 4.2, as merged by PR #1735. **M5 = `025b0f6936a5dc35421409d3f7abe461cbd0f426`**. The director re-hashed these
files at M5 from git objects (sha256 prefixes), all under `fd/ibu-coverage-f-20261128/gpu-bulk/`:
- `ibucovf_bulk.py` `f24548fe`;
- `ibucovf_bulk_connect.template.sh` `3061f85a`, and the filled `ibucovf_bulk_connect.sh` `79192d7b`;
- `ibucovf_gpu.py` `e03fc849`, and `ibucovf_gpu_connect.sh` `87d7f8f7`;
- `make_bulk_driver.py` `4d350d3b`;
- `test_ibucovf_bulk.py` `0235151c`, which holds 83 tests;
- `mutants_ibucovf_bulk.py` `46945df3`.

## What the package does

- The bulk: 4 GPU jobs, ibucovf_gpu_bulk_1..4, on m3246_g with **premium** QOS, CHARGE_FACTOR 2.
- The cap gate counts the held limits × factor against CAP_GPU_NODE_H = 100: 87.53 node-h held.
- A zero-cost `--test-only -q premium` probe falls back to regular (factor 1) if premium is refused, and records the
  path taken.
- The submit and its records:
  - every directive is on the command line, with SBATCH_* and SLURM_* unset in every remote Slurm call;
  - the submit uses a private, sha-checked copy of the job script;
  - pre-submit squeue and sacct (back to GPU_SINCE) must be empty, with each query's own rc checked;
  - an intent record and a lock prevent a double submit;
  - after the submit, squeue is polled 3 × 5 s and matched exactly on id, name, account, QOS, limit, nodes and gres.
    On a mismatch or no row, this call's own jid is cancelled, the cancel is confirmed through sacct, and the
    connect refuses (the director's 12-04 rulings);
  - before the fetch, the bulk re-checks the smoke live from sacct.
- The fetch records must be committed and clean. Every product's marker, job, deploy and digest is checked before
  bound.json is written.

## Evidence, and the director's ruling on it

- **Reads.** Four rounds by Grok and codex-school2. Round 4 ran under the director's stop rule and returned Grok
  BIND, and codex with four STOP-tagged findings. Under that rule the director found none of the four could accept a
  wrong result. Three were hardened anyway in rev 4.1, and the fourth (the smoke markers) is a stated limit.
- **The director's closure review** of rev 4.1's non-test diff (`3e3f6827..49e6105f`) found it CLEAN.
- **Mutation.**
  - Rev 4 targeted: 111 of 115 bulk mutants, plus 4 of 4 GPU.
  - Rev 4.1: 7 of 7.
  - Rev 4.2, test-only: the two survivors closed with new tests, and the two hang-BROKEN cases closed by run_d's
    900 s per-test wall. Its run killed 4 of 4.
  - **The pre-submit gate still to run at M5:** the 51 bulk and 15 GPU mutants not yet run against the final code,
    in 3 + 1 shards. It gates the BULK SUBMIT only, not the redeploy or the smoke.
  - Accepted residual: rev 4's 115 were not re-run against 4.1's new lines, though every anchor still occurs exactly
    once.
- **GPU balance.** iris 12-05 05:52Z (`receipts/ibucovf-iris-a5-20261205`): m3246_g has 20,196.8 node-h remaining,
  and the premium bulk holds 87.53 (0.43%). The lane-folder `gpu-ledger.tsv` carries the bulk's ledger line.
- **Stated limits** (from the amendment text):
  - the stat-to-submit window;
  - the 900 s fetch wall;
  - the derived squeue %b/%l spelling. The smoke (limit 1:05:00) exercises it first, including the H:MM:SS form,
    and a mismatch cancels the job rather than letting it run unchecked;
  - a job may start in the ~20–35 s before a mismatch cancels it;
  - the smoke-marker gap.

## Order

1. The M5 redeploy: its launcher sha comes to the director, then cov2d's fence and ack, on AC.
2. The smoke, with its fence and ack; then fetch-smoke, which records the first real m3246_g squeue row. If any pin
   must change, the director rules on it from that recorded row.
3. The pre-submit gate run (51 + 15) with 0 survivors or BROKEN, a timeout being rerun alone.
4. The bulk submit, with the director's GO, cov2d's fence and ack, and the 4 ids printed for guard rev 7.
5. Guard rev 7. The NERSC order then continues: P, rev 7.1, U-A, rev 7.2.

Binding authorizes nothing by itself.

## Disclosure rule

As in BINDING-3, cov2d's condition 3 applies.
