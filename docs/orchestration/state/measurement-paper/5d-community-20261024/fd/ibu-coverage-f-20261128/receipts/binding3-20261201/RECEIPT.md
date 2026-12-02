# IBUCOV-F BINDING-3 package: tests, mutation campaigns, reviews (2026-12-01)

The package at the merge `97d8fb33a` (tree equal to `7e308d86c`). The campaigns ran under the director's GO, each at
nice 19 under `caffeinate -i` with the thread caps at 1, unless noted.

## Sources (sha256)

| file | sha256 |
|---|---|
| `ibucov_f_remote.py` | `697e309906203912e49533217cbae4503cba052b8d47af96b47a739eec784892` (byte-exact, rev 4's measured helper) |
| `ibucov_f_stage_guard.py` | `b5533122a29cda8ef45ea36c6754d92bdf44852a27cc8144ebd9893f2ede90c8` |
| `ibucov_f_remap.py` | `2f5ed13a487ec51c4bdb52ce07b6273290fe33c6c23f8bc2f726f6dda18984e9` |
| `ibucov_f_connect.sh` | `26d25959fcba0bfab569429bb3448750cd289a39c4dde258b88f59c3736c24ba` |
| `config.json` | `b0a70cc3c21325bc08121e5f6c5a55526471749e45a221ac15332c6554cc2e38` |
| `gpu-bulk/ibucovf_gpu_connect.sh` | `52ffb10370aef948c6fffdde8a9eda261234eac658a3296920f685e3ff82380d` |

## Tests at 97d8fb33a

| suite | result | file |
|---|---|---|
| `test_ibucov_f_connect.py` | 109 tests, OK | `tests-connect.txt` |
| `test_ibucov_f.py` | 66 tests, OK | `tests-core.txt` |
| `gpu-bulk/test_ibucovf_gpu.py` | 50 tests, OK | `tests-gpu.txt` |
| `test_ibucov_f_remap_re2.py` (PyROOT 6.36, `/opt/homebrew/bin/python3.13`) | 4 tests, OK | `tests-remap-re2.txt` |

## Mutation campaigns

| campaign | head | runner | window (UTC) | result | file |
|---|---|---|---|---|---|
| core | `098df643` | `mutants_ibucov_f.py` `2c8b56ae` | 21:50:29–23:08:59 | baseline rc 0; 117/117 killed; sources unchanged | `mutation-core.txt` |
| GPU | `098df643` | `gpu-bulk/mutants_ibucovf_gpu.py` `cb2b2209` | 21:51:37–23:08:59 | baseline passes; 62/62 killed | `mutation-gpu.txt` |
| connect | `7e308d86` | `mutants_ibucov_f_connect.py` `fa43c52d` | 23:02:39–23:21:45 | baseline rc 0; 166/166 killed; sources unchanged | `mutation-binding.txt` |

- **Core and GPU carry over to 7e308d86.** `git diff --stat 098df643 7e308d86` lists six files: `ibucov_f_connect.sh`,
  `ibucov_f_connect.template.sh`, `ibucov_f_remap.py`, `ibucov_f_stage_guard.py`, `mutants_ibucov_f_connect.py` and
  `test_ibucov_f_connect.py`. None is in either runner's file set.
- **Sleep.** `pmset -g log` shows 0 Sleep/Wake/DarkWake events inside each window (`pmset-core-gpu-window.txt`,
  `pmset-binding-window.txt`).
- **Timeouts.** Every core and connect kill is rc 1 (`kill-rc-tally-core.txt`, `kill-rc-tally-binding.txt`). The
  GPU runner prints killed or SURVIVED without the rc. Per-test failure types were not recorded: the connect and core
  runners send the suite's output to DEVNULL. So the timeout exclusion rests on two facts. Neither the runners nor
  the test files have a timeout, signal or alarm, apart from the GPU runner's `timeout=1800` in `run_suite`. A
  `TimeoutExpired` there would crash the runner, not count a kill, and the GPU run reached its end line.
- **The sources lines.** The connect runner's sources line records guard `b5533122`, remap `2f5ed13a`, template
  `a0125da7` and test `28814c1f`, which are the committed bytes. My `shasum -c` after each run passed
  (`sources-*-end-check.txt`).

### Earlier connect attempts (superseded)

1. **Run 1 at 098df643** (`mutation-binding-run1-crashed.txt`). The runner's `srcs` table listed six files, not the
   new guard and remap, so it raised `KeyError` before its baseline (rc 1, no verdict). The runner now reads every
   file that any mutant names.
2. **Run 2 at 0e056c97, runner e869bc00** (`mutation-binding-run2-superseded.txt`). It was meant as a smoke run, but
   `kill -INT` does nothing to a job started with `&` from a non-interactive shell, so it ran to completion: 159/159
   killed, sources unchanged, at nice 10 without caffeinate. The director counted it on three conditions, and it was
   superseded by run 3 after the Grok fixes.
3. **Run 3** is the campaign above. Its smoke run (`smoke-run3.txt`) reached baseline rc 0 and was stopped with
   `kill -TERM`. That is the director's standing check: run every real runner through its startup and baseline by
   hand before any campaign.

## Reviews of the helper diff (two families)

- **cov2d (Claude).**
  - 098df643: remap PASS; the guard needed one REQUIRED fix, an allowlist on the resolved path instead of a one-name
    CFS denylist (`/dvs_ro/cfs`), made binding by the director and fixed in `0e056c97`.
  - `0e056c97`: guard PASS.
  - `7e308d86`: remap and template PASS.
- **Grok (grok-4.7, high effort, read-only sandbox, copied inputs).** The read is in `../../reads/grok-bind3-20261201/`
  and found two defects, both fixed in `7e308d86`:
  - planned stage and remap arguments went unquoted into a remote shell's command line;
  - remap's write_new left a 0444 OUT on a failed close.

  It also found four test gaps, each now with a test and a mutant.

## Residuals carried into BINDING-3

- cov2d's, verbatim: "a close failure leaves one copy, the stage refuses rc 9, and the namespace-removal step is
  named." This is `ibucov_f_remote.py` 697e3099's `stage_one` close ordering, which stays frozen byte-exact.
- `'$NS'` and `'$RDEP'` are single-quoted in the remote command string. NS passes
  `^/pscratch/sd/j/josephrb/ibucov-f-[a-z0-9-]+$` in the template before any connect, and RDEP is NS plus the
  constant HERE_REL. Every planned argument passes `^[A-Za-z0-9._/+=-]+$`.
