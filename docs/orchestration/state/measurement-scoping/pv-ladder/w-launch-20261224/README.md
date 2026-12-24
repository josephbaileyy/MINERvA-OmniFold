# The comparison with and without W: the launch package

**State, 24 December 2026:** written and tested locally; nothing has run at NERSC. The programs are those of #2829 (on main since
`eb29fffb927387869a244c89d3ec5535c3befa0a`). If they change, `mk_wstudy.py` is run again and every checksum here changes with them.

**What it runs:** the main part of the study, by [`W-ABLATION-DECLARATION.md`](../W-ABLATION-DECLARATION.md) and
[`W-ABLATION-AMENDMENT-1.md`](../W-ABLATION-AMENDMENT-1.md), unchanged: the 33 rows of `nd-unfolding/pv-ladder/w_study_runs.json` (16 with
W, 16 without, and the replay for control C1), then `w_study_analyze.py`. Addendum A1 is not in it. The steps, limits and what each one changes are in [`FORM.md`](FORM.md).

## What is new against a package that ran

The base is `tunes139-20261222` (submitted and fetched on 23 December 2026, job 63728341). Its parent is `gencmp139-20261222`; both generators use the same three source scripts.

| file | against `tunes139-20261222` |
|---|---|
| `connect_wstudy.sh` | names, the folder for the output, the two checksums. Every gate is the same |
| `submit_remote.sh`, its own lines | names, the list of 7 inputs, 2 hours in the regular queue in place of 30 minutes in debug |
| `submit_remote.sh`, the files it carries | the 17 programs, the run list, the cell list and the uncertainties that `w_study_runs.json` pins, and `fs4_row_exit.py` |
| `job.sh` | **new**: the inputs' links, four rows at a time, the time check, the analysis |
| `preflight.py` | **new**: the programs load, none from another checkout, and the row list is complete |
| `fetch_remote.sh` | the list of files; it now prints each row's log and time record too |

To see it: `diff` the two folders' `connect_*.sh`, and the lines of `submit_remote.sh` before the first and after the last carried file.

**`fs4_row_exit.py`** starts each row and the analysis. ROOT can crash in an exit routine after the work is done (KNOWN_ISSUES 176: 1 row in 272).

## Time and memory: what is measured

| kind of row | measured | where |
|---|---|---|
| data, with W | 507 to 528 s and 10.7 to 11.3 GiB for each of 4 rows × 32 threads on a GPU node | `gpu-timing-20261023/receipts/sacct.txt`, job 60145931 |
| data, without W | not measured. It has one input less | the job's second row |
| rounding | not measured. It holds the coordinates in double precision | the job's third row |
| closure and W bump | not on a GPU node. On a CPU node, five rows at a time, two of them closures, the whole job took 811 s | the job's fourth row; `pv-ladder/LEDGER.tsv`, job 60206336 |

- **So the first four rows are one of each kind, alone on the node.** The job then adds up the other 29 with these four times and stops
  (code 5) if they don't fit. If all kinds took the same time, the limit would be about 745 s for one row.
- **Expected:** 33 rows in 9 rounds of 528 s are 79 minutes, 1.3 node-hours. The limit of 2 hours is 2.0 node-hours.
- **Memory:** each row may use 56 GiB; four are 224 of the node's 224.4 GiB. The rows measured so far need a fifth of that.

## Tests

`python3 -B tests/test_wstudy.py`: 23 tests. One of them runs the real programs with the job's own command lines, from the submit script to
the report, on made-up inputs through all 33 rows (LightGBM 4.6.0; ROOT is only a stand-in there, because the rows import it and don't use it).
It is skipped where LightGBM or scikit-learn is missing, as on GitHub's machines. `mutants.txt`: 41 planted faults, all caught.

**The fault of 24 December:** `preflight.py` refuses modules from elsewhere on scratch, and in the job it lies there itself, beside `repo/`. It would have
stopped every job with code 2. The tests had only run below `/tmp`, where the rule doesn't apply; GitHub's check found it. Now the fake scratch of
every test has a path that the rule covers. The unedited scripts have also run in `review`'s closed box, where `/pscratch` is a real path: code 0, 33 products, the report.

**Not tested here:** the real ROOT and the real inputs. The preflight and the first four rows meet both first.

**Cannot authorize:** a connect, a job, a claim, a change to version 1 or 2, or a switch to four inputs.
