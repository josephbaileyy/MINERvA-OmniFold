# Do the two background files hold the same events? (BKG-SAME-1223)

**Ran on 2026-12-24** (GO-BKG-SAME-1224): the file at NERSC at 00:19Z, the file here at 00:21Z. Records: `receipts/look-20261224T001918Z/` and `receipts/home-20261224T002139Z/`. Ordered by the director on 2026-12-23; line 15 of the NERSC plan of 24 December. Written by limitation-resolver.

Version 2's central run used one copy of the background file, and our checks here use another. Their sha256 differ. That alone says little: a `.npz` file is a zip archive, so other compression or an extra member changes its sha256. This compares the arrays inside.

| | file | sha256 |
|---|---|---|
| central run, at NERSC | `/pscratch/sd/j/josephrb/eav139-u1a/lane4/out/bkg/bkg_dump.npz` | `d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a` (`arrays-a-seeds139.json`) |
| here | `~/ibu-chi-data/ki113-rebuild/stage0/bkg_dump.npz` | `2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955` |

## What runs
- `bkg_look.py`: opens one file, once, read only. It prints the file's sha256, then shape, dtype, memory order and sha256 of the arrays `bkg_reco` and `bkg_w`. A last line has the number of rows and the sha256 of all rows (event and weight joined) sorted by their bytes, so it doesn't depend on the order of the events. No value. The same program runs on both files.
- `connect_bkg_look.sh`: sends it to a NERSC login node, one connection, no job, nothing written there. Written by `mk_connect.py` from the coverage test's `connect139.sh`.
- `tests/test_bkg_look.py`: the program on made-up files, the launcher against a stand-in for ssh.

The NERSC file is one of the inputs whose access times the coverage test's jobs watch. The program opens it with `O_NOATIME`, stops if that is refused, and stops if any of the file's times changed during the read.

## How to read the result
- **Both arrays have the same shape, dtype, order and sha256:** the two files hold the same events, bit for bit.
- **The arrays differ, the last line is the same:** the same events in another order.
- **The last line differs too:** that is the answer, and it goes to the director. Nobody looks into the arrays.
- **STOP:** no answer. The reason is in the output, and there is no second connection without a new GO.
