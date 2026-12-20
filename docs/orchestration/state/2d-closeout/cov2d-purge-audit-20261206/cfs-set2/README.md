# CFS copy, set 2: the 2D merge's bytes, read from the 12-02 stage copy (cov2d, 2026-12-07)

<!-- absence-ok: this README states what the tool never opens and what its fence found; each statement cites the code line or the fence output that carries it -->

**What and why.** `docs/orchestration/DECISION-20261207-cfs-copy-three-sets.md` set 2 is the protected 2D merge by exact
bytes: 171,117,087,867 B, sha256 `220c479efa9751116fd396ea32398de5631f8b755e6b16a94ce090975f011418`. Its purge window
opens 2027-01-08 and it had no HPSS or CFS copy. The copy goes to
`/global/cfs/cdirs/m3246/josephrb/universes-2d-merge-20261207/`.

**The source is the 12-02 stage copy, not protected path 7 (the director's ruling, 2026-12-07).**
- Source: `/pscratch/sd/j/josephrb/ibucov-f-run2/stage/runEventLoopOmniFold_MEFHC_universes_full.root`. Tier3-design's
  12-02 stager copied it from path 7 at the pin (`fd/ibu-coverage-f-20261128/receipts/connects-20261202/stage-20261202T130521Z/staged.txt:18`).
  Tier3's run-2 listing (`.../connects-20261207/run2-list-20261207T131558Z/raw.tsv`) lists it as a regular file, nlink 1,
  171117087867 B, mtime 1796218097 (the staging time, 2026-12-02T13:28:17Z).
- It is not one of cov2d's 36 protected paths, and it has no relation to them or to the union of
  `cov2d_protected_paths` (see the fence below). Reading it moves no protected atime.
- The pin's provenance does not rest on the stager: it is path 7's sha256 in
  `stageF/methods/re2/run/partb_readout/preflight/inputs.stat:2`, which also gives path 7's inode, `882725391507234642`.
- The director holds the stage copy back from tier3's run-2 removal until set 2 is verified on CFS.

## The gates (the director's conditions (a)–(c) and 1)

- **(a) Path 7 is never named.** The script's only absolute literals are SRC_DIR (the stage directory) and DEST_PARENT,
  plus one-component suffixes appended to DEST. The source path is only ever `SRC_DIR + "/" + n`. The only listing is
  of DEST, the tool's own new directory. The stage directory is never listed. `fence_cfs2.py` checks each of these.
- **(b) The lstat gate, pass 1, before anything is opened or written.** First, every component of SRC_DIR is lstat'ed
  and must be a directory: no symlink is followed, so nothing can redirect a lookup into `2d-unfolding/`. On NERSC this
  path is symlink-free: tier3's listing realpath'ed its ROOT `/pscratch/sd/j/josephrb/ibucov-f-run2` and lists `stage`
  as a directory (`d`). Then the source must be a regular file, owned by the
  running uid, with nlink 1 (a hard link to path 7 would have nlink 2), the listed size and mtime, and its own realpath
  (no symlink anywhere on its path), and its inode must not be `P7_INO`. A miss exits 9 with `CFS-SET2 FAIL LSTAT GATE:
  … (an incident: the director first)`.
- **(c) The pin gate.** The streamed source sha256 must equal `PIN` before the CFS partial is verified, recorded or
  linked. A mismatch exits 1 with `CFS-SET2 FAIL PIN MISMATCH: … no link (an incident: the director first)`, leaving
  only the partial. A resume refuses a record whose sha256 is not `PIN`. W-B re-hashes the CFS final against that
  record, so it checks the pin again from disk.
- **Condition 1.** A lstat-gate miss or a pin mismatch goes to the director as an incident before anything else. The
  fallback to a path-7 design is not automatic and needs the director's word.
- **Source key.** A change of inode, device, size, mtime or ctime is rc 1 with no final at each of these points:
  between pass 1 and the open (fstat after the open), during the stream (lstat after it), after the verify (a fresh
  lstat before the record is written), and after the record (a fresh lstat just before the link). An atime move alone is recorded (`"step": "atime-moved"`), not fatal, because the
  stage copy is not protected.

Everything else is carried byte for byte from set 1's `cfs_set1_copy.py` (`a2ea1ede`, reviewed by agy three times):
- one instance, by an exclusive `fcntl` lock on `DEST/.cfs-set2.lock`;
- safe without that lock, through per-process partial and temp names, `os.link` and never a rename, and leftover
  removal by exact listed names;
- heartbeats and the `verified` line, so a dead ssh pipe ends the process before it can take a final name;
- the two-line record (`<sha256>  <name>`, `source-key …`) and resume rules.

The diff against set 1 is in `diff-from-set1.txt`.

## How it runs

`connect_cfs_set2.sh <its sha> <cov2d token>` makes ONE login connect: saul, `nice -n 19`, root_6_28's python under
`env -i` with `-I -B -S`. It pipes `cfs_set2_copy.py` to that python and holds the ssh for the whole copy. Set 1 moved
171 GB in 6 min. The local wall is 7500 s, the remote timeout 7200 s, and the cert must have 9000 s left. Each connect
runs inside a held cov2d window after a rev-9 guard. The OUT goes to `~/cov2d-data/cfs-set2/copy-<UTC>/` and is
committed before it is read.

- **Done:** `ssh-rc.txt` is `0` AND the last line of `copy.jsonl` is
  `CFS-SET2 DONE files=1 bytes=171117087867 sha256=220c479e… atime_moved=<n>`.
- **Verified (W-B):** a second launch of the same launcher sha, under the same GO, from another login node. It
  re-hashes the CFS final against its record (whose sha256 must be the pin) and checks the source key. It prints one
  `resume-skip` line and DONE.
- **Release of the stage copy:** only after W-B. The director tells tier3-design.

## Tests, mutants, fence

- `test_cfs_set2.py`: `test-cfs-set2.out.txt`, 105 checks, all pass, run with /usr/bin/python3 3.9.6. The checks
  include:
  - static checks of FILES, PIN and P7_INO against `raw.tsv`, `inputs.stat:2` and `staged.txt`;
  - "the stage path is a symlink to path 7", "… a hard link to path 7", "… has path 7's inode", and "SRC_DIR is a
    symlink to path 7's directory". Each is refused rc 9 with nothing written.
  - The watch wraps `os.open`, `os.stat`, `os.lstat`, `os.listdir`, `os.scandir`, `os.access`, `os.readlink`,
    builtin `open` and `io.open`. Paths are decoded and normalised, and any `dir_fd` call counts. It logs any call on
    the path-7 fixture's directory and any non-lstat call under SRC_DIR.
  - Its self-test proves each wrapper records, including through a `..` path, a bytes path and `dir_fd`.
  - Each of the refusal cases above logs nothing;
  - the watched happy run's only call under SRC_DIR other than an lstat is the one open of the source, and the W-B run
    makes none;
  - size and mtime changes before the open, mid-stream, at the end of the stream, and before the link, each rc 1 with
    no final;
  - a pin mismatch: the CFS verify never starts (no verify heartbeat at a 1000-byte spacing), and there is no record
    and no final. Also a pin that differs only in its last hex digit, and a resume whose record is not the pin;
  - a drop after the record and before the link, and its rerun;
  - every set-1 case.
- `mutants_cfs_set2.py`: `mutants-cfs-set2.txt`. Baseline PASS (105 checks). 83 mutants: 70 killed, 13 survivors,
  all declared with a reason in its `SURVIVORS`, and MUTANTS OK. The first run (`mutants-cfs-set2-run1.txt`) left three
  survivors undeclared:
  - `pin-gate-hex` (an 8-digit prefix compare) survived because the only mismatch case used `"0" * 64`. A case whose
    pin differs only in its last hex digit now kills it.
  - `realpath` and `final-lstat` are backstops in this design, and are declared:
    - the no-follow component walk and the regular-file lstat refuse every path that realpath would;
    - with one file, the before-link key check `s3` (mutant `prelink-key` is killed) precedes the end-of-run lstat,
      with only `os.link` and `os.unlink` between them.
- `fence_cfs2.py`: the fence for the GO.
  - Beyond the path relations, it checks by AST that SRC_DIR appears only as `SRC_DIR + "/" + n` (four times),
    `SRC_DIR.strip("/")`, `say(src=SRC_DIR)` and one message tuple, and that `P7_INO` appears only in its gate.
  - Every string constant starting with "/" (any quote style) must be SRC_DIR, DEST_PARENT, "/" or a one-component
    suffix appended to DEST. Every assignment to `src` or `p` must be exactly `SRC_DIR + "/" + n`.
  - It forbids builtin `open`, `os.stat`, `os.path.join`, `eval`, `exec`, `compile`, `getattr`, `__import__`, `chr`,
    decoding calls, `str.replace` and `.format`. No string constant may contain "unfold" or "minerva".
  - Its trial at main is CLEAR. Nine planted defects each gave NOT CLEAR, rc 3:
    - SRC_DIR set to path 7's directory;
    - a literal of path 7;
    - a listing of SRC_DIR;
    - a second use of P7_INO;
    - agy's two rev-1 dynamic-path edits;
    - a path built through a message tuple;
    - agy's rev-2 split single-quoted literal;
    - a relative `src + '/../..'` reassignment.
  - It is a static net, not a proof against every obfuscation. The pinned bytes, the second-family read and the
    watched tests carry the rest.

## Second-family read (agy, gemini-4-hydrogen-high)

`report-agy.txt` covers revision 1 (script `5d559156`). Verdict: ACCEPT WITH MINOR, with conditions (a)–(e) all
holding. Revision 2 (`diff-rev1-rev2.txt`) answers the findings:
- **SRC_DIR followed a symlink before the realpath check.** Fixed: a no-follow component walk runs before any lookup.
- **The record was written before the pre-link key check.** Fixed: a key check runs before the record and another
  before the link.
- **`int(st_mtime)` is float truncation.** Fixed: `st_mtime_ns // 10**9`.
- **The tests missed a SRC_DIR listing, builtin open or os.stat, verify-before-pin, and a drop after the record.**
  Fixed: a static check, the watch, the pin case at a 1000-byte heartbeat, and the drop-before-link case.
- **The fence passed a dynamic path to path 7.** Fixed: the AST checks above, with agy's two edits as plants.
- **The launcher when invoked through a symlink.** Not changed: it is only ever run by its real path in the launch
  worktree. A run through a symlink fails closed (the script is not found and the hash check refuses).

`report-agy-rev2.txt` covers revision 2 (script `e4af81f7`). Verdict: ACCEPT WITH MINOR, with (a)–(e) holding and
rev-1 findings 1 and 3 fixed. Revision 3 (`diff-rev2-rev3.txt`) answers it:
- **The pre-record refusal said "before the link".** Fixed: it now says "after the verify, before the record".
- **The watch could miss `..` paths, bytes paths, `dir_fd`, `io.open`, `os.access` or `os.readlink`, and had no
  positive control.** Fixed: all of them are wrapped or counted, and the self-test proves each wrapper records.
- **The fence passed a split single-quoted literal.** Fixed: constants are now collected by AST, and assignments to
  `src` and `p` are pinned. The edit is a plant.
- **Declared, not changed: with the lock not honoured, a losing instance may rewrite the `.sha256` record just before
  its `os.link` fails with EEXIST.** Both records carry the same sha256, which the pin gate forces to be the pin, and
  the final is never replaced. The record's source-key line could differ only if the source changed between the two
  instances' reads. The losing instance's own key checks refuse a change after its pass 1, and the winner's W-B
  re-check of the key refuses any mismatch, so it is "a human looks", never a wrong final.

`report-agy-rev3.txt` is agy's confirm read of revision 3. Verdict: ACCEPT WITH MINOR, with (a)–(e) holding, no
BLOCKER or MAJOR, and the script and launcher changed only in the refusal message and the re-pinned `SCRIPT_SHA`. agy
computed that sha256 as `0714a789…`, which matches the pin. After that read, only the test and the mutants file
changed (`diff-rev3-test.txt`: the self-test fix below, then the mutation run's additions above):
- **The self-test counted `open` hits with `>= 3`, so it would pass with the `dir_fd` branch broken.** Fixed: the
  `dir_fd` call is asserted by its own hit line, and the open count is exact (4). Positive control: with the
  `dir_fd` branch removed from a scratch copy of the test, the self-test FAILs (rc 1).
- **Declared, not changed (test and fence only; the launcher pins the script by sha256, so neither can make the
  copy wrong):**
  - the watch does not record `os.listdir(fd)` or `os.scandir(fd)` (the fence requires the only listing to be of
    `DEST`);
  - the fence still finds `os.open` targets by regex;
  - its assignment pin does not cover function parameters;
  - its literal net does not catch a path built by `"/".join(...)`, or by joining fragments that are not one
    constant.

  Each gap needs an edit to the script. Any edit changes its sha256, and the launcher then refuses to run it.

## Runs (GO `CFS-SET2-eaca47c7`, 2026-12-07)

Both runs used the launcher `eaca47c7…` from `~/cov2d-set2-launch-wt` at `59a23124` (the merge of #1819). The fence
and the windows are in `../../cov2d-fences-20261207/cfs-set2-59a23124/`. Each OUT was committed unread. Its folder's
SHA256SUMS lists the copied files, which are byte-identical to the OUT. The OUT's `copy.err` is committed as
`copy.err.txt`.

| run | OUT | host | utc | ssh rc | last line |
|---|---|---|---|---|---|
| W-A (copy) | `copy-20261207T182249Z/` | login09 | 18:22:49Z–18:28:28Z | 0 | `CFS-SET2 DONE files=1 bytes=171117087867 sha256=220c479e… atime_moved=0` |
| W-B (verify) | `copy-20261207T183146Z/` | login01 | 18:31:46Z–18:33:58Z | 0 | the same DONE line |

- **W-A:**
  - pass1: inode `882727748269865615` (not path 7's `882725391507234642`), nlink 1, the listed size and mtime;
  - `pin`: equal;
  - `verified`, then `copied` with the CFS sha256 equal to the pin;
  - `source-after`: the key is unchanged (`sources-after` unchanged=1, atime_moved 0).
- **W-B:** one `resume-skip`, with the CFS final re-hashed against its record and equal to the pin. There is no
  `copied` line. The source key is unchanged, and atime_moved is 0.
- **Release of the stage copy:** the director tells tier3-design. It needs its own decision.

CLOSED 2026-12-19 (DIR D01 sweep e1cc7882): laptop-only; refuses on the fleet at pmset; it reads the NERSC cert, so never port it as is. Revival = a new fleet rev with a check-only against the real window.lock first.
