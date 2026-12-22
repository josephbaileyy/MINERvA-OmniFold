# T1's at-risk files, copied home from scratch (fs4-readout, 2026-12-22)

**Done: all 121 files are home.** One read-only connect, 0 node-hours, 2026-12-22T09:44:48Z to 09:44:53Z, under GO-T1-ATRISK-1222. Every file
matches its logged sha256, and the 21 stability files also match their committed ones. Receipt: `receipts/files-20261222/`.

**Why.** NERSC may delete a scratch file 56 days after its last read. T1 needs these 121 files, and the purge check of 22 December turned
up no second copy of them. <!-- absence-ok: scope of the purge check, reported to the director the same day; the copy made here is the remedy -->

| set | files | what they are | how they are checked |
|---|---|---|---|
| `sigma` | 100 | `s5e-20260925/runs/cand/dev/sigma/boot_b1..b100.npz`, which T1's readout uses for G4(b) | no sha256 is on record, so the copy logs each one's size, times and sha256 as read on NERSC |
| `stability` | 21 | `fd-stab-a1r-20261104/runs/control/stability/`, base and jitters 1 to 20, which T1's manifest compares | committed sha256 and recorded size |

**What a sigma file's logged sha256 shows:** that the transfer was exact. It doesn't show that the file is the September original. T1's own
check does that: the recomputed `sigma_rel_pct` must equal the committed assess receipt bit for bit.

- The files are copied as bytes and never opened as arrays. Every read is `O_NOATIME`, so the access times don't change and the purge
  clock keeps running on the originals.
- A missing or failing file is logged and left out, and the rest still come. A folder that cannot be searched is an error, not "missing".

## To run

```
bash connect_atrisk.sh <launcher sha256> <token> fetch --check-only
bash connect_atrisk.sh <launcher sha256> <token> fetch
```

Remote exit 0: all 121 were sent. 5: some were sent, and the log names the others. 3: nothing usable. The output goes to
`/Users/josephbailey/fs4-data/t1-atrisk/fetch-<UTC>/`. Commit it before reading it (the tar by its sha256). Then:

```
python3 -I -B unpack.py <OUT>/s.out <OUT>/s.err <new directory>
```

It writes the files that match their log line, and `COPY.tsv` with every file's sha256, size and times. It names every file that is not home.

`mk_atrisk.py --check` confirms the generated files. **Tests:** `tests/test_atrisk.py`; `tests/faults_atrisk.py` plants faults. Receipt:
`receipts/tests-local.txt`.
