# Round 11: every text pattern pg_verify matches, from its producer down to the literal bytes

The director ruled this on 2026-11-28, after B3 run 5 (receipt `install/pg-replay-g2111a.py.run5.out`, sha256
`107d93c99382f92288cd740f37e0078b8482bfe234d997b1f399be36b6f3107a`).

Run 5 STOPped on real GENIE output. The coverage parser expected `Spline found?....Y|N`, but GENIE writes
`"Spline found?...." << utils::print::BoolAsYNString(exists)` (XSecSplineList.cxx:115-116), and `BoolAsYNString` returns
`"YES"` or `"NO"` (PrintUtils.cxx:108-112). I had read the `<<` line without opening the helper. The design note, the
fixtures, the mutants and both independent reads all carried the same wrong literal, so they agreed with the error.

This table lists, for every pattern pg_verify matches:
- the source line that writes the text;
- every helper that line calls, opened to its literal text;
- the real bytes already committed that it was checked against.

`check_sources.py` checks each GENIE citation against the tag tarball, then each pattern against its source's exact text
and against the committed real bytes. Its output is `check_sources.out` (92 ok, 0 FAIL, "pass"). The tarball is
`https://codeload.github.com/GENIE-MC/Generator/tar.gz/refs/tags/R-3_04_00`, sha256
`72cf8a119cc59d03763b11afad1a82c0974a06677bf1c154b7c2a90d9f1529c1`; it is read in memory and never extracted.

GENIE paths below are under `Generator-R-3_04_00/src/`.

## A. GENIE's log: coverage-log and coverage-keep

| pattern | written by | helpers, opened to the literal | real bytes |
|---|---|---|---|
| `GENIE_RECORD`: `<secs> <PRIO> <stream> <ndc>: [n\|s] <where (line)> : text` | `Framework/Messenger/Messenger.cxx:62` sends every record to `cout` through one OstreamAppender; `:68` sets BasicLayout (SimpleLayout only if `GMSGLAYOUT=SIMPLE`, `:63`); `:74` adds it to root | SLOG: `<< priority << "[s] <" << __FUNCTION__ << " (" << __LINE__ << ")> : "` (`Messenger.h:84-87`). LOG: `"[n] <" << __FILE__ << "::" << __FUNCTION__ << …` (`:96-99`). BasicLayout's own text is log4cpp's, not GENIE's: there is no source line for it in this tree, so its evidence is the real bytes | b3-run4-diag3.out: all 39 committed records match (check_sources §3); six of them are copied into `test_real_genie_records_from_b3_run4_diag3` |
| `check`: `Checking for spline: (\S+) in tune: (\S+)` | `Framework/Utils/XSecSplineList.cxx:103-104`, SLOG XSecSplLst DEBUG | the key is BuildSplineKey, `alg->Id().Name() + "/" + Config() + "/" + interaction->AsString()` (`:541-545`). `Interaction::AsString` (`Framework/Interaction/Interaction.cxx:246-285`) is `"nu:"` N `";tgt:"` N `";"` [`"N:"` N `";"`] [`"q:"` N `(s)\|(v)` `";"`] `"proc:"` InteractionType `","` ScatteringType `";"` [XclsTag `";"`]. `InteractionType::AsString` (e.g. `"Weak[CC]"`, InteractionType.h:59) and `ScatteringType::AsString` (`"QES"`, ScatteringType.h:69) hold no space, except kScUnknown's `"Uknown to GENIE"` (`:68`), which `\S+` refuses, a STOP | run 5's receipt: its coverage-damage problems quote keys this pattern extracted from real records, e.g. `genie::AhrensNCELPXSec/Default/nu:14;tgt:1000010010;N:2212;proc:Weak[NC],QES;` |
| `found`: `Spline found\?\.\.\.\.(YES\|NO)` (round 11; was `([YN])`) | `XSecSplineList.cxx:115-116`, SLOG XSecSplLst DEBUG | `utils::print::BoolAsYNString` (`Framework/Utils/PrintUtils.cxx:108-112`): `if(b) return "YES"; else return "NO";` | run 5: every real found record failed the old `[YN]` pattern (the STOP). No real found record is committed; run 6 is the first test of the fix on real bytes |
| `get`: `Getting spline: (\S+) in tune: (\S+)` | `XSecSplineList.cxx:135-136`, SLOG XSecSplLst DEBUG | the key, as for `check` | none committed |
| `configure`: a NOTICE record, its text searched with `CONFIGURED` | `Framework/EventGen/GEVGDriver.cxx:149-156`: `mesg` = ``"Configuring event generation driver for initial state: `" << init_state.AsString() << "' using event generator list: `" << fEventGenList << "'."``, logged as `PrintFramedMesg(mesg.str(), 0, '*')` | `PrintFramedMesg` (`PrintUtils.cxx:164-177`): `"\n"` + `string(4+mesg.size(),'*')` + `"\n"` + `"  " + mesg + "  "` + `"\n"` + the frame. `InitialState::AsString` (`Framework/Interaction/InitialState.cxx:408-425`): `"nu-pdg:" << ProbePdg() << ";"` `"tgt-pdg:" << Tgt().Pdg() << ";"` (dark matter's `dm_mass:` is refused by `CONFIGURED`) | none committed; `configure()` in test_pg_verify now builds the frame exactly as PrintFramedMesg does |
| `create`: `Creating spline \(sum-xsec = f\(logE\)\) in E = \[\S+, \S+\] using (\d+) knots` | `GEVGDriver.cxx:449-451`, LOG INFO | `inlogE` is true from the only caller, `GMCJDriver.cxx:661` `CreateXSecSumSpline(fXSecSplineNbins,min,max,true)`; nk = `fXSecSplineNbins = 100` (`:467`); Emin and Emax go through ostream | none committed |
| `sum`: `Computing the cross section sum` | `GEVGDriver.cxx:378`, LOG DEBUG | none | none committed |
| `compute`: `Compute cross section for interaction: ?` + 1 continuation line | `GEVGDriver.cxx:398-399`, SLOG: `"Compute cross section for interaction: \n" << code` | `code` = `Interaction::AsString`, as above | none committed |
| `xsec`: empty first line + `XSEC_LINES` (`Interaction   = (\S+)`, `Cross Section (*interpolated*\|*computed*) = \S+ cm2`) | `GEVGDriver.cxx:419-423`, LOG DEBUG: `"\nInteraction   = " << code << "\nCross Section " << (fUseSplines ? "*interpolated*" : "*computed*") << " = " << xsec/cm2 << " cm2"` | `code`, as above | none committed |
| `sumxsec`: `SumXSec\(.*GeV\)(*interpolated*\|*computed*) = \S+ cm2` | `GEVGDriver.cxx:429-435`, LOG INFO | `PDGLibrary::Find(pdg)->GetName()` for the probe and target (`.*` accepts any name); `"E = " << nup4.Energy() << " GeV)"` | none committed |
| markers (anywhere, each a STOP) | `"You haven't loaded any splines"` GEVGDriver.cxx:454; `"Reverting back to not using splines"` :570; `"Need xsec spline for "` :646, `"The spline wasn't loaded at initialization"` :652, `"Spline was found"` :656 (CreateSplines); `"Spline requested while CurrentTune not set"` XSecSplineList.cxx:99, :131; `"No splines for tune "` :110, :142; `"Couldn't find spline: "` :150; `"*computed*"` GEVGDriver.cxx:422, :434 | literal text | none committed |
| `MESSENGER_LINES` (DEBUG for GEVGDriver and XSecSplLst) | the pinned Messenger_laconic.xml (`record/Messenger_laconic.xml`, LACONIC_SHA256), result pinned by MESSENGER_SHA256 | `Messenger.cxx:170-171` trims the msgstream; `PriorityFromString` (`:192-205`) takes `p.find("DEBUG")`, so `"DEBUG  "` parses | run 5's 61967 kept records include XSecSplLst DEBUG lookups, so the raise took effect on real GENIE |
| `ERR_KINDS` (`Warning in <`, `Error in <`, …): counts only, never a gate | ROOT's default error handler, `"<Level> in <<location>>: <msg>"` (ROOT, not in this tree) | none | b3-run4-diag3.out: the real `Warning in <TDirectoryFile::Append>: …` spliced into a record (`REAL_GENIE[5]`) |
| `_fields`, `_spline_keys` (`(?:^\|[;/])(nu\|tgt):([^;]+)`) | `Interaction::AsString`, as above; the reduced spline is GENIE's `<spline name="KEY" nknots=…>` XML | as above | the reduce check passed on the real G21_11a reduced spline in runs 3–5 |

## B. strace's output: trace-check

The patterns are `LINE`, `SYSCALL`, `RESUMED`, `QUOTED`, `RESULT`, `ARG`, `+++ exited with N +++`,
`+++ killed by SIG… +++`, `<unfinished ...>`, openat2's `flags=` and `resolve=`, and the probe-open regex.

- **Written by:** the pinned strace 5.14 (`/usr/bin/strace`, sha256 `2c77c18f…` in pg_pins.json; pg-probe.out), run as
  `-f -q -e trace=<the calls> -o <file>` (run_gevgen_v3.sh:34), at its default 32-character string limit
  (`STRACE_STRLEN`). strace's source isn't in the repo, so its format's evidence is real bytes.
- **Failure direction:** `parse_trace` fails closed. Any line it can't decode is an `undecodable` problem, so a pattern
  that missed a real line would have stopped the check.
- **Real bytes:**
  - B3 runs 4 and 5 passed the reduce, graphs and coverage trace checks on real traces.
  - Run 3's graphs trace-check STOP listed 365 problems by code (b3-run3-diag2.out), and none was `undecodable`.
  - b3-run3-diag2.out's 106 uncut, complete real lines decode with 0 problems (check_sources §3). Seven of them are
    copied into `test_real_strace_lines_from_b3_run3_diag2`.
  - No real gevgen or gntpc trace has been checked yet; run 6 is the first.

## C. Linux and the lane's own text

- **`/proc` text** (Linux, proc(5)). `/proc/<pid>/stat`'s state is the field after the last `)` (drain); `/proc/self/mounts`'
  fourth field and `hidepid=`, and `/proc/<pid>/status`'s `Uid:` (node_record, recorded and never a gate). The macOS
  branch (`ps -o pid=,stat=`, `lsof -Fpn`) is for the tests only.
- **`ROLE_OUTPUTS`: `gntp\.\d+\.ghep\.root`.** gevgen's default name is NtpWriter's `filename_prefix="gntp"`
  (NtpWriter.h:64) + `"." << fRunNu << "." << FilenameTag` + `".root"` (NtpWriter.cxx:138-147), and `FilenameTag(kNFGHEP)`
  is `"ghep"` (NtpMCFormat.h:59-60).
- **`argv_pairs`, `argv_problems`.** This lane's own run_gevgen_v3.sh (`gevgen_cmd`, `-p`, `-t`, the coverage and genie
  cases). These are our own bytes, pinned by sha and tested on the file itself.

## What is still not checked against real bytes

Nothing committed holds a real `check` record in full, nor any `found`, `get`, `configure`, `create`, `sum`, `compute`,
`xsec` or `sumxsec` record:
- runs 4 and 5 deleted the raw logs;
- run 5's kept records (61967, sha `5d56c10a…`) are on pscratch and won't be read: the director skipped session 2
  (b3-run5-kept.sh) on 2026-11-28.

Reading them would not have tested the patterns. The kept file holds only the records the old parser already
recognized, so re-matching them is circular. They could show real field values and ordering, but never a line the
patterns miss.

Those patterns rest on the source citations above. Run 6, which keeps both tunes' records, is the first real test of
`check`, `get`, `configure`, `create`, `sum`, `compute`, `xsec` and `sumxsec`, as well as `found`.
