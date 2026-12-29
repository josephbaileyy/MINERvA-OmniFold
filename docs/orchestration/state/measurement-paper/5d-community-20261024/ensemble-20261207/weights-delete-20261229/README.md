# The first try's packed weights, deleted at NERSC

**PRELIMINARY. State:** written and tested on our own machine, not started. It authorizes nothing: the deletion needs its own form with the director's signature, a plan line and cov2d's window.

**It deletes one folder and can't be undone:** `/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261227`, 118 files, 202,627,768,694 bytes. The first try of packing version 2's per-event weights (job 64039976, 28 December 2026) left it when it stopped.
**The finished packing stays:** `/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261228`. Its name differs in one digit.

## Why nobody needs it

- The first try stopped after 46 of 47 weight files, at a negative weight (`../weights-pack-20261227`). It wrote no `SHA256SUMS`, no `factors.h5` and no list, so it was never a usable package.
- `../weights-pack-20261228` packed everything again from the same inputs into its own folder (job 64069911). All 121 of its files were later read back and are at their sums (`../weights-check-20261228/RESULT-20261228.md`).
- On main only the first packing's own package names the folder, and that package is never started again.

## What the script checks before it removes anything

One failure means STOP, and nothing is removed.

| | |
|---|---|
| The finished packing | is there, its `SHA256SUMS` is at its sum, and it has 122 files with 204,144,908,789 bytes |
| The folder | is no link, isn't the finished packing, and neither lies in the other |
| Its files | are exactly the 118 of the list, each with its size. The list is the first packing's own fetch of 28 December, 05:31Z |
| Everything else | is three folders, `factor-parts`, `rows` and `weights`, and nothing more |
| Every entry | is ours; no file has a second name (hard link) or was changed after the list was made |
| Links | none leads into it from our scratch or from its folders `ensemble-*`, `wpack-*`, `wcheck-*` (their own entries, not deeper) |

Then it removes each file by its name from the list, and the four empty folders with `rmdir`, which can't remove a file. Nothing is removed recursively.

**What it doesn't check:** the files' contents, because the first try wrote no checksums; and links in the project space, because protected files lie there.

    ./connect_wdelete.sh <sha256 of connect_wdelete.sh> <cov2d's token> delete [--check-only]

A good end is exit code 0 with the lines `PRECHECK OK` and `REMOVED ... (118 files)`. After a break half way nothing is started again: the rest no longer fits the list, so it needs a new list and a new signature.

`connect_wdelete.sh` is written by `mk_launch.py` from the launcher that ran for `weights-place-20261228`; its gates are unchanged.

## Tests

`test_delete.py` needs only Python's own library and connects to nothing. The script runs on made-up folders whose files have the real names and sizes but take no room, and the launcher runs with all its gates and a stand-in for `ssh`. All 26 planted faults were noticed (29 December 2026).
