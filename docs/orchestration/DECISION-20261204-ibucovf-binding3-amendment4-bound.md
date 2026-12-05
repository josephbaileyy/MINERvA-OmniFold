# DECISION 2026-12-04: IBUCOV-F binding 3, amendment 4 (the tolerance rule for the GPU repro) is bound, and M⁗ is named

**Signed** by the director, 2026-12-04. Joseph may veto it at any time.

**Builds on:**
- DECISION-20261130c: this is the director's.
- DECISION-20261203-ibucovf-binding3-amendment3-bound, and M‴ `523a7d185e1aa8bfe8e121675a1766df25afd4cd`.
- The GPU repro's fetch at M‴ (`fetch-repro`, 5c505900): the products differ from the CPU pilot at rounding level
  only, from reduction order at 64 threads. So the bit-identical criterion is replaced by a stated tolerance, and the
  CPU-against-CPU rerun (option c) is not run.
  <!-- absence-ok: a ruling that option (c) will not be run, not a claim that a result does not exist -->


## What is bound

`IBUCOV-F-BINDING-3-AMENDMENT-4.md`, sha256 `ba82641ab88d02a05b1db58728f84faa8e023b2d7b4364b490e318c8247c996b`, at
rev 3.1, as merged by PR #1707. Its terms stand as written. In short:
- the cross sections must agree within relative `1e-10` (XSEC_RTOL), with `xsec` exactly 2-D, `ks.shape[0]` rows and
  224 columns (ibucov_f_core NX × NY);
- the central controls must hold exactly the 15 pinned leaves, each of its pinned kind, with every `pass` the boolean
  `true` on both sides;
- each declared residual must lie between 0 and its own bound config threshold on both sides;
- two integers must be equal exactly, and every other number must be finite and within `1e-10`;
- duplicate JSON keys, deep nesting, a malformed npz and an empty object anywhere are refused, never matched.

The pin judges only the `central_G18` repro.

**M⁗ = `ffda35715caeb75f6745239ea51172bd4c660da6`**, PR #1707's merge commit, on `origin/main`. The director
re-hashed these files at M⁗ from git objects (sha256 prefixes).

Changed since M‴:
- `gpu-bulk/ibucovf_gpu.py` `b546dedb`;
- `gpu-bulk/ibucovf_gpu_connect.sh` `e3d9eb43` (the GPU_SHA pin only; the template is unchanged at `2513ce52`);
- `gpu-bulk/test_ibucovf_gpu.py` `acbb551a`, `gpu-bulk/mutants_ibucovf_gpu.py` `049f220a`.

Unchanged from amendment 3:
- `gpu-bulk/make_gpu_driver.py` `a5ff1170`;
- `ibucov_f_connect.sh` `a689b178`, and its template `265e3114`;
- `ibucov_f_remote.py` `697e3099`, `ibucov_f_unit.py` `a2fbf963`, `ibucov_f_jobs.py` `2ab9db70`,
  `ibucov_f_decide.py` `a080e7ac`, `config.json` `b0a70cc3`.

## Evidence, and the director's ruling on it

- **Reads.** Rounds 1 and 2 used two model families each; round 3 was codex-school2's closure check
  (gpt-6.2-sol, under `reads/amend4-20261204/`). Round 3 returned "DO NOT BIND" on rev 3 for one BLOCKER that rev 3
  itself introduced: an unexpected empty object on one side added no leaf. Rev 3.1 fixes it, and also pins the
  column count and catches EOFError/BadZipFile.
- **The director's review in place of a fourth round.** The rev 3.1 code diff (`4e45b9f9..1689b2e0`) is small: one
  `_leaves` branch, one column check, the except tuple and the connect's GPU_SHA pin. The director read it in full
  and found it CLEAN. Under the read cap (at most four rounds) this review stands in for round 4.
- **Mutation.**
  - On rev 3 (`4e45b9f9`): targeted 59 of 59 killed, in three shards.
  - On rev 3.1: the five r31 mutants, 5 of 5 killed. The first attempt refused at its baseline, because the mirror
    lacked `ibucov_f_core.py`. Commit 62c438c3 adds it to the runner's BOUND list, and the refused log is kept,
    labelled.
  - Receipts are under `receipts/binding3-amend4-20261204/`. The VOID disk-full run and the SUPERSEDED rev 2 run are
    kept and labelled, and count for nothing.
- **Accepted limits.** These are listed in the amendment text, and the director accepts them: native byte order,
  nonzero-exit scoring, kills by message, receipt-derived figures, the stdout-only traceback check, no direct
  signed-zero, subnormal or complex cases, the derived Driver pair, and empty metrics on structural refusals.
- **Local checks** passed 13 of 13 at the PR head `77bd0a9c`, and the hosted record-checks passed at that head before
  the merge.

## What follows from it

1. **The local re-judgment at M⁗ is done.** It ran on the committed CPU pilot and GPU repro products, at a clean
   detached checkout, with no NERSC contact, and its output was committed before it was read. Its verdict is
   **repro within tolerance, rc 0**, so under this amendment the GPU route is open: the bulk may run on m3246_g. The
   record is `fd/ibu-coverage-f-20261128/receipts/rejudge-a4-20261204T153524Z/`, on its own receipts PR.
2. **The full 146-mutant run at M⁗** gates the bulk SUBMIT. Any survivor or INVALID holds the bulk until it is fixed.
   It does not gate amendment 5's read.
3. **Amendment 5 (the bulk package)** is built on M⁗ and is reviewed and bound separately.

## Ruled today for amendment 5: the premium QOS

Joseph asked on 12-04 why IBU coverage takes so long. The bulk's largest unknown is the regular GPU queue wait, about
0.5–2 days. So the director rules that the **IBUCOV-F bulk alone** uses `-q premium`:
- **Precedent superseded for this job only.** Earlier Joseph-era authorizations said "never premium", for example
  `AUTHORIZATION-20261015-2d-closeout-stageC-production.md:82` and
  `DECISION-20261025-joseph-scope-5d-fake-data-test.md:38`. Amendment 5's text cites every such line found by
  `git grep`. Joseph is informed and keeps his veto.
- **The charge.** Under premium the bulk charges about 70 GPU node-hours expected, and 87.6 at the held limits,
  against 27,488 remaining on m3246_g (iris, 2026-11-24, `fd/iris-20261124/iris.out`), so the v2 margin stays clear.
  The NERSC policy page (fetched 2026-12-04) gives a charge factor of 2 until a project has used 20% of its allocation
  on premium; m3246_g has no premium use.
- **What amendment 5 must contain:**
  - `CHARGE_FACTOR` {premium: 2, regular: 1}. The cap gate counts the held limits × factor against
    `CAP_GPU_NODE_H = 100`; anything over refuses, with no raise.
  - The fetch's QOS check pins exactly `gpu_premium` or `gpu_regular`, according to the recorded QOS path. No real
    premium row is recorded, so the `gpu_premium` fixture is labelled invented and the check fails closed. If the
    first real row differs, it is committed and a one-line pin update is ruled from it.
  - The smoke connect runs a zero-cost `sbatch --test-only -q premium` of bulk job 1, and records `qos-path.txt`. If
    premium is refused, the bulk falls back to regular with factor 1 and the `gpu_regular` pin, with no further
    ruling, and records the path taken.
  - Tests for the cap boundary at both factors, for both paths end to end, and for the fail-closed QOS cases, with a
    mutant for each gate line.

## Order

Binding authorizes nothing by itself. Each NERSC step needs:
- its own launcher sha, reviewed by the director;
- cov2d's fence and a fresh ack;
- the laptop on AC;
- the director's GO.

## Disclosure rule

As in BINDING-3, cov2d's condition 3 applies.
