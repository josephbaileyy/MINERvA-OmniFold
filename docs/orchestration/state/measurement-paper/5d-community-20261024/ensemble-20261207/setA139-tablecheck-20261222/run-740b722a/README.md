# The two checks on setA139's batch tables b2, b3 and b4 (2026-12-22)

Run by limitation-resolver on commit `740b722af9a0ede65c2087b64e9f39400027ec62` (#2611), with `check_batch_tables.py` a0bf710c and `compare_first_batch.py` 8ca53976 as on main.

- **`check_batch_tables.txt`: ALL PASS** (exit 0). 1,950 members, b51 to b2000, each once.

| table | members | sha256 |
|---|---|---|
| setA139b2 | b51-b690 (640) | `32fb996a69739c89f1b4786d0ef57a372fb41027d084b3cadeaf5499b5bbe05c` |
| setA139b3 | b691-b1330 (640) | `b93149fcdf0b48fddd8faf7304edc0cfcdae8e72f493e13891d096eae3259d41` |
| setA139b4 | b1331-b2000 (670) | `f0a429cec2dc040f54b9d6ba36ad0a59f5685534a1f198b957b4c1eabb456d80` |

- **`compare_first_batch.txt`** (exit 0) lists every difference from the first batch: 13 in the member row and 6 in the table, at the same fields for all three batches. It judges nothing.
- **`argv_and_lists.txt`** is an added check. The argv template, filled in for b1 to b50, equals the first batch's 50 argv files. So the new batches ask for the same settings, apart from the replica pair.
- **The first batch's own rows:** b2 to b50 differ from b1 at `--validation` only. b1 points at its own record, and the others, like all the new members, at b1's.
- **At the later head** `ea1ea0f759fdc9d45a6026d1ecda200c5d75a2a1` only tests changed, and the check gives the same output.
