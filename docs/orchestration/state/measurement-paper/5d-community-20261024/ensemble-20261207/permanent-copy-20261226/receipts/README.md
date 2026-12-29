# Receipts of the permanent copies

`s.out` and `s.err` of each connection have `.txt` added to their names; their bytes are unchanged. Every output was committed and pushed before it was read.
`check_report.py`, one folder up, compares all five reports with the signed lists, row by row. `COMPARED.txt` is its output.

| Folder | What |
|---|---|
| `first-20261226T033412Z` | copy 1, the submit on 26 December 2026, 03:34:12Z, exit 0 |
| `fetch-20261226T040215Z` | copy 1, the fetch on 26 December 2026, 04:02:15Z, exit 0. **Result: all 49 files (1,601,168,010 bytes) copied. Read at the source and read back from the copy, each has its accepted sha256** (job 63919393, 18 s) |
| `permcopy2/first-20261227T040240Z` | copy 2, the submit on 27 December 2026, 04:02:40Z, exit 0 |
| `permcopy2/fetch-20261227T042840Z` | copy 2, the fetch, 04:28:40Z, exit 0. **Result: all 5,070 files (5,057,133,346 bytes) copied, every sum equal** (job 63987240, 234 s) |
| `permcopy3/first-20261227T044419Z` | copy 3, the submit, 04:44:19Z, exit 0 |
| `permcopy3/fetch-20261227T045137Z` | copy 3, the fetch, 04:51:37Z, exit 0. **Result: all 14 files (58,095,346,741 bytes) copied, every sum equal** (job 63991164, 286 s) |
| `../permcopy4/receipts/first-20261227T215335Z` | copy 4, the submit, 21:53:35Z, exit 0 |
| `../permcopy4/receipts/fetch-20261227T221436Z` | copy 4, the fetch, 22:14:36Z, exit 0. **Result: all 30 files (140,017,359 bytes) copied, every sum equal, and all 360 weight files in the project space (23,671,902,313 bytes) have their accepted sha256** (job 64033451, 54 s) |
| `permcopy5/first-20261228T152230Z` | copy 5, the submit on 28 December 2026, 15:22:30Z, exit 0 |
| `permcopy5/fetch-20261228T153746Z` | copy 5, the fetch, 15:37:46Z, exit 0. **Result: all 12 files (13,702,781,002 bytes) copied, every sum equal** (job 64077382, 81 s) |
