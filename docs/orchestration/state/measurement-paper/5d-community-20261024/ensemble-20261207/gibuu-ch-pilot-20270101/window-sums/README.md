# GiBUU small test: the whole logs, and the muon weights around 20 GeV

**Not run.** One read-only login step for the finished small test in the folder above. The director ordered it on 1 January 2027, because the test's own fetch brings only ten lines of each GiBUU log and no sums for a jump at 20 GeV. Production waits for it, the small test doesn't.

## What it reads

For each of the four runs (3001, 3101, 3002, 3102), from the run's own folder on scratch:

1. **The whole log**, with the two patterns of `hc_combine.py`. Each pattern gives null, or the number of lines, the texts found and the first such line.
2. **The event file:** number of muons, sum of weights and sum of squared weights, in all and for neutrino energies of 10 to 15, 15 to 20, 20 to 30 and 30 to 50 GeV.

Each file must have the sum in `products.sha256`. The number of muons and the total must agree with `pilot.json`. The step needs no job and writes nothing below /pscratch. An invented event file of 128 MB took 3.4 s and 190 MB of memory here.

## Files

| file | what |
|---|---|
| `window_sums.py` | the program that is sent |
| `read_head.sh.in`, `read_tail.sh.in` | the shell lines around it |
| `build.py` | makes the next two; `--check` compares them |
| `read_remote.sh` | everything that is sent |
| `connect_gibuuchsums.sh` | the launcher: the small test's own, with one mode `read` |
| `jump_ratio.py` | the evaluation, run here on the output `s.out` |
| `test_window_sums.py` | the tests, with invented events and logs |

## The jump at 20 GeV

`science` defined it on 1 January 2027, before any run:

R = [sum of muon weights / integral of E × flux] for 20 to 30 GeV, divided by the same for 15 to 20 GeV.

- All four tasks count together. Each is first divided by its own target's average, taken here as the mean of the two grids' total sums.
- **A jump is R below 0.85 or above 1.10.** It stops production and goes to the director. It doesn't choose between the grids.
- These limits are for the small test. Production has its own, for each target by itself: 0.92 and 1.05.
- The error is statistical only, from the squared weights. The four single values of R and the two other windows are printed for information.

`jump_ratio.py` exits 0 if there is no jump and no error text in a log, 4 if there is one of them, and 3 if the reading has a fault. In that last case it gives no value.

## Tests

`python3 -B test_window_sums.py`, about 15 seconds. They run the real script with a stand-in for `sacct` and compare the sums with the job's own reader. Planted cases: jumps of 0.6 and 1.5, four error lines in the middle of a log, seven damaged inputs and a job that hasn't ended. The launcher is tested without a connection.
