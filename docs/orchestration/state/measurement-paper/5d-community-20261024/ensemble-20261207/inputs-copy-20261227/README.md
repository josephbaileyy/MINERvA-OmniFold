# A second copy of version 2's input files

Version 2 may be released once every file behind a printed number is in two checked places (the director, 24 December 2026). For 62 input files the
records name one place, scratch at NERSC. This package copies them to the project space there, in one job, and reads the copies back.

| | |
|---|---|
| Files | 62, 36,874,677,829 bytes: `files.tsv` |
| From | `/pscratch/sd/j/josephrb/<path>` |
| To | `/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/inputs139-20261227/<path>`, a new folder with 81 folders in it |
| Job | `enscopy_inputs`, xfer queue, account m3246, 1 hour; no node hours. The older tool's copy of 25.8 GB took 3 minutes 15 seconds |
| Written on scratch | one folder `incopy-<UTC>`, under 40 files and 20 MiB |
| Written in the project space | the 62 files and `REPORT-<job>.tsv` |

Order: the common background file, the detector response, the shifted inputs, the run periods, the universes, the model spread. If the job is cut
short, the files that most unfoldings need are safe first.

## What the job does

1. It checks its own files, then the list against its sha256.
2. It stops before the first byte if a source isn't a plain file of ours with the listed size, if the target folder is already there, if the older
   tool's folder for nine of these files is, or if the copy would leave less than 5,120 GB or 750,000 files free in the project space (`cfsquota m3246`).
3. File by file it reads the source without moving its access time, writes to a temporary name, compares the sum of the bytes it read with the accepted
   one, reads the copy back, and only then gives the copy its final name. It never replaces a file. It deletes nothing but that temporary name.
4. At the end it opens every copy again and reads it a second time. `REPORT-<job>.tsv` has one line per file: source, copy, the sum read at the
   source, the sum read from the copy, the accepted sum, and the record it comes from.

It ends with `run/DONE` or `run/STOP`. Without either, the job was cut short.

**If it stops halfway, nobody starts it again.** What is there stays, and the director decides. A repeat is a new step with its own signature, the mode
`repeat`: a file that is already there with the right sum is skipped, one with a wrong sum stops the job before it writes anything, and a temporary
file of an earlier run is neither used nor deleted.

## Commands

    connect_incopy.sh <its sha256> <window token> first
    connect_incopy.sh <its sha256> <window token> fetch incopy-<UTC>
    connect_incopy.sh <its sha256> <window token> repeat          (only with its own signature)

Each adds `--check-only` to stop before it connects. The login step reads none of the 62 files and nothing in the project space but the quota. It refuses
while a job named `cov2d*` or `enscopy_*` is queued or running.

## Files

| file | what it is |
|---|---|
| `files.tsv` | the list; written by `mk_files.py` from the accepted lists and job tables on main |
| `copy_inputs.py` | the program that copies and checks |
| `job.sh` | the job script |
| `submit.tmpl.sh`, `submit_remote.sh` | the login step; the second is the first with the package's files as text, written by `mk_launch.py` |
| `fetch_remote.sh` | the read-only fetch |
| `connect_incopy.sh` | the launcher, small139-20261222's with the changes listed in `mk_launch.py` |
| `test_copy_inputs.py` | tests of the program with made-up files; they run again on the login node before the job is submitted |
| `test_launch.py` | tests from the submit to the fetch with stand-ins for the commands |

For a closed box with made-up files, in the same format as `files.tsv`:

    python3 -B mk_launch.py --repo <clone> --list <made-up list> --out <new folder>

This writes the login step, the launcher and the fetch with that list in place of the real one and the real paths unchanged. Commands they need that aren't
standard: `squeue`, `sacct`, `sbatch`, `scontrol`, `scancel`, `lfs`, `cfsquota`, and the Python named in `job.sh`.
