# PG rehearsal checklist: what the first real run's log must answer

<!-- absence-ok: "untested", "cannot" and "no line" here describe this host's test coverage and how to read a log, not a claim that a result does not exist -->

The director (2026-11-25) accepted two guards that this host cannot exercise, on condition that the first real run
shows whether each fired or was needed. Both log a count-only line to pg_generate.sh's stdout, which holds no seed and
no path under W. Read that stdout after the rehearsal and record each answer here, with the run's head sha.

| guard | code | log line if it fired | if no line |
|---|---|---|---|
| A job reaped only once it is dead (one in uninterruptible sleep cannot hang the cleanup) | `kill_tree` | `[pg] cleanup: a job is left unreaped, still alive after KILL`, and before it `[pg] cleanup: <n> processes of a tree outlived KILL by 15 s` | every tree ended within 15 s of KILL; the guard was not needed |
| The 30 s poll after KILL in the drain (`pg_verify.py drain`, the generation's session) | `drain` | `[pg] cleanup: <n> processes outlived their trees`, then `the survivors ended after <i> polls (0.5 s each, 30 s at most)` or `<n> survivors still alive 30 s after KILL` (a STOP) | no survivor outlived its tree; the poll was not needed |
| A process outside the run with its cwd in W (round 5) | `drain` | `[pg] cleanup: <n> processes outside this run have a cwd in W (not killed)` (a STOP) | none was there |
| Quiet means two empty scans in a row (round 6, K7) | `drain` | the `<i>` in `the survivors ended after <i> polls` includes the confirming scan | n/a |

For each line, record the step it follows (`[pg] ...: pass` or STOP), and for the poll, the `<i>` at which the
survivors ended.
On this host, `test_an_orphan_that_left_w_is_killed_by_its_group` exercises the drain's first two lines, and
`test_a_process_outside_the_run_with_its_cwd_in_w_stops_and_lives` the third row. `Round5Drain` exercises the 30 s
deadline with a simulated clock. The first row, and the 30 s STOP on a real kernel, are not exercised here.

Also record, from `W/out/node_check.json` (C3 and Q2, a record and never a gate): `hidepid`, `slurm_job`,
`all_cpus_allocated`, `other_user_processes`, `core_pattern` and `core_limit` (the job's, 0 after `ulimit -c 0`).
From `W/out/pin_hash_start.json` and `pin_hash_end.json` (Q1): `files`, `links` and `pass`.

| run | head | kill_tree | drain poll | node_check |
|---|---|---|---|---|
| (rehearsal) | | | | |

**B3 (round 6), from `run/deleted.json` and the driver's log:**
- `[replay] t0's GHEP removed by the wrapper: pass`.
- For each coverage GHEP: `decoded.hits` (expected to include `int32-object` or `inflated`), `bytes_inflated`, and
  `codecs`. GENIE writes its run number (the public seed, as Long_t) in `NtpMCTreeHeader`, the first key after the
  file's own (NtpWriter.cxx:117). Since round 7 the fixtures do the same, in both a stored and a compressed form.
  Whether the real GHEP stores the public seed (its run number) in decoded bytes is not confirmed on this host. If
  it does not, both validators STOP with "the control's seed was not found decoded", and the control must be
  redesigned before the generation.
- **Round 7 (R1), for the director's decision:** each coverage GHEP's `decoded.seed_objects`, as it stands. Expected:
  `genie::NtpMCTreeHeader`, with `inflated` false if ROOT stored the header verbatim (it compresses only objects of
  more than 256 bytes), or true if it compressed it. The director decides from this record whether a compressed
  witness is needed.
- The node runner's `quiesced` (expected 0) and `quiet` (expected true).

**Round 7 (round 6's confirm read, the director's ruling of 2026-11-26), on the node, before B3:**
- R4: `import zstandard, lz4.block, xxhash` exits 0 under both interpreters that run pg_lib's scan: B3's deletion
  helper (`/usr/bin/python3.11 -I`) and production's publish (`python3` after `source setup_salloc_env.sh`, the
  analysis environment). If it fails, a ZSTD or LZ4 block in any ROOT output that interpreter scans is a STOP
  (`root-codec-unavailable`). Record the three versions under each.
- Codex 9 (a follow-up, C10): W's staged inputs hold no symbolic links. Record the output of `find W -type l`, run
  after staging and before the run (expected empty).

| item | expected | recorded |
|---|---|---|
| `import zstandard, lz4.block, xxhash` (`/usr/bin/python3.11 -I`) | exit 0, with versions | |
| `import zstandard, lz4.block, xxhash` (the analysis environment's `python3`) | exit 0, with versions | |
| `find W -type l` after staging | empty | |
| each coverage GHEP's `seed_objects` | `genie::NtpMCTreeHeader`, `inflated` true or false | run 13 (receipt d2fffb30, 1d76c064): both slots `genie::NtpMCTreeHeader`, inflated true, kinds `int32-object` and `inflated`; hits bytes, inflated, int32-object, path |

**Round 8 (B3 run 2's exe-check STOP; the director's rulings, 2026-11-26): the compat-lib shim.**
- **The home-filesystem risk.** libxxhash.so.0, which ROOT's libCore.so needs, has no provider on the node's system or on
  CVMFS (install/b3-diag/b3-xxhash.out). It is pinned at the analysis conda env's real file
  `/global/u2/j/josephrb/.conda/envs/root_6_28/lib/libxxhash.so.0.8.2` (sha256 69468b35…). That file is on home, not
  revision-tracked, and `conda` can change it. A change before or during a run fails closed, at pin-hash's start or
  end. No other lane is known to write to root_6_28; one that does must say so before the generation.
- Record from each run: `pin_hash_start.json` and `pin_hash_end.json` with the three shim libraries hashed and
  matching, and `revision_start.json` and `revision_end.json`'s `repos` for minerva.opensciencegrid.org (baseline
  revision 2719, root hash aa0fa0c9…), with `revision_compare.json`'s `repos` entry.

| item | expected | recorded |
|---|---|---|
| the three shim libraries in pin-hash at start and end | each matching its pin | run 13 (receipt d2fffb30, 1d76c064): pin_hash_start.json and pin_hash_end.json true |
| minerva's revision at start and end | recorded; if changed, the pinned libraries re-hashed | |

**Round 9 (B3 run 3's graphs trace-check STOP; the director's rulings, 2026-11-27): ROOT's interpreter.**
- Record from each traced ROOT program's check: every exec's `bound_by`; the interpreter family's execs are children
  bound "interpreter pin", and no other process exits nonzero. Any `interp-*`, `exec-unbound`, `child-exit` or
  `dotdot-outside-roots` is a STOP to bring back, not to pin around.

| item | expected | recorded |
|---|---|---|
| graphs, coverage, gevgen and gntpc trace checks | pass; the family bound "interpreter pin", children only | run 13 (receipt d2fffb30, 1d76c064): all seven trace_check_*.json true (25 of 25 replay checks) |
| allowed '..' directories | only `/`, `/usr/include/bits`, `/usr/x86_64-suse-linux/lib`, probes or directory opens | |

**Round 10 (B3 run 4's coverage STOP; Joseph's decision, 2026-11-27): D3′(ii) on the flux path, validated in run 10.**
- B3 run 5 (receipt 107d93c9) STOPped at slot 1's coverage on GENIE's real YES/NO, which round 11 fixes. The
  validation moves to run 6.
- B3 run 6 (receipt bae90a96) STOPped at slot 1's coverage. Both drivers' create records were refused, so the scan
  stayed in the configure phase. Round 12 keeps such records whole and names them (`coverage-create`). The
  validation moves to run 7.
- B3 run 7 (receipt 26e635a2) STOPped the same way, now named: `coverage-create`, one line. The records were refused
  on TEXT: GENIE writes `f(logE) in E`, one `)` (b3-run7-kept.out, 6347c582). Round 13 fixes the pattern, builds
  check_sources' samples from the tag's pieces, and keeps an absolute path only if it is `--reduced`. The validation
  moves to run 8.
- B3 run 8 (receipt 4946f2f8) passed the remote replay whole: both slots' coverage with no problem, create read as
  `create`. The runner then STOPped at `replay-record`: its PINNED_BY and BOUND_BY lacked trace_check's "library pin"
  and "interpreter pin". Round 14 takes the words from pg_verify; run 8's deleted.json (b3-run8-deleted.out) gives no
  deleted-record problem. The validation moves to run 9.
- B3 run 9 (receipt 856eb6c1) has NO VERDICT: the laptop slept with its lid closed at 18:22:00Z and the ssh channel
  died. Two read-only fetches (b3-run9-state.out, b3-run9-state2.out) show the runner never reached its mkdir, so
  nothing of run 9 is on /pscratch. Round 15 adds stage markers, a 60 s cap on identity()'s isdir checks, an ssh
  keepalive and a fail-closed awake check. The validation moves to run 10.
- B3 run 10 (receipt c20cc3ef, 2026-12-02) passed: verdict GO, stops [], the replay's 24 checks true, and both slots'
  kept coverage records with no problem (slot 1: 78523 records, a6d441a2; slot 2: 76987, fffd1136). Left on the gate:
  the director's read of the kept records. They were fetched once on 2026-12-02 (b3-run10-kept.out, a27ea5d1,
  commit 89f3ced2); both bodies match a6d441a2 and fffd1136 by computed sha and length.
  The director's read of the kept records: done 2026-12-02 (SATISFIED; RULINGS-A2 round 15). The IntLst lines stay
  an open diagnostic, captured the next time a PG log is fetched for its own reasons. Sealing stays Joseph's act.
- B3 runs 11 and 12 STOPped at make-flux's reads (rounds 17 and 18). B3 run 13 (receipt d2fffb30, commit 1d76c064,
  2026-12-05, deploy 251d2a66, runner 30732966) passed: verdict GO, stops [], the replay's 25 checks true, both slots'
  kept coverage records with no problem (slot 1: 78523 records, slot 2: 76987). Its kept records were not fetched.
- Record from coverage_check.json and coverage_check_slot2.json, and from both coverage_kept.json files (kept on
  every exit under the runner's flag). The rule gates the sealed G only after run 10 has passed on both tunes and the
  director has read the kept records.
- Round 11: every record type seen on real bytes, each with at least one real record (`check`, `found` YES, `get`,
  `configure`, `create`, `sum`, `compute`, `xsec`, `sumxsec`). This closes PATTERNS.md's "not checked against real
  bytes". Run 6 saw every type but `create` on slot 1's real bytes (test_b3_run6_real_records_…).
- Round 12: the kept file holds every unrecognized GEVGDriver and XSecSplLst record whole. Record the create
  record's real bytes from it, and confirm no `coverage-create` problem on either slot.
- Round 13: both slots' create records read as `create` (one `)`); no `keep-path` problem, and the only absolute path
  in either kept file is that slot's own `--reduced`.
- Round 14: no `replay-record` or `deleted-record` problem; every `pinned_by` and `bound_by` word in replay.json is one
  of pg_verify's TRACE_PINNED_BY and TRACE_BOUND_BY.
- Round 15: the receipt holds the three markers in order (`stdin-read`, `identity pass`, `archive-sha ok`), its
  `# awake:` line, and `# last marker:`; no `identity` Stop.
- Round 16: reads_check_makeflux.json passes (n_unlisted 0, no problem), and its failed_outside count and sample are
  recorded; the flux record's `path` fields under W read `${W}/...`; cov2d confirms FLUXU's atime did not move.
- Rounds 17 and 17b: reads_check_makeflux.json passes with `--code-root` the run's verified deploy (no problem: no
  write under it, no `code-root`, `pseudo-alias`, `symlink` or `unresolved` problem); the only non-zero child exit is
  ldd's `/lib/ld-linux.so.2 --verify` probe; the /global/u1/j/josephrb row is stat only.

| item | expected | recorded |
|---|---|---|
| slot 1 (G21_11a_00_000) and slot 2 (G18_02a_00_000) coverage checks | pass: per pair one driver, its inventory found and in the reduced spline, one sum spline of N blocks | run 13 (receipt d2fffb30, 1d76c064): coverage_check.json and coverage_check_slot2.json true |
| each driver's N ("using N knots") | the same for every pair (GMCJDriver.cxx:467 sets 100) | |
| inventory size per pair, both tunes | recorded | |
| kept records, both slots | 0600, their sha in deleted.json, the other records' counts by stream | run 13 (receipt d2fffb30, 1d76c064): slot 1 78523 records, slot 2 76987, problems [] each; shas in deleted (not fetched) |
| records of other streams inside a sum spline | none (each a STOP) | |
| the coverage log's bytes and lines | measured (DESIGN §3, cost) | |
| each record type on real bytes, both tunes (round 11) | every type of PATTERNS.md §A present, each typed by its pattern; the records of other streams counted | |
| unrecognized GEVGDriver and XSecSplLst records, both slots (round 12) | kept whole as `unrecognized`, counted; none of them CreateXSecSumSpline (`coverage-create` absent) | |
| absolute paths in the kept text, both slots (round 13) | exactly the slot's own `--reduced` (XSecSplLst LoadFromXml :395); no `keep-path` problem | |
| pinned_by and bound_by words in replay.json (round 14) | each one of pg_verify's TRACE_PINNED_BY / TRACE_BOUND_BY; no `replay-record` problem | |
| stage markers and the awake line in the receipt (round 15) | `PG-MARK stdin-read`, `identity pass`, `archive-sha ok` in order, each with t and utc; `# awake:` names the method; `# last marker:` set | run 13 (receipt d2fffb30, 1d76c064): the three markers in order (02:55:03Z); `# awake: macOS on AC power, under caffeinate -dims`; last marker archive-sha ok |
| make-flux's reads (round 16) | reads_check_makeflux.json pass, n_unlisted 0; failed_outside recorded; FLUXU's atime unmoved (cov2d) | run 13 (receipt d2fffb30, 1d76c064): pass, n_unlisted 0, failed_outside 2224; cov2d's END audit: no receipt path equal to or under a protected path |
| make-flux's code root and child exits (rounds 17, 17b) | pass with `--code-root` the verified deploy; no write under it; no `code-root`, `pseudo-alias`, `symlink` or `unresolved` problem; only the ldd --verify exit 1 | run 13 (receipt d2fffb30, 1d76c064): pass, problems=0 |
| ldd's probe and the summary line (rounds 18, 18b) | the probe's sole exec is /lib/ld-linux.so.2 with argv[0] that same path, argv[1] --verify, none cut, exit 1; exactly one `[replay] reads-check:` line in driver_lines, with only fixed words, closed class names and integers || run 13 (receipt d2fffb30, 1d76c064): `[replay] reads-check: pass=true problems=0 classes n_unlisted=0 failed_outside=2224`, one line |
| each coverage run's stderr (gevgen.err) | its sha256, bytes, and lines by ROOT's message forms; no GENIE record in it | |

