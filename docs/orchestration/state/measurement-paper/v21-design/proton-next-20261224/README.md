# The small proton run: the launch package

**State, 24 December 2026: ready for review, nothing has run at NERSC.** The run needs its own signed steps (FORM.md); planned for 2 January 2027.

**The rule** is tier3-design's `RULE.md`. The director bound it on 24 December 2026 at sha256 `e92b355d1b626ca1a2b3397a00c80eed97790a3f2851f170101437a63c692622`
(its first lines were written before that). `RULE.md`, `INPUTS.md`, `bins.tsv` and `mk_bins.py` are byte for byte tier3-design's files.
`mk_pnext.py` writes the submit script and the launcher, and refuses with another rule.

**The question** is the rule's: does the number of proton candidates tell the unfolding something that the five measured quantities don't?
Playlist 1B, 135 MeV version, simulation; data only for whether the branches are filled.

| step | program | environment | writes |
|---|---|---|---|
| 1 | `pn_read.py`: file sum, shapes, match, checks, counts | `omnifold_py310` (uproot, no LightGBM), as the second run | `out/read.txt`; `events.npz`, a row per event, which stays on scratch |
| 2 | `pn_fit.py`: controls, cuts, errors, outcome | `root_6_28` (LightGBM, no uproot in November), as the W run | `out/fit.txt` |

- **One submit, one read-only fetch, one job:** one GPU node for its CPUs, debug queue, 30 minutes, at most 0.5 node-hours. No clone and no deletion.
- **Time:** the second run's program took 400 s with 2.0 GB, checksum of the 113 GB file included. The particle lists come on top and weren't measured,
  so step 1 may take 1,200 s. Step 2 gets what is left and doesn't start with less than 300 s.
  With 471,121 made-up events one fit takes 0.7 to 0.9 s here (4 threads, busy machine), so all 600 fits about 8 minutes; the job has 16 threads.
- **Exit codes:** 0 all; 3 the fit is done but the data part of the reading stopped; 4 the reading stopped, no fit; 5 the fit stopped or had no time; 2 a guard; 9 a file changed.
- **Undefined numbers don't stop the run.** The event loop writes NaN where the true W² is negative or the true q3 has no value. The reading program
  counts and prints such events, by quantity and for passed and missed ones, and the fit program puts them in no bin with weight 1 (rule, section 9). A
  selected event with an undefined measured value lies outside the grid, and a candidate with an undefined score doesn't count. An undefined weight stops the run.
- **The job's log** holds checks, versions, exit codes and times, no result. The fetch prints both text files and the sizes, never the events.

## What is new against a package that ran
- **Launcher, submit script:** those of `gencmp139-20261222` with other names. Queue, time limit and price are its own. The W package added the line that cov2d's register step reads.
- **Reading:** the functions of the second run's `g0_produce.py` (sha256 `27360e7d…`), carried unchanged. New: the two pion scores, the PDG branches, the
  particle lists, and that a data file without an event is skipped and listed. That was what stopped the second run.
- **`job.sh`:** new. Both environments are checked before the reading starts.

## The fit
- **It uses unchanged:** the loop's regressor and its settings, and the fine grid, from `nd-unfolding/`. They are carried with the job, with their sha256 in `mk_pnext.py`.
- **A failed control:** `fit.txt` then holds the controls and the reason, and no result. Results are written only after everything has run.
- **The sixteen cells:** the program builds them from `bins.tsv` and compares their sha256 with that of the committed map (930326a3).
- **What the controls gave here** on made-up events (4 threads instead of 16): no news E = 0.998, perfect count 0.157, only "a proton or none" ratio 1.005,
  no reaction 1.54.

## Tests
`tests/test_pn_read.py`: 21. `tests/test_launch.py`: 15. `tests/test_pn_fit.py`: 27; its fast part compares the program with slow
loops, its real part needs LightGBM 4.6.0 and scikit-learn. The submit script and the job run for real, with stand-ins for Slurm, conda and the fit, and the
real reading program on made-up files. `mutants.txt`: 157 planted faults, all caught.

**Not tested here:** the real files, the two real environments, and a real `std::vector` branch, which uproot can't write. Its type name was
checked on a public example file.

**Cannot authorize:** a connect, a job, a claim, or the next step of the proton program.
