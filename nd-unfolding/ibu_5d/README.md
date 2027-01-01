# Binned IBU in five observables, summed to the 205 muon bins (Task L)

The rules were bound by the director on 30 December 2026: RULES.md 88951abc7d99b161c1e02772c5bba12921c152abf1525a02a7b71b285282ab15.

- **`ibu5_grid.py`:** section 3, the choice of the grid, on simulation only. `run` makes 40 simulated experiments (one file each, no value on the screen), `choose` takes the finest grid
  within the limit of 0.32, `describe` adds numbers that decide nothing, and only after the choice. `run` needs the director's line with this program's sha256.
- **`test_ibu5_grid.py`:** 16 tests on made-up events, among them an independent textbook unfolding, event by event, in every grid. `mutants_ibu5_grid.py`: 47 planted faults.
- **The controls inside each experiment:** the simulation gives itself back in every grid to 1e-10; the first experiment of each truth also equals `ibu1.unfold_ibu` bit for bit in REF-G1-139's own grid.
- **Time, estimated:** about 2 hours on one core with about 10 GB, in parts of under 15 minutes. An experiment that exists is never made again, so a stopped part goes on with the experiments
  that are missing (`--experiments 8-10`, not `1-10`); a leftover `.partial` file has to be removed by hand first. It runs with OMP_NUM_THREADS=1 and OPENBLAS_NUM_THREADS=1:
  with more threads the bit-for-bit control can fail in the last digit.

- **`ibu5_truths.py`:** section 4, seven known truths. `unfold` makes IBU's results in the chosen grid, `read` puts OmniFold's beside them and writes the range of their differences. Both
  need a line of the director's own. `test_ibu5_truths.py`: 11 tests, again with a textbook unfolding; `mutants_ibu5_truths.py`: 47 planted faults.

- **`ibu5_read.py`:** at home. `factors` (ens-build runs it) gives the events without a true q3 or W, run by run; `vectors` checks every run and makes one file; `prepare` and `read` are those of
  `rule205/diff205.py`, unchanged, with the grid's pull, the range of the known truths and the bound words. `test_ibu5_read.py`: 13 tests; `mutants_ibu5_read.py`: 65 planted faults.
- **NERSC:** the package `ibu5d-20261231` beside the 2D one (`ibu2d-20261230`): run list, job, login and fetch scripts. Each launcher needs its own signed line.
- **`ibu5_data.py`:** section 5, the measured data. `run` makes one variation, started by `few_vars/fv_batch.py`; `replicas` makes the central value and the replicas. The program names the
  chosen grid and the sum of the file with the choice; that file isn't in the repository. The central run also saves section 7's arrays. `test_ibu5_data.py`: 13 tests; `mutants_ibu5_data.py`: 60 planted faults.
- **Two sets of pT edges:** six of our own pT rows end at 0.07, 0.33 or 0.47 GeV/c, MINERvA's bins at 0.075, 0.325 or 0.475. `ibu5_data.py` gives MINERvA's bins. `ibu5_grid.py` and
  `ibu5_truths.py` compare in our own rows, the same on both sides of every ratio.

Nothing has run on the measured data. The difference itself is formed at home by `rule205/diff205.py`'s rules.
