# PTMC re-pilot code (option B): tests, the red run on M, mutation runs 11–12 and the read (2026-11-29)

All of this ran on the Mac; none of it touched NERSC.
- **Authority.** Joseph chose option B ("yes lets continue with option B", directly to the director, 2026-11-29), on
  `../../PTMC-REPILOT-DESIGN.md` (#1502). The diagnosis is in `../pilot-diag/` (#1496, #1501).
- **Head.** The code and tests are at `7f0ddcca2c000aaf4b4fc505c5f4764fa68dca9b` (`head.txt`).

## What changed (from M `ace6e5552`)

| file (template, before fill_pins) | sha256 at the head | change |
|---|---|---|
| `launch/pilot.sbatch` | `f3cf23cfdc44886fa6cb5d049165ef7a647d52ad1a105cfb4dba28b19811b9e9` | `set +u` only around the conda hook, eval and activate. hr, er and ar are captured and checked once `set -u` is restored, with the same refuse messages and exit 2. A CONDA_PREFIX check by `readlink -f` on both sides |
| `launch/replicas.sbatch` | `8978457a57ecaabbaf748c532bf1c211d92e5b29869069f52c58153b8e48b6fd` | the same, and the activation moves **before** the one-shot recheck claim |
| `launch/ptmc_remote.sh` | `91d89578b78cc6a5a757c96ec11e0f51e49c2d3e95779f57a46bc9d427a1d7d4` | `activate()` in the same pattern; `activation_check()`; `prior_charge()`; mode `retool`; the pin `ATTEMPT1_JOB=62150363`; pilot requires `logs/retool/done` after a retool; post charges attempt 1 |
| `launch/ptmc_pilot_post.py` | `ec9d509dbce3df89821b0c0482eb75033fd3521fede87b937fb3df7ad29cc680` | `--prior-node-s` (canonical digits, default 0). `charged_ns = prior + pilot` in the projection, the cap left, L and the reservation |
| `launch/ptmc_launch.sh` | `fa734a5ece63eac78843bfb8355a07ff63c49c09ae3f48de911211e09f4f5e1f` | `retool` is a login mode |
| `launch/harness_remote.sh` | `c86cfa5244cfa42f1a2b66f4d0775c6589d5e7b2e155df767f1a3515a7a8ac8b` | a faithful conda stub; 50 new cases |
| `launch/harness_sbatch.sh` | `f7ceef900ee1e754fd67e3a118c5786a68ac3a068387d5c25dd5993e96714bfa` | a faithful conda stub; 10 new cases |
| `launch/harness_launch.sh` | `bc4a626d48cc03192c7168ca00b5851e6cb9c3fb08202d58e1ff217d13b0da04` | 2 new cases |
| `launch/test_launch.py` | `be42dc9431c906d1634305b07e598ae4c2b8a26cec78cb9af7cb0de19a09ad5f` | 5 new tests, including `Attempt1Pin`, which checks the pin against `../pilot-diag/sacct-20261129T1343Z.txt` |
| `ptmc_mutation.py` | `3859e7df5ba81576ba58e5ea68d8e5dabbf9dfce8065c1c516b18e0c232aedd6` | 45 new mutants; the anchors of `PP_CAP_PER_NODE` and `SH_LIB_SHA_ARG` updated; 225 anchors, each found once |

**The faithful stub.** Like real conda, `conda activate` sources the environment's activate.d script into the calling
shell. The stub's script reads an unset variable, as root_6_28's `activate-binutils_linux-64.sh` does, so a caller
still under nounset aborts there.

**Why the comparison uses `readlink -f`.** NERSC's records give the environment as
`/global/u2/j/josephrb/.conda/envs/root_6_28`, while `$HOME` is `/global/homes/j/josephrb`
(`docs/orchestration/FINDING-20260901-k0r2-redeploy-precondition-delta.md`, `MNV_CONDA_PREFIX`). An exact string
compare could false-STOP, so both sides are resolved.

## Design amendments (approved by the director, 2026-11-29)

1. **The login-node activation check runs before the claim in pilot, post-pilot, replicas and post**, not only before
   the pilot (design §2(c)). Each of those modes claims and then activates, so a broken activation would otherwise
   burn its claim.
2. **`activation_check` details:**
   - it activates in a `$( )` subshell, so the job's inherited environment (`--export=ALL`) is untouched;
   - it records `activate.txt` (rc, CONDA_PREFIX, the python3 path) and requires nounset restored (`[[ $- == *u* ]]`);
   - it refuses if `find "$R" -newer <marker>` (its own record dir pruned) prints anything;
   - between the marker and the activation it runs `sleep 1 || stop`, so anything written after the marker has a
     strictly later mtime at one-second granularity;
   - the default record dir is `logs/precheck-MODE-<UTC second>`. Two checks of one mode in the same second would
     collide on the name, and the second `mkdir` refuses, failing closed.
3. **`retool` has no duplicate target checks just before its renames.** The targets' absence is a precondition, and
   `mv -T` never moves into an existing directory. Grok's NIT 3, that a dropped `-T` survives, was waived as defence
   in depth behind the precondition.

## Tests and harnesses at the head

| record | result |
|---|---|
| `pytest.txt`: `test_ptmc.py`, `test_ptmc_score.py`, `launch/test_launch.py`; PyROOT 6.36 (Homebrew python3.13 venv with pytest, matplotlib, LightGBM, scikit-learn) | 106 passed, 0 skipped, rc 0 |
| `harness_remote.txt` (debian:bookworm-slim) | 148/148 |
| `harness_sbatch.txt` | 39/39 |
| `harness_launch.txt` | 18/18 |

## Red before green: the final harnesses on M's files

`red-on-M-inputs-sha256.txt` gives the bytes: M's `ptmc_remote.sh` `b050396c…`, `pilot.sbatch` `09fa3217…` and
`replicas.sbatch` `c769b31f…`, with the head's two harnesses.
- `red-on-M-harness_sbatch.txt`: **18 FAIL**. Nine are the existing cases that pass the activation. The other nine
  are 9 of the 10 new ones: the tenth, the stub's teeth, does not use M's files and passes. One of the nine is
  "replicas: a failed hook refuses before the recheck claim", which fails on M because M takes the claim first.
- `red-on-M-harness_remote.txt`: 61 cases pass, and then it **aborts** at the first post-pilot with
  `/tmp/hz/activate.d/fake.sh: line 1: PTMC_HARNESS_UNSET_VAR: unbound variable`. That is attempt 1's failure.

## Mutation runs (`ptmc_mutation.py`, at nice 10)

| run | at | mutants | result |
|---|---|---|---|
| 11 (`mutation-11.json.txt`, `-log.txt`, `-per-mutant.txt`) | `3931658590f6fe744fea7d86c1a9c3c05d1dc9b3`, 2026-11-29 16:32:12Z to 17:48:22Z | the 39 new ones and the 2 whose anchors moved | CONTROL PASS; **41/41 killed** |
| 12 (`mutation-12.json.txt`, `-log.txt`, `-per-mutant.txt`) | `7f0ddcca2c000aaf4b4fc505c5f4764fa68dca9b`, 19:03:25Z to 19:17:36Z | the 6 added after the read | CONTROL PASS; **6/6 killed** |

- **Each kill traces to its own case** (`*-per-mutant.txt`). `RP_PRECHECK_PILOT` was also reproduced in full: pass
  140, fail 4, the 4 intended cases.
- **Two mutants stop the harness early.** `RP_SETU_REMOTE` and `RP_RESTORE_U_REMOTE` make the activation abort under
  the stub at the first pilot, which is attempt 1's failure.
- **One stops early for another reason.** `RP_SLEEP_DELETED`'s first failure is its own order case. Without the
  sleep, two same-mode checks can collide on the record dir name.
- **The tree was clean.** The tree was clean before and after each run, and no `ptmc_mut_*` copy was left.

## The independent read

See `../../reads/repilot-grok-20261129/`. Grok 1.0.92 (`grok-4.7`, high, read-only sandbox, copied inputs only)
returned `0 BLOCKER, 0 MAJOR, 2 MINOR, 2 NIT`. Three were fixed at `7f0ddcca` and one was waived; the table is in its
`DISPOSITION.md`.

## Next

- The code PR, then its merge (M′).
- `fill_pins.sh M′` writes a new `launch/bound/`.
- PTMC-BINDING-2 names M′, the bound shas, the archived attempt-1 records and the prior-charge rule.
- Then, on NERSC, each step with cov2d's fresh ack, a cert check and the director's GO: `retool`, then `pilot`, then
  the rest as bound.
