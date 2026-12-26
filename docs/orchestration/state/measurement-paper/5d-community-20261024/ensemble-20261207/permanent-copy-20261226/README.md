# Permanent copies of version 2's files

Scratch at NERSC is purged after 56 days without a read. The director decided on 26 December 2026 that version 2's accepted files also get a copy in the
project space there, the oldest first, all by 15 January 2027.

| copy | what | files | bytes | target folder under `ensemble-copy-20261209/` | by |
|---|---|---:|---:|---|---|
| `permcopy1` | the periods' 2D unfoldings, the playlist term and four older inputs, the central value's repeat, the pool of the 2D measurement | 49 | 1,601,168,010 | `permanent139-1-20261226` | 31 December |

The other groups follow as more entries of `COPIES` in `mk_perm.py`. The per-event weights aren't part of this: their copy first needs six more tests.

**Nothing in the method is new.** `mk_perm.py` takes the package that copied the 62 input files (`../inputs-copy-20261227`, #2920, at its merge commit) and
changes only the title, the names of job and folders, the target folder and the list. `copy_inputs.py`, which does all reading and writing, stays the same byte
for byte. What the job checks and when it stops is described in that package's README.

**The list** takes each file's sha256 from the pinned list of our copies at home (`../copyhome-20261222/files.tsv`), and its size from the receipt of the fetch
that brought it home. The two must agree, file by file.

## To read the difference

    python3 -B mk_perm.py --repo <clone> permcopy1 --out <new folder>
    diff -r ../inputs-copy-20261227 <new folder>

`--out` writes the whole derived package, also for a closed box with made-up files (`mk_launch.py --list` works there as before). `--check` compares the four
committed files of `permcopy1/` with what the program writes.

## Commands

    connect_permcopy1.sh <its sha256> <window token> first
    connect_permcopy1.sh <its sha256> <window token> fetch permcopy1-<UTC>

Each adds `--check-only` to stop before it connects. Each step needs the director's signature. **If the job stops halfway, nobody starts it again:** the director decides.
