# Form: the 72 closure files of T1 and T0, home

One step, one connection, read-only. It needs the director's line, cov2d's fence CLEAR and a window token. **It is not retried:** after a failure of
any kind the next try needs a new line.

| step | GO name | command after `bash connect_wclosures.sh <launcher sha256> <token>` | token family | families= |
|---|---|---|---|---|
| home | `GO-WCLOSURES-HOME-1231` | `home`, with `--check-only` first | `ACK-COV2D-WCLOSURESHOME-…` | `-` |

**Before it:** `hub/NERSC-STOP` is absent; the launch clone is clean at the signed commit; the launcher's sha256 comes from a command, not from this
page; `python3 -B mk_wclosures.py --check` says OK twice. The launcher itself needs 35 minutes left on the key.

**What it does at NERSC:** it reads 72 named files below `/pscratch/sd/j/josephrb/`, 13.4 MB together, and compares each with its recorded sha256 and
size. Those that agree come as one tar. A file that is gone or differs is named in the log and left out, and the rest still come.

It writes, submits, changes and deletes nothing there and lists no folder. The access times stay as they are, so no purge date moves.

| exit | meaning |
|---|---|
| 0 | all 72 came |
| 4 | some files are gone, as after a purge; the log names them, and all others came |
| 5 | a file differs from its record or can't be read; the log names it, and the others came. To the director |
| 3 | nothing usable came: no file passed, or the tar failed (also if a file disappears while the tar is written). Stop, to the director |
| 2 | usage: nothing was read |
| other | the connection. Stop, to the director |

**Afterwards**
1. The output folder is `/Users/josephbailey/fs4-readout-data/wclosures/home-<UTC>/`. **`s.out` is the tar. It holds unfolded cross sections of the closure
   tests: it stays on this machine and never goes into git, the hub or a message.** The other files are committed unread, and read after cov2d's CLEAN.
2. `python3 -I -B unpack.py <that folder>/s.out <that folder>/s.err <that folder>/files` writes the files only if they are exactly those that the log calls OK,
   each at its recorded sha256. It prints counts, checksums and the names of files that did not come.

**Closed to** COVFIX, `tune-generator` and `data-truth`: the files, as part of T1's result.
