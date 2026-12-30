# Form: pions and protons, step 1 (draft)
tier3-design, 30 December 2026. **Not signed.** The rule is bound (30 December 2026, a6e8f932). Two steps, as in December's proton run (`proton-next-20261224/FORM.md`): a submit and a fetch, each with its own GO and its own line from the director. No step is tried again without a new line.

| # | step | what it changes at NERSC |
|---|---|---|
| 1 | submit | one new folder `/pscratch/sd/j/josephrb/pions-<UTC>` with 13 files (12 and the list INPUTS-PIONS.sha256), below 1 MB, plus two small ones that the submit writes (sums, job number), and one job `pions`: account m3246_g, one GPU node for its CPUs, debug queue, 30 minutes, no requeue. **At most 0.5 node-hours, about 0.25 expected [E]** |
| 2 | fetch | nothing; it reads Slurm's record, the logs, the text files, sums and sizes. The file with a row per event never comes home |

**The job** writes only in its own folder (`events.npz`, below 0.2 GB [E], stays there) and deletes nothing. What it reads: INPUTS.md.

| the job ends with | meaning |
|---|---|
| 0 | all three programs are done. The log names no result |
| 2 | stopped before the first program: a changed file, or one of the two environments |
| 3 | the particle lists stopped; no detector branch was opened |
| 4 | the reading stopped; no fit |
| 5 | the fits stopped, a control failed, or the time ran short (next paragraph) |
| 9 | a file changed during the job |

**If the time runs short before or during the fits,** the job ends with 5 and nothing repeats itself. `events.npz` stays on scratch, but this job can't start from it. A second try is a new submit with its own line from the director; it starts from the beginning and costs at most 0.5 node-hours again. No result of the first try is written, so none can influence that decision.

**Before the submit:**
1. The rule is bound, RULE.md a6e8f932d5c95897e2ef911512b682e875619bb9e5def69ac25537d02024a426 (done, 30 December).
2. The original AnaTuples of 1B are still there (check of 16 January), and the twelve particle files too.
3. `review` has read the programs and the launcher (yes to both, 30 December). It still reads the rule's sum in mk_pions.py and the three generated files.
4. The launcher's folder is on main, with the rule's sum filled in and the three files written by mk_pions.py.
5. This is a new kind of job, so it runs once in the closed box first. Done by `review` on 30 December with made-up events (REVIEW-pion-launcher.md): code 0. If a program changes, again.
6. Perlmutter is back (outage 11 to 16 January), and the hours of 2026 still run (plan with 2 February, 18:00Z, at the latest).

**Where the output lands:** the launcher writes both steps' output to `/Users/josephbailey/ibu-chi-data/pions/<step>-<UTC>/`. That is meant: it is outside the repository.

**After the submit,** its folder is committed as in December: it holds the job number and the name of the new folder, and no result.

**After the fetch, `s.out` isn't committed** (the director, 30 December): it contains `fit.txt` and so the verdicts, and the repository is public. In this order:
1. Before anybody reads it, `sha256sum s.out s.err` and `wc -c s.out s.err` go into the receipt, with the other small files of that folder. The commit's title says only what ran.
2. I read `s.out` by the bound rule and give the answer to the director.
3. `s.out` is committed when the director has opened the verdicts and says so. Its sum has to be the one in the receipt.

After a failed control, `fit.txt` holds no result, only the reason. The order is the same.

**Expected times [E]:** particle lists 1 minute; reading 6 minutes (December's program took 400 s for more branches); 221 unfoldings, ten at a time, 4 to 6 minutes.

**Tests on our own machine:** made-up files only. Command and results: NOTES.md. Never tried: the two real environments with these programs, and six of the branches.
