# The small proton run: the launch package

**State, 24 December 2026: not complete, nothing has run at NERSC.** The reading program and the launch scripts are written and tested. The
program for the fits (`pn_fit.py`) is missing on purpose: its rule is a draft of tier3-design until the director binds it (due 30 December).
Until then `mk_pnext.py` refuses to write the submit script and the launcher; only the tests build them, with a stand-in for the fit.

**The question** is the rule's: does the number of proton candidates tell the unfolding something that the five measured quantities don't?
Playlist 1B, 135 MeV version, simulation; data only for whether the branches are filled.

| step | program | environment | writes |
|---|---|---|---|
| 1 | `pn_read.py`: file sum, shapes, match, checks, counts | `omnifold_py310` (uproot, no LightGBM), as the second run | `out/read.txt`; `events.npz`, a row per event, which stays on scratch |
| 2 | `pn_fit.py` | `root_6_28` (LightGBM, no uproot in November), as the W run | `out/fit.txt` |

- **One submit, one read-only fetch, one job:** one GPU node for its CPUs, debug queue, 30 minutes, at most 0.5 node-hours. No clone and no deletion.
- **Time:** the second run's program took 400 s with 2.0 GB, checksum of the 113 GB file included. The particle lists come on top and weren't measured,
  so step 1 may take 1,200 s. Step 2 gets what is left and doesn't start with less than 300 s.
- **Exit codes:** 0 all; 3 the fit is done but the data part of the reading stopped; 4 the reading stopped, no fit; 5 the fit stopped or had no time; 2 a guard; 9 a file changed.
- **The job's log** holds checks, versions, exit codes and times, no result. The fetch prints both text files and the sizes, never the events.

## What is new against a package that ran
- **Launcher, submit script:** those of `gencmp139-20261222` with other names. Queue, time limit and price are its own. The W package added the line that cov2d's register step reads.
- **Reading:** the functions of the second run's `g0_produce.py` (sha256 `27360e7d…`), carried unchanged. New: the two pion scores, the PDG branches, the
  particle lists, and that a data file without an event is skipped and listed. That was what stopped the second run.
- **`job.sh`:** new. Both environments are checked before the reading starts.

## Tests
`tests/test_pn_read.py`: 20. `tests/test_launch.py`: 14, one of them waits for `pn_fit.py`. They need numpy, awkward and uproot. The submit script and the job run
for real, with stand-ins for Slurm, conda and the fit, and the real reading program on made-up files. `mutants.txt`: 61 planted faults, all caught.

**Not tested here:** the real files, the two real environments, and a real `std::vector` branch, which uproot can't write. Its type name was
checked on a public example file.

**Cannot authorize:** a connect, a job, a claim, or the next step of the proton program.
