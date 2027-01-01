# Steps 0 and A: tables from MINERvA's old and new event files

**State:** written and tested, not run (eav139, 2027-01-01). Before it runs, it needs joseph-codex's and `review`'s readings, cov2d's fence, a merge, and a signed form with one GO for each NERSC step. The login steps are in `../step-a-launch`.

MINERvA replaced its public event files. The plan's step 0 asks whether our old files already lack a part that the analysis assumes is there. Step A asks whether old and new files give the same answer. This job only writes the tables for both questions, old and new with the same program. **Comparing them is another job** with its own signature. Its two programs are written by others, and its rules have to be bound first.

**What it uses:** one whole CPU node on m5425 for at most 3.5 hours, at most 3.5 node-hours. It reads 87 new files from MINERvA's store, at most five at the same time. They are 429 GB in size, and only the needed columns are read: about 33 GB by step P's ratio, an estimate. It also reads 1,835 of our old files.

## Which files
Chosen by rule from names, run numbers and sizes, before any new file was opened (`choose.py`):
- **1L:** all 15 data and 6 simulation files.
- **Each of the other 11 periods:** the simulation file with the lowest run number, and five data files spread over the runs whose new file is at least as large as the median.
- **Step 0:** all 1,818 old data files and the same 17 old simulation files.

## What the job does
1. It checks its own files, MINERvA's pinned sources and the python environment, makes the private parameter folder, and writes down the access times of our own files.
2. It asks MINERvA's store for its list of folders. Without an answer it ends with exit code 4.
3. It builds the event program with `stepa.patch` and step P's `columns.patch`. Beside the build, it makes slim copies of the new files in memory, with the columns that step P found.
4. **It does period 1L first, alone.** Version 2's ordinary run reads the same files. Data, true signal events, simulated signal and simulated background must agree row by row, in order, bit for bit. Then it looks once more at the times of our own files. If anything differs, the job stops before the other periods.
5. It does the other 11 periods, old and new, side by side.
6. It checks that every table is there, and that the times of our own files and of the protected flux file haven't moved.

Beside step 5, one old simulation file runs with all weight variations. This gives its time and the columns that a whole file uses, for step B. It decides nothing here.

## The tables
One `.npz` for each event file, with the columns of the director's STEP-A-COUNTING-4, section 1: 174 tables in `tables/A`, and 1,748 in `tables/step0` for the old data files that only step 0 needs. The cuts, weights and kinematics come from version 2's own objects inside the event program (`StepATables.h`); `tables.py` writes the files.

**`rec_use`** says what version 2 does with a row, from its own signal and background loops, asked in their order with their calls:
| value | meaning |
|---:|---|
| 0 | not selected |
| 1 | used: selected data, or simulated signal |
| 2 | simulated background |
| 3 | selected, but dropped: the tree of true events doesn't call this event signal |
| 4 | selected, but dropped: a later row of a signal event already seen |

An event counts as seen from its first signal row on, selected or not, as in version 2.

**The writer stops** if
- the cuts taken one by one don't give version 2's own answer, or `rec_use` doesn't fit the selection;
- a column is missing, unknown, of another type or of another length;
- a slice is below -1 (-1 says that the row lists none);
- `rec_w` or `ref_w_truth` isn't a finite number. Only these two have to be; `rec_w_minos` may be not a number;
- a file has no exposure, its exposure can't be read, or exposure and the sum of its parts differ by more than 1e-4;
- a write fails.

**What the event files can't give:**
- **Exposure of a subrun.** The files have only one exposure for each file. So `frag_pot` is never a number, `file_pot` counts, and the 1e-4 check can't fail on these files.
- **Empty gates in data.** The files list only gates with at least one reconstructed event. So `ref_` in data holds those gates. If MINERvA dropped reconstructed events, gates can disappear with them.
- Every old and new file has one run number in its name, and the 2,307 runs are the same in both versions. The job prints a code word if the rows of a file say something else.

## What stays
- **In `stepa-t1` on scratch:** the tables, a sum for each, the counts, the event program's logs, the build log, and in `why/` the full messages of the checks.
- **The job's log** has names, times of day, and pass or fail. It never says how many events there are, how large a table is or how long a run took, because that would hint at the comparison. If a check fails, the log gets a fixed code word without digits; the whole message stays in `why/`. Reading it needs the director's yes.
- **Slim copies and outputs** lie in `/dev/shm` and are deleted at the end, also after a failure or at the time limit. If Slurm kills the job outright, they stay until NERSC clears the node.
- **Our own event files** are opened without moving their access times (`noatime.c`). The event program also asks the system about every such file that it has open, and stops if one is open in the ordinary way. The job fails if a time moved. The protected flux file is copied once by step P's `private_params.py`, unchanged.

## Files
| file | what |
|---|---|
| `job.sh` | the job |
| `StepATables.h`, `stepa.patch` | the event program's new output; without `MNV101_STEP_A` nothing changes |
| `tables.py` | tables and checks |
| `noatime.c` | opens our own files without moving their access times |
| `slim.py` | a slim copy with step P's unchanged `rootio.py`, then a look at whether the copy is whole |
| `choose.py`, `files.tsv` | the rule, and the files it chose |
| `columns.json` | the columns of the slim copies, from step P's run |
| `sources.sha256` | MINERvA's pinned sources |
| `PACKAGE.sha256` | sums of what the job uses, with four files of `../read-test`, made by `pack.sh` |

**Files and runs for the comparison programs:** `python3 -B choose.py files.tsv expected.json expected-step0.json` writes both lists from `files.tsv`. They aren't committed, because the repository's check takes the names in them for missing results. Their SHA-256:
- `expected.json` 0611c64eaf22ed49ba2c2a9573b63bf874c0f71bfddf23e89096f8a88b961e1a
- `expected-step0.json` f019340e267874af5aadf8f259bf7d5049dbfecc8e59620aab398075b44685b2

## Tests
- `tests/test_job.py` runs the whole job 28 times (about 80 s), with made-up files, real ROOT 6.28 and a real xrootd server. `tests/check_tables.py` calculates every column again from the files. Four more tests call single functions. One case has all twelve periods; with `STEPA_READERS="<compare.py> <second.py>"` its tables go through both comparison programs, which aren't in this package. On 1 January 2027 step-a-main-9 and step-a-second-6 read them, and gave the same 933 lines. It needs the variables named in the file.
- `tests/faults_job.py` plants 81 faults, one at a time.
- `StepATables.h` and the patched event program compile against MINERvA's public headers.
- **How ROOT opens files,** traced with `strace` on a dummy file (ROOT 6.28, a chain and then `Meta` from the same file): two calls of `openat`, both with `O_RDONLY|O_NOATIME` when `noatime.c` is loaded, both without `O_NOATIME` when it isn't.

**Not tested:** MINERvA's real files of other periods, the real build at NERSC, real run times, and Slurm.
