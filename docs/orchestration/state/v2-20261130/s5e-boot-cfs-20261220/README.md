# s5e data-bootstrap files → CFS (login route)

**State (2026-12-20):** package built, NOT RUN. Branch `lane/s5e-boot-cfs-20261220`.
- `test_s5e_boot.py`: 80 tests OK on omni-fleet, 0 skips.
- Mutants: run 3 at a2b49c59 killed 77/77 (`receipts/mutants-a2b49c59-run3.{json,txt}`), after the read-1 fixes.
  Run 2 at a6f48505 killed 76/76. Run 1 at 064fb92a killed 75/76: PASS1_ONE_DIR was INVALID because a walk test
  accepted any rc 9; the test now asserts the hook ran (the same fix went to gen5d in #2426).
- Read 1 (infra-247, internal second-model read, DIR-RULING-S5E-BOOT-TARGET-1220 (c)): FAIL on 1 MAJOR (a test that
  missed the post-copy check), 3 MINOR. All four FIXED in a2b49c59: `receipts/s5e-read1-dispositions.txt`, report
  `receipts/s5e-read1-infra247.txt`.
- Still to do: hosted record-checks on the PR.
- A launch needs the director's GO (the launcher's sha256) and a cov2d window with `families=-`.
- Not v2-gating. Due 2026-12-21T23:00Z.

## What and why

App. A 1.43's evidence includes 103 files in `/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/data/`:
`boot/boot_b1..100.npz` plus `data_R_jitteredge1.npz`, `data_R_jitteredge2.npz` and `data_R_upcast.npz`, 12,293,996 B
in all. Their sha256 and size are listed in the committed
`../../measurement-paper/5d-community-20261024/ensemble-20261207/setA-completeness-20261212/rebuild/fetch-group-b-a3-103.tsv`.
pscratch is purged by atime. The files have no HPSS copy, because allocation request #2077 is not granted.

**DIR-RULING-S5E-BOOT-TARGET-1220** (the director, 2026-12-20):
- The durable target is CFS, the fallback, copied in a cov2d window.
- The fleet copy stays as the second copy, and ops keep-lists it. That copy is
  `/Users/josephbailey/ibu-chi-data/ki113-rebuild/a3`; on 2026-12-20, 103 of 103 files matched the list's sha256.
- No `git add -f` of data.

This package copies the 103 files, flat, into a new directory, `/global/cfs/cdirs/m3246/josephrb/s5e-boot-20261220/`.
The 103 names are unique. It verifies each copy against its pin and records it.

## The port

The package is `../gen5d-refs-cfs-20261215/` ported, with the same login route, gates, modes, exits and descriptor
discipline. That package was read twice, its mutant run 6 killed 74/74, and it ran DONE on 2026-12-15. Only these
differ:

- **Two source directories:** `SRC_DIR` (`data/`) and its subdirectory `boot`. `boot` is opened with `open_dir`
  through `SRC_DIR`'s descriptor (`SFD[""]`, then `SFD["boot"]`). Each `FILES` row is `(subdirectory, name, size,
  sha256)`, and every source lstat and open goes through its row's descriptor.
- **No mtime pin:** the committed list carries no mtime. Size and sha256 pin each file; the sha256 carries integrity, as
  in gen5d. A change of ino, dev, size, mtime or ctime between pass 1 and the end is still fatal.
- **Counts:** DEST holds exactly 208 names (103 finals, 103 records, `SOURCE.SHA256SUMS` and `.s5e-boot.lock`).
  `CAP` is 20 MB.
- **The sums file** is read with a limit of exactly its expected length. gen5d's 4096 bytes fits 8 lines, but 103 lines
  are about 8.6 KB. The ported tests caught this.
- **New names:**
  - final line `CFS-S5EBOOT DONE mode=<m> files=103 bytes=12293996 atime_moved=<n>`;
  - tokens `ACK-COV2D-S5EBOOTCOPY-…` and `ACK-COV2D-S5EBOOTVERIFY-…`;
  - OUTROOT `~/s5e-boot-cfs`, and the snapshot dir `s5eboot-snap`.

## Files

| file | role |
|---|---|
| `s5e_boot_copy.py` | the remote script, sent on stdin: `python3 -I -B -S - copy\|verify` |
| `connect_s5e_boot.sh` | the launcher, GENERATED: `make_s5e_boot.py` fills `SCRIPT_SHA` and renders the fleet blocks |
| `make_s5e_boot.py` | the generator; `--check` exits 1 on drift, CR, or missing exec bits |
| `test_s5e_boot.py` | the tests (no network, no NERSC): 80 |
| `mutants_s5e_boot.py` | the mutant runner (77 mutants; ported from gen5d's, with the port's own four) |

## Tests

`test_s5e_boot.py` is gen5d's suite, ported. It keeps every Fence, Copy, Verify, Launcher and Generator case, and
changes or adds these:

- **Records:** every `FILES` row equals the committed list's row (subdirectory, name, size, sha256). There are 103 rows,
  in subdirectories `""` and `boot` only, with unique names.
- **Fence:** the reads now include both source directories. The structural (ast) check pins the third `open_dir` caller
  (`SFD['']`, `sub`) and the one NOATIME open through `SFD[sub]`.
- **New Copy cases:** a size pin wrong in `boot/` and in `data/`; a row naming the wrong subdirectory; `boot` replaced
  by a symlink (rc 9, nothing written); a `boot/` source changed after its copy, while a `data/` file is linked
  (refused by the verify's lstat, with its message).
- **The sums file:** one byte longer is refused unparsed, and the same length with one byte changed is refused as
  not the expected bytes.

## Commands (run from this directory)

```
python3 -B make_s5e_boot.py --check
python3 -I -B test_s5e_boot.py -v
./connect_s5e_boot.sh <launcher sha256 from the GO> ACK-COV2D-S5EBOOTCOPY-<YYYYMMDDTHHMMSSZ> copy --check-only
./connect_s5e_boot.sh <launcher sha256 from the GO> ACK-COV2D-S5EBOOTCOPY-<...> copy
./connect_s5e_boot.sh <launcher sha256 from the GO> ACK-COV2D-S5EBOOTVERIFY-<...> verify
```

Each launch writes `~/s5e-boot-cfs/<mode>-<UTC>/`. Commit that OUT before reading it.

## Open

- One scoped read, through `outside_read.sh` only.
- The director's OK before two edits it does not own:
  - `docs/orchestration/launch_suites.py` `EXTRA_PACKAGES` gains this directory, a gate-script byte;
  - `hub/gen_check.sh` GENS gains `make_s5e_boot.py`, the director's file.
- cov2d: the window, `families=-`; and a fence check that none of the 103 sources, their directories or DEST is under
  or above a protected path. The test checks this against the 36 and the union at HEAD.
