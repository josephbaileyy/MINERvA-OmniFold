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
  need a line of the director's own. `test_ibu5_truths.py`: 10 tests, again with a textbook unfolding; `mutants_ibu5_truths.py`: 47 planted faults.

The measured data (section 5) aren't in here.
