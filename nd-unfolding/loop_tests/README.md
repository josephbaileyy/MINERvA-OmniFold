# Four first tests of changes to the unfolding loop

Declaration: sha256 `89884156b7b750d6241990b9c086c191096ddf81eda341a955445c0a7134c2a2`, bound on 24 December 2026. Each test can only rule its change out. Simulated truths only.

| file | what it does |
|---|---|
| `lp_design.py` | the 86 runs, the networks' settings, the three jobs with their limits |
| `lp_arms.py` | the changes themselves: another last fit, a continued last fit, more columns, more protons, another start |
| `net_estimator.py` | the network (pull request #2899) |
| `lp_prep.py` | control 3 and the cluster summaries, from the old cluster file |
| `lp_repair.py` | the same summaries once more, without clusters whose energy is negative or undefined; only `loop_trees` calls it |
| `lp_from_one.py` | starts `lp_probe.py` or `lp_read.py` with the limit 1e-6 in place of 1e-12 where a last fit has nothing to learn; prints each round's distance |
| `lp_probe.py` | one run, the queues, the controls, the time and memory check |
| `sbatch_lp.sh` | the job script: `first`, then `trees` and `nets` |
| `lp_rules.py`, `lp_read.py` | the rules, and the one read of all results |

**Order of the steps,** in an empty run folder `RUN` with `fence.txt`:
1. `lp_probe.py manifest --run-dir RUN`, then `lp_probe.py tasks --run-dir RUN --job first` and `--job trees`
2. the job `loop_first`; it decides whether each network gets three or two training seeds (`rates.json`)
3. `lp_probe.py tasks --run-dir RUN --job nets`
4. the jobs `loop_trees` and `loop_nets`, side by side if wanted
5. `lp_read.py --run-dir RUN --uncertainty FILE --out DIR`, once

**The old cluster file** is needed by test D alone. If it is missing or can't be read, or if its sha256 or its events differ, only test D stops: `prep/NO-D` and the job's `DONE` say so, and the other tests go on.

**Bad cluster energies** stopped test D in the first job of 26 December 2026. `lp_repair.py` leaves such clusters out if at most 1 in 1,000 detected events has one (`NOTE-3-cluster-energies.md` beside the declaration). It lies beside the run folder, not in the deploy, because the deploy at NERSC is older.

**A limit below the rounding of LightGBM** stopped `loop_trees` on 27 December 2026. `sbatch_lp.sh trees ... again`, job name `loop_trees2`, makes the missing runs through `lp_from_one.py`, which lies beside the run folder too. The one read (step 5) is then `lp_from_one.py DEPLOY read` with the same arguments.

**Tests:** `python3 -B test_<name>.py`, one file each. `test_lp_arms.py` needs LightGBM; `test_lp_net.py` also needs torch and is skipped without it. All others run with stand-ins.
