# EAVAIL139 Part 1 inventory: the run of 2026-12-01 (raw output, committed before it is read in detail)

**The authority:**
- the director's GO on the script's sha256 `a99c5d51cf8b82add5acfc0f07f04c4e56c44c1de17cbe2d6a6ae4f3b8c09738`, at
  `a6ab0e5b` (#1572);
- cov2d's `ACK-COV2D-EAVP1-20261201T013027Z` (guard `6318606d…`, GUARD CLEAR, its path list re-checked clean);
- the cert checked separately and unpiped (`cert.txt`).

**The script.** It was extracted from the git object at `a6ab0e5b` into a new empty directory, and its sha was
re-checked immediately before the run. `script-as-run.py.txt` holds the same bytes, sha `a99c5d51`.

**The command,** once:
`ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 dtn01.nersc.gov 'env -i PATH=/usr/bin:/bin nice -n 19 ionice -c 3 /usr/bin/python3 -I -' < eavail139_inventory.py > inventory.jsonl 2> inventory-err.txt`

**The run:**
- dtn01.nersc.gov, from 01:31:24Z to 01:33:49Z (`start_utc.txt`, `end_utc.txt`);
- ssh rc 0 and script exit 0 (`rc.txt`); `inventory-err.txt` is empty;
- `inventory.jsonl` has 54 lines: a header, 52 entries and an end line, which reads `"failed": 0`.

**cov2d's terms, checked at END:**
- 0 records have `"ok": false`;
- all 6 PROTECTED entries have policy `protected`;
- none of them, and none of their directory entries, has a sha256 or `"hashed": true`.

**The first hashed file:** `runEventLoopOmniFold_5D_MEFHC.root`, 4,825,716,683 B in 4.5 s, about 1.07 GB/s.

The detailed reading (which inputs exist, recorded shas against the measured ones, and sizes for Part 2) follows in a
separate commit.
