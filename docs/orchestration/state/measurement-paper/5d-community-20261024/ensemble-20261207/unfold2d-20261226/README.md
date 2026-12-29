# The run in pT and p∥

**State:** all six steps are done (28 and 29 December 2026), every run passed its checks, 51.2 node-hours together. The receipts and each step's `CHECKS.txt` lie in `<step>/receipts/`; the cross sections stay on our machine.
The covariance hasn't been calculated yet (`covariance/`, pull request #3111). This page authorizes nothing: each connection needs a plan line, the director's GO and cov2d's window.

**Why:** the note's next version gets a cross section in the muon variables with all uncertainties, made by the same program, inputs and settings as the
five-variable result (decided by Joseph, 26 December 2026).

| Step | What | Nodes, limit | Node-hours at most | Starts only after |
|---|---|---|---|---|
| `central` | the central value and three checks | 1, 0:30 | 0.5 | the director's signature |
| `first` | the comparison of the replicas' weights, then the first run of each of the nine classes below | 1, 1:00 | 1.0 | `central` DONE |
| `rest` | 197 more variations | 3, 3:30 | 10.5 | `first` DONE |
| `periods` | the other 29 replicas of the run periods | 1, 1:45 | 1.75 | `first` DONE, and the rule below |
| `rep300` | the replicas 2 to 300 | 4, 4:00 | 16 | `first` DONE |
| `rep2000` | the replicas 301 to 2,000 | 20, 4:30 | 90 | `rep300` DONE |

Together at most 119.75 node-hours; the director's limit is 130. By the expected times below they use about 55. Each step needs a signature of its own.

## The central value

**What runs:** one job, `fv2d_central`, on one CPU node of m5425 for at most 30 minutes (0.5 node-hours). Four unfoldings of the data side by side:

| Run | Variables | Training seed | Must equal, bit for bit | Weights kept |
|---|---|---|---|---|
| `five` | pT, p∥, E_avail, q3, W | 42 | version 2's released central weights (sha256 db5882b8e6c20e6b36ee62fde9845341374f8a79b062975aea715944800b1bb5) | no |
| `two` | pT, p∥ | 42 | – | yes, in the project space |
| `again` | pT, p∥ | 42 | `two` | no |
| `seed45` | pT, p∥ | 45 | `two` | no |

- `five` shows that the program with the setting for the variables, on these nodes, still gives the released result. Version 2 ran on GPU nodes of m3246.
- `seed45` replaces the 80 runs with other seeds of the five-variable result: in version 2's settings the seed changes nothing.
- If one check fails, the job writes STOP and nothing after it starts. Nobody repeats it; it goes to the director.

**What every run writes:** the weight of every event, one file of 0.13 GB, straight into the project space
(`/global/cfs/cdirs/m3246/josephrb/unfold2d-20261226/fv2d-central-<time>/`): under a temporary name, flushed, read back, compared bit for bit, then renamed.
It has version 2's rows in version 2's order, so version 2's event table belongs to it, too. Beside it, as a check of the weights, lies a fine histogram of 115 kB:
the sum of push weight times truth weight in 900 steps of 0.005 GeV/c in pT times the 16 p∥ bins. Added up to our bins it must equal the program's own unfolded
sums to 1e-12. It uses the stored coordinates of the events, without a replica's shift, so anyone can make it again from the weights and the event table. On scratch: one new folder with under 250 files and folders and 2 GiB, most of it the clone's history.

**The choice of variables:** `nd-unfolding/one_program/chosen_variables.py` keeps the chosen variables right before the data are put together: after a variation's weights and
a replica's shift, before a replica is drawn. It remakes the truth denominator, and refuses unless the events also give the file's own five-variable denominator (next paragraph).
`s5c_unfold.py` itself stays as it is on main, because the programs of other tests accept only those bytes.

**How well the events must give the file's denominator:** within 1e-3 in every five-variable cell (the limit of `COMPLETENESS-1222`), more than 1e-6 off in at most 100 cells, and within 1e-6 for the sum over all cells.
In version 2's event file 34 of its cells are off by more than 1e-6, the largest by 4.3e-4, and the sum is within its limit. The 34 are 17 pairs of neighbouring cells, one a little too high and the other too low. That is
consistent with 17 single simulated events that lie on a bin edge and are counted on different sides of it in the two sums. About 1,100 of the 32.8 million events have a true value within 1e-6 (relative) of an inner edge.
The 2D result doesn't use these cells: its denominator is made from the events themselves.
**This rule was changed on 28 December 2026, after the check had stopped twice** on version 2's event file, at home and before anything ran at NERSC. The first version demanded 1e-6 in every cell, which no file with such events
can meet. The second allowed 1e-3 and at most ten cells, because the records name only the three largest. The director then set today's three limits; the one on the sum is what notices missing or doubled events.
Each run prints its cells above 1e-6. The made-up events of the tests now have such an event, too.

| File | What it is |
|---|---|
| `nd-unfolding/few_vars/fv_member.py` | one unfolding in the chosen variables: starts version 2's own writer, stores and checks the weights, and makes the cross section on the grid with MINERvA's pT edges |
| `nd-unfolding/few_vars/test_fv_member.py` | its tests with the real unfolding on made-up events. In two variables, a central value, a replica and a weight variation equal, bit for bit, the unchanged program on a file that never had more than two; another prior equals the same weights put into the input file, to 1e-12. The three limits on the file's denominator are tested with events on an edge |
| `sbatch_central.sh` | the job |
| `submit_remote.sh` | the login step: queue, balance and scratch limits; a clone of the listed files; the tests above with the job's Python; one held job, checked, then released |
| `fetch_remote.sh`, `unpack.py` | the read-only fetch of the logs and, only if the job wrote DONE, of the small files; and writing them at home, each checked |
| `mk_launch.py` | makes the launchers of all steps from small139's, once the commit is pinned: `connect_fv2d.sh` here and `<step>/connect_fv2d_<step>.sh` |
| `test_launch.py` | tests of the scripts of all steps, from the submit to the files at home, on stand-ins |

## The other runs

`runs.tsv` lists them: the five-variable check, 233 variations and one pattern row for the replicas. `mk_runs.py` makes it from version 2's records alone: each run's own
arguments, its input files with their sha256, and the five-variable weight file against which its events are checked. Where `../inputs2d-20261226/` made an input file again, the row names the new one,
found by the old one's sha256 in that package's records. The four runs with other generators come from the
table `model-spread-139-20261218/tables/model-spread-139.json`; its two closure tests aren't repeated.

| Class | Runs | What |
|---|---|---|
| `five-check` | 1 | version 2's replica 1 again, in all five variables, by the changed program: its weights and its cross section must equal version 2's bit for bit |
| `weight` | 167 | event weights, normal kind |
| `detector-weight` | 8 | event weights whose denominator comes as a finished histogram |
| `shifted` | 10 | event files with shifted muon variables |
| `response` | 11 | event files with a changed detector response |
| `period` | 3 | the run periods |
| `period-replica` | 30 | ten replicas of each period |
| `generator` | 4 | the prior reweighted to MINERvA Tune v1, GENIE with MEC, NuWro or GiBUU, in five variables as before; only then the choice of pT and p∥ |
| `replica` | 2,000 | bootstrap b with the coordinates' shift 100 + b, as in version 2 |

The 80 runs with other seeds aren't repeated: `seed45` above stands for them.

**Replica b here belongs to version 2's replica b.** A replica gives each data, simulated and background event a Poisson number. Version 2 drew them after it had dropped the events outside the five-variable range, and the 2D run keeps
a few more. With the same seed alone the numbers get out of step after the first of these. `nd-unfolding/one_program/paired_replica.py` therefore gives

- the data and background events inside the five-variable range version 2's own numbers, in its order (seeds b and b + 20,000,000);
- the data and background events that only the 2D run uses numbers from a stream of their own, b + 30,000,000, the data first. No other role on main or in the 19 pull requests open on 27 December 2026 uses 30,000,001 to 30,002,000;
- the simulated events version 2's numbers (b + 10,000,000), one for each row of the file, the 2,801 without a true q3 or W included.

So the difference between the 2D result and the five-variable one can be calculated replica by replica. Each run's record names the seeds, the numbers of events and the sha256 of all its Poisson numbers; the header of its weight file does, too.

| `check_paired_events.py` on version 2's event file, 28 December 2026, at home | Data | Simulation |
|---|---:|---:|
| events that both results use, compared one by one | 4,091,579 | 32,849,103 |
| of these with another weight, in each of the replicas 1, 2, 300 and 2,000 | 0 | 0 |
| events that only the 2D run uses | 128 | 0 |
| with another weight if only the seed were the same | about 2.82 million | 0 |

The background file has no copy at home, so the step `first` made the same comparison with it on the node, before any run started: no weight differed.

**The ten replicas of each run period aren't paired.** Their files were made again with pT and p∥ only and with more events, so a run can't see which of its events version 2 used. In a difference between the 2D result and
the five-variable one, the noise of the run-period part doesn't cancel. If a rule for such a difference needs it paired, that has to be settled before they run.
**So they have a step of their own, `periods`** (since 28 December 2026), and `rest` doesn't wait for that rule. The first of the 30 ran in `first`.

**A check with a known answer:** Tune v1 is the simulation's own prior, with weight 1 for every event. So the run `ms139_tune_v1`, which goes in the step `first`,
must equal the central value bit for bit. **It does** (`fv_member.py equal`, 28 December 2026), and version 2's replica 1 in five variables came out bit for bit, too.

| File | What it is |
|---|---|
| `nd-unfolding/few_vars/fv_batch.py` | one node's share: copies the inputs into memory, checks every sha256, runs eight unfoldings side by side, and writes one table and one archive per node. If a run fails, no further run of its class starts on that node; the replicas stop after a second failure |
| `nd-unfolding/few_vars/test_fv_batch.py` | its tests, one of them with the real unfolding |
| `nd-unfolding/one_program/paired_replica.py`, `check_paired_events.py`, `test_paired_replica.py` | the replicas' weights, their comparison with version 2's on the real files, and the tests of both |
| `sbatch_batch.sh` | the array job, one part per node; in `first` with the comparison before the runs |
| `mk_batch.py`, `first/`, `rest/`, `periods/`, `rep300/`, `rep2000/` | the login step and fetch of each step, made from the central value's |

**The clone holds only the listed files.** Review's trial on 28 December 2026 found one missing: `flux_universe.py`, which `s5p_universe.py` imports inside a function and only for a flux variation. The
central value isn't one, so its list stays as it was. Since then `test_launch.py` follows every import and every path written out in the listed programs, also inside functions, and fails if a project
file isn't in the list. The login step of the later steps also imports `flux_universe.py` once before it submits.

**The missed events of the 167 weight variations** get the variation's own truth weights, by the map of `../missed-weights-20261226/match/`, as in the five-variable runs of
`../missed-weights-20261226/runs/`. The login step takes the map only if exactly one match passed, and its sha256 is compared on every node.

**Events without a true q3 or W,** 2,801 of 32.8 million. In five variables they lie outside every cell. In pT and p∥ they count, so every run needs a rule for them:

| Runs | What these events get |
|---|---|
| central value, `weight`, `replica` | their own weight in that run |
| `shifted`, `response`, `period`, `period-replica` | version 2's event files don't contain them. `../inputs2d-20261226/` made the files again on 27 December 2026 with pT and p∥ only and all events. `runs.tsv` names them, and each run checks the number of its events |
| `detector-weight` | version 2's files give them the central weight. The same package made files with their own, which `runs.tsv` names |
| `generator` | an assumption, decided by the director on 26 December 2026: the average ratio of the other events in the same bin of true pT and p∥ (`nd-unfolding/one_program/generator_ratio.py`). The record of the run holds the counts under `ratio_rule` |

**GiBUU above p∥ = 10 GeV/c:** its ratio has a cut there, and events above it keep weight 1. In those four p∥ bins this run stays close to the central value by construction. That isn't agreement.

**The known answer of Tune v1 holds with the real files.** In five variables version 2's Tune v1 run and its central value have the same cross section in every bit, although one path turns the weights into 64-bit numbers and
the other takes them as they are (compared on 27 December 2026).

**What the fetch brings home holds cross sections,** as base64 in its output `s.out`, and pushed branches are public. The output stays on this machine. The repository gets the checksums and the names, until the director
or Joseph says that the results may be opened.

**Space:** before `rep300` and before `rep2000`, cov2d reads the quota of the project space m3246, and the number goes into the form. After the step, 5,120 GB must still be free (the director's limit).

**If replicas are missing** at the end, because a node failed or some of its runs did, they aren't repeated by these scripts: a part never starts twice. `unpack.py` then still
writes the other parts' files, names the missing ones and ends with exit code 1. The missing numbers, read from the parts' tables, get a step of their own in
`mk_batch.py`, with its own check by review and its own signature. Until then the spread is made from the replicas that exist, and their number is stated.

**One failed replica in `rep300` holds up `rep2000`,** and that is intended: `rep2000` costs up to 90 node-hours, so somebody looks at the failure first. It starts only if all four
parts of `rep300` wrote DONE, and a part with a failed run doesn't. To go on, the condition in `mk_batch.py` is changed after that look, with review's check and a signature.

**Time, measured in `first`** (job 64085263, eight side by side on one CPU node): 604 to 650 s for a run in pT and p∥, 710 s in five variables, about half for run period A, which has half the events. The first runs started
130 s after the job. Each limit is at least twice the expected time, counted with 650 s per run, and a node as slow as that would still start its last run in time:

| Step | Runs per node | One after the other | Expected | Limit | Last start of a run |
|---|---:|---:|---:|---:|---:|
| `rest` | 66 | 9 | 1:39 | 3:30 | 10,800 s |
| `periods` | 29 | 4 | 0:44 | 1:45 | 4,200 s |
| `rep300` | 75 | 10 | 1:49 | 4:00 | 12,000 s |
| `rep2000` | 85 | 11 | 2:00 | 4:30 | 13,800 s |

The weights of all runs take about 294 GB in the project space; on scratch each step leaves one folder of under 2 GiB, with under 250 files and folders, in `rep2000` under 400.

**NERSC may delete the files made again from 21 February 2027.** Every sha256 is checked before a run starts, so a missing file stops its class.

**The commit that runs:** `2225561d1a104fc87d1df1ce43916f54fe3c85d4` for the central value (`C=` in `submit_remote.sh`), `917b51ca62010cad1514e8cebc01a030dcc52a5b` for `first`, and
`16626bc44081ef1899048703a3f7b0190731d772` for the later steps (`PINS` and `PIN` in `mk_batch.py`), which need the paired replicas. Between the last two only the selection of `periods` is new. `generator_ratio.py` and the two functions in `chosen_variables.py` are ibu-chi's, from
a0def9eab005a9a7094bbfeb2a4face04eb7679c on `lane/one-program-20261226`, both read by review; there the two functions stood in `s5c_unfold.py`. The launchers carry the
sha256 of their two scripts, and `test_launch.py` compares all of them with what `mk_batch.py` and `mk_launch.py` write.
