# Which scintillator planes do the simulation files have? (planes)

Program and job for test 2. Rules: PLANES-RULES.md, bound by the director on 27 December 2026. Nothing has run on an event file.

**CANNOT AUTHORIZE:** a connection, a job, the opening of an event file, or a reading. Each needs a plan line, a form and the director's signature.

| file | what it is |
|---|---|
| PLANES-RULES.md | the rules; not to be changed |
| read_planes.py | reads 12 simulated event files, writes sums and readings per file, no event |
| event-paths.txt | the 12 files: the middle run of each playlist |
| sbatch_planes.sh | the job, named `planes`: one CPU node, 6 minutes, at most 0.1 node-hours |
| PACKAGE.sha256 | the sums that the job checks |
| test_read_planes.py, test_sbatch_planes.sh | tests with invented files only |

**What the job needs from the submit step:** the folder /pscratch/sd/j/josephrb/planes-r1, new and empty; the folder planes-r1-stage for Slurm's output; a clean checkout at the signed commit. It takes the checkout and the commit as its two arguments.

**Shortest step used:** 5 modules in the tracker (PLANES-RULES.md, section 1) and 3 modules in the ECAL. The second number is not on the rules page; the director made it part of the rules on 27 December 2026, before any event file was read.

**Which particle a step belongs to:** `truth_hadronReweightTrackID` is the index into the list `truth_hadronReweightPDG`. MINERvA's own code uses it that way (MAT-MINERvA, weighters/MnvHadronReweight.cxx, lines 2536-2541 and 2573, version 5bf46c53). No simulation file was opened to confirm it.

**Exit codes**

| code | meaning | may it be repeated? |
|---|---|---|
| 0 | finished, also with "can't tell" or "the measure doesn't work" | no |
| 2 | a guard; no event file was opened | only with a new signature, with the cause named |
| 3 | it would take more than 0.08 node-hours | the same |
| 4 | an error: a file, an access time, or a list | the same |

If Slurm ends the job at its limit, that counts as an error too.

**Other jobs:** it stops with exit 2 if `energy_constants`, `c6a`, `movedpass` or a job named `rdx_s…` is queued or running. The submit step should look as well.

**What comes home:** everything in planes-r1 (SHA256SUMS, config.json, logs/, out/result.json) and the job's two Slurm files. out/result.json holds the answer; it goes unread into the closed folder. The logs show times and numbers of files, not what came out.

**Tests**

    python -I -B test_read_planes.py NEW_FOLDER             # 37 checks, about 5 minutes
    bash test_sbatch_planes.sh PYTHON NEW_FOLDER ANOTHER_NEW_FOLDER      # about 10 seconds; needs the first test's folder
