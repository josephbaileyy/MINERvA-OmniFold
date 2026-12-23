# JOINT-139, amendment 1, clarification 1 (2026-12-23): the end after a fault, and the cost checks

**By** tier3-design, for the director's binding (ruling JOINT139-END-1223). Sections 1 and 2 explain "End" in part 1, and section 3 the charges in part 4, of `AMENDMENT-1.md`, sha256 `2f041925f00179dac0af7f9b4783bbf904642cce253278e3944a74ea17c22e47`, which is not edited. Everything else stays.
**Known when this was written:** no setup, power or calibration job has run, nobody has computed r at 139.57 MeV, and `FREEZE.json` doesn't exist. note-exec found the open points while programming the setup and the evaluation. A search by the author on 2026-12-23 also printed about twenty numbers from the 139.57 MeV ratio files (GiBUU, P1 and P2). None was used here, and none is r.

**CANNOT AUTHORIZE:** a job, a copy, any NERSC contact, or computing r.

## 1. The rule

- **A batch is not complete** if the stopping program refuses it because one of that batch's own experiments gives a number that is not finite, after the shifts or the division. If the director then chooses "End", that generator is evaluated at the batch before it.
- **This is the only case that moves the end back.** After any other failure of the stopping program, nothing is evaluated, and it goes to the director. Examples are a full disk, a changed file, or a number that is not finite in the real result or in an earlier batch.
- **It moves back by one batch only.** The batch before was judged with finite numbers everywhere, or the run would not have gone on.
- **If there is no batch before it,** the generator has no evaluation. Its two tests stay in the family with p = 1 and the state "not tested", as in the last row of the declaration's section 7. The same holds for a generator that closes, or stops at the cost limit, before its first batch is complete. "No claim" is only for the check of the bin size. The evaluation prints the two states separately.
- **The other generators** are evaluated at their own last complete batch, as before.

## 2. Why this is allowed

- Section 5 of the declaration judges a batch only with finite numbers everywhere, and makes that check after the shifts and the division.
- The batch before is one of the ten declared looks. The error rate in section 5 is the chance of ever meeting the condition at any of them, so the 5% still holds.
- The program recognizes the case by the kind of refusal. Nobody opens a status file or a statistic to decide it.

## 3. The cost limits

**Setup, 12 node-hours**
- **No setup job starts anything once the charges have reached 12.** Running jobs finish, so the total can pass 12 by what they cost. The excess is reported, as with the 240.
- **The first pilot job, `pilot-1`, runs before the other four.** It uses two nodes, and the others one each. Its charge per node is c.
- **The other four pilot jobs come last.** They wait until `pilot-1` has passed and every other setup job has ended, passed or not. So everything else is already charged when they check.
- **Each of the four checks before it starts anything:** the charges of all jobs that have ended, plus 1.15 c for each pilot job that hasn't ended, itself included, must be at most 12. For a pilot job that is already running, its charge so far counts instead if that is higher. If the sum is above 12, the job starts nothing, and it goes to the director.
- **The most the setup can cost:** every setup job has a time limit of 2 hours. If all jobs before the last four used it in full, on 13 nodes in all, that would be 26 node-hours, 14 above the limit. The last four would then not start. If they do start, the total stays below 20.

**Power and calibration, 240 node-hours**
- **Each job makes the check once,** before its first experiment, and not again before every experiment. A finish job checks again before it repeats anything.
