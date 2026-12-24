# Two copies of 23 December 2026: the results of `small139` and `purity139`

Copied home with `connect_results139.sh` and `fetch_results139.sh`, and unpacked with `unpack_results139.py`. cov2d found each receipt clean before anything was read. This record was added on 24 December; it holds no result.

| set | job's folder | receipt | return code | files | bytes | unpacked | result |
|---|---|---|---|---|---|---|---|
| `purity139` | `purity139-20261223T022327Z` | `purity139-20261223T065220Z/` | 0 | 16 | 2,469,642 | 2026-12-23T06:58Z | PASS |
| `small139` | `small139-20261223T021656Z` | `small139-20261223T070045Z/` | 0 | 82 | 13,053,988 | 2026-12-23T07:04Z | PASS |

- **What the files are:** `purity139` has 14 fits, the background share and the job's own checksum list. `small139` has 81 fits and the job's list.
- **Every checksum agreed, before and after unpacking.** `fetch_results139.sh` checked each file at NERSC against the job's list and sent nothing unless all agreed. `unpack_results139.py` checked each one again in the tar, and once more while writing it. Its output:

```
PASS purity139: 16 files, 2469642 bytes, in /Users/josephbailey/ibu-chi-data/copyhome/purity139-unpacked; tar sha256 1211eab8595c92e06a293db66ba3eab2b1bde7b62e99363ef23c7496bf9d2530
PASS small139: 82 files, 13053988 bytes, in /home/agent/lr-runs/results139/small139; tar sha256 5cdc1ffb5e3a77402306f508e5b3d5818dff8a76a54c0400f7afbec52bd31fce
```

- **Checked again for this record on 24 December, without opening a result:** the checksums in both copies' receipts are those in the lists committed with the jobs' own receipts (`../../purity139-20261222/receipts/fetch-20261223T052850Z/`, 14 of 14 fits; `../../small139-20261222/receipts/fetch-20261223T064432Z/`, 81 of 81). The unpacked files have the sizes in the copies' receipts.
- **Bytes** are the sum over the files. The tars are larger: 2,488,320 and 13,127,680. They stay out of the repo; each receipt has its tar's sha256.
- **The receipts are byte-identical to the copies' own.** Only `s.err` is renamed to `s.err.txt`. `LABEL.txt` and `tar-sha256.txt` were added, as in the other receipts.
