# Added features and a changed resolution with the reported estimator, 139.57 MeV

**State:** program and tests, not run. The rules are the bound text of FEATURES-139-1224, sha256 57cd4380c60c9ecd74e938991c9ee5fedf77c1591cf2bb45e829bd3ffc828a49
(tier3-design, bound by the director on 2026-12-24). Simulation only.

`features_139.py run` makes ten unfoldings and their checks in the order of the rules and stops at the first failure. It writes `numbers.json` only if everything passed: numbers
without words. What it prints holds no result, and neither do the logs. The products and `numbers.json` do: the runner doesn't open them.

## What the job needs
| | |
|---|---|
| Event file `--npz` | `/pscratch/sd/j/josephrb/eav139-b1-run2/out/of_inputs_5d_v2.npz`, 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f |
| Background file `--bkg`, only for control 1 | `/pscratch/sd/j/josephrb/eav139-u1a/lane4/out/bkg/bkg_dump.npz`, d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a |
| Factor 1 `--ratio` | `/pscratch/sd/j/josephrb/eav139-2k-pvl139-20261215/out/prep/ratios/L-5D-PV/tune_v1.json`, 13bb1eae4ce0db4023bb29a5b98ca8b7e1e22288a1547f6a31a735fa1445435b |
| Result folder `--out` | a new one |
| Folders of the code copy | `2d-unfolding`, `nd-unfolding` (its files and `features139`, `joint139`, `pv-ladder`, `winj139`) |
| Python | 3.11.14, numpy 1.26.4, LightGBM 4.6.0, as for version 2's central value |
| Node | one CPU node for itself: at least 128 CPUs, four unfoldings side by side with 32 threads each, about 17 GB of memory for each |

The program checks these versions, the full sha256 of the three files and the sums of the code, and opens the files without moving their access times.

**Time:** from `pvl_unfold.py`, which makes the same calls: 530 and 535 s for one unfolding with 32 threads at 139.57 MeV, 620 s with loading (jobs 63522133 and 63522134, on GPU nodes);
733 s at 135 MeV on a CPU node, where five side by side took 811 s. Expected: three rounds of about 14 minutes and a few minutes of checks, about 0.8 node-hours. The limit is 2.

A repeat needs a new folder, and is allowed only if the job itself fails.
