# Upload of five files that exist on one machine only (ens-build, 24 December 2026)

**State, 30 December 2026: not done yet.** Both tries of 26 December ended with exit 255 before anything was written (`receipts/`): NERSC's bash crashed
(`malloc_consolidate(): unaligned fastbin chunk detected`) while it read the files as text lines of up to 5.9 MB. Since then the files go as plain bytes, and
no file passes through a variable of bash; `../weights-place-20261228` sends its tar in the same way, and that worked on 28 December. The next try needs a new
form, a new signature and a new fence, and runs from 16 January 2027.

One login step copies five files from this machine into the project folder at NERSC. The copy there is their second place, which the
release of version 2 asks for, and their permanent copy.

**Why:** the last programs of version 2 read the four period truths on MINERvA's published pT edges. `../period-truth-union-20261222/build_ptruth.py` made
them here from `s.out`, a tar of histograms that a login step wrote straight to this machine on 22 December. The repository holds the checksums of all five.

| file | bytes | sha256 |
|---|---|---|
| `s.out` | 4,409,344 | `1affc9c7b5ba5659ec5d938d4daaa41173e7c92cbd15bc2d654ee8cf9ef232ca` |
| `truth_ALL.union.npz` | 645,520 | `0059a5a088e91bc4abfbb1819bf1ec82d0cbf9abf499b3a94706d79eebf4c063` |
| `truth_PA.union.npz` | 645,516 | `ee63628aea120118830c47c84c4fe25b2d54cf985552294a612cdb7fdceaaacb` |
| `truth_PB.union.npz` | 645,516 | `77001f71e1093c8b27659e6553e454bb99f855aeff717cf0122b2198580eab97` |
| `truth_PC.union.npz` | 645,516 | `419826948e575f8d305d19e27c896c2f92833170b3b2a6fae1548074b0287ed4` |

- **Together:** 5 files, 6,991,412 bytes
- **From:** `/Users/josephbailey/fs4-data/ptruth/ptruth-20261222T092229Z/` (`s.out`) and `/Users/josephbailey/fs4-data/ptruth/build-20261222/` (the truths)
- **To:** `/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/truths139-20261227`, a new folder with these five files and nothing else
- **PRELIMINARY.** The truths are the simulation's cross section at a pion mass of 139.57 MeV. They hold no data. Read
  `../period-truth-union-20261222/receipts/build-20261222/RULING-COMPLETENESS-1222.md` before using them.

## What the step does

1. The launcher checks each file against its sha256 and sends them behind the script, over one connection.
2. At NERSC, `upload.sh` puts them into a new temporary folder in the login node's `/tmp`. It checks the size and sha256 of all five, and that the target folder
   doesn't exist. Until then nothing is written in the project folder. The temporary folder is deleted at the end, also after a stop.
3. It makes the folder once, creates each file new (O_EXCL), flushes it, reads it back and compares the size and sha256.
4. Its last line is `DONE files=5 bytes=6991412`. The launcher fails (exit 5) if that line is missing.

It opens nothing at NERSC but its own five files, lists no folder, deletes nothing but its temporary folder and submits no job.

**If it stops halfway,** what is there stays, nobody starts it again, and it goes to the director. A second start can't write anything, because the folder
exists. The step's exit codes: 0 done, 9 nothing written in the project folder, 1 stopped after the folder was made.

**With any other exit code** (such as 124, 137, 142 or 255) the step was cut off, and nobody knows whether something was written. The folder is then looked at
in a step of its own. The temporary folder, 7 MB readable for its owner only, may then be left in `/tmp`. The step prints `all five files arrived whole; now making ...` right before it makes the folder, but a break can lose that line too, so its
absence proves nothing.

**If the upload slips:** the inputs of these five files exist in two places, and one recorded login step (`../period-truth-union-20261222/connect_ptruth.sh`,
step `ptruth`) with `build_ptruth.py` makes them again.

## Files

| file | what it is |
|---|---|
| `upload.sh` | the step, with the five sizes and sha256 |
| `mk_upload.py` | writes `connect_upload.sh` from `../ll5d139-launch-20261223/connect_stage139.sh`; `--check` fails if it differs |
| `connect_upload.sh` | generated: the launcher |
| `tests/test_upload.py` | runs launcher and step on made-up files, with a stand-in for ssh |

```
bash connect_upload.sh <launcher sha256> <token> upload --check-only
bash connect_upload.sh <launcher sha256> <token> upload
```

The output goes to `/Users/josephbailey/ens-build-data/truths139/upload-<UTC>/`. It has the checksums and nothing of the files.
