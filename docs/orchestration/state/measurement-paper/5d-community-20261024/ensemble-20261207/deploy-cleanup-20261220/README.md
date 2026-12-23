# deploy-cleanup-20261220: free pscratch inodes in three kept PWs (DIR-RULING-PSCRATCH-INODES-1220 (2))

## Rev 10 (two debug deploys and four verify deploys; the director's order of 2026-12-23) — LIST first, COUNTS PENDING

**It does not run yet.** The director's conditions, all of them: batch 4's copy and the 30 run-period files are home, checked and unpacked; this PR is read; it has its line in
Joseph's plan of the day (not 23 December). Then, on that day: the read-only LIST on its own GO, COUNTS from it in a small PR, the mutants on that head, the DELETE on its own GO.

| PW (or verify dir) | job | M | producer | inodes at the login | the LIST must give |
|---|---|---|---|---|---|
| `ensemble-debug-arraysa-setA139b2-20261222T192624Z` (batch 4's debug) | 63704021 | `0cd78f52` | `1a087925` | 20,302 | 20,301 |
| `ensemble-debug-arraysa-periods139r-20261222T210400Z` | 63709713 | `0cd78f52` | `a4fde1d9` | 26,293 | 26,292 |
| `ensemble-arraysa-periods139r-20261222T215543Z/verify-20261222T225441Z` | 63717154 | `40c15166` | none | 11,099 | 11,098 |
| `ensemble-arraysa-setA139b2-20261222T150600Z/verify-20261222T213659Z` | 63711736 | `7cf32968` | none | 10,683 | 10,682 |
| `ensemble-arraysa-setA139b3-20261222T165400Z/verify-20261222T220632Z` | 63713668 | `7cf32968` | none | 10,683 | 10,682 |
| `ensemble-arraysa-setA139b4-20261222T200502Z/verify-20261222T233958Z` | 63719515 | `7cf32968` | none | 10,683 | 10,682 |
| together | | | | 89,743 | **89,737** |

- **Why one fewer per row:** a login counts its `deploy` folder too. The LIST counts what is inside it, and the DELETE leaves the folder. Revs 8 and 9 showed the same.
- **Any other count is a stop** (the director). The tests check each row against this table once COUNTS is pinned.
- **LEFT OUT ON PURPOSE, do not add it back:** eav139's seventh copy, `ensemble-arraysa-periods139-20261219T061733Z/verify-20261222T211034Z` (10,683 at its login). It is confirmed, but its
  run folder is one of the six KEEP PWs (U139-WEIGHTS-KEEP-1221), which hold per-event weights. `keep_guard` refuses any row inside a KEEP PW and stops the whole run before the first
  removal. The director chose on 2026-12-23 to leave the guard as it is, so the copy stays for as long as its run folder is on the KEEP list. A test shows the refusal.
- **Only `deploy` goes.** In the verify dirs, `out/`, `job/` and the logs stay. In the four run folders around them everything else stays, their production `deploy` included.
- **Readers.** `references-rev10.tsv` lists every file on main at 2ad884dc that names one of the six: 34 records of these same runs, all OK. No script or test reads a deploy of the
  six. Every file the records name under a deploy is in git at the row's commits, except two `setup.sh` paths that occur only in "No such file or directory" lines. A class verify
  does not need its debug's deploy: batches 2 and 3 passed theirs after rev 7 had removed the deploy of the debug they were launched from.
- **Limit of that search:** the search tool leaves out four folders that hold version 2 values and are closed to this lane. This lane has not searched them, so a lane that may read them must do it before the LIST.
- **Written confirms:** `ibuchi-confirm-b4-p39r-debugs-20261223.txt` (rows 1 and 2) and eav139's `eav139-confirm-p39r-verify-deploy-20261222.txt`, `eav139-confirm-b2-b3-verify-deploys-20261222.txt` and
  `eav139-confirm-b4-verify-deploy-20261223.txt`, unchanged.
- **No logic change.** Only the rows and COUNTS differ from rev 9's scripts. **Tests:** 59, five of them new.

## Rev 9 (three finished deploys and a write-permission check; the director's order CLEANUP9-REV-1222, 2026-12-22)

First the read-only LIST on its own GO, then COUNTS from it, then the DELETE on its own GO. Its earlier one-row version (#2661) was merged but never ran.

| PW | jobs | M | producer | inodes |
|---|---|---|---|---|
| `ensemble-arraysa-setA139b3-20261222T164136Z` | 63695598, 63695600, 63695602 | `9a61ac61` | `1a087925` | 19,996 at its login |
| `ensemble-debug-arraysa-seeds-20261212T021001Z` | 63049284 | `f0fdc911` | `4231b14d` | 81,093 on 12 December |
| `ensemble-ll5d-pilot-part-resmoke-20261211` | none | `077bb060` | none expected | 53,838 on 12 December |

- **Only `deploy` goes, in each.** Everything beside it stays.
- **Why they are finished.** Row 1: its login cancelled all three jobs before they started, when its read-back stopped (`../arrays-a-20261210/README.md`, "The
  read-back and Slurm's split"; cov2d's status read committed at 30debfa8). Row 2: the job completed, and its fetch and PASS verdict are in
  `../arrays-a-seeds-run-20261212/`; the seeds production used a later debug. Row 3: its login refused before any job
  (`../ll5d-pilot-part-run-20261211/smoke-20261211T111700Z/s.out`). The outputs of rows 2 and 3 were on lane branches only and come to main with this change.
- **New: LOCKED.** Rev 8's DELETE removed its first row and then stopped at a copy that another run had write-locked. So the DELETE's precheck now counts, for `deploy` and for
  each child, the directories that are not ours or not `u=rwx`; anything but 0, or a count that cannot be made, stops it with nothing removed. The LIST prints the same
  counts. The rest of the logic is rev 5's.
- **Two near names are other PWs and no rows:** batch 3's live run `ensemble-arraysa-setA139b3-20261222T165400Z`, which every test fixture holds beside the rows, and
  `ensemble-debug-arraysa-seeds-20261219T130718Z`, which is on ops' keep-list.
- **Left out by the director's order:** batch 1's two verify copies. The write-locked one keeps its permissions.
- **`references-rev9.tsv`:** every file on main outside this package that names one of the three PWs, what it says, and OK or STOP. All 17 are OK (two came with batch 3's receipts, #2675).
- **The LIST ran on 2026-12-22** (GO-CLEANUP9R-LIST-1222, `receipts/list-20261222T201128Z/`, s.out.txt 575c9607): exactly the five children, each wrapper at its M, DIRTY 0 and
  LOCKED 0 on every line. **COUNTS is pinned from it:** 154,924 files and folders (19,995 + 81,092 + 53,837); the three `deploy` folders themselves stay.
- **Written confirms:** `ibuchi-confirm-setA139b3-stopped-20261222.txt`, `ibuchi-confirm-seeds-debug-20261222.txt` and `ensbuild-confirm-resmoke-20261222.txt`.
  **KEEP is unchanged.** **Tests:** 55. **Mutants:** `mutants_rev5.py` now has 32; they run on this head before the DELETE.

## Rev 8 (periodsfix's production deploy and two verify deploys of setA139 batch 1; the director's order of 2026-12-22)

The LIST has run once (GO-CLEANUP8-LIST-1222, at 7fbe490f): `receipts/list-20261222T160250Z`, committed unread at f50b14bb, cov2d CLEAN, s.out sha256
9bfc65fa... Four children, every HEAD as pinned, every DIRTY 0. The DELETE runs from this revision's own merge commit, 92b15320, on its own GO.

- **Data only; no logic change.** Three rows:

| PW | jobs | M | producer | inodes at the login |
|---|---|---|---|---|
| `ensemble-arraysa-periodsfix-20261222T132828Z` | 63686791, 63686792, 63686793 | `594de24e` | `a4fde1d9` | 25,918 |
| `ensemble-arraysa-setA139-20261222T091021Z/verify-20261222T113648Z` | 63681831 | `39656d73` | none | 9,652 |
| `ensemble-arraysa-setA139-20261222T091021Z/verify-20261222T145133Z` | 63690554 | `7bbaf911` | none | 10,558 |

- **COUNTS** holds that listing's four rows. The tests re-derive them from the committed file at its sha256. By that listing the DELETE frees 46,125 inodes.
- **Nothing later reads these three `deploy` folders** (checked in the code at `0ddb037b`):
  - A periods139r member opens three files of the periodsfix run: `ensemble_data.done`, `SHA256SUMS` and `run.json` under `main/task-0/5b_PC_b3001_j-/`
    (`ensemble_common.done_chain`). All three stay. periodsfix has no class manifest (`NO_VERIFIER`), so nothing re-hashes its plan.
  - The two verify deploys are eav139's, and its own confirm covers them.
- **Left out, on purpose: batch 1's own production deploy.** `class_manifest_arrays_a.py` re-hashes `plan.json` at the path the preflight recorded, which is
  inside that deploy. Without it batch 1 cannot be verified again. The production deploys of all four set A batches stay until set A's join has passed (the director).
- **Written confirms:** `eav139-confirm-a39-verify-deploys-20261222.txt` (eav139's own, unchanged) and `ibuchi-confirm-periodsfix-20261222.txt`.
- **KEEP is unchanged**, and no row is inside a KEEP PW of this script.
- **ops' keep-list** (`keep-list.txt`, which cov2d's fence reads) holds both run folders whole, and it stays that way (the director, 2026-12-22): a list of the parts
  to keep would leave any forgotten part open to deletion. cov2d's fence has an exception for exactly this revision's four targets. Batch 1's own `deploy` still refuses.
- **Tests:** 48. New: a producer inside a verify deploy refuses, and batch 1's own deploy and a verify's `out/` stay.

## Rev 7 (three finished debug deploys: setA139 batch 1, setA139b2, periodsfix; the director's order of 2026-12-22)

The LIST has run once (GO-CLEANUP7-LIST-1222, at ca88e6b9): `receipts/list-20261222T151416Z`, committed unread at 3b239523, cov2d CLEAN, s.out
sha256 fe496261... Three PWs, two children each, every HEAD as pinned, every DIRTY 0. The DELETE comes next, on its own GO. Batch 3 waits for it.

- **Data only; no logic change.** `ROWS` and the list hold three debug PWs, each the wrapper clone at its own M and ONE producer worktree:

| PW | job | M | producer | inodes at the login |
|---|---|---|---|---|
| `ensemble-debug-arraysa-setA139-20261222T082716Z` | 63669639 | `8f1d2a6b` | `1a087925` | 18,889 |
| `ensemble-debug-arraysa-setA139b2-20261222T140450Z` | 63687913 | `9a61ac61` | `1a087925` | 19,996 |
| `ensemble-debug-arraysa-periodsfix-20261222T125735Z` | 63685301 | `594de24e` | `a4fde1d9` | 25,918 |

- **COUNTS** holds that listing's six rows. The tests re-derive them from the committed file at its sha256.
- **Frees** 64,800 inodes: setA139 18,888, setA139b2 19,995, periodsfix 25,917. Each PW's `deploy` directory itself, and everything else under the PW, stays.
- **Nothing later reads these three `deploy` folders** (checked in the code at `9a61ac61`):
  - A submit reads three things of the debug PW it names: `debug/debug-run.json`, `debug.jobid` and `job/sbatch_arrays_a.sh`
    (`run_arrays_a.debug_receipt_bytes`, `debug_job_gate`). None is under `deploy`, and all three stay. So batches 2, 3 and 4, which all
    name setA139b2's debug, can still be submitted after the DELETE.
  - Every job runs from its own PW's deploy; the driver refuses another PW's (`--wrapper ... is not this PW's own`).
  - `fetch_arrays_a.sh` never reads or lists `deploy`.
  - periods139r's validation is periodsfix's PRODUCTION PW, not its debug.
- **Written confirm:** `ibuchi-confirm-debugs-20261222.txt`. setA139b2's debug fetch is read (PASS).
- **Left out, on purpose:** the finished class verifies' deploys. laterals139's, seeds139's and universes139's are inside KEEP production PWs, and `keep_guard`
  refuses every path there. They need a reviewed exception first. The production deploys wait for the class verifies.
- **KEEP is unchanged.**

## Rev 6 (setA's debug and production deploys; the director's order of 2026-12-22)

The LIST ran on 12-22 at 07:10Z (rc 0). The DELETE waits for its own GO. The census DELETE (rev 5) ran on 12-22 at 03:25Z, REMAINING 0 twice, so its rows leave.

- **Data only; no logic change.** `ROWS` and the list hold two PWs, each the wrapper clone at `b01d197d9b6fb9be3eaedec4fcf3843acd704602`
  and ONE producer worktree at `1a08792570e688c0ff428a5d0c57848559b49531` (18,431 inodes measured by each login):
  - `ensemble-debug-arraysa-setA-20261222T033732Z` (debug job 63653969)
  - `ensemble-arraysa-setA-20261222T043847Z` (jobs 63657046, 63657047, 63657048)
- **When:** the director accepted setA on 12-22 (SETA-ACCEPT-1222). Both rows go in one DELETE, on its own GO. No launch waits on it.
- **COUNTS pinned:** the four rows of `receipts/list-20261222T071035Z` (`79ebbc97…`, GO-SETA-DEPLOY-LIST-1222), all DIRTY 0. In each PW
  the producer is 1147 files and 107 dirs, the wrapper 15356 and 1820. Only this head may DELETE.
- **Written confirm:** `ibuchi-confirm-setA-20261222.txt` (ibu-chi, the lane that launched both runs).
- **Frees** 36,860 inodes. Each PW's `deploy` directory itself, and everything else under the PW, stays.
- **Nothing later reads these deploys.** A set A DEF 139 member opens its validation's done marker, `SHA256SUMS` and
  `run.json`, all in `main/task-0/data_b1_j101/`, and takes its code and the reference from its own deploy
  (`ensemble_data.prepare_reference_free`, `ens_data_fix.validation_code`). `setA_validation` reads the committed fetch
  and git history.
- **KEEP is unchanged.** Neither PW is in it or in the fleet's local keep list (`hub/fleet-disk-keep.txt`, local paths only).
  The setA production PW's outputs are kept because the script removes only the two pinned children of `deploy`.
- **Pins:** connect `ac6c3cd5fa175c27ce54dd6d047215bb83e54f6316ebabd64d58ace84fffe398`, delete
  `daaca6656fed2381176c534a3b94d4f13b80b292a6a391fd0815b3e3544d1a78`, list `0403b1be54951cc2ca61a0dad7eb6f12b480171043f3f8d38b034b92808be6d6`
  (unchanged; the LIST ran from connect `ff9bfc9d…`). Besides COUNTS and two comment lines, nothing in `delete_deploy.sh` changes.
- **For the batches:** `keep_guard` refuses every path inside a KEEP PW, its `deploy` included. A production PW that joins
  KEEP must therefore have its deploy removed first, or the guard needs a reviewed exception for `<PW>/deploy`.

## Rev 5 (five fixes from the outside review of #2519; the director's ruling, 2026-12-22)

ROWS, COUNTS and KEEP are rev 4's, unchanged, and so is `list_deploy.sh`. The review's D2, D4, D6, D10 and D11 are
fixed; the director accepted D1, D3, D5, D7, D8 and D9 as they are (reasons in director.md).

- **D2:** the KEEP guard also STOPs if a KEEP path's real target lies inside the row's real path.
- **D4:** a path is skipped as absent only if `realpath` says "No such file or directory" and the path is not a link.
  A dangling link, a link loop, or a permission or I/O error STOPs. This holds for the KEEP paths and for the row.
- **D6:** both git calls pass `-c core.fsmonitor=false`.
- **D11:** if anything remains under `<PW>/deploy` after its removals, the script STOPs (rc 2). A later PW is then not
  touched.
- **D10:** if `s-rc.txt` cannot be written, `connect_cleanup.sh` exits with ssh's rc, or 8 if that was 0. `mk_connect.py`
  makes the edit, so the step is no longer byte-equal to arrays-a's; `connect-vs-arrays-a.diff` shows the one line.

Pins: connect `964f246ce7b3b00a7c33d2a09b5c1b118dc9e72dd081c43da2e868afa39f64f6`, delete
`a65b602a145810256bc4c118cbfdca41e6ae12c837bb1cca6b9b9461b9a05ffa`, list `e4f50c79…` (unchanged). `test_cleanup.py`: 46 tests.
`mutants_rev5.py` (10 new mutants plus rev 4's 14; a run that does not reach its full test count is INVALID, review
D13): 24 of 24 KILLED, `mutants-rev5.txt`.

## Rev 4 (the rev-3 COUNTS pin + KEEP guard; CENSUS-KEEP-ROUTE, U139-WEIGHTS-KEEP-1221; 2026-12-21)

The DELETE stage of rev 3. Nothing in rev 4 has run. The rev-3 LIST ran under GO-CENSUS-LIST-1221 (launch clone at
ccfb5ea3; check-only rc 0; ONE list 23:07:54Z-23:08:07Z rc 0): `receipts/list-20261221T230754Z` (OUT committed unread
6464f113; s.out sha256 556ab16f...; cov2d PROT CLEAN 9de02274, released 23:12:39Z; cov2d verify PASS). VERDICT PASS:
`census-list-20261221-verdict.txt` (on #2518's branch, which this rev builds on).

- **COUNTS pinned:** the four rows of that listing, all DIRTY 0: 151220Z producer 6688/313, wrapper 14297/1668 (22,966);
  215451Z producer 6688/313, wrapper 15063/1789 (23,853). The DELETE frees 46,819 inodes (it removes the children; the
  two deploy dirs stay). `PinnedRows.test_counts_are_the_committed_listing` re-derives the rows from the committed
  s.out.txt and checks its sha256.
- **KEEP guard (new logic):** `KEEP` lists the six production/central PWs that hold per-event columns (each name from a
  committed record; `test_cleanup.KEEP_WANT` cites them): refree-leg-20261211, universes139-20261221T031354Z,
  seeds-20261219T135543Z, seeds139-20261219T223544Z, laterals139-20261218T142603Z, periods139-20261219T061733Z.
  `keep_guard` STOPs if a path is not absolute and canonical, is or lies inside a KEEP path, contains one, or resolves
  (realpath -e) to one or into one, including when a KEEP literal is itself a link. It runs for every ROWS PW and its
  deploy BEFORE the COUNTS check and the precheck, and again for each removal target just before its rm. ROWS (the two
  debug PWs) is unchanged and clear of KEEP. cov2d adds a fence-side KEEP STOP in cleanup r1.6, on top of this guard.
- `test_cleanup.py` (37 tests, all OK). The new KEEP cases move PW 1's real, deletable deploy onto a KEEP-shaped path
  (worktree links repaired), so without the guard the delete would pass
  (`test_the_moved_fixture_would_delete_without_the_guard` shows it does): each KEEP PW as a row; a row inside a KEEP
  PW; a row containing them; non-canonical spellings; a symlink alias; the real target of a linked KEEP literal; and
  the per-target guard alone. All refuse with nothing removed.
- **Mutants:** `mutants-keep-rev4.txt`, 14 of 14 KILLED (8 logic mutants, plus dropping each of the six KEEP rows; each
  row drop is killed by the behavioural per-path test as well as the literal check). Runner `mutants_keep_rev4.py`.
- `connect_cleanup.sh` changes only `SF_SHA` (fill_cleanup_pins.py); `connect-vs-arrays-a.diff` follows. The DELETE GO
  names the new connect sha after merge.
- Order: merge, then cov2d re-pins cleanup r1.6 (with the KEEP STOP), then the DELETE GO, then `delete --check-only`
  and ONE `delete`, then commit the OUT, then a fresh STATUS.

## Rev 3 (CENSUS-1221, 2026-12-21): TWO finished u39 debug PWs

DRAFT. Nothing in rev 3 has run. The director ruled CENSUS-1221 (candidates 3 and 4); cov2d measured both PWs (GO-CENSUS-PWCOUNT-1221,
status.txt 4574d96d: entries 23,006 and 23,925). Rev 2 ran on 12-21 (list `receipts/list-20261221T122848Z`, delete
`receipts/delete-20261221T131026Z`, REMAINING 0). Its PW's deploy is gone, so it leaves `ROWS`.

- **Data only; no logic change.** `delete_deploy.sh` `ROWS` holds two rows, each with the wrapper's M and ONE producer
  worktree at 4231b14d (login_arrays_a.sh :43, the universes producer; the worktree at :246-251 at 84e664d7 and :251-256
  at 976bc4dc):

  | PW (`/pscratch/sd/j/josephrb/…`) | job | deploy M | producer | evidence (arrays-a-run-20261211/) |
  |---|---|---|---|---|
  | `ensemble-debug-arraysa-universes139-20261220T151220Z` | 63544151 (FAILED 3:0) | 84e664d7ce24fec6d3d911c1fbacb9d04baea828 | 4231b14d… | debug-20261220T151217Z (873bf4f2), fetch-20261220T154837Z (0076116f) |
  | `ensemble-debug-arraysa-universes139-20261220T215451Z` | 63560508 (PASS) | 976bc4dcf240f4050921d8a87eb3a6651f03862c | 4231b14d… | debug-20261220T215447Z (0e209512), fetch-20261221T023224Z (f772b499), VERDICT (e54908d2) |

  Each M and the producer come from that run's SUBMITTED receipt ("wrapper porcelain=[] head=<M>" and "producer
  4231b14d… head=4231b14d…"). Those four receipt commits are on #2450's branch, so #2450 merges before the LIST.
  `COUNTS` is `PENDING`, which refuses, until the rev-3 LIST is committed. `list_deploy.sh` names the same two PWs.
  `connect_cleanup.sh` changes only `SL_SHA`/`SF_SHA` (fill_cleanup_pins.py), and `connect-vs-arrays-a.diff` follows.
- **NOT TOUCHED:** everything else under each PW (debug/, logs/, tables/, outputs). Not in rev 3: the u39 R2 debug PW
  `…20261220T141924Z` (86,770 entries, a full clone; it comes later), and the u39 production PW.
- `test_cleanup.py` (28 tests) has a two-PW fixture in which both producers sit at one shared fake commit, and each PW
  holds debug/ and logs/ that must stay. `PinnedRows` checks that ROWS is exactly the two census rows, COUNTS is PENDING
  and list names the same two PWs. The producer tests are back (missing, at another commit, a clone rather than a
  worktree), plus one new test: PW 2's producer `.git` naming PW 1's wrapper refuses, because both rows pin the same
  commit. The delete test checks that each PW removes its producer and then its wrapper, 4 REMOVED in all. Six hand
  mutants were all KILLED (no gitdir check, one row dropped, wrapper first, list one PW, no producer HEAD check, Ms
  swapped).
- Written confirm: `ibuchi-confirm-u39-debug-20261221.txt` (ibu-chi, the lane that launched both runs).
- Order: as for rev 2. LIST GO, then `list --check-only` and ONE `list`, then commit the OUT unread, then cov2d's count
  check, then the COUNTS pin rev, then DELETE GO, then `delete --check-only` and ONE `delete`, then commit the OUT,
  then a fresh STATUS.

## Rev 2 (S0F2-WRAPPER-RM-1221, 2026-12-21): ONE PW, the s0f run-2 wrapper clone

DRAFT. Nothing in rev 2 has run. Design: cov2d's `DESIGN-s0f2-wrapper-removal-20261221.txt` (sha256 3527def8…), route A.
Rev 1 (below) ran on 12-20: list `receipts/list-20261220T113914Z`, delete under cov2d fence cleanup r1.2. Its three
PWs' deploy dirs are gone, so they leave `ROWS`; otherwise rev 1's all-PW precheck would refuse.

- **Data only; no logic change.** `delete_deploy.sh` `ROWS` is the one row
  `/pscratch/sd/j/josephrb/ensemble-stage0fetch2r-20261213/work|d2d4128621ac4ed5d81027e4fd5f9d7156db28b7|`
  (PW = TOP2r/work, deploy M d2d41286 from `login_tapestage.sh` :178/:222/:232, no producers). The want-set is {wrapper}.
  `COUNTS` is `PENDING`, which refuses, until the rev-2 LIST is committed. The DELETE rev then pins it from that listing.
  `list_deploy.sh`'s one PW literal is the same PW. The comments now say "one PW" or "the pinned PWs".
  `connect_cleanup.sh` changes only `SL_SHA`/`SF_SHA` (fill_cleanup_pins.py). Its generated header still says "three PW
  literals"; it is left as is so the launcher stays byte-for-byte rev 1 apart from the two pins.
- **COUNTS pinned (DELETE stage):** from the committed listing `receipts/list-20261221T122848Z` (GO-S0F2-WRM-LIST-1221;
  s.out sha256 505e0aad…; cov2d's prot check CLEAN and its verify, 12-21 12:3xZ). The one row is
  `…/work/deploy/wrapper|54292|6320|0`, with CHILD set {wrapper} and HEAD d2d41286. `PinnedRows` re-derives it from that
  s.out.txt and checks its sha. The DELETE frees 60,612 inodes.
- **NOT TOUCHED:** the rest of TOP2r/work (logs, the job's private copies) and of TOP2r (staged groups, bound.sha256).
- `connect-vs-arrays-a.diff` was regenerated. It had gone stale on main when arrays-a's own `SL_SHA` moved at cab272d4
  (the sparse cone rev), so `Static.test_the_pins_and_the_diff` failed at 2d4f3e6c before this rev. That arrays-a pin
  line is the only other change in the diff.
- `test_cleanup.py` (23 tests) now has a one-PW fixture with TOP2r's other contents, which must stay. `PinnedRows` checks
  ROWS is the design row, COUNTS is PENDING, and list names the same PW. The producer-specific tests are replaced by: a
  missing wrapper, an unpinned producer worktree, and a wrapper that is a worktree rather than a clone (each refuses
  with nothing removed). The delete test checks REMOVED wrapper only and that TOP2r's groups and bound list stay.
- fs4's written confirm is `fs4-confirm-s0f2-wrapper-20261221.txt`: W is unneeded, and no fetch kind reads deploy/.
  cov2d's fence r1.3 requires it at DRV.
- Preconditions (DESIGN): fs4 #2474 merged plus out_commit_check; M on origin/main (yes); the LIST committed first, with
  DIRTY 0 and HEAD == M, else it goes to the director; no live enss0_* job.
- Order: LIST GO, then `list --check-only` and ONE `list`, then commit the OUT unread, then cov2d's count check, then
  the COUNTS pin rev, then DELETE GO, then `delete --check-only` and ONE `delete`, then commit the OUT, then a fresh
  STATUS.

## Rev 1 (2026-12-20)

DRAFT. Nothing here has run. It runs only if cov2d's quota rebase after MS139 is short, on the director's GO for the
launcher's sha, inside cov2d's held window (cov2d writes the fence).

**What it removes, and only this:** in each PW, `<PW>/deploy/wrapper` (the clone at the PW's deploy M) and the producer
worktrees `<PW>/deploy/producer-<c>`. `<PW>/deploy` itself and everything else under PW stay.

| PW (`/pscratch/sd/j/josephrb/…`) | deploy M | producer worktrees | made by | evidence |
|---|---|---|---|---|
| `ensemble-ms139-smoke-20261218` | a6acb7ac1ac7bd92d3ce366b986edd267eb50d5c | abdc88c5…, ee299e10… | login_ms.sh :52/:135-136 | LR's fetch-20261220T081549Z (993cb708); LR's written YES, `lr-confirm-ms139-smoke-20261220.txt` |
| `ensemble-debug-arraysa-laterals139-20261218T111937Z` (job 63416535) | 68273e627981993d03c901b6ed918719edbe2532 | c1cba7bf… | login_arrays_a.sh :121/:207 at M | debug-20261218T111933Z (41804ac3), fetch-20261218T125828Z (2d28de5d), laterals139-debug-63416535-verdict.txt |
| `ensemble-debug-arraysa-seeds139-20261219T215058Z` (job 63501030) | 543495adca7bd27f5c187d9b810fcba5a470e872 | a4fde1d9… | login_arrays_a.sh :123/:210 at M | debug-20261219T215055Z (004c31b3), fetch-20261219T222727Z (b84d6341), seeds139-debug-63501030-verdict.txt |

At each PW's M the login creates only those two kinds of `$DD` children: `$DD/wrapper` and `$DD/producer-<c>`.

**Files.**
- `connect_cleanup.sh` (be077544; the list ran at 19be6174): the launcher. It is generated by `mk_connect.py` from arrays-a's `connect_arrays_a.sh`, with the same gates (the cov2d token in window.lock, cert, power, portability, snapshot pin, one ssh). Only the modes `list` and `delete`, the two scripts and their pins, the OUT root (`~/ibu-chi-data/deploy-cleanup`) and the blinding scan (the snapshot only) differ. `connect-vs-arrays-a.diff` is the whole difference. The remote command is `exec env -i PATH=/usr/bin:/bin HOME=/tmp timeout -k 10 900 nice -n 19 bash --noprofile --norc -s <mode>`.
- `list_deploy.sh` (SL_SHA 7097717f): read-only and count-only. For each PW it prints `DD`; for each direct child of DD it prints `CHILD <name> <type> <git>` and `COUNT <name> <files> <dirs>` (find -xdev), and per git child `DIRTY <name> <n>` (`git status --porcelain --ignored --untracked-files=all | wc -l` under `GIT_OPTIONAL_LOCKS=0`, so the index is never rewritten; the director's S1); then the wrapper's `HEAD`; then `end= rc=`.
- `delete_deploy.sh` (SF_SHA fb54f886): it prechecks ALL three PWs before any removal:
  - the children are exactly the pinned names;
  - the wrapper is a clone at the pinned M;
  - each producer is a worktree of that wrapper (a .git file naming `<W>/.git/worktrees/`) at its pinned c.
  - each child's files, dirs and DIRTY equal its `COUNTS` row. `COUNTS` was `PENDING` (which refuses) until the S1 pin. It now holds the 7 rows of the committed listing `receipts/list-20261220T113914Z` (all DIRTY 0), copied byte for byte from cov2d's count-check file (sha256 093b9c19). `PinnedCounts` re-derives them from the committed `s.out.txt`. The delete sha (bebf049d) goes to the director before the delete GO.

  Then, per pinned row, producers first: `rm -rf --one-file-system -- "${PW:?}/deploy/${NAME:?}"`. Then `REMAINING <n>` per PW, then `end=`.
- `fill_cleanup_pins.py [--check]`; `test_cleanup.py` (22 tests: the pinned COUNTS equal the committed listing's rows; real clones and worktrees on a fake pscratch; list writes nothing; delete removes exactly the pinned children; any bad PW refuses with nothing removed anywhere; usage; static path and word scans; the pins and the diff; S1: DIRTY in the listing, a stale index never rewritten, PENDING counts refuse, a job output inside a tree refuses, a tracked file changed in place refuses; one DIRTY per CHILD after its COUNT, `nogit` for a non-git child).

**Order:**
1. `list --check-only`, then ONE `list`.
2. Commit the OUT unread; run `out_commit_check.py`; cov2d checks that the listing's children are exactly the pinned set.
3. On the delete GO: `delete --check-only`, then ONE `delete`.
4. Commit the OUT; run `out_commit_check.py`.
