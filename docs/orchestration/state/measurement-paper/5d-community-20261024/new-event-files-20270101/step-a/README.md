# Steps 0 and A: tables from MINERvA's old and new event files

**State:** not run in this form; no job is signed. The first job (64335518, 1 January 2027) stopped because MINERvA's new file of data run 19169, period 1L, is empty and lacks three columns. The second (64343447, 2 January) stopped in the old files of period 1L, in the part that writes the tables, because a column wasn't found. The cause: 50 of our 1,818 old data files have no rows, and exactly those lack `ev_run`, `ev_subrun` and `ev_gate` (`../step-a-heads-launch`, look of 2 January; every file with rows has every column). One of them, run 19169, is the last of its list, and MINERvA's library looks a new column up in the file that is open, which after counting is the last one. Since then `StepATables.h` opens each file before its first row is used and checks the names and types of its columns there, and `job.sh` also stops a run that ended well if its log says "Can't find". `tests/real_files.cpp` runs that check on real files: on 2 January it passed with MINERvA's public files of 1L, a data file with rows, the empty run 19169 before and after it, and a simulation file. It doesn't run the event program, which is only built at NERSC. A third job needs the director's word.

MINERvA replaced its public event files. The plan's step 0 asks whether our old files already lack a part that the analysis assumes is there. Step A asks whether old and new files give the same answer. This job only writes the tables for both questions, old and new with the same program. **Comparing them is another job** with its own signature. Its two programs are written by others, and its rules have to be bound first.

**What it uses:** one whole CPU node on m5425 for at most 3.5 hours, at most 3.5 node-hours. It reads 86 new files from MINERvA's store, at most five at the same time. They are 429 GB in size, and only the needed columns are read: about 33 GB by step P's ratio, an estimate. It also reads 1,835 of our old files.

## Which files
Chosen by rule from names, run numbers and sizes, before any new file was opened (`choose.py`):
- **1L:** all 6 simulation files and 14 of the 15 data files. **Run 19169 goes out in both versions:** its new file holds no events and no exposure, and STEP-A-COUNTING-4, section 3, leaves such runs out and names them (director, 1 January 2027). `EMPTY` in `choose.py` is the only change of the rule.
- **Each of the other 11 periods:** the simulation file with the lowest run number, and five data files spread over the runs whose new file is at least as large as the median.
- **Step 0:** all 1,818 old data files, 19169's too, and the same 17 old simulation files.

## What the job does
1. It checks its own files, MINERvA's pinned sources and the python environment, makes the private parameter folder, and writes down the access times of our own files.
2. It asks MINERvA's store for its list of folders. Without an answer it ends with exit code 4.
3. It builds the event program with `stepa.patch` and step P's `columns.patch`. Beside the build, it makes slim copies of the new files in memory, with the columns that step P found.
4. **It does period 1L first, alone.** Version 2's ordinary run reads the same files. Data, true signal events, simulated signal and simulated background must agree row by row, in order, bit for bit. Then it looks once more at the times of our own files. If anything differs, the job stops before the other periods.
5. It does the other 11 periods, old and new, side by side.
6. It checks that every table is there, or that its file is named as one without exposure, and that the times of our own files and of the protected flux file haven't moved.

Beside step 5, one old simulation file runs with all weight variations. This gives its time and the columns that a whole file uses, for step B. It decides nothing here.

## The tables
One `.npz` for each event file, with the columns of the director's STEP-A-COUNTING-4, section 1: 172 tables in `tables/A`, and at most 1,749 in `tables/step0` for the old data files that only step 0 needs.

**An old data file of step 0 without usable exposure** gets no table, because both comparison programs need an exposure. It is named instead: in the job's log (`NO TABLE <name>: no exposure, no rows` or `with rows`), and in `no-exposure/<name>.json` on scratch with its rows counted. The job goes on. If such a file has rows, the comparison waits for the director's word, because version 2 may have used them. In A, and for new or simulated files, a missing exposure still stops the job.

 The cuts, weights and kinematics come from version 2's own objects inside the event program (`StepATables.h`); `tables.py` writes the files.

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
- a file has no exposure (but see above for step 0), its exposure can't be read, or exposure and the sum of its parts differ by more than 1e-4;
- a write fails.

**What the event files can't give:**
- **Exposure of a subrun.** The files have only one exposure for each file. So `frag_pot` is never a number, `file_pot` counts, and the 1e-4 check can't fail on these files.
- **Empty gates in data.** The files list only gates with at least one reconstructed event. So `ref_` in data holds those gates. If MINERvA dropped reconstructed events, gates can disappear with them.
- Every old and new file has one run number in its name, and the 2,307 runs are the same in both versions. The job prints a code word if the rows of a file say something else.

## What stays
- **In `stepa-t2` on scratch:** the tables, a sum for each, the counts, the event program's logs, the build log, and in `why/` the full messages of the checks.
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
- `expected.json` 1aa84cc3f5ac6857fa7d515168aa7798fe7b17ee526761f7bea5991f902cdd0d
- `expected-step0.json` f019340e267874af5aadf8f259bf7d5049dbfecc8e59620aab398075b44685b2 (all old files; those that the job names in `no-exposure` have no table)

## Tests
- `tests/test_job.py` runs the whole job 29 times (about 80 s), with made-up files, real ROOT 6.28 and a real xrootd server. `tests/check_tables.py` calculates every column again from the files. Five more tests call single functions or look at the list. One case has all twelve periods; with `STEPA_READERS="<compare.py> <second.py>"` its tables go through both comparison programs, which aren't in this package. On 1 January 2027 step-a-main-9 and step-a-second-6 read them, and gave the same 933 lines. It needs the variables named in the file.
- `tests/faults_job.py` plants 91 faults, one at a time.
- `StepATables.h` and the patched event program compile against MINERvA's public headers.
- **How ROOT opens files,** traced with `strace` on a dummy file (ROOT 6.28, a chain and then `Meta` from the same file): two calls of `openat`, both with `O_RDONLY|O_NOATIME` when `noatime.c` is loaded, both without `O_NOATIME` when it isn't.

**Not tested:** MINERvA's real files of other periods, the real build at NERSC, real run times, and Slurm.
