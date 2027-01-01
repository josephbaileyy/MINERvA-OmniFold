# Second round: first tests of methods 1, 3 and 1 + 3, and test 0

Rules: sha256 `b1b7b75b68ed4ac46df8426feab917205c98a33cf5db9b24e4a4bdb6ee5a0f5e`, with ADDENDUM-1 (`bf0245e701378e3b88bf387ad034f08ba8d4e2374b0ba995e920abe089b55a77`). They are the only source for limits, words and what follows from them. Simulated truths only, all used before. **State:** written and tested, not run.

| method | what changes |
|---|---|
| 1 | the first fit also gets fifteen summaries of the stored clusters |
| 3 | the last fit and the fit for missed events also get four true quantities: number and kinetic energy of protons and of charged pions |
| 1 + 3 | both |

**Test 0** unfolds nothing. A regression learns the known true weight from detector quantities on one half of the simulation and is judged on the other.

| file | what it does |
|---|---|
| `sr_columns.py` | the fifteen summaries, the four true quantities, and the neutrons' energy, from the file with the particle clouds; clusters with a bad energy or place are left out |
| `sr_design.py` | the runs of the three cases that the rules allow (43, 15 or 32) |
| `sr_loop.py` | the loop with more columns; every extra column of every fit is compared, by checksum, with the columns at the same events |
| `sr_test0.py` | the 58 fits of test 0, the errors and the words |
| `sr_probe.py` | one run, the queues, the time check, the controls |
| `sbatch_sr.sh` | the job script, for the jobs `sr_test0` and `sr_methods` |
| `sr_read.py` | the one read of a job |
| `faults_sr.py` | plants faults and asks whether the tests notice |

**Order of the steps,** in an empty run folder `RUN` with `fence.txt`:
1. `sr_probe.py manifest --run-dir RUN` and `sr_probe.py tasks --run-dir RUN --job test0`
2. the job `sr_test0`, then its read: `sr_read.py test0 …`
3. The director names the case: `sr_probe.py case --run-dir RUN --case CASE`, then `tasks` with `--job methods`. The case is written once, into `case.json`; until then only test 0 can run. Test 0's fits are the same in all three cases.
4. the job `sr_methods` in the same folder, then its read: `sr_read.py methods …`

Each read happens once, with `--test-d` naming test D's run folder. It needs `prep/columns.json`, but not the columns themselves.

**What ties it to test D.** The reference is test D's nine stored runs of today's method, at their pinned checksums. Today's method at GiBUU runs once more through this program and must equal D's run bit for bit. Each first fit of test 0 must equal D's first iteration bit for bit. The loop tests' own files are pinned at the versions that made D.

**If a control of the preparation fails,** only the runs that need those columns are left out: more than 1 in 1,000 detected events with a bad cluster takes away the fifteen, fewer than 98% of the missed events with a stored particle takes away the four.

**Time.** Test 0's first regression runs alone and is timed; its time counts 1.5 times, because the others run eight at once. Nobody has timed a fit of this size yet, so test 0 may stop there. **Then this run folder can't finish it:** a stop at a check isn't repeated, and test 0 has no result. The director decides whether test 0 gets a new package with another limit, and whether the methods run in this folder without it. The limits are the rules' caps: 1 hour for test 0, and 1.5, 0.8 or 1.2 hours for the methods.

**Why the code is here and not in `nd-unfolding`:** it carries the limits of the rules, and this folder is already left out of the lanes' searches.

**Room.** The columns and test 0's events are a few GB in `RUN/prep`. They stay at NERSC.

**Tests:** `python3 -B test_<name>.py`, one file each. `test_sr_loop.py` and `test_sr_test0.py` need LightGBM; the others run with stand-ins. `faults_sr.py --share K/N` plants 79 faults.
