# Added features and a changed resolution at 139.57 MeV: launch package

**State:** reviewed, not run. `C`, the frozen commit, is 3d5062b8b043621f2bac1ede198d8445763f86a0, the merge of #2893, which brings the program to main. The three generated files are made from it.

**What runs:** `nd-unfolding/features139/features_139.py` (note-exec's), once, under tier3-design's rules, which the director bound on 2026-12-24 (sha256
57cd4380c60c9ecd74e938991c9ee5fedf77c1591cf2bb45e829bd3ffc828a49). Simulation only. Two controls, then checks without training, then up to eight unfoldings, four side by side.
If the controls or a check fail, the program stops before any feature is unfolded, and it goes to the director.

**Cost:** one whole CPU node of m5425, regular queue, at most 1:55 h: at most 1.92 node-hours, limit 2. About 0.8 is expected.

## Who sees what
- The results are opened by the director first, then by the lane with the second program. The runner opens none.
- **A fetch puts the results only into /home/agent/ibu-chi-data/feat139-closed/fetch-<UTC>/s.out,** a tar in a folder on both closed lists. The folder must be there before the fetch, ours and with
  mode 700, or the launcher refuses. `unpack139.py` unpacks it there. The director runs that, because it prints which results are there.
- **The rest of the fetch is committed, and this repository is public.** A feature that is too small has no unfolding, so the name of an unfolding, or a list of files, is already part of the outcome.
  The committed part holds Slurm's record, the lines of the job's log that `public()` in `fetch_remote.sh` knows, and one sha256 of the whole list. Any other line is only said to exist.
- **If the job didn't end COMPLETED with exit code 0, the fetch brings no results** (cov2d's condition, 2026-12-24; the rules read nothing of such a job). The script decides that from Slurm's record.
  The full logs, also those of the program's processes, go into the closed folder. The director opens them first and says what the runner may see to repair the fault.
- **The tar's sha256 goes into git, its size doesn't:** the size would show whether a result is missing.
- What the committed part does show: whether the job ran to its end, whether the controls and the checks passed, and whether the program stopped. It has no end time and no duration, because a job with fewer unfoldings is shorter.
  Those are in the job's log in the closed folder.

## Inputs, all three hashed in full before any job exists, and again by the program
| File | Path on scratch | sha256 |
|---|---|---|
| events, 139.57 MeV | `eav139-b1-run2/out/of_inputs_5d_v2.npz` | 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f |
| background | `eav139-u1a/lane4/out/bkg/bkg_dump.npz` | d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a |
| ratio that is 1 in every bin | `eav139-2k-pvl139-20261215/out/prep/ratios/L-5D-PV/tune_v1.json` | 13bb1eae4ce0db4023bb29a5b98ca8b7e1e22288a1547f6a31a735fa1445435b |

**They are opened with O_NOATIME only,** because other jobs watch the access times. If that fails, the step stops.

## Steps, each one connect on its own GO, inside cov2d's window
1. **submit:** one new folder `/pscratch/sd/j/josephrb/feat139-<UTC>`, the sent files, a sparse clone at C (901 files and folders when measured; more than 1,200 stops it), the input files checked, a hard link tried (the program needs them), one held
   job, read back, then released. Any doubt after `sbatch` cancels it.
2. **fetch,** after the job has ended. Read-only.

If a connection breaks during the submission, look for a job named `feat139` on its own GO before anything else. The login step can go on for up to 16 minutes after its start.
One repeat is allowed, and only if the job itself fails (node, time limit), never because of a result. **This package can't make it as it stands:** once a job has started, the login step stops at its folder.
For a repeat, that one line must name the old folder. That gives new sums, a new review and a new GO.

## Making the files
`python3 -B mk_feat139.py` writes `inputs.sha256`, `submit_remote.sh` and `connect_feat139.sh`; `--check` compares them. They are made from the packages of small139 (one whole node) and winj139 (inputs
read without moving access times), which have both run; the closed folder is done as in `ll5d139-launch-20261223/connect_closed139.sh`. `tests/test_feat139.py` runs the login step, the job, the fetch and the
unpacking on a made-up scratch folder with stub Slurm commands and a real clone. The program is replaced there; its own tests are in `nd-unfolding/features139`.
