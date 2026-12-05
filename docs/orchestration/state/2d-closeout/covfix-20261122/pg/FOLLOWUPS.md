# COVFIX PG follow-ups (not blocking)

The current list. Each item was ruled non-blocking under the director's rule: blocking means a false STOP of a
correct run, or a gate that can miss something correct producers really emit. The source of each item is named.

## From round 19's reads (delta-read-r19/; the director, 2026-12-05)

- **A gst's branch types and layout (candidate round 20).** root_schema's keys pin the branch names, and its
  streamers the ROOT classes, but a leaf's type and shape live in the TTree object: `iev/I` against `iev/D`, or
  `pdgf[nf]/I` against `pdgf/I`, give equal keys and streamers. codex-school2: "Equal keys and streamer lists do not
  establish equal branch schemas ... This branch-layout blind spot also existed with the old StreamerInfo hash."
  agy (gemini-4-hydrogen-high): "Different branch types/layouts can produce identical root_schema". Not a seed channel
  (each gst is leak-scanned). The fix: a leaf signature (branch name, leaf type code, shape) parsed from the TTree
  object, names and codes only, with real-bytes fixtures.
- **The runner's twin of M74 (from x19; the director, 2026-12-05).** pg-replay-g2111a.py's root_ok holds the same
  `_schema_ok(v.get("schema"))` check on a deleted gst as the launcher's (M74, "r4: the deleted gst's schema"), but
  install/mutants.py has no mutant on the runner's line. Add one, with the test case that kills it.

## From round 18's reads (delta-read-r18/grok-18b/grok-18b-report.txt; the director, 2026-12-04)

- **execveat's pathname by position.** `parse_trace` takes an exec's path, and round 18b's `path_cut`, from the
  first quoted string. A quoted dirfd annotation before the pathname (a `-y`-style `3<"…">`) would supply both. It is
  unreachable as pinned (RULINGS-A2.md, round 18b, by design): make-flux's trace argv (run_gevgen_v3.sh:35, in the
  sha-pinned deploy) has no -y, -yy or -s, so a dirfd prints as an integer or AT_FDCWD. Due if that argv ever changes:
  take the PATH_ARG-th quoted string for both.
- **Round 18b's test gaps** (Grok Q4; no code gap). (a) No test cuts an execveat pathname, so a mutant that sets
  `path_cut` False for execveat survives. (b) No test passes bytes as a problem (a decode mutant survives). (c) The
  unlisted mode names are not identity-checked against READS_SUMMARY_NAMES. (d) The SUMMARY regex is built from
  READS_CLASSES itself, so a widened set widens the test; it needs a literal list. Due at pg_verify.py's next byte
  change, with mutants for (a)–(c).

## From B1's receipt (probe/pg-probe.out at 040b3c70; the director, 2026-11-26)

- **The strace self-test's temp directory.** `strace_self_test` removes its `/tmp/pgst*` directory with
  `shutil.rmtree(d, ignore_errors=True)`, and the receipt records no check that it is gone (the gpg homedir's
  absence is recorded). The director accepted B1 as run: the directory held a 3-byte test file and a 6-line trace,
  mode 700 on tmpfs, with no secret and no seed. Deferred to the probe's next byte change: lstat the directory after
  removal, record `selftest_dir_removed`, and STOP if it remains.

## From round 6's confirm read (delta-read-r6/confirm/DISPOSITIONS.md; the director, 2026-11-26)

- **Codex 4: the 4 bytes after a whole freed record.** If no freed record follows, the header search starts 4 bytes
  late. In ROOT's layout every record or gap in a free gap starts with its own 4-byte length, so no block header can
  begin there. Deferred: search from the record's end when the next one does not parse.
- **Codex 6: the order of K1's walks.** Explicit and basename probes are split without regard to trace order, and
  the explicit walk's phase is applied first. GENIE's real order passes. Deferred: consume the walks in trace order
  and apply the pid's phase at each completed walk.
- **Codex 7: a tuned walk with no read.** It never binds the pid, so a later untuned read can pass. Only a wrong
  producer emits this. Deferred: let walks that end without a read bind the phase.
- **Codex 8: the drain's deadline.** Quiet can be accepted up to one poll past 30 s (two empty scans are still
  required). A process that forks and exits between enumeration and inspection on two polls in a row escapes any
  snapshot scan; that is C10's containment. After a quiesce STOP the runner still sweeps W1's public-seed files.
  Deferred: check the deadline before accepting quiet.
- **Codex 9: a write through a pre-existing link in W, unlinked before verification.** Links made during the run
  are STOPs (B10). This is C10's enforcement at execution, with a checklist row that W's staged inputs hold no
  links.
- **Codex 11: nested bash subscripts** (`TUNE[1+arr[0]]=x`) escape F12's pattern. The wrapper's bytes are fixed by
  its sha (5c3fd520…). Deferred: parse assignments, or refuse forms the pattern does not cover.

## From round 5's confirm read (delta-read-r5/confirm/DISPOSITIONS.md; the director, 2026-11-25)

- **K5 (F7): a duplicated zip member name.** `_members` reads each name in `namelist()`, so a name stored twice is
  read twice as its last member. numpy and gzip never write such files, and every published file is ours. Deferred:
  iterate `infolist()` and STOP on a duplicate name. Also deferred: requiring gzip magic for `.gz` and zip magic for
  `.npz`.
- **K10 (F11): an XML comment inside a spline's knot.** ElementTree joins `1<!-- c -->2` into one value, while
  GENIE's libxml2 reader sees two text nodes. The source splines are pinned CVMFS files, hashed at both ends (Q1(c)),
  so a comment there is already a hash STOP. Deferred: keep comments in the parse and STOP on one inside a spline.
- **F9 (B8): record each gated link's resolved target with the trace receipt** and compare it at the revision
  check. Today `pin_hash` checks every manifest link's target at both ends, and that covers it.

## From round 5's delta reads (delta-read-r5/DISPOSITIONS.md)

- C2: bind the traced launch's own environment, not the setup's GXMLPATH. pg_generate refuses GXMLPATHS and
  GALGCONF, and every launch inherits its shell.
- C11:
  - Bind each role to its exec epoch.
  - Allow dirfd-relative lookups and track cwd per process. Today these STOP, which fails closed. Round 9 (the
    director's ruling, 2026-11-27) made a chdir to the launch cwd a no-op and left the rest here: full per-process
    tracking needs clone, clone3, fork and vfork in run_gevgen_v3.sh's trace set, which moves its pin (5c3fd520…).
  - Replace `ROOT_GENIE_LIB` with a list (S9: it matches libEGL and misses libGenVector). The proposal is to
    allowlist the system-directory libraries B3 observes, confirmed with root-schemas.json.
- C6: compare parsed TTree branch and leaf declarations.
- C10: enforce writes at execution (Landlock or a mount namespace). strace only verifies.
- C12: interaction strings in the coverage log carry no tune identity. The coverage run's argv and its spline read
  bind the tune.
- S9, S11 (a symlinked directory in W refused at publish), S12 (cosmetic).
- Round 10, the replay's pass path deletes the coverage logs (D5, `delete_events`) before replay.json is written. A
  STOP after that point keeps the coverage checks' results, but no records unless the runner's flag is set.

