# Permanent copies of version 2's files

Scratch at NERSC is purged after 56 days without a read. The director decided on 26 December 2026 that version 2's accepted files also get a copy in the
project space there, the oldest first, all by 15 January 2027.

| copy | what | files | bytes | target folder under `ensemble-copy-20261209/` | by |
|---|---|---:|---:|---|---|
| `permcopy1` | the periods' 2D unfoldings, the playlist term and four older inputs, the central value's repeat, the pool of the 2D measurement | 49 | 1,601,168,010 | `permanent139-1-20261226` | 31 December (done on the 26th) |
| `permcopy2` | rows 2 to 5 of `../release-list-20261226/RELEASE-LIST.md`: the central value with its events and weights, closures, order test, shifted inputs, model spread, seeds, periods, universes, set A, detector response, generators, small closures, purity test, converted assembly | 5,070 | 5,057,133,346 | `permanent139-2to5-20261226` | 30 December (done on the 27th) |
| `permcopy3` | 14 event files that the 2D run needs: the detector variations' 11 and the three run periods' | 14 | 58,095,346,741 | `permanent139-events2d-20261226` | 30 December (done on the 27th) |
| `permcopy4` | version 2's new runs (`../missed-weights-20261226/runs`), trial and full job: each part's archive and table, the logs, the DONE notes, the jobs' own checksum lists | 30 | 140,017,359 | `permanent139-newruns-20261227` | done on 27 December |
| `permcopy5` | an old study's files with the interaction type of every simulated event, one for each run period (`mp2/s1`); not a part of version 2 | 12 | 13,702,781,002 | `permanent-mp2-s1-20261228` | done on 28 December |
| `permcopy6` | what the event program wrote in November: one file for each run period and one with all of them | 13 | 13,925,190,843 | `permanent-evloop-nov-20270101` | not run; from 16 January, needed by 20 January |
| `permcopy7` | the original simulated event files of the run periods 1L, 1B, 1O and 1P | 54 | 1,131,892,274,818 | `permanent-mc-1L-1B-1O-1P-20270101` | not run; from 16 January |

Each is an entry of `COPIES` in `mk_perm.py` and runs as a job of its own, so a missing file stops only its own copy. The per-event weights aren't part of this; `permcopy4` only compares those of the new runs.

**Nothing in the method is new** (`permcopy4` has one step more, see below). `mk_perm.py` takes the package that copied the 62 input files (`../inputs-copy-20261227`, #2920, at its merge commit) and
changes only the title, the names of job and folders, the target folder and the list. `copy_inputs.py`, which does all reading and writing, stays the same byte
for byte, except in `permcopy6` and `permcopy7` (see below). What the job checks and when it stops is described in that package's README.

**The list** takes each file's sha256 from the record that pinned it, and its size from the receipt of a reading at NERSC, which must show the same sha256.
It stops at the first difference, file by file, and if a set doesn't have the number of files and bytes on record.

| sets | pinned in | receipt |
|---|---|---|
| all but the ones below | `../copyhome-20261222/files.tsv` | the fetch home |
| `v2b2`, `v2b3`, `v2b4` | `../copyhome-20261222/fetch_v2batches.sh` | the fetch home |
| `events139` | `../copyhome-20261222/fetch_events139.sh` | the fetch home |
| `gencmp`, `gencmpH`, `gencmpN`, `small139`, `purity139` | the job's own sum file. It isn't in the repository, but its sha256 is in the fetch's command. `mk_perm.py` writes the file again from the receipt, and it must have that sha256 | the fetch home |
| `staged139` | `../ll5d139-launch-20261223/stage139.sh` | the step that put the two files there |
| `events2d` | the checks of the jobs `mp1` and `b5` (`v2-20261130/eavail139/binding3/config-p-*.json`) | the inventory of 1 December (`v2-20261130/eavail139/inventory/run-20261201`) |

**`small139` and `purity139` stay closed.** Only their paths, sums and sizes are here, and copying doesn't open them.

**`staged139`:** the coverage test reads these two files and stops if an access time moves. `copy_inputs.py` opens every source with `O_NOATIME` and stops if it can't. The folder's third file isn't in the list, and no folder is listed at the source.

**Folders:** `permcopy2` makes about 7,600 folders beside its 5,071 files. The program's own estimate of what it adds (10,240) is below that sum (about 12,700). The project had 32.5 million files free on 26 December and keeps 750,000, so it makes no difference here.

**`permcopy4`:** the fetched files hold new results and stay closed, so only names, sizes and sums are here.
- **The list** comes from `take_sums.py`. It reads the two fetches at home, hashes everything they sent again, and writes `permcopy4/sums/`. It takes the weights' sizes and sums from `members.tsv`, and only
  with the note of `check_runs.py` that says PASS for that very file. It prints no value.
- **One step more:** the new runs wrote their 360 weight files (180 of about 0.13 GB, 180 small texts) into the project space themselves, so they aren't copied. After the copy the same job reads each of them once and compares its size and
  sha256 with `weights.tsv` (`check_weights.py`, which reads with `copy_inputs.py`'s own function and never moves an access time). For the texts only the sha256 is on record. The job writes one table into its
  run folder and nothing beside the weights. If a weight file is missing or wrong, the job says STOP, and also that the copy itself is complete.
- **The changes** to the derived job, fetch and tests are all in `weights_edits.py`.
- **Not in the list:** `job.jobid`, `logs/env.log` and the logs of the programs' tests, for which the fetch has no sum, and the five error logs, which are empty.

**Results:** the first five copies are complete. Their outputs are in `receipts/` and `permcopy4/receipts/`, the comparison with the lists is `receipts/COMPARED.txt`; `python3 -B check_report.py` compares them again.

**`permcopy5`:** the job that wrote the twelve files (60045652, 20 October 2026) summed them itself. Its list, `../../../phase1/mp2/s1_npz_sha256.txt`, gives each sha256, and its receipt, `s1_receipt.json` beside it,
gives each file's path, size and sha256 again. The two must agree. That sha256, compared at the source and in the copy, shows that these are the files the study made. The receipt also has each period's number of
events. They add up to 32,849,103, and the job found each of these events, in the same order, in the main simulated sample at 135 MeV of that time (its controls C1 and C2).

**`permcopy6` and `permcopy7`** (made by cov2d, 1 January 2027; the director's decisions of that day): files that exist only on scratch.
- **Sums:** for `permcopy6` the list that the event program's job made of its own outputs (`../../../../ibu-chi2-20261123/evloop/results/run_record.txt`). For `permcopy7` the list of all 2,307 original event
  files of October (`publication/release/preservation/anatuple-checksums/ANATUPLE-SHA256.tsv`), which also has each size.
- **Sizes:** from a look on 1 January 2027 that read no file (`../../../../2d-closeout/cov2d-condb-guard-20261128/status/event-sizes-20270101T034522Z/s.out.txt`, taken by its sha256). For `permcopy7` they must equal October's.
  The look gives no sums. Whether the files still have the recorded bytes is decided by the job, which reads each source and compares.
- **A file that isn't the recorded one** (missing, of another size, with another sum, a link, not ours) doesn't stop the others. The log and the report name it, it never gets its name in the copy, and the job ends with STOP and
  all such names, so nobody can take the copy for complete. Bytes that were already read stay under a temporary name. The edits to `copy_inputs.py` and its tests are all in `others_edits.py`. In copies 1 to 5 the first such file stopped everything.
- **Access times:** the job reads with `O_NOATIME`, so copying does not put off a deletion date.
- **Time limit:** `permcopy7`'s job has 10 hours instead of one (`LIMIT` in `mk_perm.py`). At the speed of the copy of the 62 files (36.9 GB in 404 s) it takes about 3.5 hours. If it is cut short, every file under its final name is complete,
  and a repeat, which needs a signature of its own, goes on from there.

## To read the difference

    python3 -B mk_perm.py --repo <clone> <copy> --out <new folder>
    diff -r ../inputs-copy-20261227 <new folder>

For `permcopy4`, write `permcopy2` into another new folder and compare the two: `diff -r <permcopy2's> <permcopy4's>`.

`--out` writes the whole derived package, also for a closed box with made-up files (`mk_launch.py --list` works there as before). `--check` compares the
committed files of a copy with what the program writes.

## Commands

    connect_<copy>.sh <its sha256> <window token> first
    connect_<copy>.sh <its sha256> <window token> fetch <copy>-<UTC>

Each adds `--check-only` to stop before it connects. Each step needs the director's signature. **If the job stops halfway, nobody starts it again:** the director decides.
