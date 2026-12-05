# FDBIAS V3E package (b) v1.1: the installed G18_02b card hash check (v1 ran once, run 1: NO-CANDIDATE; v1.1 ran once, run 2: PASS)

**By** limitation-resolver, 2026-12-03. **Under** V3E (bound `c2d4e9b0`), the director's ruling (b) of 2026-12-02 and
CR-1–CR-3 of 2026-12-03. Ruling (b), verbatim: "The card read is limited to config/G18_02b/ itself plus the top-level
generic files that V3E's CommonParam row needs. Never config/G18_02a*, any spline, xsec or plot file. Only pass/fail and
file counts reach cov2d."

**What it does.** One read-only ssh to saul hashes the installed v3_00_04a cards and compares them with the public tag's
(step 0, commit `15f29561`):
- `config/CommonParam.xml`;
- `config/G18_02b/ModelConfiguration.xml`;
- `config/G18_02b/TuneGeneratorList.xml`.

It does this under both prof flavours, and also counts the non-directory entries directly in `config/G18_02b/` (the tag
has exactly the two cards). **All these paths are tag-relative, and v1.1 resolves them under `<flavour>/GENIE-Generator/`**
(TREE). That is the install's source-tree root, where package (a)'s run 1 hashed TuneId (`../tuneid-check/run-1/`).
Transcript lines carry the tag-relative paths. v1 looked directly under `<flavour>/` and its run 1 found nothing
(`run-1/README.md`: NO-CANDIDATE, a path-layout design error, not a card verdict). It is package (a)'s bound pattern: no copy, no NERSC write, no pscratch call, no name from
any listing leaving the process, and no card content crossing back. By the remote's design, only plaintext shas, fixed
names and a count cross back. Unexpected ssh startup or transport output can still land in the local 0700 OUT, never in
the session. If it makes the transcript INVALID, it is quarantined and escalated (staging, below). Class names come from
step 0b on the tag's copies (`step0/`).

| file | sha256 | what it does |
|---|---|---|
| `crd-remote.py` | `73cf0c6569f53d587404185e1e038b24ed53cdd39aa9fa95d3c5b5a57b269d82` | The remote. Package (a)'s walk, open and hash functions are byte-identical (only `say()`'s prefix differs), except that v1.1's `candidate()` and `count()` both walk TREE first. New: TREE = ("GENIE-Generator",), walked like every component (lstat, no-follow, O_DIRECTORY); PINS (the step-0 shas), the count (`listdir` on the G18_02b dir fd, `lstat` per entry, non-directories counted, no name returned), and the verdict: NO-CANDIDATE > MISMATCH > COUNT > PASS. |
| `validate-crd.py` | `221d645e3bee6f21bd60cde183b920f0c16378d93ae3955d082c9ef6ee8acc71` | The validator. Package (a)'s, with one gate (ssh rc 0 and empty stderr) before any raw byte is read. It has the card schema (three candidate lines then `CRD COUNT` per flavour), recomputes MATCH and the verdict from FILE/ABSENT/COUNT and PINS, and adds a count phase to the cut-short rules. |
| `connect-crd.sh` | `8c6e04b45cbb8b9e387da72173dc492fe0da9de2d7dda67edcfc8c5e26c86747` | The connector. Package (a)'s with P1–P6 unchanged; names only, and no HEADER-ONLY. v1.1 changes only BOUND and the header's version. |
| `harness-crd.py` | `0ee92ec041e08c3951132829821a120e9f787e95670defd9abf26a3fa10c4e00` | 116 cases at v1.1, plus three in round 2 (below). |
| `mutants-crd.py` | `37dfbd157909e9917fc5f4f3f7c99011888e17b8ee5c47ee0d887df4184c7ec4` | 101 mutants (95 at v1.1, four in round 2, two in round 3), each counted as killed only when its named case fails (other cases may fail too; the receipt prints how many), with the inventory and tally reconciled; production BOUND/VBOUND checked first. |

**The harness on sealed cards.** The real cards are sealed (V3E; CR-1), so unlike package (a) they cannot be fixtures.
The harness runs a fixture-pinned copy of the package under test:
- its PINS block names synthetic cards' shas, and BOUND is rebound to it;
- `fixture-rebind-scoped` proves the copy differs only there;
- `production-pins` ties the real PINS block and `EXPECT_COUNT = 2` to `step0/run/stdout.txt` (31ef09d8).

The fixture cards carry numeric sentinels (G-V3E-2). The cases that go through `boundary()` scan these captures for
the sentinels and the canary tokens: the session's stdout and stderr, the shim's copy of the remote stdout it sent, and
the top-level OUT files. The quarantine is unread by design, and the remote's stdout before the shim's transform is not
scanned separately. Some direct `check()` cases do not go through `boundary()` (L10). The canaries are chmod 000:
- config/G18_02a/;
- a top-level config/OtherAlgorithm.xml;
- a config/G18_02b/ subdirectory, present in every fixture that builds the normal layout (not in the missing, linked,
  not-a-directory, no-tree, tree-not-a-directory or v1-layout-only flavours), never counted, never opened;
- the extra-file and link targets;
- the target tree of a followed flavour link.

**Cases** (116 at v1.1's first receipts, plus three in round 2; each receipt's CASES line is the count): the verdicts, the count (extra-file, extra-link, no-g18b, absent-beats-count, mismatch-beats-count), the
walk and links, the leaves and access, the wall and interruption, the quarantine, forged, lying and damaged transcripts
(count-lie-only, count-noncanonical), the cut-short rules with the count phase, refusals, and fault injection on the
remote (fstat, read, close, the count's listdir and lstat, and the count's value with a link not followed). It also
checks the production package itself. **v1.1** builds each normal flavour on the install's layout (cards under
`<flavour>/GENIE-Generator/`), with v1's layout as a chmod-000 decoy; the v1-layout-only, missing, linked and
not-a-directory flavours take their own branches without it. It adds four cases:
- `no-tree`: v1's run 1's sequence and verdict (three ABSENT lines for the first flavour, NO-CANDIDATE, END); the
  header carries the local Python version, not run 1's `3.6`;
- `v1-layout-only`: valid cards at v1's path and no TREE, still NO-CANDIDATE;
- `link-tree`: LINK;
- `tree-root-proven`: TREE equals the root that package (a)'s run 1 hashed TuneId.cxx under in both flavours, read from
  that committed transcript (exactly one TuneId row per flavour). Round 2: by AST, TREE must have exactly one binding
  of any kind in crd-remote.py (round 3: function and lambda parameters, and any star import, count), a module-level
  literal equal to (root,), and the file may not contain `globals()` or
  `setattr(`.
It also adds four mutants: TREE dropped from the candidate walk, from the count walk, TREE's literal changed, and a TREE
symlink followed. **Round 3** adds the mutants `tree-param` and `tree-star-import`. **Round 2** (read crd-v11) adds the cases `not-dir-tree`, `eacces-tree` and `cleanup-moved-lock`,
and the mutants `tree-concat`, `tree-augassign`, `tree-global-rebind` and `restore-modes-gone`.

**Limits** (package (a)'s L1–L5 carry over, plus L6–L15):
- **L6, scope.** The card check covers the tune's own cards and CommonParam.xml, as ruling (b) scopes it. Per-algorithm
  default XMLs elsewhere under `config/` are outside the ruling and are not checked.
- **L7, the count.** It counts non-directory entries, so it shows the layout equals the tag's (two cards). It cannot
  show what GENIE loads beyond the named cards.
- **L8, the count's range** (read 1, C1; the director accepted it). The validator accepts a count of at most six digits,
  while the remote prints any count. A count of 10^6 or more is INVALID, never PASS.
- **L9, untested precedence** (read 1, C2; the director accepted it). No case combines an absent card with a mismatched
  one, so swapping those two verdict branches would go unnoticed. Their order is the same in the remote and the
  validator, and both outcomes are FAIL: only the reason word could differ. <!-- absence-ok: a stated test-coverage residual of this package; not a claim about any result -->
- **L10, harness and runner coverage** (closure check, points 21, 25, 27–32 and 36; the director accepted them as one
  limit). None of these can turn a FAIL or INVALID into a PASS. Each is behaviour inherited from package (a)'s connector,
  or behaviour that fails closed. The gaps: <!-- absence-ok: stated test-coverage residuals of this package; not claims about any result -->
  - the mutant runner reconciles the tally and the inventory, but does not match each CASE line's name and order;
  - some direct `check()` cases bypass `boundary()`, and `interrupted` makes no quarantine assertion;
  - no case at the count's range boundary (the behaviour is L8);
  - no case replaces a leaf between `lstat` and `open`;
  - no case has ssh exit just past the wall, between two polls;
  - no case interrupts in the launch window before the pid and pgid are recorded;
  - no case has a quarantine move that only partly completes;
  - the read-order gate (no raw stdout read before the rc and stderr checks) is tested by a FIFO only on the bad-rc
    branch. The stderr branch is the same condition in `validate-crd.py`'s main;
  - `production-pins` does not check step 0's tag line, trailer, row uniqueness or commit (that record was committed
    before use at 31ef09d8 and reviewed at CR-1).

- **L11, the free-space monitor's gap** (rounds 2 and 3, findings 9 and 5). A disk whose free bytes or free inodes
  (statvfs f_favail) fall below the floors and recover between two 0.5 s samples, with the connector's diagnostic
  hidden, can still let a mutant be credited; so can a hidden user quota, which statvfs does not show. <!-- absence-ok: a stated residual of the runner; not a claim about any result -->
- **L14, non-infrastructure errnos** (the director's ruling (a), 2026-12-04). An infrastructure ENOENT or EACCES
  that happens to fail a mutant's named case would be credited as a kill; the free-space monitor and the disk and
  quota substrings cover the disk case. <!-- absence-ok: a stated residual of the runner; not a claim about any result -->
- **L12, dynamic writes to TREE** (round 2, finding 4). `tree-root-proven` refuses every syntactic binding and the
  substrings `globals()` and `setattr(`; other dynamic writes (`exec`, `vars()`, `sys.modules`) are not checked.
- **L13, a TREE link in the count walk** (rounds 2 and 3, finding 6). In a stable fixture it is unreachable: the
  candidate walk always opens TREE first and stops on a link (`link-tree`). A replacement between the two walks is an
  L1-type race.
- **L15, the cleanup's races** (round 3, finding 9). `restore_modes()` and the runner's `remove_own()` restore only
  directory modes, never through a link; a link swapped in between the check and the chmod, inside the harness's own
  temporary tree, is outside the threat model (L1: a single cooperating process). <!-- absence-ok: a stated residual of the cleanup; not a claim about any result -->

**v1.1 runner rule** (the director, 2026-12-04, after a full disk made two mutants of the first v1.1 run "survive"; that run was stopped and is not used): an infrastructure error is never a verdict. A mutant is INVALID and the campaign stops (exit 3) on a full disk anywhere in the harness's output, an errno-bearing OSError in the harness's own stderr, an unreconciled tally, or an OSError while preparing or running it. `test_mutants_crd_runner.py` (7 tests) checks this without the harness. **Round 2** (read crd-v11, findings 8–10, the director's rulings): an exception line in the harness's own stderr
matching `^[\w.]+: \[Errno (-?\d+)\]` (qualified names included) is INVALID only for an infrastructure errno,
resolved by symbolic name from the platform's errno module (EIO, ENOMEM, ENFILE, EMFILE, EFBIG, ENOSPC, EROFS,
ENOBUFS, EDQUOT, EAGAIN) or a negative one; any other errno line counts nowhere (ruled after the v2.3 pre-check, where
a mutant's own ENOENT was made INVALID); "No space left on device" or "Disk quota exceeded" anywhere in either stream is
INVALID; a statvfs monitor samples /tmp and the worktree's filesystem every 0.5 s during each run and around the
baseline, and a least free space below 2 GiB makes the run INVALID (a connector's ENOSPC is hidden behind its closed
stderr); the campaign refuses to start below 30 GiB free; the runner's own timeout is INVALID; and a harness run that
leaves its temporary directory fails the campaign. **Round 3** (read crd-v11r2, the director's rulings): no bare
`ENOSPC` token (only the two phrases and the errno set); the monitor also samples free inodes (statvfs f_favail, floor
100 000) and the baseline's least free bytes and inodes are printed; each harness run gets a parent directory the runner
allocates (mkdtemp inside its own work directory) as TMPDIR, the monitor watches that filesystem, leftovers are judged
only inside it, and the runner removes only its own directory (`remove_own()`: directory modes restored, never through a
link); the harness's last line must be exactly one `CLEANUP: removed` (or, for the one expected-leftover mutant
`restore-modes-gone` only, exactly one `CLEANUP: LEFTOVER <path>` naming the one entry in the runner's directory), and an
unexpected leftover or a malformed record is INVALID before any verdict; a harness killed by a signal is INVALID; the
baseline's timeout is reported, not a traceback. `test_mutants_crd_runner.py` has 22 tests. The receipts script gives each
step its own allocated TMPDIR and records `runner-dir entries after: N`, which must be 0.

**v1.1 receipts**, both at head `21938f8d`, run from a separate clean worktree under nice 10 with threads 1 (head
unchanged and tree clean at the end, 2026-12-04T09:12:14Z):
- `receipts/harness-v1.1.txt`: CASES 116 PASS 116 FAIL 0, RC=0.
- `receipts/mutants-v1.1.txt`: baseline 116 all PASS; MUTANTS 95; not killed by their target: 0; anchor errors: 0;
  RC=0. No `[Errno` line in either receipt.
- `receipts/mutants-v1.1-7ed0abf3-ENOSPC-INVALID.txt`: the first v1.1 mutant run, kept as the record. A full disk on the
  laptop (another lane's temporary clones) made two of its mutants report SURVIVED with `[Errno 28] No space left on
  device`. It was stopped and is not used; the runner rule above came from it.
- Housekeeping finding: a completed harness run leaves its `/tmp/crd-harness.*` directory behind (96 after this
  campaign, a few MB in all). Some fixtures are moved after they are chmod 000, so the cleanup's restore misses them and
  `rmtree(..., ignore_errors=True)` leaves the tree. It affects no result. Fixed in round 2 (the director's condition):
  `restore_modes()` gives the owner every mode under the temporary tree before the rmtree, `cleanup-moved-lock` tests
  it, the harness prints `CLEANUP: removed` or `CLEANUP: LEFTOVER`, and the runner fails on any leftover.

**v1 receipts** (superseded by v1.1; kept as the record of what run 1 launched), both at head `b922455a`, run from a
separate clean worktree under nice 10 with threads 1 (head unchanged and tree clean at the end, 2026-12-04T00:01:51Z):
- `receipts/harness-v1.txt` (`f841ad81…`): CASES 112 PASS 112 FAIL 0, RC=0.
- `receipts/mutants-v1.txt` (`6585c910…`): baseline 112 all PASS; MUTANTS 91; not killed by their target: 0; anchor
  errors: 0; RC=0.

**Read 1** (`reads/crd-1/`): codex-school2 NOT READY, Grok READY. The readers were codex-school2 and Grok rather than
CR-3's codex-school and agy, per Joseph's 12-03 change, relayed by the director. The director ruled on
`DISPOSITIONS.md`: C1 and C2 accepted as L8 and L9; C3 reworded; the connector points stand as ruled in package (a);
D2 accepted (staging, below). Because one reader said NOT READY, one delta-only closure check by codex-school2 followed
(`reads/crd-1c/`). It found "README.diff: MATCHES RULINGS" and "VERDICT: NOT CLOSED". The director ruled:
- points 35 and 37 are answered by files outside the delta (`mutants-crd.py:13-21`; there is no CR in the compared
  files);
- 24, 41, 42 and the labels are fixed in wording (above, and `reads/crd-1/DISPOSITIONS-ADDENDUM-1.md`);
- 21, 25, 27–32 and 36 are L10;
- 39 is cov2d's fence step.
There is no second codex round: the director's read of this doc commit closes the review.

**Staging the run record (D2).** Only an explicit allowlist is staged: SHA256SUMS and the files it lists, connect.log,
and the exit line. Never `quarantine-do-not-read/`; never `listing.*` from an INVALID or refused run; and from an OUT
holding `INVALID-DO-NOT-READ`, nothing beyond its SHA256SUMS-listed files. Any INVALID or refused run goes to cov2d and
the director before anything else is done with it (V3E §1 escalation).

**v1 ran once** (run 1, 12-04, under the conditions above: `run-1/`). **v1.1 runs only after** (the director,
2026-12-04):
- the director has the v1.1 shas;
- the full v1.1 receipts;
- one delta-only read by codex-school2 on the v1.1 diff;
- the director's read;
- cov2d's fence on the new path list (with `GENIE-Generator/` in every candidate and count path) and a fresh ack;
- the director's GO.

The command:
`caffeinate -i bash connect-crd.sh <sha256 of crd-remote.py named in the GO> <parent dir>`. That is one login-node ssh.
The record is committed before it is read, and then Addendum 1's installed side is filled.

**v1.1 ran once** (run 2, 2026-12-05, bound at M `dcd52d95` by `DECISION-20261205-fdbias-cardread-v11-bound.md`,
under every condition above: `run-2/`): `CRD-EXIT rc=0 transcript=VALID verdict=PASS err-bytes=0`. All six
cards (three per prof flavour) equal the tag's, with COUNT 2 in each flavour. The director ruled Addendum 1's
installed side ESTABLISHED for these three cards (`../ADDENDUM-1-DRAFT-20261202.md`). No relaunch.
