# DECISION 2026-12-03: IBUCOV-F binding 3, amendment 3 (the sacct QOS check) is bound, and M‴ is named

**Signed** by the director, 2026-12-03. Joseph may veto it at any time.

**Builds on:**
- DECISION-20261130c: this is the director's.
- DECISION-20261203-ibucovf-binding3-amendment2-bound, and M″ `86f45206daa2211ea31f8979220fa55d6ec47b6e`.
- The GPU repro launch at about 18:59Z (`receipts/…/3befb8b9`). It refused before any write (rc 5): the bound `row_ok`
  required QOS `regular`, and sacct records the CPU pilot 62468058 as `regular_1`. No job was submitted.

## What is bound

`IBUCOV-F-BINDING-3-AMENDMENT-3.md`, sha256 `bcdfdfaaea1af7012392939540b5cf75ea58c734c7e49496fa04eb33091068bf`, as
merged by PR #1692. Its terms stand as written. `row_ok` takes a role:
- **cpu:** QOS exactly `regular` or `regular_1`, and Account `m3246`. This follows `2d-unfolding/ibub/ibub_readout.py:421`
  and the recorded row.
- **gpu:** QOS matching `^(gpu_)?regular(_[0-9]+)?$`, Account `m3246_g` (the recorded spelling, from 60145930), and an
  AllocTRES item matching `gres/gpu=[1-9][0-9]*`. Debug, shared, premium, interactive and any other QOS fail closed.
- Both call sites print the full sacct row, pass or fail, so the first real GPU QOS string gets pinned in the next
  revision.

**M‴ = `523a7d185e1aa8bfe8e121675a1766df25afd4cd`**, PR #1692's merge commit, on `origin/main`. The director re-hashed
these files at M‴ from git objects (sha256 prefixes).

Changed:
- `gpu-bulk/ibucovf_gpu_connect.template.sh` `2513ce52`, and its `.sh` `dd6fbad9`;
- `gpu-bulk/test_ibucovf_gpu.py` `d420f200`, `gpu-bulk/mutants_ibucovf_gpu.py` `d8c2bb4f`.

Unchanged from amendment 2:
- `gpu-bulk/ibucovf_gpu.py` `894f3e35`, `gpu-bulk/make_gpu_driver.py` `a5ff1170`;
- `ibucov_f_connect.sh` `a689b178`, and its template `265e3114`;
- `ibucov_f_remote.py` `697e3099`, `ibucov_f_unit.py` `a2fbf963`, `ibucov_f_jobs.py` `2ab9db70`, `config.json` `b0a70cc3`.

**Evidence, and the director's ruling on it:**
- The test fixtures are recorded rows wherever one exists: the pilot's `regular_1` row verbatim, and the recorded
  `gpu_debug` and `gpu_shared` QOS strings and 60145930's AllocTRES. The GPU-positive QOS strings are **synthetic**,
  because no m3246_g regular row is recorded yet. They are labelled so in the test file. `gpu_premium` is invented,
  as a negative.
- Mutation:
  - **targeted 19/19 killed** on `da8120b9`, covering every changed line (`receipts/binding3-amend3-20261203/
    mutation-gpu-targeted.txt`);
  - **the full 87 was still running at the merge** (60/87 killed, 0 survived, in `mutation-gpu-partial.txt`).
  - The director ruled on 12-03 that the amendment binds on the targeted receipt and the full suite (61 OK), so the
    repro can run tonight. If the full run finds a survivor, the BULK waits for the fix. The repro result stands,
    since every changed path fails closed. The complete log is to follow in a receipts PR.
- Local checks 13/13 at the PR head `4c7397b4`. Hosted record-checks passed at that head before the merge.

## Order

1. `redeploy` to M‴. The deploy at M″ must move, because the repro's deploy check requires M. cov2d fences it.
2. GPU `repro` with `IBUCOVF_PILOT_JOB=62468058`.
3. `fetch-repro`, which prints and checks the GPU job's row under the gpu role.

Each step needs its own launcher sha reviewed by the director, cov2d's fence and fresh ack, the laptop on AC, and the
director's GO. Binding authorizes nothing by itself.

## Disclosure rule

As in BINDING-3: cov2d's condition 3 applies.
