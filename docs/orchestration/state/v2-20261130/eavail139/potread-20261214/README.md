# POT_Total discriminating read: launch package (eav139, 2026-12-14)

It runs nothing by itself. A submit needs all of the following:

- the director's GO for `connect_potread.sh`'s sha256 and mode;
- a cov2d window whose eav139 token lists `EAV139_EXEMPT_JOBS`;
- the new family `eav139_potread` at every fence.

## What it answers

Our data exposure is Σ POT_Used = 1.057394261158926e21 over the 12 ME FHC playlists. The paper we compare to prints
1.061e21. The question is whether the printed number is consistent with Σ **POT_Total** instead.

- Spec: `../records-20261214/POT-TOTAL-SPEC.txt` (sha256 d8182039…, approved; the rule is frozen).
- Route: **R2**, a direct ROOT open of each data anatuple on a compute node (DIR-RULING-POTREAD-ROUTE-20261214). No
  input is cov2d-protected, so the noatime staging of route R1 is not used.
- No event tree is read, and our normalization does not change: the result is descriptive.

## The verdict rule (as frozen in the spec)

1. **Self-check, which must pass first.** Each playlist's U equals `expected-u.json` (copied from potcheck.json) to
   ≤ 1e-12 relative, and every file was read without error: it passed the preflight (its own canonical path, a
   regular file, one link), opened with a Meta tree holding POT_Used, every entry and branch read with status > 0 and
   a finite value, each branch's entry count equal to the tree's, and was still the same file (device, inode)
   after the read; and every U and T sum is finite. A refused preflight stops the run
   before any file is opened.
   - Else **STOP** ("file set or reader differs from production"): no T anywhere.
   - In that case the TSV's POT_Total column is `-` and the summary carries no T key.
2. **UNDETERMINED** if any file's Meta lacks POT_Total. The count and the paths are reported.
3. **SUPPORTED** if |T − 1.061e21| ≤ 5e17, else **REFUTED**. Either way T, T/U and the per-playlist T/U are reported.

The 1e-12 tolerance is safe. The q2 triage read our 1A with this same loop (`triage/scripts/probe.py` lines 17-25)
and got 8.972756120489265e19, against production's 8.972756120489268e19: 3e-16 relative.

## Files

| file | role |
|---|---|
| `pot_meta_sum.py` | the reader (in the job): preflight, Meta sums per file in readset order, the rule above, `potread.tsv` (8 columns, the last `error`) and `potread-summary.json`, written to `out.partial` and renamed whole. Exit 0 SUPPORTED or REFUTED, 3 UNDETERMINED, 4 STOP, 2 input error; a worker lost past 1500 s raises (no verdict) |
| `sbatch_potread.sh` | the job, `<PW> <M> <BSHA>`: refuses BASH_ENV/ENV and a restart; takes `PW/run.lock`; clean clone at M; bound.sha256 is the file the login hashed (BSHA), 9 rows, `sha256sum -c --strict`; PyROOT by literal paths (the conda that built root_6_28, then `conda activate` of its prefix; no setup script); PyROOT import check; 16 workers |
| `login_potread.sh` | login step (saul), `bash -s <M> submit <EXEMPT>` |
| `connect_potread.sh` | the fleet's launcher: `submit <M>` or `fetch <PW name>`, each `[--check-only]`. Rendered power and portability blocks |
| `fetch_potread.sh` | read-only fetch: the job id through a checked descriptor; the logs by exact name (login.log, cancel.txt, sbatch-line.txt, tee.rc, job-<id>.out/.err, env-<id>.log); the bound sums; the two outputs; a MANIFEST |
| `fill_potread_pins.py` | generates `readset-potread.tsv` (from `2d-unfolding/playlist_manifests/MEFHC_Data.txt`) and `expected-u.json` (from potcheck.json, duplicate keys refused), validates both with the reader's own loaders; fills the BOUND block and the launcher pins; `--check` fails on any drift |
| `fence-build.json` | job_fence_check at build (branch base origin/main 1a0b5963 plus this package): 0 hits over 1818 rows, 36 protected paths, 361 atime files |
| `tests/` | `test_pot_meta_sum.py` (27), `test_potread_login.py` (54, with the job script's own checks), `test_potread_connect.py` (29), `mutants_potread.py` (120) |
| `reads/` | read 1 (codex-school2, high, at af90adec) and read 2 (the same, at fc5ce801): each verbatim report, its prompt and run record, and a `DISPOSITIONS.md` |
| `mutant-runs/` | mutant receipts: the full run at cc926328 (97/97), the full run at the PR head ac587067 (108/108), which covers the read-2 mutants, the GPU re-bind's full run at 9f6089fd (117/117), and the D01 Features fix's targeted run at ace54bde (G1-G12, 12/12) |

Built from the F0 launch package (`lane/eav139-f0-launch-20261214`, PR #2196).

- Carried unchanged: the login's cancel_all, stop, traps and publish body; the queue-fence loop and EXEMPT matching;
  the launcher's gates, snapshot, cert check, blinding scan and step (two RCMD strings changed, below); the fetch's
  walk, plain, same and show. Reduced to this package's one mode: the login's finish. Extended: the fetch's MANIFEST
  loop (npz-not-read, out.partial pruned).
- Changed after read 1 (each row in `reads/read1-af90adec-codex-school2/DISPOSITIONS.md`):
  - login: the sacct checks moved into fence(), which also refuses any eav139_potread job in sacct's 14 days; the
    queue fence now runs after job_fence_check; sbatch must print a bare id; the read-back checks JobId and records
    Requeue and OverSubscribe; BASH_ENV, ENV, SLURM_CLUSTERS and SLURM_CONF are refused; the quota row must be
    /pscratch with numeric fields; PW is made 0700; the BOUND block must have 9 rows and is checked with --strict;
    the job gets BSHA;
  - launcher: both RCMDs start `exec env -u BASH_ENV -u ENV`;
  - fetch: exact log names in place of globs; the job id is read through a checked descriptor (at most 20 digits);
    with no id, sacct by name over 14 days; the MANIFEST lists npz names without opening them;
  - the fence JSON: exact integer types and duplicate keys refused.
- Changed after read 2 (`reads/read2-fc5ce801-codex-school2/DISPOSITIONS.md`):
  - reader: an overflowing U or T sum is a STOP, with the summary still valid JSON; a NUL in a readset path is
    refused; each branch's entry count must equal the tree's; the pool wait is 1200 s;
  - job: the bound list is copied once into run.lock, and the hash, the count and the check all read that copy;
    activate.d is recorded;
  - login: the read-back record must begin `JobId=<id>`; the quota's used field must be digits with an optional `*`;
  - fetch: the id file's byte size must match its digits (and at most one newline); `out.partial` present, or only one
    of the two results, is an error, and out.partial is pruned from the MANIFEST.
- GPU re-bind (the director's GPU-only rule of 2026-12-15, "no new m3246 CPU"; plan accepted 2026-12-16, no new read;
  the job script is byte-identical):
  - login: iris reads the `m3246_g` row; sbatch takes login_t0.sh's SB flags, `-A m3246_g -C gpu --gpus-per-node=4`,
    with `-q debug`; the read-back requires `Account=m3246_g`, exactly `QOS=gpu_debug`, `Features=gpu` and
    `TresPerNode=gres/gpu:4` (gated, no longer only printed);
  - tests: the fake sbatch reads back Slurm's GPU forms (QOS `gpu_<q>`: `arrays-a-run-20261211/debug-20261216T072503Z/s.out:50`;
    `TresPerNode=gres/gpu:4`: `final-members-run-20261211/smoke-20261211T064149Z/s.out:69`); a planted test refuses
    `Account=m3246` and a missing, `cpu`, empty or compound Features; mutants G1-G9;
  - the limit this re-bind disclosed (no committed receipt showed a GPU job's Features field; the gate assumed
    `Features=gpu`) is closed by the D01 fix below.
- D01 Features fix (the director, 2026-12-17, from the T0 smoke STOP):
  - real form: Perlmutter reads `-C gpu` back as `Features=gpu&a100` (power-predicate's T0 smoke, receipt 3a52e673,
    `fs4-t0-fleet-20261214/receipts/smoke-20261217T133037Z/s.out.txt:17`). The old gate (`Features=gpu` only) would
    have STOPped and cancelled every real submit;
  - login: the read-back requires Features to be exactly `gpu` or `gpu&a100`; anything else STOPs and cancels;
  - tests: the fake sbatch reads `-C gpu` back as `gpu&a100`, so every submit test runs on the real string; a new test
    submits on `gpu&a100` and on plain `gpu`; the planted test replaces the whole field and refuses absent, `cpu`,
    `cpu&a100`, empty, `a100`, `gpu&hbm80g`, `gpu&a1000`, `gpu&a100&hbm80g`, `a100&gpu` and `gpux`; mutants G10-G12
    (the real form refused, any `gpu&` compound accepted, a `gpu&a100` prefix accepted), G6/G9 re-anchored;
  - the F0 login only records Features (login_f0.sh:549-551, not gated), so it needs no fix.
  - re-pin (fill_potread_pins.py): login_potread.sh db8dcd856a037445e4f281d3196d9ca3cbe289a33671122fd2a7f420d6c3034a ->
    88dade729051ac5b4422a5f033285058885c40c78d319dc42c2e39804434fde9; connect_potread.sh (its SL_SHA)
    82a83d19cc7c3ed19a4f64a10c19423c68055d0b8412d82ca891e480be4030fb ->
    371dea6a9e9853b06e8ec2fbd311016d1392271b875fd079352e9885ab231d6e; fetch_potread.sh ae475864 and sbatch_potread.sh
    4c08a2fc unchanged. The POT GO names the new connect sha.

## The login, in order (each step refuses with STOP)

1. **Arguments and environment.** ENS_DRY_RUN, BASH_ENV, ENV and the Slurm input variables (SLURM_CLUSTERS and
   SLURM_CONF included) are refused. PYTHONPATH and the other PYTHON* variables are cleared before any python runs;
   the NERSC login sets PYTHONPATH=/opt/nersc/pymon.
2. **Lock and fences.**
   - The submit lock `eav139-potread-submit.lock` is taken by an exclusive mkdir.
   - The fence: no eav139_potread job queued, and no job of ours that EXEMPT does not name (squeue); no cov2d job
     unended, and no eav139_potread job at all in the last 14 days, whatever its state (sacct). This read is one
     submit: a second needs a new GO and a person to look first.
3. **PW.** `eav139-potread-<UTC>`, reserved by an exclusive `mkdir -m 0700`.
4. **Deploy.** A fresh clone at M, clean, then the BOUND block: exactly 9 rows, `sha256sum -c --strict`, over the
   reader, the job script, the two generated files, their two sources, job_fence_check.py, make_readset.py and the
   protected-path config make_readset reads. BSHA, the sha256 of bound.sha256, goes to the job.
5. **Budget.** iris: 0.5 GPU node-h is at most half the m3246_g balance. lfs: at least 1 GiB of headroom. The job script
   copy must match its bound digest.
6. **Just before sbatch:**
   - `job_fence_check.py --repo <clone> --readset <bound readset>`, which must give rc 0, 0 hits, 1818 rows, 36
     protected paths and no read-mode mismatch;
   - then the fence of step 2 again, last, so no queue or sacct change hides behind the scan;
   - then sbatch `-A m3246_g -C gpu --gpus-per-node=4 -q debug -t 00:30:00 -N 1 --exclusive --no-requeue -J eav139_potread`, whose output
     must be the bare job id;
   - then the read-back, which must find one record, JobId that id, with that name, `Account=m3246_g`,
     `QOS=gpu_debug`, the time limit, one node, Features exactly `gpu` or `gpu&a100` and `TresPerNode=gres/gpu:4`, and not an array
     (Requeue and OverSubscribe are printed, not gated);
   - then SUBMITTED.

The job fence check therefore runs twice: at build (`fence-build.json`, and a test that reruns it on this checkout)
and on the login just before sbatch.

## Deviations from the spec, and limits of the tests

- **Route R2, as ruled, so the TSV has no per-file staged sha256.** There is no staged copy, and hashing 0.9 TiB would
  mean reading every byte. Each row records size and mtime instead.
- **GPU node, not the spec's CPU node.** `POT-TOTAL-SPEC.txt:90,93,95` gives one CPU debug node on pool m3246. The
  director's GPU-only rule (2026-12-15) moves it to one GPU debug node on m3246_g, at the same 0:30 and 0.5 node-h.
  The job itself is unchanged.
- **Run it on the fleet.** The real-fence tests and the launcher tests run against this checkout. On a host the power
  predicate does not list, the launcher tests skip by design, so the mutant runner's skip gate refuses there.
- **What the job script's local tests reach.** `JobScriptInside` runs a copy whose PW pattern and conda paths point
  at a temp dir, with a fake git. Tested there: BASH_ENV/ENV, restart, BSHA (value and format), row count, --strict,
  run.lock, an existing PW/out, a drifted bound file, and a missing conda binary or prefix. Not tested locally: a
  failed git rev-parse or status, the conda hook, `conda activate`, the readlink checks, the PyROOT import, and the
  reader under real PyROOT (the reader's tests use a fake ROOT). Only a real run shows those.
- **Activation scripts.** `conda activate` runs root_6_28's own `etc/conda/activate.d` scripts. The job records their
  sha256 in its output before activating and does not gate on them: the env is the account's production PyROOT env.
- **The remote login shell.** `env -u BASH_ENV -u ENV` clears both for the login script and everything it starts,
  but sshd's own `bash -c` that runs the RCMD starts before it. The login also refuses both, for a start without this RCMD.
<!-- absence-ok: scoping statement about which job-script guards the local tests can reach -->

## Cost

- Budget: 1 GPU debug node (m3246_g), time limit 0:30, at most 0.5 GPU node-h (the spec's figure, about 0.3 expected; the
  job is serial with no srun, so the node's GPUs sit idle).
- The read touches only the Meta tree of 1818 files, with 16 workers.
- Lane effort is in the spec.
