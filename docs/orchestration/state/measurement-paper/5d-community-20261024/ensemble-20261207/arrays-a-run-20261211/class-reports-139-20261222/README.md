# Class reports at definition 139: laterals, seeds, universes, set A batch 1 (eav139, 2026-12-22)

The class verifier's own files from four NERSC jobs, all at `39656d737bbf91bafa0adf2a13f0b7f2a3b4f337`. In each job the
guard returned 0 and found the run folder unchanged.

| folder | class in the report | PW | verify job | C-COMPLETE | C-REPEAT | fetch it comes from |
|---|---|---|---|---|---|---|
| `laterals139/` | laterals | `ensemble-arraysa-laterals139-20261218T142603Z` | 63680014 | PASS 10/10 | PASS, 3 witnesses | `../l39-fetch-20261222T110957Z` |
| `seeds139/` | C_seed | `ensemble-arraysa-seeds139-20261219T223544Z` | 63681239 | PASS 80/80 | PASS, 5 witnesses | `../s39-fetch-20261222T113303Z` |
| `universes139/` | universes | `ensemble-arraysa-universes139-20261221T031354Z` | 63682797 | PASS 175/175 | PASS, 11 witnesses | `../u39-fetch-20261222T121036Z` |
| `setA139-b1/` | C_stat set A, batch 1 only | `ensemble-arraysa-setA139-20261222T091021Z` | 63681831 | PASS 50/50 | PASS, 4 witnesses | `../a39-fetch-20261222T114423Z` |

- **Batch 1 is not set A.** The class has 2,000 members. Its verdict needs batches 2 to 4 and the join.
- **The universes' 7 anchors are not rows.** They ran in the first pass, a gate. Each anchor's name is also a roster
  member, with its own main run, and the manifest takes that run.
- **Bytes:** each file is cut from its fetch's `s.out.txt` at the length and sha256 printed there. `SHA256SUMS` in each
  folder lists them, and each report names its manifest's sha256.
- **Paths in a manifest** are relative to its PW on the cluster.
- **File name (CLASS-REPORT-TXT-1222, the director, 2026-12-22):** the reports are committed as `.json.txt`, byte for byte.
  They name members as `.npz` labels, which the pre-commit check `verify_receipt_artifacts.py` takes for missing files.
  That check reads `.json` only, so it no longer covers these reports. A reader must take a report's path and sha256 and
  refuse a mismatch.
- **The laterals ran twice.** The first job (`../l39-verify-20261222T093516Z`, `../l39-fetch-20261222T094858Z`) stopped at
  the guard's git check before it verified anything. #2604 fixed the login, and the second job is the one reported here.
