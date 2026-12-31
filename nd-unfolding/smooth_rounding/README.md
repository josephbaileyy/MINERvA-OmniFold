# The rounding test for candidate 10, the smooth fits

Does the unfolded result stay within the stability gate's limits if the events' quantities move by at most half a unit in their
last stored digit? The answer is yes or no, and says nothing about bias. Simulation only, 139.57 MeV. The plan is
`PLAN-draft5.md` of the estimators lane; its checksum stands in `sr_design.py`.

| file | what it does |
|---|---|
| `sr_design.py` | runs, seeds and pins |
| `sr_run.py` | the control "same program", the runs, and the check of finished runs |
| `sr_read.py` | the one reading: controls, then today's method, then candidate 10 |
| `sbatch_sr.sh` | the job for the first experiment, on one CPU node |
| `test_sr.py`, `test_sbatch_sr.py` | tests on made-up events and numbers, and of the job script |

**Nothing starts yet.** `FIRST_MANIFEST_SHA256` in `sr_design.py` is empty until candidate 10's first test has run. That manifest
names the knots, the event file and the program of the first test, each by checksum.

**Order of a job:** `control` → `worker --stage first` (candidate 10 without a shift, alone) → `price` (do the others fit into
the time?) → `worker --stage rest` for both methods → `check`. Today's method with shifts 1 to 10 can come from the network rounding test (`--taken`).

**If a run stops:** a stop by the method's own rules means that candidate 10 fails. Any other error means no outcome, and the
director decides. The reason is only in `stops/<run>.json`. A run killed for time, memory or a node can be repeated once
(`set-aside`).

**Exit codes of the reading:** 0 result written, 6 no outcome, 7 the second experiment is needed.
