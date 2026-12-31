# Form: the W comparison's 33 products, home

One step, one connection, read-only. It needs the director's line, cov2d's fence CLEAR and a window token. **It is not retried:** after a failure of
any kind the next try needs a new line.

| step | GO name | command after `bash connect_wproducts.sh <launcher sha256> <token>` | token family | families= |
|---|---|---|---|---|
| home | `GO-WPRODUCTS-HOME-0104` | `home`, with `--check-only` first | `ACK-COV2D-WPRODUCTSHOME-…` | `-` |

**Before it:** `hub/NERSC-STOP` is absent; the launch clone is clean at the signed commit; the launcher's sha256 comes from a command, not from this
page; `python3 -B mk_wproducts.py --check` says OK twice. The launcher itself needs 35 minutes left on the key.

**What it does at NERSC**
1. It reads 33 files in `/pscratch/sd/j/josephrb/wstudy-20261226T020924Z/products/`, 3.5 MB together, and compares each with its recorded sha256 and size.
   Only if all 33 agree does it send them, as one tar.
2. It asks for size, last access and last change of 72 named closure files (`closures.tsv`). It opens none of them and lists no folder.

It writes, submits, changes and deletes nothing there. The access times stay as they are, so no purge date moves.

| exit | meaning |
|---|---|
| 0 | the 33 products came, and all 72 closure files are there |
| 4 | the 33 products came; the log names the closure files that are missing |
| 3 | a product is missing or differs, or the tar failed: nothing usable came. Stop, to the director |
| 2 | usage: nothing was read |
| other | the connection. Stop, to the director |

**Afterwards**
1. The output folder is `/Users/josephbailey/fs4-readout-data/wproducts/home-<UTC>/`. **`s.out` is the tar. It holds unfolded data cross sections: it stays on this
   machine and never goes into git, the hub or a message.** The other files are committed unread, and read after cov2d's CLEAN.
2. `python3 -I -B unpack.py <that folder>/s.out <that folder>/products` writes the 33 files only if they are exactly the recorded ones. It prints counts and checksums.
3. The director gets the list of closure files with the first day on which each may be purged (last access + 56 days) and decides whether any of them come home too.
   That would be a new step with its own form.

**Closed to** COVFIX, `tune-generator` and `data-truth`: the products, as the comparison's result.
