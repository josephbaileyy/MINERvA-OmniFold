# Delta batch runner: design note (for the director's review; nothing has run on Delta beyond the probe)

**Scope.** Pure-Python test campaigns and CI suites, run as a Slurm array on Delta's `cpu` partition. The first target is tier3-design's 30 remaining IBUCOV-F M5 gate mutants. Joseph (12-06, via the director) approved unattended use of account bhvk. Delta is not NERSC: nothing here reads or connects to NERSC. Any step that would is a NERSC connect and needs cov2d's fence and ack plus the director's GO.

## Facts from the probe (`probe/`, committed verbatim at 6aa69823)

| Item | Value |
|---|---|
| Login host | dt-login01.delta.ncsa.illinois.edu; access only through Joseph's ssh master (`~/.ssh/cm-delta`); Duo makes a new login impossible unattended |
| CPU allocation | `bhvk-delta-cpu`: 1208 of 6000 hours left (2026-12-06 01:05Z). The allocation is the group's ("ai for fundamental …"), not ours alone |
| GPU allocation | `bhvk-delta-gpu`: 623 of 1000 hours (not used here) |
| Home | /u/jbailey2: 45.3 of 100 GB |
| Storage | `/work/nvme/bhvk` 484.3 of 500 GB soft (**avoid**); `/work/hdd/bhvk` 1.84 of 9.77 TB; `/projects/bhvk` 37 of 500 GB |
| Env | No `$SCRATCH`/`$WORK` defined. System python3 is 3.9.21; modules `python/3.13.5-gcc13.3.1`, `cray-python/3.12.12`, `miniforge3-python` |
| Partition | `cpu`: 136 nodes, 2-00:00:00 limit, 13 idle at probe time; `cpu-interactive` 1 h |

**Not yet known.** These must be measured before any campaign; NCSA's charging page returned 404 and its docs source is not public.
- The charging unit (core-hour or node-hour, shared or exclusive nodes).
- Cores and memory per cpu node.
- Job-local `/tmp` size, and array and queue limits.

## 1. Code transfer: a pinned `git archive`, rsynced over the master (not Globus, not a clone)

- Locally, run `git archive --format=tar.gz <pinned main sha> -- <path list>`. Record its sha256.
- The full tree is 608 MB gzipped, so each campaign archives only the paths its runner needs (tier3 supplies the list).
- Copy it with `rsync -e 'ssh -o BatchMode=yes'` through the existing master into a new run directory, `/work/hdd/bhvk/jbailey2/minerva-runs/<UTC>-<sha12>/`, created with plain `mkdir`, so it must be new. Then re-hash it on Delta. A mismatch refuses.
- **Why not Globus:** it needs its own login and consent. One tarball of tens of MB does not need it.
- **Why not `git clone` on Delta:** it would put repository credentials on Delta, and the bytes are pinned by sha anyway.

## 2. Environment (a one-time setup, needing its own GO)

- One venv per campaign, in the run directory, from `cray-python/3.12.12` or `python/3.13.5`. The version must match what the target's runner pins.
- Install the exact pinned versions with `pip install --no-deps -r requirements.lock`. Record `pip freeze` and the interpreter in the receipt.
- This is the only network use: PyPI from the login node. If compute nodes lack outbound network, the venv is built on the login node and only read by jobs.

## 3. The array job

```
#SBATCH --account=bhvk-delta-cpu  --partition=cpu
#SBATCH --array=0-(N-1)%K          # K concurrent tasks; K <= 16 to start
#SBATCH --cpus-per-task=1 --mem=<from tier3's peak + 50%> --time=<2 x max measured per-mutant wall, capped at 4h>
#SBATCH --output=<rundir>/logs/%A_%a.out
```

Each task:
1. `mkdir /tmp/mnv-$SLURM_ARRAY_JOB_ID-$SLURM_ARRAY_TASK_ID`, then extract the tarball into it.
2. Check the target runner's sha, so the target's own sha checks still apply.
3. Read line `$SLURM_ARRAY_TASK_ID` of the committed names file and run that one mutant with the target's exact command line.
4. Write one receipt line: name, rc, verdict, wall seconds, node, runner sha and tarball sha. Also keep the last 40 lines of the log.
5. Write both to `<rundir>/results/`, then remove its `/tmp` directory.

Nothing is written outside `<rundir>` and the task's `/tmp`.

## 4. Results back

- `rsync` of `<rundir>/results/` only (text) through the master into a fresh local directory.
- Committed before reading, as with the NERSC connector.
- If Joseph's master has ended, the jobs still finish on Delta, and retrieval waits for his next login. Nothing is lost.

## 5. Budget and the balance gate (like iris's)

- **Calibration first** (its own GO): one 1-task, 1-core, 2-minute job. Read `accounts` before it and after it (allowing for refresh lag). This gives the charging unit and the per-job minimum. The design uses the measured factor, not an assumption.
- **Budget line per campaign:** held = N × cores × wall_limit_hours × factor. This is the worst case, at the wall limit.
- **Gate in the launcher.** It parses `accounts` for `bhvk-delta-cpu` immediately before `sbatch`. It refuses if held > remaining − reserve.
  - The reserve is 300 hours, proposed because the allocation is shared with the group.
  - It also refuses if `accounts` is unreadable, if `ssh -O check delta` is not "Master running", or if the run directory already exists.
- **First campaign, as an estimate pending tier3's runtimes:** 30 mutants × 1 core × ≤ 4 h. If charged per core-hour, that is ≤ 120 h held. If whole nodes are charged, it is 128 × that, which the gate would refuse, so the calibration decides.

## 6. The launcher (to be written; the director's GO is on its exact sha)

`delta_launch.sh <campaign> [--check-only]` runs these gates in order, each failing closed:
1. The master is running.
2. AC power, as for cov2d's windows.
3. The tarball sha matches the committed manifest.
4. The names file and runner shas match the committed values.
5. The balance gate passes.
6. The run directory is new.

Then, in a single ssh session: rsync, re-hash, `sbatch --parsable`. The job id goes to a local receipt, and only the rc is printed. A separate `delta_fetch.sh <rundir>` brings the results back.

## Order of GOs requested
1. A **second read-only probe**:
   - `scontrol show partition cpu`
   - `sinfo -p cpu -o "%n %c %m" | head`
   - `sacctmgr show assoc user=jbailey2 format=account,partition,maxjobs,maxsubmit`
   - `scontrol show config | grep -i -E "MaxArraySize|MaxJobCount"`
2. Calibration job (≤ 1 core-hour).
3. Venv setup in a new run directory.
4. The first campaign, on the launcher's exact sha.

## 7. First target: tier3's 30 IBUCOV-F M5 gate mutants (from tier3-design's answer, checked here)

`<pkg>` = `docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128`

**Pinned inputs.** I checked each with git in this worktree.

| Input | Value |
|---|---|
| Code commit | M5 `025b0f6936a5dc35421409d3f7abe461cbd0f426` (**not** current main) |
| Runner | `<pkg>/gpu-bulk/mutants_ibucovf_bulk.py` at M5, sha256 `46945df3baab4b24ffcab2816c33ba94733aed2be9a9acd0c38e5f9f7728f709` (M5's runner, not #1752's f2565daa) |
| Tree check | `git rev-parse M5:<pkg>/gpu-bulk` = `git rev-parse 15fc54ce:<pkg>/gpu-bulk` = `a24756455ef0d94911a56eb5b3a17567a3d32ba7`. Checked before archiving; both ids go in the manifest |
| Names | `<pkg>/receipts/gate-a5m5-20261205/a5m5-left-bulk.txt` at 29383b9c (PR #1752, unmerged), sha256 `918864b729ababb0cc7c280a9c09b66d59c224a48d1bd19c9fac69299f79764c`, 30 lines. Staged beside the archive and re-hashed on Delta |
| Archive | `git archive M5 -- <pkg> nd-unfolding 2d-unfolding`, 209.6 MB gzipped. The runner's mirror symlinks both unfolding trees and reads only in-tree inputs |
| Python | `cray-python/3.12.12` venv with numpy 1.26.4 (local: 3.12.2, numpy 1.26.4); unittest only. Also needs bash, git, tar, shasum (perl Digest::SHA) and coreutils |

**Command per task.**
- Working directory: `<pkg>/gpu-bulk` of the task's `/tmp` copy.
- Environment: `TMPDIR=<task /tmp>`, plus `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS` and `VECLIB_MAXIMUM_THREADS` all set to 1.
- Command: `python3 -I -B mutants_ibucovf_bulk.py NAME [NAME]`.
- The runner is used unmodified. Its rc meanings stand: 0 all killed, 1 any SURVIVED or BROKEN, 2 refused, 7 baseline or platform failure.

**Shape.**
- 2 names per task gives 15 tasks.
- Locally that is about 16 min baseline + 2 × 16 min. Worst case is 3 × 3600 s at the suite timeout, so the wall limit is 3 h 15 min.
- `--cpus-per-task=1`; `--mem=4G` until a MaxRSS is measured.

**The pilot is task 0 alone, run first.** Per the director's ruling of 12-06 it runs the baseline plus 3 cross-platform controls: `controls-names.txt` (sha256 a1425eee…), which holds b-smoke-out, b-staged-size-off and b-steps-touch. Each is `killed` in the laptop pass-1 logs at 6eff18d0 (A, B and C), appears once in the M5 runner, and is not among the 30. If any control isn't `killed` on Delta, nothing from Delta counts and the result goes to the director. The pilot doubles as the calibration job, and the array follows only if it passes.
1. Its baseline line is the platform check: GNU tar and coreutils vs the macOS development platform. If it isn't "baseline suite passes … 83 tests, none skipped", rc is 7 and nothing counts.
2. It measures `sacct` MaxRSS and Elapsed.
3. `accounts` before and after it gives the charging factor.

**Budget.** If charging is per core-hour, held = 15 × 3.25 ≈ 49 h, against 1208 remaining − 300 reserve. The pilot decides before the array is submitted.

**Per-task receipt** (tier3's list):
- the runner's full stdout+stderr and its rc;
- `python3 -VV`, numpy's version, `tar --version | head -1`, the hostname;
- sha256 of the four staged files (mutants_ibucovf_bulk.py, test_ibucovf_bulk.py, ibucovf_bulk.py, ibucovf_bulk_connect.template.sh);
- the M5 id;
- sacct MaxRSS and Elapsed.

On SURVIVED or BROKEN, that name is rerun alone to capture the suite's stderr tail. The runner is not modified.

**Director's ruling (12-06).** Delta kills count if all of the following hold:
- (a) Delta's baseline passes the same suite: Bulk, BulkRev2 and BulkDriver, 83 tests, none skipped. A Delta-only failure or skip is a STOP.
- (b) all 3 controls are KILLED.
- (c) the runner sha and the pinned tree are re-hashed on Delta.
- (d) the verdict rules are unchanged: BROKEN or a timeout is rerun alone and never counted.

Only one of Delta and tier3's laptop resume runs at a time; the laptop is the fallback.
