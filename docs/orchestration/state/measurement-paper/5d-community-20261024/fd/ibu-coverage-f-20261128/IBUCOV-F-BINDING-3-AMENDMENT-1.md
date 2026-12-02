# IBUCOV-F-BINDING-3, amendment 1: the jobs activate root_6_28, and a redeploy mode

Written by tier3-design, 2026-12-02. The director approved it in substance, with the residual made a condition. M′ is filled in after the merge. **The terms are BINDING-3's, with the changes
below.** Every connect still needs its own cov2d ack on a fresh guard and its own GO from the director.

## Why

The pilot `ibucovf_pilot`, job `62426583`, submitted at 15:45Z under BINDING-3, FAILED. The read-only diagnosis
(`receipts/connects-20261202/diag-pilot-20261202T181853Z/`, committed before reading) shows this step-level sacct,
verbatim:

    62426583|ibucovf_pilot|FAILED|1:0|20|
    62426583.batch|batch|FAILED|1:0|20|0
    62426583.extern|extern|COMPLETED|0:0|23|
    62426583.0|python3|CANCELLED|0:11|11|0
    62426583.1|python3|CANCELLED|0:11|11|0
    62426583.2|python3|CANCELLED|0:11|11|0
    62426583.3|python3|CANCELLED|0:11|11|0

All four lane logs begin with the same lines:
- `ERROR in cling::CIFactory::createCI(): cannot extract standard library include paths!`
- `Error in modulemap.overlay!`
- a segmentation violation in `TROOT::InitInterpreter`, reached from the Python import of ROOT.

The job script called root_6_28's `python3` (`ibucov_f_decide.py:240`, `:349`; `ibucov_f_jobs.py:243`, `:248`) without
ever running the conda hook or `conda activate`. IBUB's job, which the PYTHON line was copied from, does both
(`2d-unfolding/ibub/jobs/ibub_job.sbatch:126-127`). No unit code ran. No product was written, and no protected input was
opened by the job.

A new M is therefore needed. `pilot` requires the deploy at M, but only `stage` could deploy. So a `redeploy` mode is
added (the director's option A). Option B, a deploy commit separate from M, was rejected: one M everywhere stays the
rule.

## M

M′ = **the merge commit of the PR from `code/ibucovf-conda-activate-20261202`**, filled in after the merge. The shas
below are at that branch's head `5c376dc3`. Each is re-verified at M′ with `git show <M′>:<path> | shasum -a 256` by
the director, tier3-design and cov2d before any connect.

## What changes

**Changed:**
- `ibucov_f_jobs.py` `0c921e3b…` → `2ab9db705b5d4ebde189ef52a630b172eb19a4e2bd8b355d66c363b0b42e38f2`.
  - `sbatch()` emits these lines right after `set -eo pipefail`, after the caller's `export IBUCOVF_PYTHON=…`, and
    before `set -C`:
    - `hook=$(<conda> shell.bash hook)`;
    - `eval "$hook"`;
    - `conda activate /global/homes/j/josephrb/.conda/envs/root_6_28`;
    - a check that `command -v python3` equals `IBUCOVF_PYTHON`.
  - Each line exits 3 on failure, and there is no `set -u`. One builder serves the pilot, the bulk and the GPU scripts.
  - **The hook is captured in a variable first.** IBUB's older form, `eval "$(… hook)"`, can't see the hook binary
    failing, because eval of an empty string returns 0. That is a known weakness of the older form. IBUB is done, so it
    is not changed.
- `ibucov_f_connect.template.sh` `a0125da7…` → `9454320788e58bd11ab1f8dbf11e626d8285c1560cc496794e9d970a2752bc01`, which
  adds `redeploy`.
- `ibucov_f_connect.sh` `26d25959…` → `753a03aed76fa3a772cf4393b52998cb7e3281ab295b4f192bc4be67a3d2bcf7`. It is generated
  by `gen_connect.py` and pins jobs `2ab9db70…`.
- `gpu-bulk/ibucovf_gpu_connect.template.sh` `5ac4ef13…` → `d9a2fdc66ac99041374ef51776d8e1c49cd0609e226c6a3d15569d06695457fe`
  (its literal `JOBS_SHA`). The generated `.sh` goes from `52ffb103…` to
  `bb46e238b18dd081338ba0be16ace9c78a313d792225e055900ac9b2e0e98f4c`.
- Evidence files (not run on NERSC):
  - `test_ibucov_f_connect.py` `f69b78e3fa041f6354bd99b9264642b61e60ea3c9453eb9c168110c9d9a8d17b`;
  - `mutants_ibucov_f_connect.py` `7d3c629ce02ba144d8028e987f7db0b366b0f7d7bf82bf5544bbf051a9498108`;
  - `reads/conda-scan-20261202/scan_root628.py` `73e9e255ef557a08441ccbe150f2aa9f97123bb6f4c8033cf55a958f9c04016a`,
    plus its output and README.

**Unchanged, byte-exact as bound in BINDING-3:**
- `ibucov_f_remote.py` `697e3099…`;
- `ibucov_f_stage_guard.py` `b5533122…`;
- `ibucov_f_remap.py` `2f5ed13a…`;
- `ibucov_f_decide.py` `a080e7ac…`;
- `ibucov_f_unit.py` `a2fbf963…`;
- `ibucov_f_readout.py` `fa0317ec…`;
- `config.json` `b0a70cc3…`;
- `make_config.py` `094f0775…`;
- `gen_connect.py` `8b970d33…`;
- `ibucov_f_core.py` `f5534316…`;
- `gpu-bulk/ibucovf_gpu.py` `894f3e35…`;
- `gpu-bulk/make_gpu_driver.py` `a5ff1170…`;
- `test_ibucov_f_remap_re2.py` `2ca7616e…`;
- `IBUCOV-F-DECLARATION.md` `12da9485…`.

So **no protected-read path changes.** The staged copies in `ibucov-f-run2/stage` and the re-pathed map stay valid,
and nothing is re-staged.

## The new connect: `redeploy`

The connect does these steps in order:
1. the fence, as in every mode;
2. a refusal (exit 5) while any `ibucovf_` row is in squeue, so the deploy is never moved under a queued or running job;
3. on saul, in one ssh:
   - `test -d $NS/deploy && test ! -L $NS/deploy`;
   - `git -C $NS/deploy fetch -q origin`;
   - `checkout -q --detach M′`;
   - then it prints HEAD, the porcelain length and the sha256 of the deploy's `config.json`, `ibucov_f_remote.py` and
     `ibucov_f_unit.py`.

The printed text must equal the bound text exactly: M′, `0`, `b0a70cc3…`, `697e3099…`, `a2fbf963…`. Otherwise it exits
7. An ssh failure exits 6.

It **writes only inside `ibucov-f-run2/deploy`**. It reads nothing protected, and it touches nothing in `stage/`,
`out/` or `jobs/`. Before its ack, cov2d fences the one path `/pscratch/sd/j/josephrb/ibucov-f-run2/deploy`.

## The connects and their order (re-pilot)

From a clean, detached checkout of M′, with `IBUCOVF_LOG` set, each on its own cov2d ack and GO:
0. **The b1 condition (a STOP gate, before any re-pilot connect).** EAVAIL139 b1 job 62433042's sacct row must be
   known, from cov2d's guard or the EAVAIL139 receipt. **If it ended FAILED 3:0 at its `:29` check, STOP**: the
   `command -v python3` check needs a fix and a new M, and the re-pilot waits. Any other outcome lets the order proceed.
1. **`purge`**, if the last purge (13:02Z, 2026-12-02) is more than a day old. By any realistic re-pilot time it will
   be, so **the purge is expected**;
2. **`redeploy`** to M′;
3. **`pilot`**: the same 0.5 node-h held. The re-pilot is the real-environment test: if the activation is still wrong,
   it fails in about 11 s, at about 0.006 node-h;
4. **`fetch-pilot`**, with the director's sacct pre-step (`launch-fetch-pilot.sh` pattern) on its own ack.

The local launchers are derived from the approved ones (`receipts/connects-20261202/launchers/`). Each new launcher's
sha goes to the director before it runs.

## Evidence

- **Tests:** core 66, connect 116, GPU 50 and remap_re2 (PyROOT python3.13) are all OK at the branch head.
  - Three activation tests (Decide) cover the pilot and a bulk-shaped script: order and contiguity; no
    `"$IBUCOVF_PYTHON"` before the activate line; and a bash run against a fake conda, which exits 3 on each of five
    failures.
  - Four redeploy tests (Wrapper).
  - The activation tests fail against main's `ibucov_f_jobs.py` on a temp copy.
- **Mutation:**
  - a targeted run of the 9 activation mutants: all killed, sources unchanged;
  - the full connect run: **181/181 killed, survivors: none, sources unchanged after the campaign.**
    - runner `7d3c629c` on the committed tree `5c376dc3`;
    - `nice -n 10`, threads 1, `</dev/null`, under caffeinate;
    - 18:46:23Z to about 19:04Z, with a clean baseline;
    - the log is `receipts/binding3-amend1-20261202/mutation-connect.txt`.
  - All 62 GPU mutant texts still occur exactly once. The GPU runner's file set is unchanged apart from the pinned
    driver.
- **The repo scan** (`reads/conda-scan-20261202/`): IBUCOV-F was the only live job with the defect. EAVAIL139 b1 and
  PTMC activate before use.

## Residual, which is a CONDITION

The `command -v python3` check assumes `conda activate` keeps the env path as given, `/global/homes/…`. A local conda
25.3 test kept a symlinked path as given, but that is evidence, not proof for NERSC's Miniforge 24.7.1. EAVAIL139 b1
(job 62433042) carries the identical check (`eavail139_b1.sbatch.template:29`).

**Condition (the director):**
- the re-pilot happens only after 62433042's sacct row is known;
- **if it ended FAILED 3:0 at its `:29` check, STOP.** The activation check needs a fix and a new M, and the re-pilot
  waits;
- this is step 0 of the re-pilot order below.

## Disclosure rule

As in BINDING-3: cov2d's condition 3 applies. No IBU grade, count, label or "APPROXIMATE…" outcome word appears in
shared text outside the ibu-coverage folders, and none reaches tune-generator.
