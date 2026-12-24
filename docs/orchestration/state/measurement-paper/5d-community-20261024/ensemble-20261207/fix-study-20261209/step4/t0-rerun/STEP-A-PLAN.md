# Fix study step (iv), step A: the T0 package at main for the B re-smoke and the C full run (tier3-design, 2026-12-14)

**Ruling:** DIR-RULING-FIXSTUDY-RELEASE-20261214, item A ("T0 package refresh at main").
**Consumer:** power-predicate, which generates the fleet T0 driver `connect_fs4_t0.sh` from this file. It took
these answers on 2026-12-14 (M=012d9cc6, pins from `git show M:`) and never chains the smoke into the full run.
**Study owner:** the limitation-resolver lane.

**Re-pinned 2026-12-16 at M = `c235a9d139955c2219603e7d44bb41c2f09b901a`** (the merge of #2225, the T0 GPU re-bind,
DIR-ORDER-T0-GPU-REBIND-20261215). Of the 15 pinned files, only `nd-unfolding/sbatch_fs4_t0.sh` changed against
012d9cc6: `7d31a1f9…` became `b5db39b979ee4146e89eabec18541971a386b3b25956b2eb152d9a7e93f4df0e`. The other 14 are byte-equal
(`receipts-c235a9d1/byte-compare-vs-012d9cc6.txt`, `receipts-c235a9d1/pins-at-M.txt`). The 012d9cc6 text below stays
as the record of the first pin. Where it says M, read c235a9d1, except in the byte compare against 12e811f2. §8 at the
new M is in §8b.

This file runs nothing and authorizes nothing. Every NERSC step still needs its own director GO, a cov2d window and
cov2d's fence at M. Every sha below was computed by a command at M; the receipts are in `receipts-012d9cc6/`.

## 1. M, the deploy commit

**M = `012d9cc6554d6af69a49a1ec621746a7c1932c31`**, origin/main at 2026-12-14T10:4xZ. Later main commits up to
b5fe55b1 changed no byte under `nd-unfolding/` or `setup_salloc_env.sh`.

The fix itself is #2011, merge `12e811f26`. It carries the T0 fix for job 62963719: the staged F-null ratios, the
16-row smoke on 2 nodes, host-placed steps, the barrier and STOP propagation. On every file the deploy runs, M is
byte-equal to that merge, with three exceptions:

| file | change since 12e811f2 | effect on a T0 row |
|---|---|---|
| `estimator_stability_probe.py` | 53851c9a (#2119): the gate writes `log/STOP` once and whole, by hard link | **Wanted.** T0 runs 8 concurrent gates per node and propagates STOP across nodes, which is the race this fixes. |
| `fs4_readout.py` | 63612ee7: the wording of one refusal message | Wording only. |
| `s5c_unfold.py`, `s5n_pseudo.py`, `s5c_pseudo.py` | KNOWN_ISSUES 113: `mark_replica`, `completeness_weights` | **Byte-identical for every T0 row.** See below. |

Why KNOWN_ISSUES 113 leaves T0 rows byte-identical:
- `completeness_weights(d)` returns `d["w_truth"]` unless `COMP_KEY` is present.
- Only a bootstrap replica gets `COMP_KEY`, through `mark_replica`, from `s5n_pseudo.bootstrap_replica` or
  `s5c_pseudo.run_bootstrap`.
- The queue regenerated at M holds no bootstrap row. All 54 `--pairs=` rows (52 distinct values) are `-:<jitter>`
  (bootstrap `-`), and no row names `--bootstrap-seeds` (`receipts-012d9cc6/queue.txt`).

Unchanged between 12e811f2 and M, by byte compare:
- `setup_salloc_env.sh`
- `sbatch_fs4_t0.sh` (sha256 `7d31a1f9…`)
- `fs4_t0_entry.py`, `fs4_t0_queue.py`, `fs4_t0_queue.sha256`
- `fs4_manifest.py`, `sbatch_fd_stab.sh`
- `s5e_candidate.py`, `s5p_nullexp.py`, `s5p_numerics.py`

The full pin table at M is in `receipts-012d9cc6/pins-at-M.txt`. The driver regenerates it from `git show M:<file>`,
which is the authority.

**Why not 12e811f2:** it lacks #2119's STOP-race fix in the bound gate that T0 runs concurrently.
**Why not a later main:** any later M needs this file's checks redone (the queue sha256s, the suites, the byte compare
above) before cov2d fences it.

## 2. Roots

| root | path |
|---|---|
| OUT | `/pscratch/sd/j/josephrb/fs4-20261210b` |
| D | `$OUT-deploy` |

- **OUT is bound in code:** `fs4_t0_queue.py:257` `ROOT = "/pscratch/sd/j/josephrb/fs4-20261210b"`, and
  `fs4_t0_queue.sha256` is made at that root. It was named by the T0 fix (ruling C, `t0-fix/README.md`) and has never
  been created: no receipt names a run there.
- **Do NOT reuse `fs4-20261210`.** Its deploy is at the old M `ce85acbe…` (#2011's fixes absent), and its `log-smoke/`
  and `log-full/` exist. The job refuses an existing log.
- **The deploy refuses** if OUT or D exists (exit 3), as C1 did on 12-10.

## 3. Job names and family

- **Smoke:** `fs4_t0_smoke`. **Full:** `fs4_t0_full`, the 12-10 names. They are given by `sbatch --job-name`; no code
  binds them.
- **Family:** `fs4_`. cov2d must re-fence at the new M and list the job names in the window's FAMILIES argument
  (window guard rev 13). The 12-10 ack covered the old M only.
- Ask cov2d for one window per mode: deploy+queue, smoke, then full.

## 4. B's scope: C1 + C2 + C3, fresh

1. **C1 DEPLOY** (0 node-h):
   - clone, checkout M, check `HEAD==M` and that M is an ancestor of origin/main;
   - `sha256sum` of the pin table, checked against `git show M:` locally;
   - writes D only.
2. **C2 QUEUE + PRE-CHECK** (0 node-h, no submission):
   - run `fs4_t0_queue.py --root "$OUT" --out "$OUT"` under `setup_salloc_env.sh`;
   - `sha256sum -c "$D/nd-unfolding/fs4_t0_queue.sha256"`: **15 files OK** (it was 13 on 12-10);
   - the input pins of §7;
   - creates OUT only.
3. **C3 SBATCH SMOKE.** See §5.

A C3-only run on a refreshed old deploy is not possible: no deploy exists at M, and the old OUT has logs.

## 5. QOS, time and CAP_LEFT: the T0 fix's ruling-C terms, not the 12-10 first plan's

The figures quoted to me (smoke 1 node, CAP 0.35; full CAP 4.2) are from the 12-10 plan **before** #2011. They are
superseded.

**Smoke (B):**
- Header: `debug`, `--nodes=2`, `00:30:00` (`sbatch_fs4_t0.sh:4-6`). The mode wants debug and 00:30:00.
- Arguments: `smoke "$D" "$M" "$OUT" 0.60 /pscratch/sd/j/josephrb/pv-ladder-20261024/products/L-5D-PV_e_closure_nuwro.npz`.
- **CAP_LEFT 0.60** (0.30 node-h per node, the director's 2026-12-10 ruling).
- Expected charge: 0.33–0.39 node-h.
- Ceilings: the gate's 0.60 and the TimeLimit's 1.0 node-h.
- Readback must show JobName=fs4_t0_smoke, QOS=debug (or debug_*), NumNodes=2, TimeLimit=00:30:00. On a mismatch:
  scancel and STOP.

**Full (C):**
- `sbatch --qos=regular --nodes=8 --time=0:45 … full "$D" "$M" "$OUT" 4.0 regular 00:45:00`.
- **CAP_LEFT 4.0** (0.5 node-h per node).
- Expected charge: 2.2–2.5 node-h, repriced from the smoke.
- Ceilings: 4.0 by the gate and 6.0 by the TimeLimit.
- Readback must show JobName=fs4_t0_full, QOS=regular, NumNodes=8, TimeLimit=00:45:00.

**Re-pricing at M: no change.** No per-unfold code changed (§1), and the gate's `project()` is unchanged; #2119 only
changed how STOP is written. The T0 fix's fits still hold:
- smoke: 1080 + 300 + SECONDS(T0) ≤ 1800;
- full: 1800 + 600 + SECONDS(T0) ≤ 2700.

**The repricing gate stays between B and C** (`t0-fix/README.md`, ruling C):
- price each full shard from the smoke's measured per-family rates;
- if 1.4 × the total exceeds 4.0 node-h, or any node projects above 0.5 node-h, the full run returns to the director. Superseded 2026-12-16: the director's DIR-RULING-T0-FULL-PRICING-20261216 raised this to 1.4 × total ≤ 5.5 node-h. Per node 0.5, the TimeLimit 6.0 and CAP_LEFT 4.0 are unchanged; the gate prices lanes only, and C3 rows use the smoke's slowest C3 rate. Where it lands: power-predicate's PR #2251 (`fs4-t0-fleet-20261214/connect_fs4_t0.sh`, `reprice_t0_full.py`).

**The GOs stay separate:** smoke GO → the repricing commit → full GO.

## 6. C's preconditions

1. B's PASS:
   - `log-smoke/DONE`, and `log-smoke/READOUT` rc 0 (AMENDMENT-1 §A.3);
   - the fetched receipt committed;
   - the repricing commit of §5.
2. **P1: no re-run is needed before B. C needs none unless it starts after 2026-12-24.**
   - P1 (#1966, run 2026-12-10T16:12Z) found 110/110 EQUAL: S REUSE 52, B REUSE 18, C3 REUSE 40.
   - Ages from its own fstat records (O_NOATIME, so its reads moved no atime). The oldest atime is 2026-11-05T10:18Z
     (S and B) and 2026-11-26T00:36Z (C3). An 8-week atime purge therefore reaches no reused product before
     **2026-12-31**.
   - The full run's manifest and readout read and digest-check every reused product anyway (CHAIN-PLAN 12-10, "the
     other 105 are read by the full run's manifest"). A purged or changed product fails C closed. It does not
     silently pass.
   - If C has not started by 2026-12-24, re-run P1 first (zero-reserve read, its own window and GO).
3. A cov2d fence at M, and a window whose FAMILIES lists `fs4_t0_full`.

## 7. Input pins: unchanged

These are bound in the queue rows at M: `queue.tsv` `--expect-npz-sha256` and `--expect-bkg-sha256`, checked again by
C2.

| input | sha256 |
|---|---|
| `/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/of_inputs_5d.npz` | `07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f` |
| `/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/bkg_dump.npz` | `2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955` |
| F0b, `/pscratch/sd/j/josephrb/pv-ladder-20261024/products/L-5D-PV_e_closure_nuwro.npz` | `fff9030e7fd63c538b27c58f2a35417b5d28c3d2f6de2880219b181812215182` (the same digest is pinned in `pv-ladder/build_cmodel5d.py:59`) |

- `ratio-relocation.json`: sha256 `827679e2…`, unchanged since #2011. It maps the 4 staged F-null rho files from
  cov2d's `fs4-stage-nullsF-20261210` receipt (c56674d6).

## 8. Checks at M on the fleet (receipts-012d9cc6/)

- **Queue:** `fs4_t0_queue.py --root …/fs4-20261210b` gives rc 0, 117 rows, a 16-row smoke [8, 8], shards
  [13, 13, 13, 13, 12, 12, 12, 13].
- **Committed queue sha256s:** `sha256sum -c fs4_t0_queue.sha256` gives 15/15 OK.
- **Suites** (miniconda python on PATH, nice 19, BLAS=1, in a git-archive copy of M):

| suite | tests | result |
|---|---|---|
| `test_fs4_t0` | 78 | OK |
| `test_fs4_readout` | 121 | OK |
| `test_estimator_stability_probe` | 118 | OK |
| `test_fs4_t0_queue_opens` | 11 | OK, in a git checkout at main b5fe55b1 (it needs `git ls-files`; nd-unfolding there is byte-identical to M) |

- **Fleet note:** the job-script tests call bare `python3`. With `/usr/bin/python3` first on PATH they refuse with rc 7
  ("lacks lightgbm/scipy"), as in VM-PARITY-20261209.

## 8b. Checks at the re-pin M = c235a9d1 (receipts-c235a9d1/)

- **Pins:** `receipts-c235a9d1/pins-at-M.txt` lists 15 rows from a git archive of M. Against 012d9cc6, only
  `sbatch_fs4_t0.sh` differs (`receipts-c235a9d1/byte-compare-vs-012d9cc6.txt`).
- **Queue:** `fs4_t0_queue.py` and `fs4_t0_queue.sha256` are byte-equal to 012d9cc6, so §8's queue (117 rows, smoke
  [8, 8]) and its 15/15 sha256s carry over unchanged.
- **Suites:** M's tree `e493c7dd…` is the tree of the director's trial merge a92d1a5c. There: test_fs4_t0 83 OK,
  test_check_login_pins 27 OK, check_login_pins OK (fs4-t0-fleet-20261214 FROZEN at login-pins.txt:22), gen_check OK
  (director, 2026-12-16). Hosted record-checks passed at the PR head db1b7c85 (run 49703046823). test_fs4_readout,
  test_estimator_stability_probe and test_fs4_t0_queue_opens, and the files they test, are byte-equal to 012d9cc6
  (git diff empty), so §8's results carry over.
- **Job script, new behaviour** (#2225):
  - the smoke accepts QOS `gpu_debug` (full mode's GO names `gpu_regular`);
  - `T0_LANES` is 1 to 8 (unset means 8, empty refuses);
  - `--gres=none` on both srun lines;
  - env.log records the lanes and MemTotal.
  The GPU submit override (`-A m3246_g -C gpu --gpus-per-node=4`) is login side: power-predicate's refill of
  fs4-t0-fleet-20261214 at this M. The smoke GO waits on its shas and runs after 17T06:00Z.
- **Disclosed:** the host check ignores srun's exit status when stdout matches, a pre-existing behaviour: KNOWN_ISSUES
  KI-136 (owner tier3-design, due 2026-12-20).

## 9. Open for the director (defaults apply unless ruled otherwise)

- (a) **M:** 012d9cc6 (default), or 12e811f2. My recommendation is 012d9cc6, for §1's STOP-race reason.
- (b) **P1 before C:** none unless C starts after 2026-12-24 (default).
- (c) **The NERSC-status curl:** an operator step outside the driver (default, as power-predicate proposed).
