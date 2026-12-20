# E, the node-class witness (tier3-design, 2026-12-15)

The job that [`STEP4-T1-INTERFACE-SPEC-ERRATUM-3.md`](../STEP4-T1-INTERFACE-SPEC-ERRATUM-3.md) ("The node-class witness")
requires before erratum 3 binds. It follows that section and the limitation-resolver's (LR's) rulings of 2026-12-15:
the E1 edges are read in place, and the root-leaf check runs inside the job.

**STATUS (2026-12-18): A FIX AT A NEW M, NOT YET DEPLOYED. SUBMIT #2 ran as job 63414737, which stopped at the node
record (exit 2:0 after 28 s).**
- **Job 63414737:** submitted 2026-12-18 10:42Z under DIR-GO-EWSUBMIT-2-20261218, readback QOS `gpu_debug`
  (`receipts/submit-20261218T104151Z/`).
  - Its first srun step started with an empty environment: `node.txt` reads "execve(): bash: No such file or directory".
    See "Real-Slurm premise: srun under `--export=NIL`".
  - The diagnostic fetch (DIR-GO-EWFETCH-DIAG-20261218) is `receipts/fetch-20261218T105637Z/`. Its `pre.json` is held
    out, as `OMITTED.txt` explains.
- **The fix (DIR-RULING-EW-SRUN-EXPORT-1218):**
  - SRUN carries `--export=ALL`.
  - The deploy, stage and W move to `/pscratch/sd/j/josephrb/e-witness-20261218{-deploy,-stage,}`. The login refuses an
    existing deploy or stage (`login_e_witness.sh` deploy mode) and the job refuses an existing W (`sbatch_e_witness.sh`
    "a fresh root only"). The 20261215 roots stay as evidence, for ops' delete list.
  - Step 3's code-identity pairs carry `revision` (see "The job", step 3).
- **Next:** cov2d's fence r2.3 for the new pins, then DEPLOY at the new M, SUBMIT and FETCH, each with its own GO and
  window.
- **The refused first SUBMIT:** 2026-12-18 09:44Z, DIR-GO-EWSUBMIT-20261218.
  - The cause was the QOS request name (see "Real-Slurm premise"). The receipt is `receipts/submit-20261218T094455Z/`.
  - DIR-RULING-EW-QOS-B-1218 put a `-q debug` override in the login. The deploy stays as it is.
- **Deploy:** run once on 2026-12-15 under DIR-GO-EW-DEPLOY-20261215, token ACK-COV2D-EWDEPLOY-20261215T123742Z.
  - It printed `DEPLOY-OK` at M `93b0d63fc7c6c56dc17b55ef7763aac5897304db`, with rc 0.
  - The receipt is `receipts/deploy-20261215T123838Z/`.
  - The deploy (`/pscratch/sd/j/josephrb/e-witness-20261215-deploy`) and the stage were created there.
- **Reviews and tests:** LR's owner read (2026-12-15) passed the package with one required fix (the lanes'
  environments), made together with LR's two minors. LR's scoped re-read passed ("PASS WITH MINOR … nothing blocks"),
  and its wording residuals are fixed. Tests pass (59 and 49), and every mutant is killed (job 100/100 with the seven srun/revision mutants of run 6, driver 77/77 with the three QOS mutants of run 5;
  see "Tests and mutants").
- No NERSC action happens without the director's GO.

**MEASURES:** whether one `gpu_debug` node, run at erratum 3's classes (P = 4 lanes × 32 threads, `--gres=none`,
`--cpu-bind=none`), reproduces three CPU-node or step (iii) references bit for bit, with the code held fixed.
**CANNOT AUTHORIZE:** a binding. The compute-director accepts or rejects the witness.

## What it tests and what it does not

- **Tests:** the node class only. Each row runs from ITS reference's deploy commit, so every file its reference
  recorded in `code_sha256` is byte-identical:
  - the C3 and closure rows from 62963719's deploy, at `ce85acbeb54ba9b50c19e9befcc021a39101cbaf`;
  - E1 from step (iii)'s deploy, at `2741a8b0556c94ae7ce159655cc903d6acb58ae1`.
- **Does not test the T0 fix** (#2011: placement, the barrier, the staging hook, the relocation map). The rows run at
  the pre-fix pins on purpose. The erratum's section says why those changes are T0's, proven by the T0 rerun's smoke.
- Both deploys' `setup_salloc_env.sh` have sha256 `ea3c6998d33f45c831b80da5e5228032a19fc392018ede54a7f52f2f283d1d48`
  (`git show <pin>:setup_salloc_env.sh | sha256sum` at each pin), so the environment script is the same for all three
  rows.

## The rows

| row | runs from | reference | its sha256 |
|---|---|---|---|
| `E1_-` (s5p_numerics, fixed edges) | step (iii)'s deploy | `pfbs-20261210/runs/E1/pfb_E1_b-_j-.npz` | `95f5a9b6…` (step (iii) SUMS `88e6c2bc…`) |
| `fs4_T0B0_C3_s800008` (s5n_pseudo) | 62963719's deploy | `fs4-20261210/runs/T0B0/c3/nominal_a0_s800008.npz` | `824b1a94…` |
| `fs4_T0B0_B_closure_nuwro` (s5p_nullexp) | 62963719's deploy | `fs4-20261210/runs/T0B0/closure/closure_nuwro/fs4_T0B0_closure_nuwro_s991000.npz` | `7fa64150…` |

The full digests, argv and code maps are in `pins.json`.

## Files

| file | what it is |
|---|---|
| `make_e_witness.py` | Writes `pins.json` from committed records only (git blobs at named commits). `--check` exits 1 on any drift. |
| `pins.json` | Pins, references, argv, code maps, edges digests and the compare files' digests (schema `e-witness-pins/1`). |
| `e_witness.py` | The job's `pre`, `compare` and `argv` steps, run as `python3 -I`. |
| `sbatch_e_witness.sh` | The job: 1 `gpu_debug` node, 0:30:00, one srun step with 3 lanes. It has a local test mode (`EW_LOCAL_TEST=1`). |
| `test_e_witness.py` | 59 tests: unit tests, `pre` and `compare` end to end on a temp fixture, the job in local mode, the Slurm branch's srun argv, and the generator. |
| `mutants_e_witness.py` | 100 mutants on a sparse shared clone at a head, after a baseline with a skip census. |
| `connect_e_witness.sh` | The gated driver on the fleet: one attached connect per call (see "The driver"). |
| `login_e_witness.sh` | Sent on stdin to a NERSC login node: `deploy <M>` or `submit <M>`. |
| `fetch_e_witness.sh` | Sent on stdin: `<job id>`; read-only (sacct, a listing, a tar of a fixed list). |
| `make_ew_fleet.py` | Fills the login's SUMS block and the connect's SL_SHA/SF_SHA; renders the power and portability blocks. `--check`. |
| `test_ew_fleet.py` | 49 tests: generator, launcher gates, a real step, the fetch pass check, login deploy/submit, fetch. |
| `mutants_ew_fleet.py` | 74 mutants of the driver's four files; the generator runs after each mutation (UNDONE verdict). |

## How the pins are made (`make_e_witness.py`)

- **T0 rows.**
  - The pin `ce85acbe` is checked against 62963719's `.out` start line.
  - The argv comes from `fs4_t0_queue.py`, regenerated at that pin from a `git archive` of its inputs. The generator
    refuses unless the regenerated sums equal the committed `fs4_t0_queue.sha256` (117 rows).
  - Each product needs its `.end` stamp and its line in `log-full/SHA256SUMS`.
  - The deploy path comes from 62963719's `env.log`.
- **E1.**
  - The pin `2741a8b0` is checked against step (iii)'s `logs/DONE`.
  - The SUMS file must have the spec's prefix `88e6c2bc`.
  - The 13 edges digests must equal the committed copies.
  - The runner sha is checked against the rerun plan, and the deploy against `r2-remote-sent.txt`.
- **Run-branch dependency.** The T0 receipts live on `origin/run/fs4-t0-full-submit-20261210` at
  `f02b1d758b28a8a8443858f93e133bbd758346fc`, which is not on main. That commit must stay reachable, or `--check`
  refuses.
- **Compare files.** `nd-unfolding/fs4_manifest.py` and `fs4t1_manifest.py` are pinned at
  `62bc0b306b8e3635f8b6d96738ae7cf0461606d2`. If main changes either file, the job refuses at its pre-step (fail
  closed), and the pins must be regenerated and re-read.

## The job (`sbatch_e_witness.sh <M deploy> <M>`)

Order (LR):
1. Guards: one node, the job name, QOS `gpu_debug`, TimeLimit 00:30:00. The stage must exist and W must not. The M deploy
   must be at M, clean, and hold this package.
2. **pre** (`e_witness.py pre`). It stops at the first failure, and `pre.json` keeps the steps that passed:
   1. both deploys at their pins and clean (git, without refreshing the index), and the compare files at their pins;
   2. each reference's bytes against its SHA256SUMS line;
   3. code identity: every digest in the reference's `code_sha256`, `fs4.code_sha256` and `stability_probe.code_sha256`
      equals that file at the row's deploy. A key with no mapped file stops the job. Each recorded pair is
      `{file, sha256, revision}`, `revision` being the deploy's pin. With it, the repo's hash-binding check
      (`docs/orchestration/verify_hash_bindings.py`) verifies the pair by `git show <revision>:<file>` and not against
      today's worktree. Without it the 2026-12-18 fetch's `pre.json` could not be committed (`OMITTED.txt` there).
      A fetched `pre.json` with these pairs also needs its entries in `REVIEWED_REVISION_PINNED`
      (`nd-unfolding/tests/test_hash_bindings.py`) in the same commit, since that set must equal the tree's pairs.
   4. **the root-leaf check** (below);
   5. the 13 edges files that E1 reads in place, against their pinned digests;
   6. RECORD ONLY, never a stop (LR, MINOR 3): every input file a row names that no pin covers. That means absolute
      paths in its pinned argv, plus its reference's `fs4.opened`, `hypothesis.path` and `alternative.path` (the
      closure's nuwro.json among them); none under a run root or `/dev/shm`. For each it records the stat identity
      (size, mtime_ns, dev, ino) and, up to 64 MiB, the sha256. Directories (the t0 rows' `--bank` and `--detector-dir`
      argv values, `…/ensemble-stage-20261208/bank` and `bank_detector`) get their stat only ("not a regular file"), so
      the bank has no content digest unless its files appear one by one in `fs4.opened` (LR's re-read, 2026-12-15). A
      relative argv path (e.g. `--hypothesis docs/…/null-mnvtune_v1-J.json`) is a file in the deploy, which step 1
      holds at its pin and clean, so step 6 skips it.

   A run root is matched as a whole path: followed by the end of the string or by a character that cannot continue a
   name. So `…/fs4-20261210-deploy/x` does not name the root `…/fs4-20261210` (LR, MINOR 2). The argv check uses the
   same match.
3. The node record: `lscpu`, `nproc` (≥ 128), and per deploy, under that deploy's lane environment (below):
   `python3 -VV`; the user-site flag and path and the files numpy and lightgbm import from; the lightgbm and numpy
   versions; `numpy.show_config()`.
4. The three rows in ONE srun step. Each lane:
   - starts under ITS reference's environment (below);
   - unsets `SLURM_CPUS_PER_TASK`, as the parent's lanes do (`sbatch_fs4_t0.sh` at `ce85acbe`, :106);
   - writes `env | sort` to `logs/<row>.lane-env-pre.txt`;
   - sources its deploy's `setup_salloc_env.sh` (the E1 lane then exports the four Python/git values again, as step
     (iii)'s runner does);
   - writes `logs/<row>.lane-env.txt`, and `logs/<row>.site.txt` (the user-site flag and path, and numpy's and
     lightgbm's files);
   - runs `cd <deploy> && python3 <argv>` under `/usr/bin/time -v`.

   The argv is the committed one with ONLY its output moved under W.
5. **compare**: `fs4t1_manifest.compare_witness`, unchanged, on each (witness, reference) pair.
6. `SHA256SUMS` over W, then `status.json`.

Exit codes: 0 EQUAL (3 of 3), 2 a usage or guard failure, 3 a pre-step STOP, 4 a row failed, 5 DIFFERENT, 6 a compare
STOP.

**The lanes' environments (LR, MAJOR 1).** The job itself re-executes under `env -i` with LC_ALL,
PYTHONDONTWRITEBYTECODE, PYTHONNOUSERSITE, GIT_CONFIG_NOSYSTEM, GIT_CONFIG_GLOBAL and EW_REEXEC. A lane must not inherit
those: PYTHONNOUSERSITE alone can change which numpy or lightgbm a row imports, outside every code digest. Each lane
gets its reference's environment instead.
- **t0 lanes (C3, closure).** 62963719 was submitted as `env -i HOME=… PATH=/usr/bin:/bin sbatch` of
  `sbatch_fs4_t0.sh` at `ce85acbe` (`#SBATCH --export=ALL,HOME=…`). The record is
  `t0-run/receipts/f1-sbatch-20261210T164733Z/command.txt` on `origin/run/fs4-t0-full-submit-20261210` at `f02b1d75`.
  Its lanes saw HOME, PATH, SLURM_*, the setup's additions, and whatever else Slurm or NERSC set in the batch
  environment (ENVIRONMENT, SLURMD_NODENAME, TMPDIR if the site sets it). Here a t0 lane gets this job's environment
  with the five names and every EW_* removed. This job's re-exec keeps only SLURM_*, so a t0 lane LACKS those
  non-SLURM_ batch variables (LR's re-read, 2026-12-15). The rows read TMPDIR (tempfile, ref_g1); no byte effect is
  expected, and `logs/<row>.lane-env-pre.txt` shows exactly what each lane had.
- **E1 lane.** 62950872 was the same submit of `sbatch_pfb_s_rerun.sh` (sha256 `81693010…`, at `9ef36d63`; see
  `step3/rerun/RERUN-PLAN.txt`), which is `#SBATCH --export=NIL`. It re-executes under `env -i` with exactly:
  `PFBCLEAN=1 LC_ALL=C PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null`,
  `HOME USER LOGNAME PATH=/usr/bin:/bin SCRATCH`, and `SLURM_JOB_ID SLURM_JOB_NAME SLURM_JOB_NUM_NODES SLURM_EXPORT_ENV`
  (:62-76). It exports the four Python/git values again after the setup (:108). The E1 lane gets the same names and
  values. So the five are right for E1 and wrong for the t0 rows; one blanket unset would have broken E1.
- **Not reproduced:** the parents' other exports (`D T0 TIME_BIN P Q L CAP_LEFT`; `D L OUT SHM COMMON_STR`). No
  nd-unfolding Python file at either pin reads them through `os.environ` or `getenv`.

The C3 row needs that unset: s5n_pseudo's `--threads` defaults to `SLURM_CPUS_PER_TASK` (else 32), and the C3 argv gives
no `--threads`. Without the unset, the step's 128 would reach the row and its meta.

## The root-leaf check (LR, 2026-12-15)

The bound compare has no path rule. So a meta leaf that records a run root would differ between the witness and the
reference, or (if the witness wrote into the reference root) be hidden. The check runs inside the job, on the references:
- It flattens each reference's meta with `fs4_manifest._flatten` (from the pinned compare checkout) and drops EXCLUDED.
- It lists every leaf whose value holds `/pscratch/sd/j/josephrb/pfbs-20261210` or
  `/pscratch/sd/j/josephrb/fs4-20261210`. `_flatten` does not descend into lists, so an index-aware walk names each place
  inside a leaf, such as `estimator_params[1].forcedbins_filename`.
- **E1's places must be exactly the four forcedbins paths:** `estimator_params[0..2].forcedbins_filename` and
  `refinement.classifier_params.forcedbins_filename`. They hold the edges path, which is why E1 reads the edges in place
  (the same path in witness and reference).
- **C3's and closure's places must be none.**
- The leaf list goes into `pre.json` step 4, whether the check passes or fails.

**The evidence behind those expectations:**
- **E1.** Step (iii)'s witness compared E1 across two roots (pfbs-20261209 → pfbs-20261210):
  `../step3/rerun/receipts/fetch-62950872/root/pfbs-witness-62950872.json`. The only meta leaves that differ are the four
  forcedbins leaves, plus `refinement.seconds`, which is in EXCLUDED. So no other E1 leaf holds a run root.
- **C3 and closure.** No committed compare across roots exists for them. Statically, s5p_nullexp records
  `hypothesis.path` and `alternative.path`, which are its argv input paths and sit under no run root. The in-job check
  confirms this on the real references before any row runs.
- **A leaf that holds the witness root** (W) in a witness product is caught by `compare_witness` itself as a
  `meta_differ` entry, because the reference holds its own root there. The tests plant one and see it reported
  (`CompareEndToEnd.test_witness_root_leaf_is_meta_differ`).

## The driver (`connect_e_witness.sh`)

It is `fs4-t0-fleet-20261214/connect_fs4_t0.sh` (power-predicate's T0 driver) with exact replacements: the gates, the
step and the fetch pass check are that file's code. The modes, the names and the fetch's fixed list are E's; T0's
full-go gate is dropped (E has no smoke/full pair). `diff` against the T0 file shows only those rows.

```
connect_e_witness.sh <sha256 of the connect, named in the GO> <cov2d token> deploy <M> [--check-only]
connect_e_witness.sh <sha256 of the connect, named in the GO> <cov2d token> submit <M> [--check-only]
connect_e_witness.sh <sha256 of the connect, named in the GO> <cov2d token> fetch <job id> [--check-only]
```

Three modes. Each needs its own director GO naming the connect's sha256 and the mode, and its own cov2d window.
Nothing chains.

| mode | cov2d token family (proposed) | window families= | on the login node |
|---|---|---|---|
| deploy | `ACK-COV2D-EWDEPLOY-` | `-` | clone the M deploy (`/pscratch/sd/j/josephrb/e-witness-20261218-deploy`) at M; M on origin/main; the 5 bound files; `mkdir` the stage |
| submit | `ACK-COV2D-EWSUBMIT-` | `ew_witness` | the deploy at M and clean; the stage present; W (`…/e-witness-20261218`) absent; both reference deploys at their pins and clean; no `ew_witness` queued; one sbatch; Slurm's readback `ew_witness` / `gpu_debug` / 1 node / 00:30:00, `scancel` on a mismatch |
| fetch | `ACK-COV2D-EWFETCH-` | `-` | sacct (one record, `ew_witness`, ended); a tar of W's `status.json`, `pre.json`, `compare.json`, `node.txt`, `SHA256SUMS`, `logs/*`, `argv/*` and the stage's `slurm-<job>.out/.err` |

The gates, all before any connect, in order:
1. usage;
2. the token of this mode's family;
3. the connect's sha256 is the GO's;
4. the script snapshot hashed against its pin;
5. power (the fleet power predicate);
6. the held cov2d window (guard rev 13, one 7-line block, `launch_by_utc` ahead, families as above);
7. the NERSC cert, by the ENS launchers' one automated form (`ssh-keygen -L` inside `certleft`);
8. no `.tape` path in the snapshot;
9. M is a commit and every bound row is M's blob in this checkout (not fetch).

**Known differences from its parents' logins and connects:**
- **No full-go gate.** E has no smoke/full pair, so T0's full-go gate is dropped.
- **No unended-cov2d refusal.** The login does not refuse on an unended cov2d job in sacct. Its parents and siblings
  do: `arrays-a-20261210/login_arrays_a.sh:131`, `f0-20261213/launch/login_f0.sh:218` and `fs4-t0-fleet-20261214/login_t0.sh:58`, each
  `stop "a cov2d job is unended"`. Three things cover it instead (DIR-RULING-EW-NAMED-ATIME-1218):
  - cov2d's `fence_ew` sections 12 and 13;
  - the window guard's pair refusal while the lock is held;
  - ew_witness is on R2-LL5D-STAGE's reader side, so the guard refuses it against `ensll5d_new_*`,
    `ensll5d_rerun_*` and `ensll5ddbg_new` both ways (guard r14.3, cov2d 2026-12-18).
- **The QOS is requested on the command line.** The login passes `-q debug` to sbatch (`login_e_witness.sh`, the
  `submit ew_witness` line). That overrides the job script's `#SBATCH --qos=gpu_debug`, which stays as bound at
  93b0d63f (DIR-RULING-EW-QOS-B-1218). See "Real-Slurm premise" below.
- **One window only.** The connect accepts exactly ONE lock block (the rev-13 form, which guard r14.3 still writes).
  A SUBMIT therefore runs only in a gap where no other cov2d window is held.

**Real-Slurm premise: the readback name is not the request name.**
- **The rule:** on Perlmutter a GPU debug job is REQUESTED as `-C gpu -q debug`, and Slurm READS IT BACK as QOS
  `gpu_debug`.
- **What failed:** the 2026-12-18 SUBMIT requested `--qos=gpu_debug` from the job script's header. sbatch refused it:
  "Job request does not match any supported policy", rc 1, no job id
  (`receipts/submit-20261218T094455Z/s.out.txt`).
- **Precedents that ran:**
  - `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fs4-t0-fleet-20261214/login_t0.sh:310` passes `-N 2 -q debug`;
  - `docs/orchestration/state/v2-20261130/eavail139/potread-20261214/login_potread.sh:223` ("-C gpu -q debug reads back gpu_debug");
  - `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/laterals139-rebind-20261215/sbatch_rebind.sh:8` ("Perlmutter reports a GPU job's debug QOS as gpu_debug").
- **What checks each side:** the login's readback regex (`gpu_debug|gpu_debug_…`) and the job's own guard
  (`sbatch_e_witness.sh:59-60`) check the READBACK, so they keep `gpu_debug`. The tests fake sbatch, so they cannot
  prove a request is accepted. `test_ew_fleet.py` asserts the exact argv (`-q debug` before the script) and that no
  argument names `gpu_debug`.

**Real-Slurm premise: srun under `--export=NIL`.**
- **The rule:** a job submitted with `#SBATCH --export=NIL` has `SLURM_EXPORT_ENV=NIL` in its environment, and srun
  reads that as its own `--export`. A step started without an explicit `--export` therefore gets no environment, so it
  has no PATH and a bare `bash` cannot be found. The job's re-exec (`sbatch_e_witness.sh`, the `env -i` block) keeps
  every `SLURM_*` name, so it keeps this one.
- **What failed:** job 63414737's node record, the first srun step: "error: execve(): bash: No such file or directory",
  "srun: error: nid001664: task 0: Exited with exit code 2" (`receipts/fetch-20261218T105637Z/root/e-witness-20261215/node.txt`).
  The lane step uses the same SRUN, so it would have failed the same way.
- **Precedents:**
  - `nd-unfolding/sbatch_fs4_t0.sh:9` submits with `--export=ALL,HOME=…` and runs the same srun steps at `:92` and `:163`;
  - `nd-unfolding/sbatch_pfb_s_rerun.sh:14` submits with `--export=NIL` and runs no srun.
  - E was the first package to combine the two. The director's grep of main (D01) found 4 scripts with
    `#SBATCH --export=NIL`, and only E uses srun.
- **The fix:** SRUN carries `--export=ALL`. The explicit flag overrides `SLURM_EXPORT_ENV`, so each step inherits this
  job's re-exec environment, which the lanes assume and the local tests' `SRUN=(env)` models. An absolute `/bin/bash`
  alone would not do: the t0 lanes' `env -u …` inherits the step's environment, and would still lack HOME and PATH.
- **What checks it:** the local tests cannot run srun. `test_e_witness.py`'s `SrunArgv` evaluates the Slurm branch's
  SRUN line in bash and asserts its argv, `--export=ALL` included. It also asserts that the node record and the lane
  step both run that SRUN and that nothing replaces it after the branch. Five mutants check these tests.

The login checks the bound files against the deploy again in both modes. The products themselves are not fetched:
`compare.json` holds their digests. `docs/orchestration/login-pins.txt` lists the connect as ACTIVE, so
`check_login_pins.py` checks the SUMS rows against the blobs at each commit.

## Tests and mutants

```
cd <this dir>
/home/agent/miniconda3/bin/python3 -B make_e_witness.py --check          # OK: pins.json
/home/agent/miniconda3/bin/python3 -B test_e_witness.py                  # Ran 59 ... OK, 0 skipped
/home/agent/miniconda3/bin/python3 -B mutants_e_witness.py --validate    # 100 of 100 apply exactly once
/home/agent/miniconda3/bin/python3 -B mutants_e_witness.py --head <40-hex>   # under an ops slot only
/home/agent/miniconda3/bin/python3 -B make_ew_fleet.py --check            # OK (5 bound files)
/home/agent/miniconda3/bin/python3 -B test_ew_fleet.py                    # Ran 49 ... OK, 0 skipped (Linux)
/home/agent/miniconda3/bin/python3 -B mutants_ew_fleet.py --validate      # 77 of 77 apply exactly once
/home/agent/miniconda3/bin/python3 -B mutants_ew_fleet.py --head <40-hex>   # under an ops slot only
```

Mutant receipts (fleet, serial, nice 19, under ops slots):

Run 1 (ffbce7bd, 2026-12-15 03:02-03:21Z, ops GO-combined): `mutants-run1-e.txt` 67/69 killed, `mutants-run1-fleet.txt` 67/74 killed, `mutants-run1-arm.txt` the arm log. The 9 survivors were test gaps, fixed in the tests of the commit after ffbce7bd (job guards now assert their own message; the stdin test's stub was `cat` under `env -i PATH=$JPATH`, not found, so it read nothing). Run 2 (4e3f49e9, 06:33-06:35Z, ops GO, scoped `--only` to the 9): `mutants-run2-e.txt` 2/2 killed, `mutants-run2-fleet.txt` 7/7 killed, `mutants-run2-arm.txt`; each killed by the test written for it. Totals: 69/69 and 74/74. LR's owner read (2026-12-15, at e43b64d9) asked for one MAJOR and two MINOR fixes, all taken in the commit after e43b64d9, with 24 new mutants (93 in all). Run 3 (89fd1dee, 08:54-09:11Z, ops GO): `mutants-run3-e.txt` 92/93 killed, `mutants-run3-fleet-baseline.txt` the driver baseline (48 = 48, no driver code changed), `mutants-run3-arm.txt`. The survivor `node-e1-after` (node.txt's e1 record without the exports after the setup) was a test gap: `env -i` already set PYTHONNOUSERSITE, so `user_site False` showed with or without the re-export. The fixture setup now unsets PYTHONNOUSERSITE, as a site setup might, so only the re-export brings it back. Test-only. Run 4 (1fb56840, 11:32-11:33Z, ops GO, `--only node-e1-after` after the baseline, census 56 = 56): `mutants-run4-e.txt` 1/1 killed by test_each_lane_runs_under_its_references_environment, `mutants-run4-arm.txt`. Totals: job 93/93, driver 74/74.

Run 5 (882c409d, 2026-12-18 09:54:13-09:55:24Z, dev-scale per ops, `--only qos-dropped,qos-gpu-debug,qos-after-script`): `mutants-run5-fleet-qos.txt` baseline 49 = 49 PASS, 3/3 killed, each by test_no_sbatch_argument_requests_gpu_debug and test_submit_sends_the_job_and_reads_it_back (DIR-RULING-EW-QOS-B-1218). Driver total 77/77.

Run 6 (47546ad7, 2026-12-18 11:13-11:16Z, dev-scale, `--only srun-export-dropped,srun-export-nil,lane-step-bare-srun,node-step-bare-srun,srun-replaced,revision-dropped,revision-one-pin`): `mutants-run6-srun.txt` baseline 59 = 59 PASS, 7/7 killed (DIR-RULING-EW-SRUN-EXPORT-1218). Job total 100/100.

LR's three planted-meta refusals and the mutants that each one kills:
- an extra E1 root leaf: `roots-e1-any`;
- a C3 root leaf: `roots-others-any`;
- a missing forcedbins leaf: `roots-subset`.

Each refusal runs as a unit test (`RootLeaves`) and end to end (`PreEndToEnd`). The equivalent mutants left out are
listed, with the reason for each, at the top of `MUTANTS` in `mutants_e_witness.py`.

## Done and waiting

- **Done:**
  - cov2d accepted the three token families and `ew_witness` as a job family on 2026-12-15;
  - the M deploy and the stage were created on 2026-12-15 (see STATUS).
- **Waiting:**
  - cov2d's fence r2.3 for the new pins (deploy, submit and fetch);
  - the DEPLOY at the new M (`e-witness-20261218-deploy` and `-stage`);
  - the SUBMIT, which creates W (`/pscratch/sd/j/josephrb/e-witness-20261218`);
  - then the FETCH, which needs its own GO and window (families `-`), and the verdict.
