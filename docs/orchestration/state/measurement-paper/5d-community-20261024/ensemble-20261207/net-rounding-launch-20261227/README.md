# The rounding test for networks: the launch package

**By** the estimators lane, 27 December 2026. Plan: sha256 `37549b1395b45f18504f73e4b07f92d38ede8e3f1ad1436cea86698712d5ce88`. Program: `nd-unfolding/net_rounding/`. Simulated events only, 139.57 MeV.
**State:** nothing has run. This package permits no run: every step below needs its own signed GO from the director and its own cov2d window.

| step | what it does | at most |
|---|---|---|
| `deploy` | sparse checkout at commit M, and the check of the bound files | no job |
| `first` | one GPU node: the background fit, one run of each kind and the repeats | 1.0 node-hour (60 minutes) |
| `fetch` | brings home the job's log folder and its two Slurm files | no job |

The main job (128 runs) follows in a second state of this package, with its time limit set from the first job's times.

**What comes home from the first job:** exit codes, times, memory, the GPU's model and the versions through `check.json`, and whether the controls passed, including whether a repeated run gave the same numbers. The products stay at NERSC; nothing in the fetch names them, and no log says how far a result moved.

<!-- absence-ok: the reason for a setting of this job, not a claim about a result; nd-unfolding/loop_tests was searched at a1c851351 for a network's memory --> **Memory.** The memory of a network's run on a GPU was never measured here, so nothing else runs beside the four networks: the runs of today's method, which have used up to 43 GiB each, start after them. The main job runs both side by side only if the measured sum stays within 200 GB (`nr_run.py together`).

**If the first job ends in any way but a full pass,** it can't be continued: the login step refuses a second first job, and the program refuses a folder that has runs. Finished runs stay. The rest needs a new version of this package with new folder names, and new signatures. If copying the inputs, the background fit or a run fails, a STOP file is written as well. None is written if the time runs out, if a control at the end fails, or if the job refuses before it starts; then the exit code and the Slurm files show it.

**Inputs.** The job copies both once into its node's memory, opening them with `O_NOATIME`, so that their access times don't move, and stops if that is refused or a sum differs. Everything after that reads the copies, which go when the job ends:
- `/pscratch/sd/j/josephrb/eav139-b1-run2/out/of_inputs_5d_v2.npz`, `3fcf34c2…`; its measured events are never read
- `/pscratch/sd/j/josephrb/eav139-u1a/lane4/out/bkg/bkg_dump.npz`, `d1ea28f5…`

The launcher, its pins and its tests come from `docs/orchestration/launch-kit/`. Test: `python3 -B test_net_rounding_launch.py`.
