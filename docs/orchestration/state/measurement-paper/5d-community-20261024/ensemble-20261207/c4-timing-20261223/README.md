# C4's timing fit: the launch (c4-timing-20261223)

**State: prepared, nothing has run.** estimators, 2026-12-23.

One fit of C4's largest network (3 layers of 128, 20 epochs, batch 4096) on the rows of one simulated experiment (seed 700000). Amendment 2, section 2 asks for it before any development run of C4.
**It reports seconds only.** No loss, weight or product is written or printed. If the fit is too slow, an amendment on epochs or batch size can follow, before C4's smoke.

**To be known when reading this:**
- It needs torch at NERSC. The install has its own form and GO (GO-TORCH-INSTALL-1223). Without the folder the job stops at once.
- I had read C2's K1 before I wrote this package.
- The fit runs alone on the node. In C4's main job up to 8 runs share a node, and C2's rows took 2.48 times as long there as in its smoke. So these seconds are a lower bound for later runs.

## Shape
| Stage | What | Cost at most |
|---|---|---|
| `submit` | one new folder at NERSC, one job: 1 GPU node in CPU mode, debug, 30 minutes, account m3246_g | 0.5 node-hours, 64 MiB, 100 files (39 in the rehearsal) |
| `fetch` | after the job: sacct, the job's log and `timing.json`; read-only | 0 |

Each has its own GO. No retry.

## What the job does, in this order
1. It compares every sent file with its sha256, and Python, numpy, scipy and lightgbm with the pinned versions.
2. **It makes the sha256 of the torch folder's list of files** and compares it with 75e17777f8d19b263b2b4644b849cdd00d9c098fda09d0e5e8499b4b5eaa5f45 (the list `FILES.sha256` of the install). Anything in the folder that is neither a file nor a folder stops the job, because the list sees files only. It prints that sum and the versions of torch, sympy and mpmath (ruling C4-TORCH-1223).
3. **It prints `torch.get_num_threads()`** (ruling C4-THREADS-1222). If it isn't 32, it sets `MKL_DYNAMIC=FALSE` and prints it again. If it still isn't 32, the job stops, and that goes to the director. Whatever was needed here, C4's later jobs need too.
4. It runs `smooth_c4_timing.py` with `timing.args`. That program refuses observed data: it takes only the one seed.
5. It ends the fit a minute before the time limit. Then there is no time, only a lower bound for reading the inputs and fitting together, and it goes to the director.

A refusal of the fit gives only `refused: true` and the seconds until then (exit code 4). That goes to the director and tier3-design.

## The configurations
C4's six were made here on 23 December in one call of `make_configs.sh`, from main at 7fe19715 with `smooth_rest.py` f59a36347feb4c22a4266e8a772dee174c0cb588fe205854c234194dd8f2f092 (ruling C3P-C4-GRID-LOCAL-1223).
They are private (CONFIG-PRIVATE-1223); `C4-CONFIGS.sha256` holds their sha256. The one of 2 x 64 is the freeze gate's, bit for bit. The submit script carries the one of 3 x 128, so it is private too.

    bash make_configs.sh <stage0>/of_inputs_5d.npz 07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f \
      <stage0>/bkg_dump.npz 2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955 <private folder>/prep

## Tests
- **`tests/test_c4timing.py`** runs submit, job and fetch at the real paths in a closed box. Made up: the inputs. Stand-ins: Slurm, conda, LightGBM, the number of CPUs and the torch folder. With a Python that has torch the fit is real, on a few hundred rows; otherwise a small program takes its place. Both were run here.
- It also runs `test_smooth_c4_timing.py` and `test_smooth_rest.py`, which no other check on GitHub names.
- 18 faults planted by hand were all caught.
- The check of the torch folder's file list was run once on the same 4,585 files, unpacked here: it gives the pinned sum.
- **Not shown here:** the real torch folder at NERSC, real Slurm, and how long the fit takes on 3.29 million rows.
