# One pass over the simulation's event files: launch package for the first run period

**State (30 December 2026):** changed after two outside readings, not reviewed, not run. Approved in kind by the director as plan line 62 (at most 12 node-hours together for all periods). Every step at NERSC has its own signed line.

**What it's for:** simulated events whose true muon lies in the reported range, but which fail another part of the phase space, are subtracted as background today. The next version's binned unfolding counts them as signal where it is compared with the
published result. For its test the simulation's event files must be read once more, because nobody saved these events' true E_avail, q3 and W, nor their weights without detector corrections.
**No unfolding of real data uses these files before that test has passed and the final estimator is fixed** (the director, 26 December). No measured data are used: the comparison opens the event file of version 2, which also holds the measured events, and takes only its simulated ones.

**What runs:** `nd-unfolding/moved_pass/run_moved.py` once, for the periods in `periods.txt`: here only 1L, the smallest, with 1,056,661 of the 91,390,364 entries. It makes a private copy of the one protected flux file, compiles
`moved_dump.cpp`, runs it, and compares its output with version 2's saved files (`check_moved.py`).

## The job: 16 CPUs of one shared CPU node on m5425, at most 1:30 h, so at most 0.1 node-hours
- Nobody has measured this program on real files. The earlier estimate for all periods is 0.2 to 10 node-hours. This run gives time, memory and size for 1L; the other eleven periods follow only after that, with a new review of the changed package and a signature.
- The comparison needs about 10 GB for the 20 million saved signal rows; that's my estimate from their size, not a measurement. The job asks for 29 GB, because the shared queue allows 1,905 MB for each CPU.

## What the comparison can show, and what not
- **Complete:** the number of entries and of background rows equals November's pass (another program; for 1L 1,056,661 and 7,820). Every background row in the reported range equals the saved one, bit for bit, for the central version and for each of the ten
  shifted ones. So no row in that range can be missing. For rows outside it, the central version's number is compared; for the shifted versions nothing was saved, and the same code writes them. Which rows may move is worked out again from the saved columns.
- **A sample:** of every 100th entry, the signal rows with their true and measured values and both weights. If production left out a signal row for a reason that only its truth tree knows, this check stops the run. It never passes wrongly for that.
- **By formula, in every row that may move:** the recoil energies, which nobody saved before. Total blob energy and fuzz must give the reconstructed E_avail, and q0 the reconstructed q3 and W (where W isn't cut at zero), each to 1e-9 GeV.
  Only reported: how far the five blobs miss their total, and in how many rows q0 falls while the ten parts rise. Two parts or two blobs that were exchanged would not be noticed; review compared their names with the header one by one.
- **Not comparable, because nobody saved it before:** true E_avail, q3 and W, and the truth-mode weights of the rows that may move. The weights must be finite; gaps in the three true values are counted.
  Their formulas are checked by the signal sample. The report also names every variation whose detector correction (reco-mode over truth-mode weight) differs from the central one; for flux and interaction none should. A person reads the reported numbers before the other periods run. Then all twelve periods are compared together, with 1L's file from this run: only that shows that the saved files have no row left over.
- **A value that ROOT can't read** ends the program, as in production (`CrashOnROOTMessage.h`).

## Files
- **Read:** 193 files on scratch (`files.tsv`): the 6 event files of 1L, in the ordinary way; 187 saved files of version 2, only with O_NOATIME and only at their pinned sums (`config.json`). The setup script, the libraries and three headers in the ordinary way.
- **The flux file `sorted_NuEConstraint_FHC_RHC_IMD.txt` is protected.** It is copied with O_NOATIME, without a fallback, into a folder of the job that stands in for `MParamFiles`; everything else there is a link. The job writes down
  the original's times before and after. If they differ, it fails and says so (cov2d, 26 December).
- **Headers:** `CVUniverse.h` and `MaxPtMu.h` from this repository (charged-pion mass 139.57 MeV). Three others from the November folder, at the production tree's sums. If any other header of that folder is used, the job stops.
- **Written:** one new folder `/pscratch/sd/j/josephrb/movedpass-<UTC>`. The login step asks for 2 GiB and 1,000 files of room; the job prints its real size. Nothing is deleted.

## Steps, each one connect on its own GO, inside cov2d's window
1. **submit:** queue, balance, room; every input file there with the recorded size, none opened; one held job, read back, then released.
2. **fetch,** after the job has ended: text only. Logs, time and memory, the comparison's counts, sums. The ROOT files stay on scratch.

**Good end:** `comparison: rc 0`, `MOVEDPASS rc=0`, and the fetch ends with `rc=0`, which it does only if Slurm says COMPLETED 0:0. Anything else: nothing is started again; the output goes to cov2d and the director first. Once a job has started, the login step refuses a second one.

## Checks
`tests/test_movedpass.py` runs the login step, the job and the fetch on a made-up scratch folder with stub Slurm commands and a real clone; `tests/mutants.py` plants faults in copies of the package.
Not tested before the real run: Slurm itself, the real libraries, and the program's speed.
