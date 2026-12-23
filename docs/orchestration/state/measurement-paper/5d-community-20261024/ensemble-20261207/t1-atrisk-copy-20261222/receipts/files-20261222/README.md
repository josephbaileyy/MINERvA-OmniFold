# The copy of 22 December 2026: 121 of 121 files home

- **Run:** `receipts/fetch-20261222T094448Z/`, one connect, exit 0. Its log says listed=121 sent=121 missing=0 errors=0.
- **Tar:** `/Users/josephbailey/fs4-data/t1-atrisk/fetch-20261222T094448Z/s.out` on omni-fleet, 22,169,600 bytes, sha256
  a59f93aaf7be18f6f3c661cda2633c7438cb851a2afa510565d1403bac1249b7.
- **Files:** `/Users/josephbailey/fs4-data/t1-atrisk/files-20261222/`, written by `unpack.py` (exit 0, `unpack-output.txt`). They are not in the
  repo. `COPY.tsv` here has every file's sha256, size, modification time, access time and path.

| set | home | bytes | last read on scratch (UTC) | 56 days after that |
|---|---|---|---|---|
| `sigma` | 100 of 100 | 18,213,166 | 2026-10-08 to 2026-10-23 | 2026-12-03 to 2026-12-18 |
| `stability` | 21 of 21 | 3,869,464 | 2026-11-05 | 2026-12-31 |

**The sigma files were already past the 56 days** when they were copied, so the originals could be deleted at any time.

**A sigma file's logged sha256 only shows an exact transfer.** It doesn't show that the file is the September original. T1's own check does
that: the recomputed `sigma_rel_pct` must equal the committed assess receipt bit for bit.

All 100 sigma files were modified between 2026-09-26T03:24Z and 04:37Z and have 100 different sha256s. That fits September originals but doesn't
prove it.
