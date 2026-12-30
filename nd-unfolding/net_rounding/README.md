# How much does computer rounding move the result when networks do the fits?

Plan: sha256 `37549b1395b45f18504f73e4b07f92d38ede8e3f1ad1436cea86698712d5ce88`, approved on 27 December 2026. Simulated events only, 139.57 MeV. The test says nothing about bias.

Each input number is moved by at most half a unit in its last float32 digit, as in the stability gate, and the same simulated experiment is unfolded again. The loop tests' two networks do all three fits, once alone and once as the average of five training seeds. Today's method runs beside them on the same events. The gate's limits hold unchanged.

| file | what it does |
|---|---|
| `nr_design.py` | the 134 runs, the inputs' checksums, the limits, the jobs' time limits |
| `nr_net.py` | the loop tests' networks for all three fits, also on a GPU |
| `nr_run.py` | the background fit, one run, the workers, the controls |
| `sbatch_nr.sh` | the job script: `first`, then `main`; `more` only if a value lies too close to its limit |
| `nr_read.py` | the one read of all results |

**Order of the steps,** in an empty run folder `OUT` with `fence.txt`:
1. the job `netround_first`: the background fit, one run of each kind and the repeats; `nr_run.py check --job first` gives times and memory
2. the job `netround_main`
3. `nr_read.py --out OUT --to RESULT.json`, once
4. if the result says "open": the job `netround_more` for that method, then `nr_read.py` with `--more` and a new result file

**Memory:** in the first job today's method waits for the networks. In the main job it runs beside them if the memory measured by the first job allows it (`nr_run.py together`).

**An undefined true value** is stored as -9999, and the shift moves it too. `nr_net.defined` therefore looks for it in float32. Without that, every shifted run would differ from the unshifted one for a reason that isn't rounding.

**Another method** needs its name in `nr_design.METHODS` and a branch in `nr_run.unfold`; another background treatment needs its name in `BACKGROUNDS` and a branch in the same place.

**Tests:** `python3 -B test_<name>.py`, one file each. Parts of `test_nr_net.py` and `test_nr_run.py` need torch, and one part of `test_nr_run.py` needs LightGBM with scikit-learn; without them those parts are skipped.
