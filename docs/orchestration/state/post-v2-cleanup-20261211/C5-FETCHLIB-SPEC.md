# C5 fetch_lib: spec (post-v2 cleanup, input 3)

This is the director's pull-forward of 2026-12-11 for tier3-design. It is design only: no code, no PR to main.

**Sources:**
- LAUNCHER-INVENTORY.md §3 C5 and C6-TESTKIT-DESIGN.md (`lane/launcher-inventory-20261211`);
- the pilot part's DESIGN.md, from "Smoke 1" to "Read 7" (#2034, `lane/ll5d-pilotpart-fix-20261211` @6d8f6198), where the director
  ruled: "this inherited pilot-c fetch logic is what tier3's C5 `fetch_lib` replaces, and reads 4-6's findings go on that list";
- LR's final-members fetch fix 6c7cbd98;
- `ll5d_fetch.sh` (ll5d-launch's own lineage);
- the C6 M4 mutant run (#2029).

Cites are at origin/main `44a6adc4` unless marked (`PP` = the pilot part's DESIGN.md at 6d8f6198).

## 0. Finding for now (outside this design)

**F4. final-members' fetch, a live v2 package, carries three pilot-c fail-opens that reads 5-7 fixed for the pilot
part.** LR's 6c7cbd98 fixed (c) only. None of the three is in the director's RULED residual class ("a link or file
ALREADY PRESENT in the PW reaches `.sealed`", PP §Read 6). They are fail-opens: read 7 defined a fail-open as a
BLOCKER (PP §Read 7).

| `fetch_f.sh` (at 6c7cbd98) | The defect | Fixed for the pilot part by |
|---|---|---|
| `:42` `for f in "$d"ensemble-union/RUN-*.json ... "$d"product/ensemble-union/STOP-*.json; do [ -f "$f" ] && show "$f"; done` | A regular file at `ensemble-union`, `product` or `product/ensemble-union` makes the globs miss silently, and the fetch exits 0 | read 7 finding 1 (BLOCKER), `fetchunionparent` |
| `:55-60` `find ... -printf '%P\t%s\n'` read back with `IFS=$'\t'` | A name holding a tab is hashed as its prefix, possibly a link's target. GNU-only | read 5 finding 2 (MAJOR), `fetchmantab` |
| `:32` `show()` and `:58`: `$(sha256sum ... \| cut ...)` | The status is `cut`'s, so a failed hash prints an empty digest and RC stays 0 | read 6 finding 3 (MAJOR) |

**The director's ruling (2026-12-11):** F4 does NOT block final-members' production fetch. There is no re-pin or
re-fence mid-run. Instead, LR adds a compensating check on the committed fetch OUT, each clause with a planted
negative:
- every roster attempt has its RUN/STOP section;
- every digest is 64-hex;
- no name holds a tab or a control character.

The `fetch_f.sh` port (these three deltas from the pilot part's `FETCH_BODY`, not the whole body) comes before
`fetch_f`'s next use, or in C5. The ruled residuals stay residual.

**Shared by `ll5d_fetch.sh` (the director: into this spec).** F4's rows 2 and 3 are also in ll5d-launch's own
fetch: the tab-split manifest (`ll5d_fetch.sh:75-84`, `find -printf '%P\t%s\n'` read back with `IFS=$'\t'`) and
the cut-status digest (`:79`, `d=$(sha256sum "$PW/$rel" | cut -d' ' -f1) || fail`, whose status is `cut`'s). Row 1
does not apply: `ll5d_fetch.sh` reads records by fixed globs under plain()'s gate, with no union-record parents. R7
and R8 below replace both shared items. Until then, the same compensating check on its fetch OUT (64-hex digests;
no tab or control-character names) is the stopgap; whether to add it is the director's call.

## 1. What C5 replaces

| Lineage | Fetches | State |
|---|---|---|
| pilot-c (`fetch_c.sh`) → generated copies | `fetch_part.sh` (pilot part), `fetch_f.sh` (final-members), `pilot_fetch.sh`, `repilot_fetch.sh` | The pilot part carries reads 3-7. final-members carries only (c) (F4). The others are spent |
| ll5d-launch's own (`ll5d_fetch.sh`, `fetch_arrays_a.sh`) | 2 | Has plain() (per-component `-L`, nlink 1, `:33-41`) and a tail-all for a record-less root (`:62-68`). Has the tab-split manifest (`:75-84`) and cut-status hashing (`:79`), the same as F4's last two rows |
| single-job (`copy_fetch.sh`, `latredump_fetch.sh`, ...) | several | Named-file lists. Not inventoried for reads 4-7 |

## 2. Requirements (each one is a test in §4)

The numbers are this spec's. "Source" names where the requirement was found.

**Order of operations**

| # | Requirement | Source |
|---|---|---|
| R1 | Usage and PW first. `fetch <kind>`: the PW comes from a fixed kind→path map (no free path). A linked PW, or a PW that is not a directory, is a STOP (exit 2) before anything under it is touched. | PP read 5.1 |
| R2 | sacct, from job ids read only by `one()` (R6). An absent id file means "partial submit". A malformed, linked, multi-name or NUL-holding id is a FETCH-ERROR, not read. The NUL case is KEPT residual at PP read 7.3 and is closed here for free by `one()` plus a strict regex. | PP read 5.1, 6.1, 7.3 |
| R3 | THE GATE, before any log or record reader. It runs `find -P` with no following and prints `%q`-escaped paths only, listing in the pass trees (`logs`, each pass, and each pass's `logs`, `logs-table`, `rerun`): every symlink; every file with more than one name (`-links +1`); every control-character name; and every non-directory where a directory must be. Any hit is a FETCH-ERROR, and then no log or record is read. sacct and the manifest still run. `-L` is tested before `-d`. | PP read 4.1-4.2, 6.1-6.2, 6.5 |

**Readers (only after the gate passes)**

| # | Requirement | Source |
|---|---|---|
| R4 | Records. The spec lists record globs per pass and per attempt. For each glob, its parent must be a directory when present (else FETCH-ERROR), and each match is read by `show` through `one()`. | PP read 7.1; F4 row 1 |
| R5 | Tails. Every `logs/*.err` of every pass is tailed exactly once: the attempt loop's own, then every other one, "not tailed above". With the spec's policy `tail = all \| not-pass`, a production pass tails only members whose record row is not PASS, PLUS every record-less root's logs (`ll5d_fetch.sh:60-68`) and every orphan err (LR 6c7cbd98). Each `tail` status is checked (`tl`). | smoke 1 (c); LR 6c7cbd98; ens-build ec4d28f0; `ll5d_fetch.sh:60-68`; PP read 6.3 |
| R6 | `one(path)`: read only a regular file that is not a link and has ONE name (`find -P path -type f -links 1` must succeed and print the path). Every component below PW is not a link. A present file of the wrong type (a `run.json` that is a directory) is a FETCH-ERROR. | PP read 6.1, 6.3; `ll5d_fetch.sh:33-41`; C6 M4 run 1 survivor (#2029) |
| R7 | `show`: hash and size from stdin (`sha256sum <`, `wc -c <`) with each status checked. No `stat -c`, so it is portable and has no GNU escaped-digest prefix. | PP read 6.3, 6.5 |

**Manifest**

| # | Requirement | Source |
|---|---|---|
| R8 | `find -P "$PW" -path "$PW/deploy" -prune -o -type f -print0 \| sort -z`, inside an explicit subshell. Each path is hashed from stdin (sha256 under the spec's size cap, else `size-only`). A file with another name is listed `not-hashed` and is NOT an error (tar under `refs/` makes legitimate hard links). A control-character name is refused, unhashed and `%q`-shown. The status is every `PIPESTATUS` entry plus the substitution's own; a failure prints "the manifest is incomplete" and sets RC 3. No `-printf`. | PP read 5.2, 6.1, 6.4, 7.2; F4 rows 2-3 |

**Closing**

| # | Requirement | Source |
|---|---|---|
| R9 | The last line is `end=<UTC> rc=<RC>`. RC is 0, or 3 if any FETCH-ERROR occurred. A STOP exits 2. The `.sealed` sibling, the deploy, and npz content are never read. npz files appear as digest and size lines only. | all fetches; PP §Smoke 1 |
| R10 | Read-only: the fetch writes nothing anywhere. | C6 M4 |

**KEPT residuals, carried as written and not fixed** (PP read 6.7, read 7.3-7.7, the director's ruling):
- the race class (check-then-open under a concurrent writer);
- the RULED class (a pre-existing link or planted copy reaching `.sealed` under the single-user condition);
- output-write failures (the ssh status is propagated by the connect);
- a tail with no final newline (display only);
- `hostname`/`date` (decoration).

## 3. Interface

`launchlib/v1/fetch_lib.sh`, sourced by a generated per-package fetch whose only per-package text is a SPEC block.
The SPEC block is data (bash arrays), and the library refuses unknown keys (no hidden defaults):

```
KINDS=( "submit=/pscratch/.../ensemble-final-<UTC>" ... )   # R1; exact paths
PASSES=( main repeat )                                       # or task-* roots / debug (ll5d shape)
JOBIDS=( main.jobid repeat.jobid )                          # R2
TOP_RECORDS=( logs/*.out logs/*.log main/pilot-run.json ... )
ATTEMPT_RECORDS=( run.json STOP.json ensemble_data.done SHA256SUMS
                  ensemble-union/RUN-*.json ensemble-union/STOP-*.json product/ensemble-union/STOP-*.json )
TAIL_POLICY=all | not-pass:<record glob>                     # R5
SKIP_DIRS=( logs logs-table table rerun )                    # names in a pass that are not attempts
HASH_CAP=67108864                                            # R8 (ll5d's 64 MiB)
SEALED=<PW>.sealed                                           # named so that tests can assert it is never read
```

Exit codes and line formats (`== FILE`, `== TAIL`, `== SKIPPED`, `FETCH-ERROR`, `== MANIFEST`, `end= rc=`) are the
library's. A package's receipt checker (`check_smoke_receipt_f`, pilot part) parses one format. A migrated package's
checker is re-pointed once, and that is a re-pin, so it happens only post-v2.

## 4. Tests: the library suite, and one conformance test per package

The library suite merges the pilot part's `FetchTails` (PP read 6.6: a clean tree exercising every reader; 14
placements of link, second name, control character or non-directory at every depth; a linked PW; four bad job ids;
the manifest's second name and odd names; stubbed failures of the scan, each tail, a hash and a silent `sort`;
wrong-type files; a record parent that is not a directory), LR's FetchTails cases (never-started at main and repeat,
an err beside a skipped dir), and C6 M4's plants (a record-less task root, a STOP member with no directory, PASS not
tailed in production, a symlinked err, a hard-linked err, read-only). The existing tests run in bash 3.2 on the
laptop. The `lastpipe` case needs bash ≥ 4.2 (PP read 7.2); it is skipped on the laptop and must run on the VM or
NERSC, which is a K4 item.

- **Mutants:** the pilot part's 17 `FETCH_BODY` mutants, plus `fetchunionparent`, LR's two and C6 M4's 11, re-targeted
  at `fetch_lib.sh`.
- **Per-package conformance:** the package's fetch equals what the generator makes from its SPEC (as
  `make_pilot_part.FETCH_BODY`'s refusal does). The library suite then covers it with no per-package fetch tests
  beyond one smoke fixture of that package's PW shape.
- **Portability (R7, R8):** no GNU-only flag in the library. `find -P`, `-links`, `-print0`, `sort -z` and
  `sha256sum` exist on both macOS 27 and NERSC. C6's `stat`/`find -printf` tool shims are then unnecessary for a
  fetch built on the library.

## 5. Migration and order

Constraints from the inventory hold: `launchlib/v1/` is versioned by directory, there are no hidden defaults, and
no live package migrates before the v2 fetches.

1. **Now, outside C5 (ruled):**
   - LR's compensating OUT check for final-members (§0);
   - the `fetch_f.sh` three-delta port before its next use;
   - for ll5d-launch, the same OUT check as a stopgap, if the director wants it.
2. **Post-v2, first:** build `fetch_lib.sh` plus the suite. Prove it by generating the pilot part's fetch from a SPEC and
   diffing it against its committed `FETCH_BODY` deltas. Every requirement in §2 has its test, and the mutants run.
3. **Then:** each new package's fetch is generated from SPEC. The spent packages (`pilot_fetch`, `repilot_fetch`,
   `fetch_c`) are not migrated: they are FROZEN history.
4. **Live packages after their last fetch:** final-members, ll5d-launch and arrays-a can be regenerated only with a
   re-pin and a new GO, so they keep their current fetch until spent. The exception is the ruled `fetch_f.sh` port above.

**Estimate:** about 6-9 lane-h for the library and the merged suite, plus one high read. The mutants run on a laptop slot.
