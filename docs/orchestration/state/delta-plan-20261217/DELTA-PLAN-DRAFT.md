# Delta plan: DRAFT (infra-247, 2026-12-17)

**SHELVED 2026-12-17 by DIR-RULING-DELTA-20261217; revisit only if a NERSC outage blocks a critical step.**
(Kept as a record. The director's reasons: Duo MFA means Joseph must be present at every connect, and the group's
~150 GPU node-h is small against our 12,028 on m3246_g plus m5425 CPU.)

Status: **draft for the director**, due 2026-12-20. It is a plan only: nothing here connects to NERSC or Delta, submits a
job, or contacts NCSA or ACCESS. No Delta or NERSC read was made to write it. Every fact cites our file:line at main
81e89c66 (or the 12-06 Delta probe branch `lane/delta-probe-20261206`, path `docs/orchestration/state/delta-20261206/`,
abbreviated `PROBE/`), or a public doc URL read on 2026-12-17. Where nothing supports a fact, it says **unknown**.

Decision context: Joseph said "Delta firm YES (setup 12-19, plan 12-20, kill if no prod job by 2027-01-15)", as relayed
in the director's log (hub resume director.md, 2026-12-16T07:26Z). He also ruled "gpu or delta only" on 2026-12-15
(`docs/orchestration/state/measurement-paper/v21-design/PROTON-MULTIPLICITY-20261216.md:146`).

(The 2027-01-15 drop milestone that this draft carried was removed when the plan was shelved: nothing is planned.)

## 0. What Delta is, against Perlmutter (facts for porting)

| Item | Perlmutter (ours now) | Delta | Source |
|---|---|---|---|
| OS | unknown (not stated on the NERSC pages read) | Red Hat; the docs title says "New OS, Red Hat 9", but an older job transcript shows "RedHat 8.4". Confirm at first login | https://docs.ncsa.illinois.edu/systems/delta/en/latest/index.html ; …/user_guide/running_jobs.html |
| Login | our own session | Duo MFA; ssh keys disabled for general use. Our 12-06 runs went through Joseph's ssh master (`~/.ssh/cm-delta`) | …/user_guide/login.html ; PROBE/DESIGN.md:9 |
| GPU node | 4×A100, `-C gpu` | `gpuA100x4`: 4×A100 40 GB, 64 cores, 256 GB (the default GPU partition); also gpuA40x4, gpuA100x8, gpuH200x8, gpuMI100x8; 48 h max | https://docs.nersc.gov/systems/perlmutter/architecture/ ; …/user_guide/architecture.html |
| GPU account | `-A m3246_g` | `bhvk-delta-gpu`: 623 of 1000 h on 2026-12-06; a group allocation, not ours alone | `…/arrays-a-20261210/login_arrays_a.sh:284` ; PROBE/DESIGN.md:10–11 |
| CPU account | m3246 (no new CPU, Joseph 12-15) | `bhvk-delta-cpu`: 1208 of 6000 h on 12-06, ~1187 after our M5 campaign | PROBE/budget-ledger.tsv |
| Charging | node-hours | SU = max(core share, memory share, GPU share). A whole 4-GPU node for 1 h = 4 SU; partition factors gpuA100x8 1.5, gpuH200x8 3.0. Our 12-06 CPU jobs billed per core (billing=1000 per cpu, 512 per GB) | …/user_guide/job_accounting.html ; PROBE/budget-ledger.tsv |
| QOS | debug / regular (read back as gpu_debug / gpu_regular) | not stated in the docs; our July jobs set no `-q` (§0b) | `…/potread-20261214/login_potread.sh:223` ; …/user_guide/running_jobs.html |
| Compilers / MPI | — | Lmod; PrgEnv-gnu (gcc 13.2) default, AOCC, Cray, NVHPC; cray-mpich; cudatoolkit 25.3_12.8 | …/user_guide/prog_env.html |
| ROOT | conda env root_6_28 | no ROOT module listed: we bring our own | …/user_guide/software.html |
| Python | root_6_28 via NERSC conda 24.10.0 | modules python/3.13.5-gcc13.3.1, cray-python/3.12.12, miniforge3-python (our 12-06 probe); docs recommend venv/conda | PROBE/DESIGN.md:14 ; …/user_guide/software.html |
| Containers | Shifter, podman-hpc (not used on Perlmutter) | Apptainer only; `apptainer run --nv` for GPUs. We used it on Delta in July (§0b) | https://docs.nersc.gov/development/containers/ ; …/user_guide/containers.html ; `3d-unfolding/genie/README.md:24` |
| Storage | /pscratch (user), CFS m3246/josephrb, HPSS | /u 100 GB; /projects/bhvk 37/500 GB; /work/hdd/bhvk 1.84/9.77 TB; /work/nvme/bhvk 484/500 GB (avoid); /tmp per job; none purged | PROBE/DESIGN.md:13 ; …/user_guide/data_mgmt.html |

(`…/user_guide/` = https://docs.ncsa.illinois.edu/systems/delta/en/latest/user_guide/)

## 0b. Our own Delta precedent (July 2026): GPU jobs have run there

We have run real GPU and CPU jobs on Delta before. This is the closest basis for the porting effort:
- `docs/orchestration/RUNS.tsv:225` DELTA-PET-FPS-XPS2-FULLSTATS: bhvk-delta-gpu, 4×A100 gpuA100x4, 2026-07-24 13:02Z→22:35Z, rc 0, MaxRSS 98.9 GiB.
- `RUNS.tsv:227` DELTA-PET-FPS-XPS2-FLOOR-REPEAT: the same recipe repeated (bit-matched), elapsed 09:38, rc 0:0.
- `RUNS.tsv:226,228,231`: three cpu-partition jobs on bhvk-delta-cpu (dry run, host-memory ladder, stress closure), all rc 0:0.
- Environment: NGC container `nvcr.io/nvidia/tensorflow:24.01-tf2-py3`, pulled to `$HOME/tf215.sif` and run with `apptainer exec --nv` (`nd-unfolding/sbatch_pet_train_fps_delta.sh:32,71`).
- Data: staged to `/work/nvme/bhvk/$USER/…` (:42). That volume is now 484/500 GB full (PROBE/DESIGN.md:13), so new staging goes to /work/hdd.
- Flags used, with no `-q` anywhere: `--account=bhvk-delta-gpu --partition=gpuA100x4 --gpus-per-node=4 --cpus-per-task=64 --mem=200g` (:3–9). Smaller jobs used `--gres=gpu:1 --cpus-per-task=16 --mem=64g` (`nd-unfolding/pet/sbatch_coupled_phi_sweep_delta.sh:3–9`). Five `*_delta.sh` job scripts are tracked.

Limits of this precedent: those jobs were TensorFlow/PET in a container. They needed no ROOT, no root_6_28 and no lightgbm,
and they ran before the current launch/guard discipline (login/connect fences, readback checks, receipts), so none of that
code exists for Delta yet.

## 1. First packages to port, with a one-line port delta each

All three use our Perlmutter SB `-A m3246_g -C gpu --gpus-per-node=4 [-N n] --exclusive --no-requeue` with
`-q debug|regular`, and paths under `/pscratch/sd/j/josephrb` and `/global/homes/j/josephrb`.

Common delta (applies to every package):
- **Scheduler:** `-A m3246_g -C gpu -q <q>` becomes `-A bhvk-delta-gpu --partition=gpuA100x4`, with no `-C`. QOS is unknown until a readback.
- **Exclusive:** `--exclusive` becomes `--exclusive --mem=0`.
- **Readback guards:** the check `QOS=gpu_debug|gpu_regular`, `Features=gpu&a100` is rewritten for `Partition=gpuA100x4`.
- **Account guard:** the check on `Account=m3246_g` is rewritten.
- **Quota guards:** `lfs quota … /pscratch` guards are retargeted to `/work/hdd/bhvk`.
- **Paths:** `/pscratch/sd/j/josephrb` becomes `/work/hdd/bhvk/jbailey2/…`, and `/global/homes/j/josephrb` becomes `/u/jbailey2`. PROBE/DESIGN.md:26 used `/work/hdd/bhvk/jbailey2/minerva-runs/`.
- **Login:** the login half runs inside Joseph's Duo session.

| Package (ACTIVE pin) | Env / conda delta | Scheduler delta | Paths delta |
|---|---|---|---|
| **T0**: `…/ensemble-20261207/fs4-t0-fleet-20261214/login_t0.sh` → `nd-unfolding/sbatch_fs4_t0.sh` (smoke `-N 2 -q debug` :184; full `-N 8 -q regular` :197) | `setup_salloc_env.sh` activates root_6_28 by full prefix through NERSC's conda 24.10.0 (`setup_salloc_env.sh:3–11`). On Delta that becomes our own Miniforge base plus a rebuilt env. Its import gate is `lightgbm, scipy, numpy` (login_t0.sh:170) | `SB` (:38) → Delta flags; the `-N 8` regular full run → 8 gpuA100x4 nodes, which is 32 SU/h at 1 SU per node-GPU-group (job_accounting.html) | OUT, NPZ, BKG and F0B are four /pscratch paths (:19–27). Their inputs must first be staged to /work/hdd |
| **POT read**: `v2-20261130/eavail139/potread-20261214/login_potread.sh` → `sbatch_potread.sh` | literal ENVP/CONDA_BIN (`sbatch_potread.sh:15,17`) and the PyROOT import check (:58) → our Delta conda base + env; `MINERVA_PREFIX` is unset there (:45), so no MAT build is needed for this package | ARGV (:211) `-q debug` → partition flags; the exact `QOS=gpu_debug` guard (:223) → partition readback | PW regex `^/pscratch/sd/j/josephrb/eav139-potread-…` (`sbatch_potread.sh:31`) and `lfs quota` (`login_potread.sh:200`) → /work/hdd. The POT inputs are ROOT files on Perlmutter: **staging them is the big unknown** |
| **laterals rebind**: `…/laterals139-rebind-20261215/login_rebind.sh` → `sbatch_rebind.sh` | `PY=…/root_6_28/bin/python3` (`sbatch_rebind.sh:21`; `login_rebind.sh:27`) → Delta env path | `SB` (:170) and `sbatch --hold … -q debug` (:225) → partition flags. `--hold` and release are standard Slurm, so expected to carry over (unverified on Delta); the cluster-routed answer check (:235) stays | `P=/pscratch/sd/j/josephrb` (`login_rebind.sh:24`, `sbatch_rebind.sh:18`) and `lfs quota` (:110) → /work/hdd |

**Unfold costing basis:** 0.028559 GPU node-h per member, configuration (e), 411.25 s median, packed 4×32
(`state/gpu-timing-20261023/REPORT.md:9,22,70`, per the 12-07 costing note). The step wall is 507–528 s, about 0.036 node-h.
On Delta, one gpuA100x4 node-hour is 4 SU if charged exclusive (job_accounting.html). So **≈ 0.114 SU per member** at
the timer basis, or **≈ 0.144 SU** at the step wall. Note the basis was measured **on a GPU node's CPUs** (REPORT.md:22),
not on the GPUs. So the speed factor that matters is Delta's 64-core gpuA100x4 CPU side against Perlmutter's GPU-node CPU.
Delta's `cpu` partition (128 cores, 256 GB, charged per core) is a second candidate under Joseph's "gpu or delta" rule.
Both factors are **unmeasured**: a calibration job (see §3) gives them before any member count is priced.
Search: git grep -i 'delta.{0,40}(speed|slowdown|calibrat)|gpuA100x4' over docs (protected paths excluded) @ 81e89c66: hits are the July PET runs (§0b, TensorFlow, not this unfold) and an audit note on host memory; no Delta timing of the configuration (e) unfold.

**Environment rebuild (blocks all three).** root_6_28 cannot be copied: it is a conda env under the NERSC HOME prefix
(`setup_salloc_env.sh:10`). The route:
1. Export a package list on Perlmutter (`conda env export` or `conda list --explicit`). This is a read-only NERSC login action; it needs a NERSC connect GO and was not done for this draft.
2. Build the env on Delta from a Miniforge base.
3. Check ROOT, lightgbm, scipy and numpy versions against the Perlmutter export.

Build time is **unknown** until step 1. MAT is needed only by packages that set MINERVA_PREFIX, and none of these three
first packages does.

**Porting effort: unknown in lane-days; no measured basis for these packages.** Precedents:
- the July GPU/CPU jobs of §0b (container route, already proven on gpuA100x4);
- the 12-06 CPU-only M5 campaign, which ran from calibration to fetched results in one session (01:44Z–07:05Z, PROBE/budget-ledger.tsv).

Neither ported a ROOT/root_6_28 package or our current launch fences. The new work is the env (or a container with ROOT +
lightgbm), data staging, and rewriting each login/connect guard (§1 common delta). A measured estimate follows from steps 1–3 of §3.

## 2. Outside-account actions (LIST ONLY: for Joseph via desk; none sent, nothing spent)

1. **Delta login (Duo).** Every connect needs Joseph's interactive login and ssh master. There is no unattended login
   (…/user_guide/login.html; PROBE/DESIGN.md:9). This is not a request to anyone, but it gates every step below.
2. **GPU allocation size.** `bhvk-delta-gpu` had 623 of 1000 h on 12-06 and belongs to the group (PROBE/DESIGN.md:10–11).
   A production ensemble may need more. Any increase is an ACCESS/NCSA or PI request, so it goes to Joseph.
3. **/work/hdd quota for staged inputs.** 1.84 of 9.77 TB was used on 12-06 (PROBE/DESIGN.md:13). Staging plus outputs
   may need more. Any increase is a request (data_mgmt.html: "up to 1–100 TB" by request), so it goes to Joseph.
4. **Data transfer route.** Moving POT/T0 inputs from Perlmutter to Delta: either rsync through two interactive masters,
   or Globus, which needs its own login and consent (PROBE/DESIGN.md:27). Globus would be Joseph's login.
5. **NERSC side.** A read-only `conda env export` and the input size inventory on Perlmutter. These are NERSC connects:
   they need a director GO (and the cov2d fence for any protected path), but no NERSC ticket or request.
6. **Use of the group's allocation.** The allocation is "ai for fundamental …" (PROBE/DESIGN.md:10). Whether the
   PI/Ben agrees we use its GPU hours for production is Joseph's conversation (the email to Ben in progress).

## 3. Order of work (draft; each step needs its own GO)

1. (NERSC, read-only) `conda env export` of root_6_28, plus a size inventory of the three packages' inputs (non-protected paths only).
2. (Delta, Joseph's session) Probe: `sinfo -p gpuA100x4`, `sacctmgr show assoc user=jbailey2`, and `accounts`. This settles the QOS question.
3. (Delta) Build the env from a Miniforge base. Version check against step 1.
4. (Delta) A GPU calibration job: 1 node, `--exclusive --mem=0`, 5 min, with `accounts` read before and after. This gives the SU factor and the speed factor for the unfold timer; a same-size job on `cpu` gives the per-core alternative.
5. Port the POT read first: smallest inputs, no MAT, and one debug-QOS job on Perlmutter today. Consider a ROOT container (Apptainer, as in §0b) instead of a conda rebuild if step 3 is slow. Then the laterals rebind, then T0 (8-node full).

## Open unknowns (do not guess)

- Delta QOS names (the July jobs ran without `-q`; the docs don't name one).
- Perlmutter's OS version.
- root_6_28's exact package list, and its rebuild time.
- Input sizes for T0, POT and laterals.
- The Delta vs Perlmutter speed factor for the unfold basis (measured on GPU-node CPUs).
- Whether Delta compute nodes have outbound network (PROBE/DESIGN.md:34 left this open).
