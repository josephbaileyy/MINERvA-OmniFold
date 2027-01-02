# The headers of step A's old event files: one read-only look

**State:** written and tested on made-up files, not started. It authorizes nothing: the one connection needs a plan line, the director's GO and cov2d's window.

Step A's second job stopped because MINERvA's library didn't find a column in an old data file of period 1L. Before a third job we want to know this of **every** old file, not only of the one where it stopped.
The cause is very likely, not proven: the library looks for a column in the file that is open at that moment, and that was the last one of the chain, which has no rows and fewer columns.

| | |
|---|---|
| Question 1 | Which column did the library not find? One line of the log, `evlogs/old-1L.log` in the second job's folder |
| Question 2 | Which of the columns that our programs ask for are missing, or have another type, in each of the 1,835 old files? |
| Read | the package of the second job (`files.tsv`, `columns.json`, `StepATables.h`, each held to its sum), the one log, and the headers of the files in `files.tsv` |
| Written | nothing at NERSC. The text comes back into a folder on our side |
| Load | the login node, 6 processes, nice 19, at most 15 minutes. No job |

**The list of columns comes from the programs,** not from a hand-written list: `columns.json` was measured from the event program itself (`../step-a`), and the names in `StepATables.h` are taken from its own calls.

**What comes back:** one line for each kind of header, with the number of files and one example. A kind is: data or simulation, which trees have rows, and which columns differ from the usual header in being there or in type.
Names and types only. No event is opened, and no number of rows is printed, only whether a tree has rows.
It also says whether the usual header is the same as in the new files. Their headers were read from home on 2 January 2027, from MINERvA's public store: all 86 have one kind for data and one for simulation, with every column there.

**Access times:** each event file is opened with `O_NOATIME` and never without it. A file that isn't ours can't be opened this way; it is then listed as not readable.

## Command

    connect_heads.sh <its sha256> <window token> read [--check-only]

`--check-only` stops before it connects. Exit code 0: every file was read. 3: at least one wasn't, and the output names it. 2: nothing was read, because the package, python or a sum isn't as expected.

## After it

The table goes to the director, and to science if a compared quantity depends on a missing column. The repaired table code then has to get through one real file of every kind, old and new, before a third job is asked for.

## Files

| file | what it is |
|---|---|
| `read_remote.sh` | the whole remote step, sent on stdin |
| `connect_heads.sh` | the launcher, written by `mk_connect.py` from `../step-a-launch/connect_stepa.sh` |
| `tests/test_stepa_heads.py`, `tests/faults_stepa_heads.py` | tests on made-up event files; the second plants 28 faults, one at a time |

**Tests:** `python3 -B tests/test_stepa_heads.py`. The reading part needs uproot: `HEADS_PY` names a python that has it. Without uproot only the launcher's tests run.
