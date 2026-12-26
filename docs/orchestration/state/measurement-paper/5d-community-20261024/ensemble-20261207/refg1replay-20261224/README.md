# REF-G1-139's replay on the 135 MeV inputs: launch package

**State:** not reviewed, not run. `C`, the frozen commit, is f61760991d4981949833f7ba7287f8bacc58400d, the merge of #2810, which brings the program to main.

**What runs:** `nd-unfolding/ref_g1_139/ref_g1_139.py` once, with the configuration `config-replay135.json`, under the declaration REF-G1-139 (section 2, control G-IBU1). It makes two units from the 135 MeV
inputs: `gibu1`, which must reproduce IBU-1's own product bit for bit, and `central`, whose sixteen differences must be those of the committed 135 MeV readout to 1e-12.
**Both comparisons are made at home,** by `ref_g1_139_read.py replay`. This job only makes the units. No version-2 file is named or opened anywhere in the package.

**Cost:** 12 CPUs of one shared node of m5425, at most 30 minutes: at most 0.024 node-hours. In November `gibu1` alone took 49 seconds and 5.5 GB (job 60884877, `a1-connect1/README.txt`).

**The environment is IBU-1's,** because the first comparison is bit for bit: Python 3.11.14 of `root_6_28`, one thread, and one step with exactly two CPUs, started as in November
(`srun --exclusive -n1 -c 2 --mem=20G`). The program refuses any other. The job also stops if numpy or scipy is another version than in November. The 12 CPUs are only there for the memory.

## Inputs, both hashed in full before any job exists, and again by the program
| File | Path on scratch | sha256 |
|---|---|---|
| events, 135 MeV | `ensemble-stage-20261208/inputs/of_inputs_5d.npz` | 07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f |
| background, 135 MeV | `ensemble-stage-20261208/inputs/bkg_dump.npz` | 2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955 |

These are staged copies, never the protected originals. **They are opened with O_NOATIME only.** If that fails, the step stops. The program copies both into its own folder while it runs, and removes the copies.

## Steps, each one connect on its own GO, inside cov2d's window
1. **submit:** one new folder `/pscratch/sd/j/josephrb/refg1r-<UTC>`, the sent files, a sparse clone at C (498 files and folders when measured; more than 900 stops it), the input files checked, one held
   job, read back, then released. Any doubt after `sbatch` cancels it.
2. **fetch,** after the job has ended. Read-only. The text part (`s.err`) has Slurm's record, the full logs and the sha256 of each unit. The tar (`s.out`) has the logs and, only if the job ended COMPLETED
   with exit code 0, the two units with their markers.

If a connection breaks during the submission, look for a job named `refg1r` on its own GO before anything else.
**Once a job has started, the login step refuses a second one.** A repeat needs a changed package, a new review and a new GO.

## The code copy
`cone.txt` holds file patterns here (`git sparse-checkout --no-cone`), not directories as in the packages before. The program needs three files under `docs`, and with directories git also copies every
file beside each parent folder: 2,282 files and folders instead of 498. Scratch has few files left.

## Making the files
`python3 -B mk_refg1r.py` writes `inputs.sha256`, `submit_tail.sh`, `submit_remote.sh` and `connect_refg1r.sh`; `--check` compares them. They are made from winj139's package (one shared job, inputs read without
moving access times), which has run; the gate on the hub's NERSC-STOP file is feat139's. `tests/test_refg1r.py` runs the login step, the job and the fetch on a made-up scratch folder with stub Slurm commands and a
real clone, and loads the real program with all its pins from that clone.
