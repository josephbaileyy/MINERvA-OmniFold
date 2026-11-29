# PTMC re-pilot: design (DRAFT for the director's review, 2026-11-29)

**By** ibu-chi. **For** the director's review, then Joseph, with the diagnosis. Nothing here has run, and nothing runs on
NERSC until a binding and its GOs exist.

## 0. Why

Pilot job 62150363 exited `1:0` after 4 s on 2026-11-28, at 14:26:04Z. The diagnosis is in
`docs/orchestration/state/ptmc-20261127/receipts/pilot-diag/` (#1496, merged at 69063d6e).

- **The cause.** `pilot.sbatch` sets `set -u` and then runs `conda activate root_6_28`. Under nounset, one of that
  environment's activation scripts aborts bash:
  `activate.d/activate-binutils_linux-64.sh: line 68: ADDR2LINE: unbound variable`. The script's `|| refuse` never runs.
- **What the job did.** No unit ran and no number exists. `units/`, `tmp/` and `logs/pilot-62150363/` were never
  created.
  <!-- absence-ok: the failed job's own state, measured by the read-only log fetch (fetch-out.txt); not a claim that a study does not exist -->
- **Why it isn't a §7 retry.** PTMC-DECLARATION §7 allows retrying a unit that failed for a non-deterministic reason.
  This is a deterministic launcher defect, so the re-pilot is a corrected launch under a new binding, which Joseph
  approves. The design, the statistic, the controls and the readings are unchanged. The pilot produced no reading, so
  nothing is chosen after seeing data.

## 1. Where the defect lives (from M = `ace6e5552`, read, not run)

| file | lines at M | what fails |
|---|---|---|
| `launch/pilot.sbatch` | `set -u -o pipefail` (16), then hook + `conda activate` (36–39) | aborted 62150363 |
| `launch/replicas.sbatch` | `set -u -o pipefail` (16), then hook + `conda activate` (44–47) | would abort the same way. **It would do so after** the job takes the one-shot `replicas-check/recheck.claim` (39–43), leaving the claim held by a dead job and a resubmit refused |
| `launch/ptmc_remote.sh` | `set -u -o pipefail` (15); `activate()` (110) | `post-pilot`, `replicas` and `post` would abort after taking their phase claims |
| `launch/harness_remote.sh:94`, `harness_sbatch.sh:30` | the conda stub is `conda() { return ${CONDA_RC:-0}; }` | the stub never sources anything, so nounset was never exercised |

`ptmc_stat.sh` (with `set -u`) and `ptmc_couple_launch.sh` (activates without `-u`) are not affected. The couple
launcher's activation ran clean on 11-27.

## 2. The code change (proposed bytes)

**(a) Both sbatch files.** Lift nounset only around the hook and activation, then check the result positively:

```bash
set +u   # conda's activate.d scripts read unset variables (pilot 62150363: ADDR2LINE); nounset only around them
hook=$(/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda shell.bash hook); hr=$?
[ "$hr" = 0 ] && eval "$hook" && conda activate "$HOME/.conda/envs/root_6_28"; ar=$?
set -u
[ "$hr" = 0 ] || refuse "the conda hook failed"
[ "$ar" = 0 ] || refuse "conda activate"
[ "${CONDA_PREFIX:-}" = "$HOME/.conda/envs/root_6_28" ] || refuse "conda activate did not set CONDA_PREFIX to root_6_28"
```

- **Why this form.** The refusals keep their exit code 2 and their messages, so the existing harness and test
  expectations hold. The `CONDA_PREFIX` check refuses an activation that returned 0 without activating.
- **The replicas claim order.** In `replicas.sbatch`, move this block **before** the recheck claim (39–43).
  Activating has no side effect outside the process, so an activation failure can no longer spend the claim. The
  claim is still taken before any lane starts, which is what B1 (code-confirm-3) required.

**(b) `ptmc_remote.sh` `activate()`.** The same pattern, ending in `stop`:

```bash
activate() {
  local hr ar hook
  set +u
  hook=$("$CONDA_HOOK" shell.bash hook); hr=$?
  [ "$hr" = 0 ] && eval "$hook" && conda activate "$HOME/.conda/envs/root_6_28"; ar=$?
  set -u
  [ "$hr" = 0 ] && [ "$ar" = 0 ] && [ "${CONDA_PREFIX:-}" = "$HOME/.conda/envs/root_6_28" ] || stop "conda activate"
}
```

**(c) A login-node activation check before any compute.** A new mode or step runs `( activate )` in a subshell on the
login node. That is the same environment and the same activate.d scripts, under the same pattern. It runs before the
pilot's `sbatch` and is recorded, so a still-broken activation STOPs at 0 node-h instead of in a 2-node job.

- **Why a subshell.** The batch job inherits the submitting environment (`--export=ALL`). Activating in the submitting
  shell would change the job's starting environment and trigger the deactivate scripts (the 1A note's
  `CONDA_BACKUP_ROOTSYS`).
- **What it doesn't cover.** It checks the login node, not a compute node. Both mount the same `$HOME/.conda`, and a
  compute-only difference would still be refused fail-closed by (a).
- **What it writes.** Nothing in `$R` beyond its own record, `logs/retool/activate.txt` (status, `CONDA_PREFIX` and
  `python3` path).
  - The subshell sets no `TMPDIR` under `$R` and runs nothing from the deploy tree or the stage.
  - Enforcement: just before the check, retool touches a marker, `logs/retool/activate.start`. Right after it,
    `find "$R" -newer` that marker, with `logs/retool/` pruned, must print nothing. Anything else is a STOP.
  - A harness case plants a stray write into the stub's activation, and the check must refuse.

## 3. The harness, tests and mutants

- **A faithful conda stub.** The harness's `conda shell.bash hook` prints a `conda()` that, on `activate`, sources a
  harness `activate.d/fake.sh` reading an unset variable (`: "$PTMC_HARNESS_UNSET_VAR"`). It also sets `CONDA_PREFIX`
  to the requested prefix. This is how real conda behaves: activate.d scripts are sourced into the calling shell.
  Variants:
  - `CONDA_RC=1`: activation fails;
  - `CONDA_NOPREFIX=1`: returns 0 but leaves `CONDA_PREFIX` unset.
- **Red before green.** The new harness case runs **M's** `pilot.sbatch`, `replicas.sbatch` and `ptmc_remote.sh`
  (`post-pilot`) and must reproduce the abort: rc 1 and an "unbound variable" message, with no `refuse` line. The
  patched files must pass. This shows the harness can see the defect.
- **New cases:**
  - each sbatch activates under the nounset stub;
  - the `CONDA_PREFIX` check refuses;
  - in replicas, an activation failure leaves `recheck.claim` absent;
  - `activate()` in post-pilot, replicas and post;
  - the login-node check in (c) STOPs before `sbatch`.
  - (option B) `retool` refuses, with nothing changed, if any of these hold:
    - `claims/retool` exists;
    - `logs/pilot-attempt1.jobid` or `claims/pilot-attempt1` exists;
    - `logs/pilot.jobid` is absent or the job is COMPLETED;
    - `units/`, `pilot-post/` or `claims/post-pilot` exists.
  - (option B) A second `retool` after a completed one refuses.
  - (option B) A stop injected at each step leaves `claims/retool` and the records up to that step, and a rerun
    refuses.
  - (option B) A stray write planted in the stub's activation is refused by the `find -newer` check.
- **Mutants**, each killed by its own test:
  - drop `set +u` in each of the three files;
  - drop the restoring `set -u`;
  - drop the `CONDA_PREFIX` check;
  - move the replicas activation back after the claim;
  - drop the login-node check.
  - (option B) drop each `retool` precondition, the claim-before-act order, a rename's target check, and the `find -newer` check.
- **Mutation run.** About 20–40 min, judging by runs 6, 7 and 9 on 11-28. It runs after the code is committed, with no
  edits during the run.

## 4. `$R` and the claims: the ruling needed

`$R = /pscratch/sd/j/josephrb/ptmc-20261128` holds:
- `tool/` (the clone at M), `deploy/` (digests in `logs/deploy.sha256`) and `stage/` (CV, MC, rows and join, each
  re-hashed against its pin);
- `claims/{setup, stage, pilot}` (`pilot` spent; `prestage` takes no claim);
- `logs/pilot.jobid` (62150363).

`claims/post-pilot`, `pilot-post`, `units` and `tmp` are absent.
<!-- absence-ok: measured state of $R by the 11-29 read-only fetch (stat-only test -e), not a claim that a study does not exist -->

**Option A: a new `$R`** (for example `ptmc-20261201`), starting fresh.
- **Code.** Only the `R=` literal changes, plus the fixes above.
- **Work.** A full setup, prestage and **stage**. That means a second DTN read of the cov2d-protected CV, under
  O_NOATIME, with a fence and cov2d's ack.
- **Scoring pins.** `config.json` is pinned to the staging string, so its digest changes. `PINS.json` must be
  regenerated and bound again, and scoring uses the new string.
- **Cleanup.** The old `$R` is removed later, under the unused-scratch authorization.

**Option B: reuse `$R`** with one new login-node mode, `retool`. **Recommended.** Like every other phase, it claims
before it acts, and every gate fails closed.
1. **Preconditions.** Each one, if it fails, STOPs before anything is written:
   - the fence passes, and no ptmc job is queued or running;
   - `claims/retool` is absent. If it exists, retool has already run or is part-way through, so it refuses;
   - `logs/pilot-attempt1.jobid` and `claims/pilot-attempt1` are absent. If either exists, attempt 1 has already been
     archived, so it refuses;
   - `logs/pilot.jobid` and `claims/pilot` both exist, the jobid is numeric, and sacct shows that job terminal with a
     state other than COMPLETED;
   - `units/`, `pilot-post/` and `claims/post-pilot` are absent.
2. **Claim.** `claims/retool` is taken with a plain `mkdir`, which is atomic. A second invocation refuses at step 1 or
   here, with nothing changed.
3. **Archive attempt 1.** Each rename checks that its target is absent, then runs a same-filesystem `mv --` with its
   status checked. The renames are `logs/pilot.jobid` → `logs/pilot-attempt1.jobid` and `claims/pilot` →
   `claims/pilot-attempt1`. The `pilot` mode's own guards then hold again: no `logs/pilot.jobid`, no `claims/pilot`.
4. **Update the tool clone.** In `$R/tool`, `git fetch` and check out M′. `tool_ok` must then hold at M′.
5. **Re-verify.** `deploy_ok` and `stage_ok` check the deploy tree and the stage against their unchanged digests.
6. **Activation check.** The login-node activation check from §2(c).
7. **Records.** Each step's output goes under `logs/retool/` as it runs, and `logs/retool/done` comes last.

**If it stops part-way.** Once `claims/retool` exists, no further invocation proceeds. A stop after step 2 leaves the
claim and the step records showing exactly how far it got, and the case goes to the director. Nothing is retried
automatically, and nothing is deleted. That makes `retool` idempotent: it either completes once, or it refuses.

**What B keeps.**
- The deploy tree, `config.json` and `PINS.json` stay valid. Only `launch/` files change at M′, and the scorer's
  `OWN_FILES` (`ptmc_lib.py`, `ptmc_score.py`, `ptmc_run.py`, `make_tree.sh`) are unchanged. The runner and scorer
  never read the tool commit; I grepped M for `TOOLC`, `tool_commit` and `rev-parse` in those files and found none.
- There is no second read of the protected CV.

**What B costs.** One new mode in `ptmc_remote.sh`, with its harness cases and mutants, and a binding that names
attempt 1's archived records.

**The charge (both options).** §7's cap of 12.5 node-h covers "pilot and retries included". Attempt 1 charged 2 nodes ×
4 s = 8 node-s, about 0.002 node-h.
- `ptmc_pilot_post.py` and `post` subtract the projection and cap-left from the **one** pilot job's charge. So they get
  the prior charge from accounting: the remote runs sacct on `logs/pilot-attempt1.jobid`, and the decision subtracts
  the result from the cap left. In option A it would come from the old `$R`'s jobid.
- The value is never typed. The time-limit formula is unchanged.

## 5. Sequence (each step on its own GO)

1. The director reviews this design, and Joseph decides: re-pilot yes or no, and option A or B.
2. The code at a branch:
   - the fixes, harness, tests and mutants;
   - the harness red on M and green on the fix;
   - the local test suite, then the mutation run;
   - one independent read of the diff (Grok or codex-school2, which the director arranges).
3. Merge, giving M′. Then `fill_pins.sh M′` into a new `bound/`. The PTMC-BINDING-2 addendum names M′, the bound shas,
   the archived attempt-1 records, and the prior charge's rule.
4. **On NERSC**, each with cov2d's fresh ack, a cert check, and the director's GO:
   - (B) `retool`, with its activation check, at 0 node-h;
   - then `pilot`, on 2 nodes, `-t 60`, about 0.4 node-h at the scoped timing;
   - then `post-pilot` and the rest, as bound.

**Budget.** Attempt 1 cost 0.002 node-h. The re-pilot's projection is unchanged at about 10.2 + 0.002, against the 11.5
STOP and the 12.5 cap.

## 6. What this does not change

The statistic, the units, the seeds, the controls (C-COUPLE, C-PINS, …), the readings and their bars, the deploy
tree, the staged inputs, the replica layout and the time-limit rule all stay as bound. The question for Joseph is
narrow: re-pilot yes or no, and A or B.
