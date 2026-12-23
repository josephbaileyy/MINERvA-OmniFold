# The injected W shape at 139.57 MeV: launch package

**State:** ready, not run. `C`, the frozen commit, is 4f0d7015ffa89893cdf90886b57b912d56b2d8d5, the merge of #2807, which brings the program to main.
`inputs.sha256`, `submit_remote.sh` and `connect_winj139.sh` are generated from it.

**What runs:** `nd-unfolding/winj139/w_injection_139.py`, once, as the declaration says
(`docs/orchestration/state/v2-20261130/w-injection-139-20261223/DECLARATION.md`, sha256 b83a50beefa678d1f57ad8d936ecdd1c8a33e869e5a7c2120c850d635d26dc49). Simulation only.
1. The control at 135 MeV. If it fails, the job stops before any fit at 139.57 MeV, and it goes to the director.
2. Five unfoldings at 139.57 MeV, one per seed. The rule is for seed 42 only.

**Cost:** one job in the shared queue of m5425, 52 of a node's 256 CPUs, 96 GB, at most 2:25 h: at most 0.49 node-hours, limit 0.5. The old job had the same CPUs and memory, and
was charged for 52 CPUs (`state/2d-closeout/stageD-inputs/evidence/sacct_josephrb_since_20261010.txt`, job 59719296). It took 38 minutes for two unfoldings; this one makes six.

**Who reads the result:** the director and tier3-design first. The job's log and the fetch's output hold it, so the runner doesn't open them.

## Inputs
| Event file | Path on scratch | sha256 |
|---|---|---|
| 135 MeV, for the control | `ensemble-stage-20261208/inputs/of_inputs_5d.npz` | 07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f |
| 139.57 MeV | `eav139-b1-run2/out/of_inputs_5d_v2.npz` | 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f |

cov2d named the first one on 2026-12-23: a copy with the same sha256 that is not on its protected list. The login step hashes both in full before any job exists, and the job hashes them again.
**Both open them with O_NOATIME only,** because other jobs watch the access times of the second file. If that fails, they stop.

## Steps, each one connect on its own GO, inside cov2d's window
1. **submit:** one new folder `/pscratch/sd/j/josephrb/winj139-<UTC>`, the sent files, a sparse clone at C (718 files and folders when measured; more than 1,200 stops it), both event
   files checked, one held job, read back, then released. Any doubt after `sbatch` cancels it.
2. **fetch,** after the job has ended: Slurm's record, the log and the seven small result files. Read-only.

If a connection breaks during the submission, look for a job named `winj139` on its own GO before anything else. The login step can go on for up to 16 minutes after its start.
One repeat is allowed, and only if the job itself fails (node, time limit). It needs its own GO. The job refuses to run twice in one folder.
The first run is fetched before the repeat, and its finished fits are kept: the fetch prints every result file there is, also after a job that was cut off. The repeat has its own folder.
**This package can't make the repeat as it stands:** once a job has started, the login step stops at its folder. For a repeat that one line must name the old folder it may pass over,
which gives new sums, and the change is reviewed before its GO.

## Making the files
`python3 -B mk_winj139.py` writes the three generated files, and `--check` compares them. `tests/test_winj139.py` runs the login step, the job and the fetch on a made-up scratch
folder with stub Slurm commands and a real clone. The program is replaced there; its own tests are in `nd-unfolding/winj139`.
