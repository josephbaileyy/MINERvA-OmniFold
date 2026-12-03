# DECISION 2026-12-03: IBUCOV-F binding 3, amendment 2 is bound, and M″ is named

**Signed** by the director, 2026-12-03. Joseph may veto it at any time.

**Builds on:**
- DECISION-20261130c: this is the director's.
- DECISION-20261202-ibucovf-binding3-amendment1-bound: amendment 1 and M′ `d73a9c0aedf6092cb469eec4b295a212fb06f2d0`.
- The re-pilot `62468058`, COMPLETED 0:0 (`receipts/connects-20261202/fetch-pilot-20261203T041251Z/`).

## What is bound

`IBUCOV-F-BINDING-3-AMENDMENT-2.md`, sha256 `16c7974ede501ddf89c4007e55b93de05836f27f4eba273b46ce7ab26ce952d8`, as
merged by PR #1669. Its terms stand as written:
- the GPU `repro` names its CPU pilot explicitly, as `IBUCOVF_PILOT_JOB`, and every other logged pilot must be terminal;
- the pilot and the GPU repro write one job file per submit (`-<UTC>.sbatch`), guarded by `test ! -L` and `test ! -e`;
- every remote call of the fence, pilot, repro and fetch-repro runs under a 180 s local wall (TERM, then KILL 10 s
  later), which signals only its own child.

**M″ = `86f45206daa2211ea31f8979220fa55d6ec47b6e`**, PR #1669's merge commit, on `origin/main`. The director re-hashed
these files at M″ from git objects (sha256 prefixes).

Changed, matching the amendment's table:
- `ibucov_f_connect.template.sh` `265e3114`, and its `.sh` `a689b178`;
- `gpu-bulk/ibucovf_gpu_connect.template.sh` `c958a94a`, and its `.sh` `3607f7e6`;
- `test_ibucov_f_connect.py` `9c6c247d`, `mutants_ibucov_f_connect.py` `387758f4`;
- `gpu-bulk/test_ibucovf_gpu.py` `0abc52ce`, `gpu-bulk/mutants_ibucovf_gpu.py` `2d031260`.

Unchanged from amendment 1:
- `ibucov_f_remote.py` `697e3099`, `ibucov_f_stage_guard.py` `b5533122`, `ibucov_f_remap.py` `2f5ed13a`;
- `ibucov_f_decide.py` `a080e7ac`, `ibucov_f_jobs.py` `2ab9db70`, `ibucov_f_unit.py` `a2fbf963`;
- `ibucov_f_readout.py` `fa0317ec`, `config.json` `b0a70cc3`, `ibucov_f_core.py` `f5534316`;
- `gen_connect.py` `8b970d33`, `make_config.py` `094f0775`;
- `gpu-bulk/ibucovf_gpu.py` `894f3e35`, `gpu-bulk/make_gpu_driver.py` `a5ff1170`;
- `IBUCOV-F-DECLARATION.md` `12da9485`.

tier3-design's independent re-verify at M″ agrees: 22/22.

No protected-read path changed. The deploy at M′ must move to M″ by `redeploy` before the repro, because the repro's
deploy check requires M.

**Evidence:**
- Full mutation runs on the committed tree `33db010a424e11e1a11aafe3b9008b8bb8bbbe01`: connect **186/186 killed**,
  sources unchanged; GPU **71/71 killed**. Both under `nice -n 10` with threads 1. The logs are in
  `receipts/binding3-amend2-20261203/`.
- The first targeted GPU run's survivor `t2-wall-no-kill` is killed by a timing assertion. That log is kept.
- Local checks 13/13 at the PR head `247556d3`. Hosted record-checks passed at that head before the merge.

## Order before the bulk

1. `purge`, expected, since the last purge (2026-12-02T22:23Z) is more than a day old.
2. `redeploy` to M″, after cov2d fences `/pscratch/sd/j/josephrb/ibucov-f-run2/deploy`.
3. GPU `repro` with `IBUCOVF_PILOT_JOB=62468058`.
4. `fetch-repro` with `IBUCOVF_CPU_PILOT` = the committed `fetch-pilot-20261203T041251Z/pilot/`.

If the repro is identical, the bulk runs on m3246_g, with its own connect mode, binding and GO. If it is different, the
bulk stays on CPU, and only by the director's explicit ruling.

Each step needs its own launcher sha reviewed by the director, cov2d's full read-set fence and fresh ack, and the
director's GO. Binding authorizes nothing by itself.

## Disclosure rule

As in BINDING-3: cov2d's condition 3 applies.
