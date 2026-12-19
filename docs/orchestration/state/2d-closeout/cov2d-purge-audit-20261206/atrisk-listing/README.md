# Stat-only listing of the five-observable inputs with no off-scratch copy (cov2d, 2026-12-07)

<!-- absence-ok: this README states what the tool never opens or writes; each statement cites the script line or test that carries it -->

**Why.** The planned per-event rerun must read inputs that, by ibu-chi's inventory, have no HPSS or project-disk
copy. The director's ruling of 2026-12-07 (`director-ruling-20261207.txt`, verbatim) covers a project-disk (CFS) copy of
them up to 40 GB, as a further exception to Joseph's 3 TB rule for his project-disk area. Joseph has since said "sure"
to copying these now (the director to cov2d, 2026-12-07). Before that copy (B), this one login connect lists the
directories, so B's file list, its bytes and the 40 GB cap rest on a measurement and not on the 11-29 pscratch survey.
It also reads the CFS m3246 quota, adding `cfsquota m3246` (the director: "Add `cfsquota m3246` to the same connect").

**The roots** (the director, 2026-12-07: ibu-chi's inventory is complete):
- `/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps` and `.../fd-ct-5b-20261030/merged`: the run-period dumps and merged
  period files. The 11-29 survey saw 12 files (6,250,368,938 B) and 8 files (9,682,574,214 B).
- `/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/active_universe_5d/standard/merged`: to confirm that nothing
  non-active is there. Its ten active files were copied to CFS on 2026-10-12
  (`stageB/diagnostics/copy/files_active.txt`, `SHA256SUMS.active.src` equal to `.dst`).

The s5p lateral dumps are not listed. They were removed in a recorded cleanup
(`state/s5p/campaign-state.json`, entry 2026-09-27T15:05Z) and are re-dumped from the project-disk source when needed.

## The script

`cov2d_atrisk_listing.py` is the protected listing (`../cov2d_protected_listing.py` `19639515`, which ran on 12-06 as
`listing-20261206T181445Z`) with a new root list and its root gate inverted. `diff-from-protected-listing.txt` holds the
whole change:
- **The walk and the guard are unchanged.** Directories are opened `O_RDONLY|O_DIRECTORY|O_NOATIME|O_NOFOLLOW` and
  scanned by descriptor, and every entry is lstat'ed. An audit hook refuses any other open, any `os.listdir`, and any
  `os.scandir` of a path, so no file is ever opened. Each directory's atime is compared before and after.
- **The root gate.** Each root must:
  - lie under `/pscratch/sd/j/josephrb/`;
  - be unrelated to every one of the 36 embedded protected paths (not equal, not under one, not above one; `related()`);
  - be listed once;
  - be its own realpath, so it has no symlink and no dot component.
  The embedded list keeps its sha256 pin and its count of 36.
- **Per-root outcomes.** A missing root is `{"missing": true}`, a root that is not a directory is `{"refused": …}`, and
  any other OSError is `{"error": "<type>: <msg>"}`. The other roots are still listed.
- **Other changes.** The schema is `cov2d-atrisk-listing/1`, and the cap is 100,000 entries (exit 5 over it).

`connect_atrisk_listing.sh <GO sha of the script> <cov2d window token> [--check-only]`. It makes one login connect
(saul, root_6_28's python under `env -i`, `-I -B -S`, remote `timeout 900`) and then the quota connect:
`showquota`, `showquota m3246` and now `cfsquota m3246`. The quota connect is recorded only and is never fatal. The
OUT is `~/cov2d-data/atrisk-listing/listing-<UTC>/`, committed before it is read.
`diff-launcher-from-protected-listing.txt` holds the whole change: the script name, the OUT root, the quota line, and
the quota alarm (200 to 260 s). Nothing is written remotely. Neither connect reads a protected path or CFS file data.

## Receipts

- `test_cov2d_atrisk_listing.py`, run with /usr/bin/python3 3.9.6: 31 tests, OK (`test-atrisk.out.txt`). They cover:
  - the parent's walk and guard cases;
  - the inverted gate, including shared-prefix pitfalls;
  - three end-to-end `main()` runs with the real guard on a temporary P (missing, unreadable and file roots; overflow
    across roots; the guard installed by `main()`);
  - launcher static checks and refusals that make no connect.
- `mutants_cov2d_atrisk_listing.py`: one exact substitution per mutant, in a temp copy of the script or the launcher.
  - `mutants-atrisk.txt`: 44 mutants, 44 killed, none declared surviving.
  - `mutants-atrisk-run1.txt`: a draft before revision 1, which still listed the two lateral roots. Its one survivor,
    "protected count not checked", led to the test of a 35-path list carrying its own sha.
- `report-agy.txt`: agy's read of revision 1 (gemini-4-hydrogen-high, ACCEPT WITH MINOR, no BLOCKER or MAJOR).
  `response-agy.txt` says what revision 2 changed (`diff-rev1-rev2.txt`) and why the rest stays.
- `diff-test-from-protected-listing.txt` and `diff-mutants-from-protected-listing.txt`: the tests and the driver
  against the parent's.

## After the run

The listing gives the file list for B: every regular file under the two fd-ct-5b roots, and any file in
`active_universe_5d/standard/merged` that is not one of the ten in `files_active.txt`. B will be the set-1 copy
pattern (`../cfs-set1/`), with a verify-only second pass from another login node, capped at 40 GB. It is a separate
package, with its own GO.

CLOSED 2026-12-19 (DIR D01 sweep e1cc7882): laptop-only; refuses on the fleet at pmset; it reads the NERSC cert, so never port it as is. Revival = a new fleet rev with a check-only against the real window.lock first.
