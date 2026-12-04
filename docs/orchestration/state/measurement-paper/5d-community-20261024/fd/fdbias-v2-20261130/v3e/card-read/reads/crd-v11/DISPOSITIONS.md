# Read crd-v11 (codex-school2, gpt-6.2-sol): dispositions, round 2

**By** limitation-resolver, 2026-12-04. The read (`codex-report.txt`, committed unread at `b52a2be3`) ended:
`ITEMS: ITEM 1: CLEAN | ITEM 2: 4 | ITEM 3: CLEAN | ITEM 4: 8, 9 | ITEM 5: CLEAN` / `VERDICT: NOT READY`.
The director ruled on every point the same day. Round 2 of at most 4: one codex-school2 delta read on these fixes
follows the round-2 receipts, then the director's read, then cov2d's fence.

| # | tag | point | disposition (the director's ruling) |
|---|---|---|---|
| 1, 2 | OK | layout; TREE walked like every component | none |
| 3 | OK | the root's derivation is sound; duplicate rows per flavour not rejected | `tree-root-proven` now requires exactly one TuneId row per flavour |
| 4 | BLOCKER | `tree-root-proven`'s regex accepts `TREE = (...) + (...)` and misses `TREE += ...` | ACCEPTED. `tree_is()` parses crd-remote.py by AST: exactly one binding of TREE of any kind (assign, augmented or annotated assign, tuple or list target, walrus, for/with/comprehension/except/match targets, import-as, def/class, global/nonlocal, del), and it is a module-level `TREE = <literal>` equal to (root,). The substrings `globals()` and `setattr(` are refused (neither occurs in crd-remote.py at v1.1). Mutants `tree-concat`, `tree-augassign`, `tree-global-rebind`. Other dynamic writes: L12. |
| 5 | OK | the delta's cases and mutants | none |
| 6 | MINOR | no TREE not-a-directory or EACCES case; no count-walk TREE link | ACCEPTED. Cases `not-dir-tree` and `eacces-tree`. A TREE link reached only by the count walk is unreachable: L13. |
| 7 | OK | the runner's verdict precedence | none |
| 8 | BLOCKER | the stderr pattern misses qualified names and negative errnos | ACCEPTED, in all seven runners, each with its own test. Pattern `^[\w.]+: \[Errno (-?\d+)\]`, INVALID only for an infrastructure errno (by symbolic name: EIO, ENOMEM, ENFILE, EMFILE, EFBIG, ENOSPC, EROFS, ENOBUFS, EDQUOT, EAGAIN) or a negative one, as the director ruled after the v2.3 pre-check showed a mutant's own ENOENT made INVALID; limit L14; also "No space left on device" or "Disk quota exceeded" anywhere in either stream is INVALID and stops the campaign. |
| 9 | BLOCKER | a connector's ENOSPC is hidden behind its closed stderr, so a mutant can still be credited | ACCEPTED, connector bytes untouched. A statvfs monitor samples /tmp and the worktree's filesystem every 0.5 s during each mutant's run and around the baseline; a least free space below 2 GiB makes the run INVALID and stops the campaign. The campaign refuses to start below 30 GiB free. The sub-0.5 s gap: L11. The same monitor and gate go in the other six runners. |
| 10 | MINOR | the runner tests stub the parser; no preparation failure; the runner's own timeout | ACCEPTED. `parse()` is split out and tested on harness-format text; tests for a preparation OSError, the runner's timeout (now INVALID), the monitor floor, the start-gate values, a qualified name, a negative errno and both substrings. 17 tests. |
| 11 | MINOR | README: "Cases (112)"; count() also walks TREE; the G18_02b subdirectory is not in every fixture | ACCEPTED, reworded. |
| 12 | MINOR | README: "reproduced line for line" overstates `no-tree` | ACCEPTED, reworded (sequence and verdict; the header carries the local Python version). |
| 13 | OK | receipts agree with the README | none |

**The director's canary condition**, met in the same change: `restore_modes()` restores every mode under the
harness's temporary tree before the rmtree; case `cleanup-moved-lock` (mutant `restore-modes-gone`); the harness prints
`CLEANUP: removed` or `CLEANUP: LEFTOVER`; the runner counts leftovers and fails on any; the receipts script records
`ls -d /tmp/crd-harness.* | wc -l` before and after. The director's further blocker on this (the
`restore-modes-gone` mutant necessarily leaves its directory) is met by option (i): that one named mutant's leftover
is removed by the runner (only a `/tmp/crd-harness.*` path, else INVALID) and not counted; tests check that, a bad
path, and that any other mutant's leftover still counts. Runner tests: 20.
