# cov2d window guard on omni-fleet: install receipt (2026-12-15)

Lane: cov2d. Plan: `~/director-tools/hub/nersc-lane-move-plan-20261214.md`. Install GO: DIR-GO-COV2D-RESTORE-INSTALL-20261215
(after the director's delta check of chain R7). No codex read after R6 (DIR-RULING-E08-R6-20261215: review cap; each
blocker closed by a STOP test plus a revert mutant the test kills).

## What was installed

- Source: the local restore repo `/home/agent/cov2d-ops/fleet-guard/restore` (git, 1.7 MB, on omni-fleet only) at
  R7 `3af16c2de070558a7534f4c112f3e89b69165816`; receipts commit `fd9989607647c38740dca36036fcb4daab51bf42`.
  Its history is `restore-repo-log.txt`; its tree at fd99896 (git blob ids, receipts/ left out) is `restore-tree-fd99896.txt`.
- Command (README form), 2026-12-15T06:34:33Z, rc 0 (`install-out.txt`, verbatim):
  `bash install-restore.sh /home/agent/cov2d-ops/fleet-guard/restore 3af16c2de070558a7534f4c112f3e89b69165816 /home/agent/cov2d-ops/census-20261214T003603Z/census.txt 88a114702567a2e3ff03e4898c3c22fc3319e2ebcb75aff89facd25e67cef4ab cd83058ae804bc7f159c646047bcf3852ff79126:docs/orchestration/state/cov2d-fleet-20261214/census-20261214T003603Z/census.txt`
- Changed installed files: only `cov2d-window-guard.sh` 97ef337f… -> ae5789badc2585f643d58809ff4c2282ca01ac9f2d5501897bdcb1e836851c3c
  (rev 13, GNU port + E08 fixes) and `cov2d_overlap_set.py` df5a32ba… -> cdb6859899c8617195b191f26eab19d55823f94093b50f099d3fafddf3cb3acb.
  The other 9 installed files were byte-identical before and after.
- State: the laptop ledger (1a22401c…, 840 rows, last 2026-12-13T20:39:10Z) and registry (501f658a…, 66 rows, all
  REGISTERed and TERMINAL) archived 0400 in `~/cov2d-ops/laptop-final-cov2d/`; the new ledger is one GENESIS row
  (e106856f34a621e481e752d50a3b032cdbe53759568c8d395d61176dc264ae42) naming the census sha and receipt above; no registry
  (the guard accepts an absent one: guard l.143-144). overlap_set: 0 items.
- Revert (kept, not run): `~/cov2d-ops/install-revert-20261215T063433Z.sh` e7fc19e687eefda10b7abea2d77313bb869e1b1bbff8b0a9f24ed215bc050758.
- Post-install read-only check (`post-check.txt`): no window.lock, no window.mutex, overlap 0 items, restore tree clean.
- Lock path for #2170: the installed guard writes `/home/agent/.cov2d/window.lock` (first live block, `window1-refused-console.txt` line 1).

## Evidence before the install (chain R7, 06:24:41-06:33:32Z; `chain-r7-lines.txt`)

- Restore HEAD = R7, clean; `sha256sum -c shas-at-campaign.txt` OK; no production/harness byte changed since R6 beb8add2.
- Reader limit-check plant test 10/0.
- Installer test 144/0 in the tree and in the runner's baseline; skip census tree = mirror 144, 0 skip, 0 power.
- Installer mutants: total 40 run, killed 40, every KILLED with at least one FAIL line.
- FLAKE rule (director): no kill is UNRESOLVED (the baselines have 0 FAIL); the R4 screen found 0 unresolved.

## Edits from the real laptop bytes (restore repo, in order)

R0 the real installed bytes (bc43be2); R1/R1b GNU port of the guard (date -d, stat -c, write_lock `return $?`) and harness
adaptation; R2/R2b/R2c overlap_set GENESIS row, the fleet campaign launcher, the lock-absent test; R0b status/cov2d_scancel_one.sh;
R3/R3b survivors of the 06:07Z campaign as harness cases; R4 E08 fixes S6/S7/S8/N10; R5 installer rev 2 (E08 B1-B3, S4);
R6 installer test S4c/S4c2; R7 installer rev 3 (E08 read-2 findings 1-8, 12), reader limit check. Full list: `restore-repo-log.txt`.

- S6 was a PRE-EXISTING defect in the laptop rev 13 guard that the E08 read caught: the family-pair exclusion pipeline
  dropped its formatter statuses, so the d0bbba91 guard HELD a window with a rule or family dropped (pair harness X2, X3,
  X6). Fixed in R4 (pipefail and line-count checks; test X10 for the family stream; the rule stream DECLARED, corrected
  text per E08 read 2 finding 9). See `dispositions.txt`.
- Overlaps during the R4 campaign (ops): a tier3 LightGBM test and power-predicate tests ran during the driver's unmutated
  baselines, before any mutant (`dispositions.txt`).
- guard-main skip: the R4 campaign (a937de41) skipped the guard-main driver (MUT_SKIP_GUARD_MAIN=1, director-accepted) because
  guard-main.sh ff39c2675f7c0cb8b27b01839c46493cf056dcbba564a0a404085d4678c7ee4b and test_cov2d_condb_guard.sh
  67b0c0c38446d24a44aa116f35e46ebf6094c482600758c1e45796886186036d are byte-unchanged since 24016d54; that campaign's one
  survivor ("r12: the id prefix unanchored") is a documented rev-12 EQUIVALENT. Finding 11 (the launcher does not verify
  the unchanged condition) is KNOWN_ISSUES row 131.

## First live windows

- Window 1 (ens-build LL5D rerun debug smoke, FAMILIES ensll5ddbg_rerun, reserve `cpu=0 gpu=0.5 pscratch=20 cfs=0`)
  06:37:16-23Z: guard CLEAR, then REFUSED at the sum, `short: cpu 4.60 < floor 20`; the block was removed, the ledger has
  OPEN + DROPPED, no lock or mutex left (`window1-refused-console.txt`). The guard behaved correctly; no retry.
- A status-only CPU trace window (zero reserve) 06:44:58-06:45:29Z: HELD and RELEASED (the first full cycle). iris: the
  m3246 CPU PROJECT line is 19995.4 of 20000.0 charged (remainder 4.6); josephrb's user line 2652.6 of 10000.0. josephrb ran
  no m3246 job after 2026-12-13T19:39Z; the ~18.8 node-h drawn since then were other project members' jobs (aggregate
  18.35 node-h, elapsed x nodes). Per-job detail stays on the host, not in the repo.

## R8: per-resource floors (DIR-RULING-GUARD-FLOOR-PER-RESOURCE-20261215), installed 2026-12-15T11:24:06Z

- Rule: a resource's floor is checked only when the window reserves > 0 of it. The floor values are unchanged (cpu 20
  node-h is Joseph's reserve); a window that reserves a resource still needs balance - (held + registered + this) >= its
  floor. The console prints `<res>: floor checked` / `<res>: floor skipped (reserve 0)` per resource.
- Restore repo R8 `b6d3c1f034f766ae0caa64399511fd13bb6bcff9` (receipts commit `11a884013bd199f959ea3c78d858e5f01b3d2c79`).
  Chain R8 07:34:56-08:16:46Z (`chain-r8-lines.txt`): guard baselines pass; census of the 4 suites tree = mirror = 1445,
  0 skip, 0 power, identical check lines; 19/19 targeted guard mutants and 22/22 reinstall mutants (1 declared) KILLED
  with a FAIL; tree clean. The director checked the receipts (DIR-GO-COV2D-R8-INSTALL-20261215).
- Guard-only re-install (`reinstall-guard.sh`, rc 0; `r8-reinstall-out.txt`): `cov2d-window-guard.sh`
  ae5789ba… -> 37d82c5d776f18e7880f802bc8f2af891d0d489a14649c7053e17306e822513d; the old guard archived 0400; revert
  `~/cov2d-ops/reinstall-revert-20261215T112406Z.sh` (kept). `r8-post-check.txt`: all 9 installed files equal their
  blobs at b6d3c1f0, no lock, no mutex, ledger untouched.
- Window 1 re-opened 11:25:31Z under R8 and HELD (`window1-held-console.txt`): cpu floor skipped (balance 3.3), gpu and
  pscratch floors checked, GUARD CLEAR.

## KNOWN_ISSUES rows filed with this receipt

- 130: release --register's hard-coded checkout path (E08 read 1 S5), owner cov2d, due 2026-12-20.
- 131: the campaign launcher trusts MUT_SKIP_GUARD_MAIN=1 (E08 read 2 finding 11), owner cov2d, due 2026-12-20.
