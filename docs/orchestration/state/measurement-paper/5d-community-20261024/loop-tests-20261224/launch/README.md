# The loop tests: submit and fetch of their jobs

**State:** the first job has run (`../runs/RUN-first.md`). The package of the two later ones was corrected after that and is tested on stand-ins, not run (loop-tests, 2026-12-26). It authorizes nothing: each connection needs the director's GO and cov2d's window.
The rules of the tests are in their declaration, sha256 `89884156b7b750d6241990b9c086c191096ddf81eda341a955445c0a7134c2a2`. The job script is `nd-unfolding/loop_tests/sbatch_lp.sh`; this folder only brings it to NERSC and brings its logs back.

**28 December 2026:** `loop_trees` stopped at a check whose limit was below the rounding of LightGBM (`../README.md`). The login step, the job script and the fetch now also know `loop_trees2`, which makes the runs that are missing. Tested on stand-ins, not run.

**What runs:** 86 unfolds of simulated truths, on m5425 CPU nodes, 4.5 node-hours at most.

| Job | Runs | Limit | Needs |
|---|---|---|---|
| `loop_first` | 9, one of each kind that costs a different time | 1:00 | nothing |
| `loop_trees` | 61 without a network, and test D's repair before them | 2:00 | a first job that ended well |
| `loop_trees2` | the 54 of those 61 that `loop_trees` left | 2:00 | `loop_trees` stopped at the known check and at nothing else |
| `loop_nets` | 16 with a network, or 10 | 1:30 | the same; the first job's times decide between three and two training seeds |

`loop_trees` and `loop_nets` may be in the queue at the same time. Each connection submits one job or fetches one job's logs.

| File | What it is |
|---|---|
| `submit_head.sh`, `submit_tail.sh` | the first job's login step, by hand: queue, balance and scratch limits; the clone; six test files with the job's Python; the manifest and two queues; one held job, checked, then released |
| `submit_rest.in.sh` | the later jobs' login step, by hand: the same limits; the first job's folder, clone and records; the networks' queue; the job script, test D's repair or the check with the new limit; one held job |
| `fetch_remote.sh`, `fetch_rest.sh` | the read-only fetch for the first job, and the same for the later ones with `loop_trees2` added: logs, times, checksums, sizes. It opens no product |
| `run_tests.py` | the missed-event test's, unchanged: shows each failed test with its error |
| `files.txt`, `inputs.txt`, `fence.txt` | the 58 files of the clone; the six inputs; job names that must not be queued or running |
| `mk_loop.py` | writes `code.sha256`, `submit_remote.sh`, `submit_rest.sh`, `fetch_rest.sh`, `connect_loop_first.sh` and `connect_loop_rest.sh` |

- **`C` in `submit_head.sh` is the first of #2943's commits of 25 December,** with the code of #2936 and the exception in control 5 (`../README.md`). It reaches main when #2943 is merged. If `C` or the tests change, `submit_tail.sh` needs their numbers; `test_the_constants` compares all six numbers with commit `C`.
- **The later jobs run a newer job script than the first one.** If a run fails and none is left to start, `C`'s script leaves at once, and Slurm kills the runs still going. review found it on 26 December, before the first submit; it can cost running time, not give a wrong result, so the first job went as signed. The later jobs' login step sends the corrected `sbatch_lp.sh` along as `job-trees.sh` or `job-nets.sh`; all other code stays the clone's at `C`. `mk_loop.py` pins its sha256.
- **Test D's repair,** by `../NOTE-3-cluster-energies.md`. The first job stopped test D because a cluster's energy was negative or undefined.
  - **How:** `loop_trees` calls `nd-unfolding/loop_tests/lp_repair.py` before its own runs. The login step sends it along too, as `lp_repair.py`; the job script asks for its sha256.
  - **What it does:** it repeats the preparation without the bad clusters and prints how many there are. Then it makes the run that the first job left out, adds its line to `log-first/SHA256SUMS`, and renames `prep/NO-D` to `prep/NO-D.first`. The old list stays as `SHA256SUMS.first`.
  - **If more than 1 in 1,000 detected events has a bad cluster,** or if any step fails, `NO-D` stays, and the job makes the 38 runs of the other tests.
  - **`loop_nets` may run at the same time:** the mark goes last, so its controls never ask for a run that isn't there yet.
- **`loop_trees2`** works in the same folder with the same queue, by the job script's new fifth argument `again`:
  - **Before it writes:** it asks that `log-trees/STOP` holds exactly the known line, that `loop_trees` has no `DONE`, and that `lp_from_one.py`, sent along, has its sha256.
  - **What it renames:** `run/log-trees` becomes `run/log-trees-first`. Then it makes a new `run/log-trees`. Nothing is deleted, and no product is replaced.
  - **The finished runs** keep their marks. Their products must still match the old list, or the job stops. The new `log-trees/SHA256SUMS` names all 61.
  - **The distances from 1** of the runs at the unchanged simulation stand in the job's output, as lines `[lp] from one:`.
  - **It runs once:** it refuses if `log-trees-first` exists.
- **The two later jobs have swapped their limits.** `C`'s `lp_design.py` says 1:30 for `loop_trees` and 2:00 for `loop_nets`. With the repair, `loop_trees` needs about 1.5 hours; `loop_nets` needs about 0.8. The sum stays at 4.5 node-hours with the first job. The login step and the job script each ask `lp_probe.py` for the other job's limit.
- **The later jobs' launcher refuses** if `/home/agent/director-tools/hub/NERSC-STOP` exists. The first job's doesn't look for it.
- **The old cluster file** isn't in `inputs.txt`. Only test D needs it. The login step prints its size, or that it is missing, and goes on. The job checks its sha256, and without it only test D stops.
- **Scratch, upper limits for each job.** The first submit asks for the room of all three, each later one for the last two together. The first job's sizes must confirm the figures.

  | Job | Room | Files and folders | What it is |
  |---|---|---|---|
  | `loop_first` | 5 GiB | 300 | copies of the six inputs 3.5, clone 0.8, cluster summaries 0.3, products 0.1 |
  | `loop_trees` | 1 GiB | 450 | cluster summaries 0.3, products 0.1, logs |
  | `loop_nets` | 0.5 GiB | 200 | products 0.1, logs |
- **Every file read at NERSC** is in `READS.md`, with how it is opened.
- **For the box run before the first signature:** `BOX.md`.
- **Nothing is submitted twice:** a first job stops if any `loop139-*` folder has a first job's logs, a later one if any has its job number or its logs. The one repeat that the job script allows after a technical failure is not in this package: it would need its own step and its own signature.
- **If a control fails,** the fetch gives the number of failures, not the names: they stay in `controls.json` until the director rules.
- **Generated files:** `python3 -B mk_loop.py --repo <clone> [--check]`. **Tests:** `python3 -B tests/test_loop_launch.py`, about three minutes; its head says which settings it takes.
- **Derived from** the larger-tree test's `launch-lt-sizes` (first job) and the missed-event test's `launch-rest` (later jobs).
- **Not tested here:** the connection, the clone from GitHub, NERSC's own Python setup and network library, and the real inputs.
