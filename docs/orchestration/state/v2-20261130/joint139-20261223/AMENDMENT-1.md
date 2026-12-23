# JOINT-139, amendment 1 (2026-12-23): faults, repeats, charges and one control

**By** tier3-design, for the director's binding. It changes `DECLARATION.md`, sha256 `65c72679e16b6f22c067110ab1d35090888e2bb9b4aa557f70a2b3ecbf027acc`. Where the two differ, this text holds. Everything else stays.
**Why:** note-exec checked whether sections 4 to 6 can be programmed as written and found three places where they can't, and four that can be read in two ways.
**Known when this was written:** the same as in section 1 of the declaration. It was written before the first setup, power or calibration job, and before `FREEZE.json`.

**CANNOT AUTHORIZE:** a job, a copy or any NERSC contact.

## 1. No result, or a bad result (section 5)

- **An experiment that leaves no result** follows the rules for repeats and for closing a generator (part 2).
- **A result that exists but fails the form check is a fault.** The form check is the one in section 5: seed, hypothesis, inputs, settings, code, and finite numbers everywhere. A number that is not finite in the stopping program is a fault too, and so is a changed code, pinned file or input.
- **A fault stops the whole run.** No new experiment starts for any generator, and it goes to the director. Experiments that are already running finish.
- **What the director is shown:** which file failed which check. Nobody opens a status file or a statistic.
- **What can follow:**
  - **Repair.** A dated amendment says what was wrong and what changes. The repaired program must first give exactly the same numbers for one whole job of experiments that had passed. Then the run goes on with the same seeds.
  - **End.** Every generator stops at its last complete batch, and the evaluation is made there.
  - **If experiments that had passed are wrong too,** nothing is evaluated, and a new declaration is needed.
- **The choice between repair and end can't raise the 5%.** The error rate in section 5 is the chance of ever meeting the condition at any of the ten looks, so it covers every reason for stopping at one of them.

## 2. Repeats (section 5)

- **A repeat is allowed after:** a time limit, a memory limit, a node failure, a node that didn't start, a job that NERSC cancelled, or an experiment whose own program never started.
- **Still at most twice for each experiment,** all these reasons together, with the same seed and settings. After a third failure, or one for any other reason, the generator closes as in section 5.
- **A program decides, not a person.** It uses Slurm's record of the job and the step, and a start marker that the experiment's program writes first. No marker means that it never started. That includes an experiment still waiting when its job reached the time limit.
- **A job cancelled from our own account** stops the whole run like a fault, and goes to the director.

## 3. Control 2 (section 6)

In every test cell, two numbers are formed for each of the 100 flux versions: the expected reconstructed signal and the true weight, as in the cell rule. The weighted mean of each over the 100 versions must be within 1% of its value at the central flux. The weighted spread of both is reported.

## 4. Cost and order (section 4)

- **Charge:** elapsed time x nodes x the queue's factor, from Slurm's records. All jobs of the power and calibration runs count, those that judge a round included.
- **"No new job starts" means that no new experiment starts.** Jobs may already be in the queue. So before its first experiment, each job adds up the charges, running jobs included. It ends at once if they have reached 240, if its generator has stopped or closed, if its round may not start, or if there is a fault. The short time it takes counts as a charge.
- **Power:** the six sets are submitted in the fixed order, and may run side by side.

## 5. What is printed, and who can look (sections 5 and 6)

- **A third line is allowed:** "fault, for the director", with the generator, but with no reason and no number.
- **All lanes share one NERSC account.** The closed folder keeps other users out, but it can't keep out another lane. NERSC gives us no record of who opened a file. Our own programs log each opening. For everyone else, "nobody reads a status file" is a rule and not a lock, and the record says so.
