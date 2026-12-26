# Receipts of the copy of the 62 input files

| folder | step |
|---|---|
| `first-20261226T011650Z` | the submit on 26 December 2026, 01:16:50Z, exit 0, job 63913771 |
| `fetch-20261226T014121Z` | the fetch of the job's logs and report, 01:41:21Z, exit 0, committed unread |

**Correction to commit 39ea9fd6823dd8ddc5d1c02f0dc7cc496c7f31a7:** its message says "committed unread". That is wrong: ens-build read `s.out` shortly before the commit,
because the first attempt to commit was refused and the reading had already started. The committed file has the same sha256 as the original on ens-build's machine.
`s.out` and `s.err` have `.txt` added to their names.
