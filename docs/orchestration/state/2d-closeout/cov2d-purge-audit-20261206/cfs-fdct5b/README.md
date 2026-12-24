# CFS copy B: the 20 fd-ct-5b run-period inputs (cov2d, 2026-12-07)

**What and why (`../atrisk-listing/director-ruling-20261207.txt`, verbatim).** The director covers "the project-disk copy
of five-observable inputs that have no off-scratch copy (the run-period dumps and merged period files under
fd-ct-5b-20261030, about 16 GB; ...)" as an exception to Joseph's 3 TB rule, "for these copies only and up to 40 GB in
total". On B itself, the director's message of 12-07 to cov2d accepted the plan (O_NOATIME, report any atime move,
name eavail139 in the fence) and reserved the ruling on B for this package.

The 20 files of `/pscratch/sd/j/josephrb/fd-ct-5b-20261030/{dumps,merged}/` (15,932,943,152 B) go to
`/global/cfs/cdirs/m3246/josephrb/fd-ct-5b-20261030-inputs-20261207/{dumps,merged}/`.

**Pins.** Each file is pinned three ways in `FILES`. Its path, size and mtime_ns come from the 12-07 at-risk listing
(`../atrisk-listing/listing-20261207T224313Z/listing.json.gz`). Its sha256 comes from eavail139's committed inventory
(`docs/orchestration/state/v2-20261130/eavail139/inventory/run-20261201/inventory.jsonl`). The test checks every row
against both records. It also checks that the inventory's own stat (size, mtime_ns) of each file equals the listing's,
so the hashed bytes are the listed file.

**Not protected; eavail139 named.** None of the 20, nor DEST, nor any listed or written directory, is one of cov2d's 36
protected paths, under one, or above one. None is in the union of `cov2d_protected_paths` at main either. The fence
checks this at M (`fence_cfsb.py`). The two sets agree. The union has 37 entries from 35 files. Its one entry not in
the 36 is the unexpanded template placeholder `${EXACT_COV2D_INPUT_PATHS_FROM_RUN_LANE}`, held by four draft production
configs. So the 36 are exactly the union's real paths (`protected-sets.txt`, asked by the director). One atime-named file at main holds B tokens:
`docs/orchestration/state/v2-20261130/eavail139/binding3/receipts/submit-20261206/atime.txt`. It is eavail139's
binding-3 submit record, and it names 8 of the 20 (the 4 `lat_*.npz` without `_bkg`, and the 4 merged `.root`).

The fence names that file as expected. Any other atime-named hit fails the fence, and so does the named file
disappearing. Every source is opened by exact path; no source directory is listed. An atime move on any of the 20 is
reported to the director and to eavail139's lane with the OUT.

**The script is the set-1 copy** (`../cfs-set1/cfs_set1_copy.py` a2ea1ede, run and verified 12-07). `diff -u` against it
shows these changes:

- the 20 sources in two subdirectories;
- the sha256 pin: the source's streaming sha256 must equal the pin before the CFS verify, and before any final name is
  taken;
- on a resume, a final's record must equal the pin;
- pass 1 compares mtime_ns exactly, not seconds;
- the two subdirectories are made under the lock, and both are checked before either is made;
- per-subdirectory leftover cleaning;
- load-time checks: exactly 20 unique rows, each `<dumps|merged>/<name>` with no empty, `.` or `..` name, a lower-case
  64-hex pin, and a sum equal to TOTAL and at most the 40 GB cap;
- the new names (`CFS-FDCT5B`, `.cfs-fdct5b.lock`);
- the wall and timeout.

Everything else in set 1's README holds unchanged here: one instance and safe without the lock; link, never rename; no
orphan reaches a final; a drop is safe; "a human looks". That covers: lock first; own `.partial.<host>.<pid>` files;
`os.link`; a heartbeat and a "verified" line before the record and the link; pass 1 refusing with rc 9 before anything
is written; the source state before and after.

**Rev 2 (the codex-school read's fixes; `dispositions-codex.md` takes each finding in turn):**

- every source, hash and record open is `O_NONBLOCK`;
- the copy never writes past the pinned size;
- the partial's (dev, ino) is checked before and after the link;
- on resume, the source is lstat'ed afresh against pass 1, and the final and its record must each have one link;
- no row may take a name like the script's own sidecars;
- the launcher sends a private snapshot of the script, the same bytes it hashed, and pins ssh to no proxy, no agent
  forwarding and the gated cert;
- the fence fails on a protected-path JSON it cannot parse;
- every mutant must be valid code before it counts.

The threat model is unchanged from set 1. Races that need a hostile writer, running as cov2d inside its own fresh DEST,
are declared, not defended.

**How it runs.** `connect_cfs_fdct5b.sh <its sha> <cov2d token>` makes ONE login connect: saul, `nice -n 19`,
root_6_28's python under `env -i`, `-I -B -S`, with the script on stdin. The connect is held for the whole copy.

Set 1 moved 171,136,616,965 B in 365 s (copy) and 135 s (verify launch), from its `copy-*/utc.txt`. So B's 16 GB
should take about a minute. The local wall is 3900 s and the remote timeout 3600 s. The cert must have 5400 s left.

## Done, and verified

- **Done** means `ssh-rc.txt` is `0` AND the last line of `copy.jsonl` starts `CFS-FDCT5B DONE files=20`. Both are
  checked only after the OUT is committed unread.
- **Verified** means a SECOND launch of the same launcher sha, under the same GO, after the first is done: 20
  `resume-skip` lines (each final re-read from CFS against its record and the pin, each source key re-checked) and DONE.

## Files

| file | sha256 |
|---|---|
| `cfs_fdct5b_copy.py` | `e80c833220d022edca7e31d357b9243e683a07fd2b3e6719fc730e229e93bbd6` |
| `connect_cfs_fdct5b.sh` | `741fe3666436b88374670ba472ea2585731c577083fdbc621b945611a72924ad` |

- `test_cfs_fdct5b.py`: 108 checks, all pass (`test-cfs-fdct5b.out.txt`). It needs a checkout holding the listing and
  the inventory: `REPO=<checkout> /usr/bin/python3 -I -B test_cfs_fdct5b.py`. No network, no NERSC.
- `mutants_cfs_fdct5b.py`: 105 mutants (`mutants-cfs-fdct5b.txt`): 89 killed, 16 survived, all 16 declared, 0 not
  applied, none invalid.
  - The runner refuses any mutant that does not compile (Python) or parse (`bash -n`), so no kill comes from broken code.
  - The set: set 1's 69, ported (its two link-block mutants are now cut from the script's own text); 19 for B's
    pin, subdirectories (the lock swap also cut from the script's text), cap, FILES shape, wall and timeout; and 17 for
    rev 2.
  - The 16 declared survivors: set 1's 12, plus four rev-2 backstops (part-id-after-link, and the three O_NONBLOCK
    opens). Each guards a swap that cannot be timed in a test.
- `fence_cfsb.py`: the pre-launch fence. `fence_cfsb_plants.sh` runs the plant trials (each plant changes one thing and
  must trip its own gate); its summary is `fence-plants.txt`.
- `report-codex.txt`: the second-family read of rev 1 (codex-school, gpt-6.2-sol, high; `VERDICT: REVISE`). The other
  readers had no quota: Grok was at its free limit, and agy's Gemini session was spent until 03:44Z. Its findings are
  answered in `dispositions-codex.md`.
- `report-agy.txt`: the confirm read of rev 2 (agy, gemini-4-hydrogen-high, 2026-12-08T04:13:57Z to 04:17:21Z;
  `VERDICT: ACCEPT WITH MINOR`). Its five MINORs are answered in `dispositions-agy.md`; none changes a byte.
- `protected-sets.txt`: the 36 against the union (asked by the director).

CLOSED 2026-12-19 (DIR D01 sweep e1cc7882): laptop-only; refuses on the fleet at pmset; it reads the NERSC cert, so never port it as is. Revival = a new fleet rev with a check-only against the real window.lock first.
