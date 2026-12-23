# Class reports at definition 139: laterals, seeds, universes, set A's four batches, the run periods in two parts (eav139, 2026-12-22 and 23)

The class verifier's own files from ten NERSC jobs. The first four ran at `39656d737bbf91bafa0adf2a13f0b7f2a3b4f337`,
batch 1's second verify at `7bbaf911d8593371b9a1f4b1a0c47843f722b312`, the replicas of the run periods at
`40c151662733d3b0faab4bcc173e641729fbad3a`, and the other four at `7cf32968b4f2b1d76a51ebed11fb2db843981ea3`. In each job the guard returned 0 and found the run folder unchanged.

| folder | class in the report | PW | verify job | C-COMPLETE | C-REPEAT | fetch it comes from |
|---|---|---|---|---|---|---|
| `laterals139/` | laterals | `ensemble-arraysa-laterals139-20261218T142603Z` | 63680014 | PASS 10/10 | PASS, 3 witnesses | `../l39-fetch-20261222T110957Z` |
| `seeds139/` | C_seed | `ensemble-arraysa-seeds139-20261219T223544Z` | 63681239 | PASS 80/80 | PASS, 5 witnesses | `../s39-fetch-20261222T113303Z` |
| `universes139/` | universes | `ensemble-arraysa-universes139-20261221T031354Z` | 63682797 | PASS 175/175 | PASS, 11 witnesses | `../u39-fetch-20261222T121036Z` |
| `setA139-b1/` | C_stat set A, batch 1 only | `ensemble-arraysa-setA139-20261222T091021Z` | 63681831 | PASS 50/50 | PASS, 4 witnesses | `../a39-fetch-20261222T114423Z` |
| `setA139-b1-second/` | C_stat set A, batch 1 only | `ensemble-arraysa-setA139-20261222T091021Z` | 63690554 | PASS 50/50 | PASS, 4 witnesses | `../A39R-fetch-20261222T150149Z` |
| `setA139-b2/` | C_stat set A, batch 2 only | `ensemble-arraysa-setA139b2-20261222T150600Z` | 63711736 | PASS 640/640 | PASS, 40 witnesses | `../A39B2-fetch-20261222T220209Z` |
| `setA139-b3/` | C_stat set A, batch 3 only | `ensemble-arraysa-setA139b3-20261222T165400Z` | 63713668 | PASS 640/640 | PASS, 40 witnesses | `../A39B3-fetch-20261222T222216Z` |
| `setA139-b4/` | C_stat set A, batch 4 only | `ensemble-arraysa-setA139b4-20261222T200502Z` | 63719515 | PASS 670/670 | PASS, 42 witnesses | `../A39B4-fetch-20261222T235742Z` |
| `periods139-centrals/` | C_PL,5D, 3 of its 33 members | `ensemble-arraysa-periods139-20261219T061733Z` | 63710295 | PASS 3/3 | PASS, 3 witnesses | `../P39-fetch-20261222T213427Z` |
| `periods139r-replicas/` | C_PL,5D, the other 30 members | `ensemble-arraysa-periods139r-20261222T215543Z` | 63717154 | PASS 30/30 | PASS, 3 witnesses | `../P39R-fetch-20261222T231246Z` |

- **No batch is set A by itself.** The four batches are its 2,000 members, b1 to b2000. The class's verdict is the join,
  `../class-join-139-20261222/setA-join-verdict.json.txt`: PASS, 2,000 of 2,000.
- **Neither run-period report is the class.** The 3 centrals and the 30 rerun replicas are its two parts. The class's verdict
  is the join, `../class-join-139-20261222/periods-join-verdict.json.txt`: PASS, 33 of 33.
- **The join's own check** accepts all six reports it reads here (batch 1's second, batches 2 to 4, the run periods' two) and
  refuses every planted fault. The four batches have one producer code set, one wrapper code set, one input list and one
  release list, and no member or product in common: `join-check-parts.txt`, made by `join_check_parts.py`.
- **Batch 1 was verified twice, for the join.** The accepted report, `setA139-b1/`, stands. It comes from the verifier
  before #2634 and lacks what the join compares: each member's `validation_sha256`, `producer_commit` and
  `producer_code_sha256`, and the report's `producer_code`. `setA139-b1-second/` has them, and it is the report the join
  names. The two member lists are the same file, all 50 products have the same identity, and every member field the two
  reports share is equal. The join's own report check
  accepts the second and calls the first INCOMPLETE: `setA139-b1-second/join-check.txt`, made by `join_check.py` beside it.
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
