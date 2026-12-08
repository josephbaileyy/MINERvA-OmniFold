# B rev 2: dispositions of the codex-school read (report-codex.txt, VERDICT: REVISE)

**The read.** codex-school, gpt-6.2-sol, effort high, read-only sandbox, packet copies only, 2026-12-07T23:58:08Z to
2026-12-08T00:00:34Z. The packet held rev 1: script 8af019ff, launcher 857280ab.

**What it is answered by.** Rev 2: script e80c8332, launcher 741fe366, and the fence, tests and mutants in this
folder.

**Threat model (unchanged from set 1, which the director accepted and which ran).** DEST is a new directory under
cov2d's own project-disk area. Only this script writes there, and only on a director GO inside cov2d's held window. The
sources are cov2d's own files on pscratch. The design defends against:
- cov2d's own instances, two at once (a dropped session, a re-launch);
- crashes and drops at any step;
- a source changed by anything.
It does not defend against a hostile process running as cov2d's own uid inside DEST. That process could do anything
cov2d can, including editing the records. Where a check against such races was cheap, rev 2 adds it anyway.

## BLOCKER 1: the linked file can differ from the hashed one; a subdirectory swapped for a symlink

- **Fixed for the partial.** Its (dev, ino) is taken by fstat of the descriptor that wrote it. Before the link, the
  lstat of the partial must have that identity and be a regular file. After the link, the final must have it too.
  Either mismatch is rc 1, "a human looks". The test is `partial-swapped`: the partial is replaced by another file with
  the same bytes before the link, giving rc 1 and no final. The mutants are part-id-before-link (killed) and
  part-id-after-link (a backstop; see the mutant receipt).
- **Declared for directories.** A subdirectory of DEST replaced by a symlink after its check needs a writer inside
  cov2d's own fresh DEST: see the threat model. The subdirectories are checked under the lock, both before either is
  made.

## BLOCKER 2: the launcher sends bytes other than those hashed; leftover lock; two launches; the cert; check-only

- **Fixed.** The launcher copies the script to a private `mktemp` snapshot, hashes the snapshot against SCRIPT_SHA, and
  ssh reads the snapshot. A trap removes it on exit.
  - The test: the fake pmset, which runs after the hash, rewrites the script on disk, and ssh still receives the hashed
    bytes.
  - The mutants: snapshot-sent, snapshot-hashed, snapshot-removed.
- **Fixed.** ssh is pinned with `-o ProxyJump=none -o ProxyCommand=none -o ForwardAgent=no -o CertificateFile="$CERT"`,
  so the cert the gate reads is the cert offered. `ssh -G` (no connection made) resolves identityfile ~/.ssh/nersc,
  the gated certificatefile, forwardagent no, and no proxy. The test asserts all four options. There are four mutants.
- **Declared.** The window lock is written and removed only by cov2d's guard and release scripts. A launch runs once,
  by hand, inside a held window, and a second instance is refused by the remote lock. If that lock is not honoured, the
  set-1 construction (own partials, link, never rename) keeps it safe. `--check-only` exits before any connect by
  design: that is its purpose.

## BLOCKER 3: the fence

- **Fixed.** A protected-path JSON at M that does not parse now FAILS the fence (gate "unparsed protected-path json at
  M").
- **Fixed.** The connect line, the ssh option pins and the snapshot lines are pinned exactly.
- **Fixed (the hard link).** On resume, a final and its record must each have nlink 1, so a planted hard link to any
  other file is refused before it is read. There are two tests and two mutants.
- **Declared: local paths.** The local paths are the window lock, the cert, pmset and OUT. They are on the laptop, and
  the 36 and the union are all NERSC paths, so no local path can relate to one.
- **Declared: the fence checks text.** It checks the reviewed script and launcher at their pinned shas. A different
  script is a different sha: it fails the launcher's pin and needs a new GO. The fence is not a sandbox.
- **Declared: SSH configuration adding a jump host.** This is now closed by `ProxyJump=none` and `ProxyCommand=none`.

## MAJOR: losing-record race with an ineffective lock and a replaced source; resume-skip against a cached key

- **Fixed (the cached key).** On resume, the source is lstat'ed afresh and must equal pass 1's key before the skip. The
  test: a hook changes the source's ctime after pass 1, giving rc 1 "changed since pass 1" and no resume-skip for it.
  The mutant is resume-fresh.
- **Declared (the race).** It needs three things at once: the lock not honoured, a second cov2d instance running at the
  same time, and the source replaced by identical bytes with a new inode during the copy. The worst case is a later
  verification run that refuses ("a human looks"). No wrong bytes get a final name: payload publication stays gated on
  source == pin == CFS.

## MAJOR: the manifest colliding with its own sidecars

- **Fixed.** At load, no row's name may end in `.sha256` or contain `.partial` or `.tmp.`. There are three load-time
  tests, and the mutant is sidecar-names.

## MAJOR: an unbounded streaming write

- **Fixed.** The copy loop refuses before writing any byte past the pinned size, so the partial never exceeds the pin.
  The test: a source grows after the open, giving rc 1 "grew during the read" and a partial no larger than the pin. The
  mutant is grow-bound.

## MAJOR: a FIFO swapped in between lstat and open

- **Fixed.** The source, hash and record opens are `O_NONBLOCK`. On a regular file this has no effect. A FIFO opens
  without blocking, and the fstat check that follows refuses it. The three mutants are declared as backstops: the swap
  cannot be timed in a test, and lstat refuses a static FIFO first.

## MAJOR: false-confidence kills, and missing interleavings

- **Fixed.** Every mutant is now checked for validity (Python compile, `bash -n`) before it runs, and an invalid one is
  refused, not counted.
  - subdir-before-lock now swaps the whole lock block with the whole subdirectory block, cut from the script itself.
  - key-ctime replaces ctime with 0, which keeps the record format.
  - pin-before-link, a duplicate of pin-copy, is dropped.
  - The two link-block mutants are rebuilt from the script's current text.
- **Fixed.** The fake ssh counts its invocations; the happy launch asserts exactly one. The resume-refusal helper now
  requires every file present before the rerun to still exist, with its bytes.
- **Added:** the growth, partial-swap, resume-freshness and hard-link cases above.
- **Declared:** a crash injected exactly at the record rename or the link. Its end states are the ones set 1's README
  lists: an orphan record without a final is replaced by the next copy, and a final without a record refuses on rerun
  (tested).
- **Declared:** `NOATIME = 0` in the local fixture. macOS has no O_NOATIME. Linux behaviour is covered by the static
  check of the open flags and by set 1's run, which reported `atime_moved=0` over 12 files.

## MINOR: a flaky corruption byte; "nothing rewritten" overstated

- **Fixed.** The corruption flips one bit (XOR 1), so it always changes the byte.
- **Fixed.** The verification-launch case now asserts that every final and record keeps its inode and mtime_ns, and
  that SOURCE.SHA256SUMS is rewritten with the same bytes.

## The delta from set 1 (the reader's list)

These are all intended, and listed in the README:
- mtime_ns in place of seconds;
- the cert gate at 5400 s (the 3900 s wall plus margin, against set 1's 7500 + 1500);
- relative paths in log fields and SOURCE.SHA256SUMS (two subdirectories);
- the test's two-record provenance check.
