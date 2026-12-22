# An independent check of setA139's batch tables (2026-12-22)

`check_batch_tables.py` reads the three committed tables of set A's added replicas (b2, b3 and b4: b51-b2000) and holds them to the
three frozen rosters, the argv template, the DEF 139 input list and the release manifest. It uses no code from
`arrays-a-20261210`, which makes and runs the tables. The director's batch GO waits for its output on the real tables.

```bash
python3 -I -B check_batch_tables.py --repo <checkout> --rev <the tables' full commit>
python3 -B tests/test_check_batch_tables.py          # about 40 s
```

**Current state:** not yet run on the real tables, which don't exist until setA's production is accepted. The script's first lines say what it
checks and what it doesn't. Any mismatch exits 1 and names the member.
