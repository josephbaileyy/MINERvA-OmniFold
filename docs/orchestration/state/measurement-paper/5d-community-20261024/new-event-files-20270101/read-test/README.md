# Can we read MINERvA's new event files from a computing node?

**State:** written and tested, not run (eav139, 2027-01-01). A first submit on 1 January stopped itself before the job ran; see `../read-test-launch/README.md`. It needs `review`'s reading, cov2d's fence, a merge, and a signed form with one GO for each NERSC step. The login steps are in `../read-test-launch`.

MINERvA has replaced its public event files: 2,307 files, 11.69 TB. We have no room for a second copy. This is step P of the plan for a rerun. It decides how step B makes our reduced copies.

**What it uses:** a quarter of one shared CPU node on m5425 (64 CPUs, 116 GB: the shared queue gives at most 1,905 MB for each CPU), at most 2 hours, at most 0.5 node-hours. It reads six simulation files and one data file of run period 1L from MINERvA's store, at most five at the same time. MINERvA's page warns that its store can be overloaded.

## What the job does
1. It checks its own files, MINERvA's pinned sources and the python environment, and makes the private parameter folder.
2. It asks the store for its list of folders. **If the node gets no answer, it says "NOT REACHED" and ends with exit code 4.** Nothing else has run then.
3. It reads only the heads of one simulation and one data file: trees, columns, stored sizes. They are compared with October's committed lists of our old files of 1B.
4. It copies both files whole into memory, timed, with MINERvA's own checksums. Beside it, it builds the event program.
5. It runs the event program on the whole files: central, and one shifted version. On the first 2,000 rows of each tree it runs all weights and five shifted versions. MINERvA's library then prints the columns that each run used.
6. It makes the slim copy, with only these columns and a few that later steps need (`extra-columns.txt`): once from memory, once from afar. Both must be equal.
7. It runs the same eight runs on the slim copies. Every tree, column and value must be equal to the output from the whole files, bit for bit.
8. It deletes the copies and outputs so far and measures the speed: five simulation files slimmed from afar at once, then three copied whole at once.
9. It gives the verdict by the plan's rule.

## The rule, set before any new file was opened
| Verdict | When |
|---|---|
| `REMOTE` | the outputs are equal, and all files would take under 48 hours from afar |
| `MEMORY` | otherwise, if the outputs are equal and copying whole files through memory would take at most 72 hours |
| `STOP` | otherwise; the plan goes back to the director |

The hours are for all 11.69 TB at the speed measured with five files at once (from afar) or three (whole copies, plus the time to slim one). Step B may use up to eight at once. Simulation files stand for the data files too.

## What stays
- **In `newread-p2` on scratch, text only:** the two lists of columns, `columns.json`, `times.json`, `result.json`, the build log, the event program's logs.
- **The job's log** has names, numbers of columns, rows of MINERvA's own trees, sizes, times, and equal or not equal. Of the event program's outputs it shows no number of rows. The event program's own logs hold numbers of selected events: they stay on scratch, and the fetch doesn't show them.
- **Everything large** lies in `/dev/shm` and is deleted at the end, also after a failure or at the time limit. If Slurm kills the job outright, for too much memory for instance, nothing of ours runs any more and the files stay until NERSC clears the node. If the deletion itself fails, the log says so.
- **None of our own event files is opened.** The protected flux file is copied once without moving its access time, by C6a's `private_params.py`, unchanged.

## Files
| file | what |
|---|---|
| `job.sh` | the job |
| `rootio.py` | everything with ROOT or `xrdcp` |
| `reading.py` | columns, comparison of outputs, the rule |
| `columns.patch` | adds the printing of the used columns to the event program; the output file is the same with and without |
| `files.tsv` | the seven files, with sizes from cov2d's list of 1 January |
| `sources.sha256`, `private_params.py` | from `../../ensemble-20261207/c6a-20261226`, unchanged |
| `PACKAGE.sha256` | sums of what the job uses, made by `pack.sh` |

## Tests
`tests/test_job.py` runs the whole job 20 times (about 100 s), with made-up files, real ROOT 6.28, a real xrootd server on the same machine, and stand-ins for `cmake`, `make` and the event program. It needs two variables, named in the file. Where they aren't set, only the tests of `reading.py` run. `tests/faults_job.py` plants 39 faults, one at a time.

**Not tested:** MINERvA's real files and store, the real build with the patch, and Slurm.
