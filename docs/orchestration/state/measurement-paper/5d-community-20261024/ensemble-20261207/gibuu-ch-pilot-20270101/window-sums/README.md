# GiBUU small test: whole logs, events without a usable muon, and the weights around 20 GeV

**Not run.** One read-only login step for the finished small test in the folder above (job 64335052, 1 January 2027). That run **failed**: no energy grid passed. Its check on carbon stopped at an event without exactly one muon of positive weight, and the message didn't say which case it was. The director ordered this step to find out.

## What it reads

Ten files, each named with its known sum in `window_sums.py`. A file with another sum isn't counted.

1. **The four logs, whole**, with the two patterns of `hc_combine.py`: null, or the number of lines, the texts and the first 20 such lines. Also the last line and the line "BUU simulation: finished".
2. **The four event files.** Each event is put into one class: as expected, no muon, several muons, weight zero, weight negative, or other.
   - For each of the five odd classes: number, channels, smallest and largest muon weight, how many are exactly zero or negative, their sum over the sum of all events, and whether any other row has a weight. All rows of the first five events are printed.
   - If an event's muons have different channels, both are named, such as "1+34".
   - An event of class "other" has one positive weight but something else is unusual. It is counted and stays in the sums.
   - T2 to T7 come from the job's own function, after leaving out the events without a usable muon. They are information, not a verdict.
   - Sums of weights and squared weights for 10 to 15, 15 to 20, 20 to 30 and 30 to 50 GeV.
3. **pilot.json.** For hydrogen, the step must give all of the job's numbers T2 to T7 again. If one is missing or differs, it exits 3.
4. **The first event file of our older carbon sample** (`work_gibuu_arr/task1`), classified in the same way. That sample is used in the note.

No event stops the step. Each of the ten files is opened once, one at a time, and its access time doesn't move. If that isn't possible, the file isn't read. There is no job, and nothing is written below /pscratch.

## Files

| file | what |
|---|---|
| `window_sums.py` | the program |
| `read_head.sh.in`, `read_tail.sh.in` | the shell lines around it |
| `build.py` | makes the next two; `--check` compares them |
| `read_remote.sh` | everything that is sent: the program, with `hc_combine.py` and `hc_flux.py` carried in it unchanged |
| `connect_gibuuchsums.sh` | the launcher: the small test's own, with one mode `read` and only that run's folder |
| `jump_ratio.py` | the evaluation at 20 GeV, run here on the output `s.out` |
| `test_window_sums.py` | the tests, with invented events and logs |

## The jump at 20 GeV

`science` defined it on 1 January 2027, before the run:

R = [sum of muon weights / integral of E × flux] for 20 to 30 GeV, divided by the same for 15 to 20 GeV.

- All four tasks count together. Each is first divided by its own target's average, taken here as the mean of the two grids' total sums.
- **A jump is R below 0.85 or above 1.10.** It stops production and goes to the director. It doesn't choose between the grids.
- These limits are for the small test. Production has its own, for each target by itself: 0.92 and 1.05.
- The error is statistical only, from the squared weights.

`jump_ratio.py` exits 0 if there is no jump, 4 if there is one, and 3 if the reading has a fault in the small test's files; then it gives no value. It prints what the logs hold and decides nothing from it. GiBUU ends every normal log with "STOP:" and the date, and the small test's search took that for an error.

## Tests

`python3 -B test_window_sums.py`, about 20 seconds. They run the real script with a stand-in for `sacct` and compare the sums with the job's own reader. Planted: events of every class, unreadable rows, jumps of 0.6 and 1.5, error lines in the middle of a log, and files that are changed, missing or replaced by a link. The tests also check that no access time moves. The launcher is tested without a connection.
