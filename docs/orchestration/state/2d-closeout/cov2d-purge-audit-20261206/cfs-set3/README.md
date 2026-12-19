# CFS copy, set 3: `bank_sweep_5d_bkgaware`, a cov2d-protected directory (cov2d, 2026-12-07)

**What and why (`docs/orchestration/DECISION-20261207-cfs-copy-three-sets.md`, set 3).** The flat directory
`/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware` holds 701 regular files
(71,581,937,610 B; the largest, `cv.npz`, 2,163,648,810 B), from A rev 2's listing (`../listing-20261206T181445Z/`,
login40, 2026-12-06T18:14:49Z). It is **protected path 11** of cov2d's 36. Its oldest atime gives a purge window
from 2026-12-20; `cv.npz` is in the 11-10 retention archive and the other 700 have no copy. They go to
`/global/cfs/cdirs/m3246/josephrb/bank-sweep-5d-bkgaware-20261207/` (flat, 701 finals). Set 3 goes before set 2 (the
protected 2D merge), whose read needs a rev 5 probe row first.

**The rulings this tool follows** (the director, 2026-12-07, on cov2d's set-2/3 design note `design-note.txt`, as
sent, sha256 318a04c3…; the rulings are recorded verbatim beside it in `director-rulings-20261207.txt`, and the
ruling on agy's read of the first draft in `director-ruling-rev2-20261207.txt`):
- "ASK 2 (set 3 does not wait on set 2): YES. Set 3 first; its window opens 12-20."
- "ASK 1, SET 3: COVERED by the existing lift. Row: login | pscratch | eavail139_patch.read_noatime | root_6_28 python
  3.11.14 | 2048MiB | SAFE (reclassify-3.1/table.tsv, cited as f82440e2 and repeated at bac9e099). … set 3's largest
  file is 2,163,648,810 B, the same band. Conditions 1 and 2 apply to every one of the 701 reads."
- ASK 3: no run-time listing; "the README states the limit that a file added after 12-06 is not copied"; the source
  DIRECTORY is lstat'ed before the first open and after the last close, and "a moved directory atime is reported on a
  PROTECTED-ATIME-MOVED line and makes the run end rc 7 even though every file copied."
- ASK 4: an atime move is fatal, rc 7, an incident: "lstat before the open, at each heartbeat, after the close; stop
  before any link; no attempt to restore; reported to me at once and the lift is suspended until I rule. The partial
  of the file in hand is kept, not removed, and earlier finals stay."
- Section 3 accepted, with (3.1): "the recovery is the run log's 'verified' line … say so in the README, and keep that
  line's order under test."
- Revision 2 (agy's read of the first draft, `report-agy.txt`: REVISE, three BLOCKERs by the director's definition):
  "on EVERY way out of the process after pass 1 except a dead stdout pipe, each source's atime (and SRC_DIR's) has
  been compared with its pass-1 value, any move has printed its PROTECTED-ATIME-MOVED line, and the exit code is 7
  (7 outranks 1 and 9)"; the resume existence check through the descriptor; a catch-all for other exceptions; and (C),
  a check of each OUT's atimes against the listing, run before the next launch.

## Reads

- First draft (script `2a5d2678…`, PR #1803 head `17fce658`): the director's own read, and agy
  (gemini-4-hydrogen-high, 2026-12-07T05:36:13Z–05:40:49Z, rc 0; `report-agy.txt`, sha256 `60031e5f…`): Q1, Q3, Q5,
  Q7, Q8 SOUND; Q2, Q4, Q6 DEFECT; REVISE. The director's ruling, verbatim, is `director-ruling-rev2-20261207.txt`.
  Defects 1–3, 4 and 6 are fixed in revision 2; 5 needed no change and is also closed by the module assert that no
  name is another's (or `SOURCE.SHA256SUMS`'s or the lock's) plus a dot.
- Revision 2: re-read on the diff from `2a5d2678…` plus the whole files, under the stop rule set before it (only a
  BLOCKER by the director's definition reopens).

## The read path: `read_noatime`, carried byte-identical

Every source byte is read by `eavail139_patch.read_noatime` as it is at commit `eadd05eb` (file sha256
`9a502665ed7ae4daaf9fc7d7112b0c3cebefeda2d18d91c5829082f2085daf06`), the read path of the lifted probe row. Its
functions `noatime_flags`, `open_noatime`, `lstat4`, `_fd_state` and `read_noatime`, with `GUARDED` and `READS`, are
pasted between the markers `# --- carried verbatim …` and `# --- end of the carried code`; nothing else in the script
opens a source. It opens `O_RDONLY|O_NOATIME|O_NOFOLLOW` with no fallback, streams 16 MiB blocks to a sink (here,
the CFS partial), returns the sha256, and refuses (rc 1) on any change of mtime, ctime, size, inode or device between
its lstat and open, during the read or by its closing lstat. `carryover-eadd05eb.txt` is the proof: the probed file's
sha256 from `git show`, and an empty diff of the carried block against that file's segment and against `main`'s. The
test asserts the same byte identity on every run.

## Protected atimes: fatal (rc 7)

Each source's atime is taken in pass 1 and compared, for that file, before its open, at every 256 MiB heartbeat during
the read (inside the sink, so the read stops there), at `read_noatime`'s own opening and closing lstat, and again for
all 701 at the end. The source directory's atime, mtime and ctime are lstat'ed (lstat only: it is never opened or
listed) before the first open and after the last close. Any atime move prints

    PROTECTED-ATIME-MOVED <path> <before_ns> <after_ns>

and ends the run with rc 7 and `CFS-SET3 FAIL a protected atime moved (<path>, <where>): incident to the director; the
partial in hand is kept`. Nothing links after it; the partial of the file in hand is kept; earlier finals and their
records stay; nothing restores an atime. **rc 7 is an incident: it goes to the director at once and the lift is
suspended until the director rules.** A moved directory mtime or ctime (an entry added or removed during the run) is
rc 1, a human looks.

**Every way out compares the atimes (revision 2, the director's ruling on agy's read).** A refusal by `read_noatime`,
an OSError (a CFS quota or I/O error on the write is the likeliest failure of this run), a key change, any other
exception, or a stop before any write all end in `run()`, which then sweeps every source pass 1 saw, and SRC_DIR,
against its pass-1 atime: from every read's own lstats (`READS`) and from a fresh lstat now (lstat only). Any move
prints its `PROTECTED-ATIME-MOVED` line (once per path) and the exit is 7, which outranks 1 and 9; the FAIL line then
reads `a protected atime moved (<path>, sweep): … the run had stopped with rc <n>: <its reason>`. An lstat the sweep
cannot make is named on the FAIL line and never lowers a 7. The two exceptions: DONE (whose end checks over all 701
and the directory have just run) and a dead ssh pipe (nothing can be reported; see the next paragraph). Also: the
heartbeat takes its atime lstat before it prints its line (a move with a dead pipe still exits 7); the end loop
compares the atime before the key; any other exception is caught (`CFS-SET3 FAIL <type>: <message>`, rc 1, no
traceback) so that it passes the sweep too.

**Every OUT is checked against the listing before the next launch (the director's (C)).** The tool's atime baseline
is its own pass 1, as conditions 1 and 2 require, so a move in a run that could not report (a dead pipe) would be
invisible to the next run. `check_vs_listing_set3.py <OUT>` compares every `pass1` and `source-after` atime_ns in the
OUT's `copy.jsonl` with the atime_ns A rev 2's listing recorded for that file (the listing's sha256 is pinned), and
every `src-dir` line's atime_ns with the listing's record of the directory. Exit 0 = every recorded atime present
equals the listing's; **1 = a difference, the same incident as rc 7** (an `ATIME-DIFFERS` line per path); 3 = only the
directory's mtime or ctime differs (an entry added or removed since 12-06: a human looks); 2 = it could not run.
**A short OUT is not an error:** every such line that IS present is compared (a partial log still fails on any
difference it shows); none at all (a launch that failed at ssh, an OUT with no `copy.jsonl`, a run that stopped in
pass 1) is nothing to compare; an unparsable last line (a log cut by a dead pipe) is skipped and counted; the counts
compared are printed. What a short run did not print is verified by the next run's pass 1, which the check on that
next OUT compares. **The launcher enforces it:** before connecting it runs the check (its sha256 pinned like the
script's) on every earlier OUT under OUTROOT and refuses with exit 5 unless each exits 0. Each check's output is
committed in its OUT as `listing-check.txt`, after the OUT itself is committed unread. No file in this folder has
"atime" in its path, so nothing here joins the atime-named records every lane's fence reads.

**Resume never re-reads a source on an error.** Whether a final exists is an lstat through the DEST descriptor: only
ENOENT means absent; any other error (EACCES, EIO) is rc 1, a human looks.

## The file set: the committed listing, nothing listed at run time

`FILES` in the script is A rev 2's 701 rows (name, size, mtime_ns, ctime_ns); the test checks them against
`../listing-20261206T181445Z/listing.json.gz` on every run. Each file is opened by exact name. **Stated limit: a file
added to the directory after 2026-12-06 is not copied** (it would also move the directory's mtime, which the end check
reports as rc 1). A file removed or changed since the listing fails pass 1 (rc 9, nothing written). DONE requires all
701.

**Pass 1 refuses before writing (rc 9)** unless SRC_DIR is a directory that is its own realpath and every source is a
regular file owned by the running uid, with nlink 1 and the listed size, mtime_ns and ctime_ns. DEST_PARENT must be a
directory that is its own realpath; its lstat is recorded before the `mkdir` and at the end (not a gate: the `mkdir`
moves its mtime and ctime).

## How it runs

`connect_cfs_set3.sh <its sha> <cov2d token>` is set 1's launcher with its header, usage, OUTROOT, script name and
pinned script sha changed, and one gate added (revision 2: the listing check of every earlier OUT, above): ONE login
connect (saul, `nice -n 19`, root_6_28's python under `env -i`, `-I -B -S`, the
script on stdin), attached, local wall 7500 s, remote `timeout -k 10 7200`, cert at least 9000 s, AC power, a held
cov2d window. Estimate: under 15 min. Set 1 moved 171 GB in 6 min 5 s with the same three passes per file (read, write,
CFS re-read); set 3 has 42% of the bytes but 701 files, each with six small CFS metadata operations and one listing of DEST.

The safety design is set 1's (its README, sections "One instance, and safe without it", "No orphan reaches a final
name", "After a silent network drop": **never remove `.cfs-set3.lock` by hand**), with these changes, each from a
review finding or a ruling:

1. **The record is written after the link, without clobber.** After the CFS verify: the `verified` line, then
   `os.link(partial, final)` (EEXIST is rc 1, a final is never replaced), unlink the partial; then the record is
   written to this process's own temp, fsync'ed, and linked to `<name>.sha256` (EEXIST is rc 1, never a rename over a
   record), and the temp unlinked. `SOURCE.SHA256SUMS` is written the same way.
2. **All DEST operations use one descriptor of DEST** (`O_DIRECTORY|O_NOFOLLOW`, checked against its lstat and owner):
   open, link, unlink, lstat and the listing of DEST.
3. **Leftovers are tag-validated.** Before each file, the names in DEST that begin `<name>.` are checked: only the
   final, its record, and `<name>.partial.<host>.<pid>` or `<name>.sha256.tmp.<host>.<pid>` (host `[A-Za-z0-9.-]+`,
   pid digits, nothing after) are allowed. Tag-valid leftovers are removed and logged (`removed-leftover`); one
   already gone is logged `leftover-gone` and skipped; a leftover that is not a regular file, or any other name, is
   rc 1 and left for a human.
4. **The protected rules above:** the fatal atime checks, the directory lstat, the pass-1 ctime pin.

**A final without its record (a crash between the link and the record).** A rerun stops with rc 1: "exists without
its .sha256 record (a human looks; the run log's verified line holds its sha256)". **The recovery is the run log's
`verified` line for that file**: it carries the source sha256 and is printed after the CFS verify and before the link
(the test checks that order for every file, and that a crash there leaves exactly this state). A protected source is
never re-read to fill a record.

**Resumable, and the verify-only run.** A final is skipped only if it is a regular file, its record is a regular
two-line file of at most 4096 bytes (`<sha256>  <name>`, `source-key <ino> <dev> <size> <mtime_ns> <ctime_ns>`), its
CFS re-hash equals the record, and the source's pass-1 key equals the recorded key. A resume never re-reads a source:
it lstats it (pass 1 and the end check, atimes included). So a second launch over complete finals is the verify-only
run (W-B): 701 `resume-skip` lines and DONE, reading only the CFS copies and lstat'ing the sources.

## Done, verified, and what follows

- **Done** means the launcher's `ssh-rc.txt` is `0` AND the last line of `copy.jsonl` is `CFS-SET3 DONE files=701
  bytes=71581937610 copied=701 resume_skips=0` (or copied + resume_skips = 701 after a resumed run). Both are checked
  only after the OUT is committed unread, and the log is then checked for any `PROTECTED-ATIME-MOVED` line, and
  `check_vs_listing_set3.py` is run on the OUT (its output committed as `listing-check.txt`; exit 1 is an incident).
  rc 7 is an incident; rc 9 means nothing was written; rc 1 means a partial or the last state is left.
- **Verified** means a second launch of the same launcher sha, under its own window, on a login node other than
  W-A's (the director's host rule), ends DONE with 701 `resume-skip` lines, each sha256 equal to W-A's `copied` line.
- **The CFS copies are not added to the protected set by this tool.** If they are added later, later reads follow the
  probe table (no login × CFS); W-B must finish first, since it reads them from login.
- Nothing is touched to evade the purge: the pscratch originals still purge on schedule.

## Receipts for what the script assumes on saul

- *`fcntl.lockf` and hard links on CFS:* set 1's W-A (`../cfs-set1/copy-20261207T043503Z/copy.jsonl`, login22) logged
  its `lock` line on a CFS lock file and took 12 final names with `os.link` under the same DEST_PARENT.
- *root_6_28's python under `env -i … -I -B -S -` on stdin:* the same run's `remote-command.txt`, unchanged here.
- *`read_noatime` on login × pscratch at this size band:* the lifted rev 3.1 row (above). `dir_fd` forms of `open`,
  `link`, `unlink`, `lstat` and `listdir(fd)` are Linux-supported in Python 3.11; they are exercised locally by the
  test (macOS, Python 3.9.6), not on saul. If one fails, it fails as an OSError before or at the first file's write
  (rc 9 if nothing was written, else 1); no source is affected.

## Tests and mutants

- `test_cfs_set3.py` (132 checks) -> `test-cfs-set3.out.txt`. Revision 2 adds: an atime move together with (i) a
  read_noatime refusal, (ii) an OSError on the CFS write, (iii) a key change at the end loop (rc 7 at the end check
  itself), any other exception (with the directory's atime moved), and a stop before any write (rc 9 outranked), each
  rc 7 with one PROTECTED-ATIME-MOVED line, the partial kept and no final; the sweep's own lstat failing while the
  read's closing lstat holds the move; a move caught before the open whose file the sweep then cannot lstat (the
  handler's own rc 7 stands, so the sweep is not the only path to 7); a dead pipe with an atime moved before a heartbeat (exit 7); (iv) an lstat error
  on an existing final at resume (rc 1, the source not opened); any other exception alone (rc 1, a FAIL line, no
  traceback); the name-prefix assert; the listing check on a full equal OUT, planted differences (a pass1, a
  source-after, the directory's atime), a directory mtime change (exit 3), an OUT with no copy.jsonl, an empty one, a
  run stopped in pass 1 (299 lines, equal and with a difference), a last line cut mid-line (with and without a
  difference before it), an unparsable middle line (exit 2), no OUT directory (exit 2) and a wrong listing (exit 2);
  the launcher passing four short earlier OUTs and refusing (exit 5) after an earlier OUT with a difference or an
  unparsable middle line, and refusing an edited check. Static checks: the 701 FILES rows against the listing; TOTAL; the live
  block's values; the carried block byte-identical to eadd05eb's (sha256 `9a502665…`) and present at `main`; the
  source read only through one `read_noatime(src, sink)`, DEST the only directory listed, no rename. Run cases on
  small fixtures: happy (record format, the verified-before-copied order, source and directory state before and
  after); the verify-only second run; heartbeats; each pass-1 refusal (size, mtime, ctime, missing, symlink, nlink 2,
  non-owner, DEST_PARENT missing, symlink, file, under a symlinked ancestor; SRC_DIR a symlink or under one); a source
  changed before, during and after its read; **atime moves before the open, before the read, at a heartbeat, during a
  read with no heartbeat, at the end, and on the source directory, each rc 7 with one PROTECTED-ATIME-MOVED line**; a
  directory entry added during the run; a CFS corruption; the OSError wrapper; a drop and resume; **a crash between
  the link and the record, and the refusal that names the verified line**; a record and a final appearing before
  their links (EEXIST); one instance (lock race) and two with the lock disabled; a broken stdout at a heartbeat and at
  the verified line; each resume refusal; SOURCE.SHA256SUMS differing; DEST a file; tag-valid leftovers removed,
  six invalid names refused, a non-regular leftover, the ENOENT race; `lockf` ENOLCK; an OSError before any write. The
  launcher's gates with a fake ssh. Atime moves are modelled by wrapping `os.lstat` in the test copy, because
  `utime` would also move ctime.
- `mutants_cfs_set3.py` -> `mutants-cfs-set3.txt` (119 mutants: 103 killed, 16 declared survivors with reasons, 0 not
  applied): each mutant is one or two exact substitutions in a temp copy, including the verified line moved after the
  link, the record moved before the link, a rename in place of each no-clobber link, each atime check removed, and a
  change to the carried block.
- For the reader: `diff-rev1-rev2.txt` holds the diffs from revision 1 (#1803 at 17fce658, script `2a5d2678…`,
  launcher `bf7843e6…`) to revision 2, and `check_vs_listing_set3.py` is new and whole. `diff-from-set1.txt` is the
  script against set 1's. `carryover-eadd05eb.txt` is regenerated for the revision-2 script.

The OUT (`~/cov2d-data/cfs-set3/copy-<UTC>/`) is committed unread.

CLOSED 2026-12-19 (DIR D01 sweep e1cc7882): laptop-only; refuses on the fleet at pmset; it reads the NERSC cert, so never port it as is. Revival = a new fleet rev with a check-only against the real window.lock first.
