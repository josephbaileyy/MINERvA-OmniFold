# Guard rev 11: dispositions of the r4 reads (final)

The director ruled on 2026-12-09 that r4's read is the LAST read. With a BLOCKER, the fix binds on the reader's own
reproduction as a test that must STOP, plus a killed mutant, with no further read; the MAJORs and MINORs are fixed in the
same commit and listed here.

Two reads of r4 (packet `~/second-reads/guard-rev11-r4-20261209/`):
- **codex-school (gpt-6.2-sol, high):** cut off before its report (rc 1, filtered). Its probes are in `codex.log`.
- **agy (gemini-4-hydrogen-high):** report `agy/out.txt`, verdict REVISE, no new BLOCKER. It also ran 10 wrapper
  mutants on 6 parallel workers beside the campaign; cov2d stopped that pool by PID at about 06:25Z (load 70).

Tests named here: `wl-harness-r11.sh` R13 cases, run by `wl-r11-run.sh` and `wl-harness.sh`; gate cases in
`test_rev11_helpers.py`. Mutants: `mutate_rev11_wrapper.py`. Final results: `baseline-final.txt` and
`mutants-*-final.txt`.

## BLOCKER (codex-school probes)

| Finding | Disposition | Test / mutant |
|---|---|---|
| The registry replaced by a directory while a guard runs: awk reads a directory as empty (rc 0), so the sum misses its reserves and a window is HELD (reproduction "registry-directory") | FIXED: `regular()` (absent, or a regular non-symlink file) for the ledger and the registry at the token check (exit 2), before the guard, and at the sum (exit 3) | R13m (MUST STOP; exit 3, no block), R13m2; mutants "sum: a non-regular ledger/registry not refused (the r4 BLOCKER)", "token check: …", "regular(): a directory counts as regular" |

## MAJOR and MINOR, codex-school probes

| Finding | Disposition | Test / mutant |
|---|---|---|
| Gate: options after a quoted `$( )` not read (`-p "$(printf 22)" -J jump`; the destination from `$( )`, then `-J`) | FIXED: `seg_end` tracks `( )` depth, so a `$( )` after the tool stays in its segment | STOP "options after a quoted $( )", "destination from a quoted $( ), then -J"; mutants "seg_end: no nesting depth", "seg_end: backslash escapes not skipped" |
| Gate: `-e` inside another option's value read as rsync's `-e` | FIXED: `rsync_rsh()` reads rsync's own words, and the LAST `-e`/`--rsh` wins | STOP "-e only inside another option's value", "the last -e wins", "-e, then a later --rsh= wins"; mutants "rsync: the first -e wins", "-e value read by a text search again", "--rsh= not read" |
| Gate: `scp -S /tmp/wrapper` passed (scp's `-S` names the program it runs) | FIXED: scp `-S` must name an ssh | STOP "scp -S names another program"; CLEAR "scp -S an ssh"; mutant "scp -S program not checked" |
| Gate: options after a redirect, after the host | FIXED (seg_end depth and redirect skip) | STOP "options after a redirect, after the host" |
| Gate, false STOPs: `User=alice\(test\)`, `rsync -ae`, `-e "'/a b/ssh' -S none"` | FIXED: escapes skipped in `segments`/`seg_end`; `-ae` clusters read; `-e` path `(?:.*/)?ssh` | CLEAR cases of the same names, plus "a lone escaped ) before the options" and "an escaped ( before a quoted word"; mutants "segments: backslash escapes not skipped", "rsync -e path back to TOOLP" |
| Gate: a `-Te` cluster (a value-taking option before `e`) | FIXED: unreadable, so unsafe | STOP "a cluster with a value option before e"; mutant "a value option before e in a cluster not checked" |
| Gate, false STOPs kept on purpose: a remote command quoted over several lines, `echo "$SSH"`, `"$SSH"` in the remote command, `"${SSH[1]}"`, a heredoc body | KEPT fail-closed. Each is rare, and the fence reads such launchers by hand. None occurs in the 188-launcher sweep's CLEAR set | STOP "kept: …" cases |
| Wrapper: a malformed TERMINAL row (`id:name trailing`) marked the job terminal | FIXED: `TERMS` grammar; any other TERMINAL row refuses | R13n; mutant "TERMINAL row grammar not checked" |
| Wrapper: OUTFILE read back by name after the inode check | FIXED: read once through fd 8 | R13o (the stat shim swaps OUTFILE right after the check); mutant "OUTFILE read back by name after the inode check" |
| Wrapper: a symlinked OUTFILE parent swapped mid-run | FIXED: OUTFILE rebased on the physical directory | R13p; mutant "OUTFILE not rebased on the physical directory" |
| Wrapper: a stray temp OUTFILE name left by a TERM after the link | FIXED: `on_exit` removes `$OTMP` | R13q; mutant "on_exit does not remove the temp OUTFILE name" |
| Wrapper: the watchdog's `sleep 120` outlived the wrapper (and held the probe pipe) | FIXED: the sleep is killed with the watchdog | declared ("checked by hand with pgrep": 0 orphan `sleep 120` after a harness run, 2026-12-09) |
| Release: a registry unreadable under the mutex | FIXED (r4 `reg_has` fails closed) and now tested write-only (0200), so only the read fails | R13r, R13h (0200 since final); mutants "reg_has: a registry read error taken as 'absent'", "already-registered id allowed" |
| Release: a non-regular registry | FIXED: `reg_has` requires a regular non-symlink file | R13u; mutants "release: a symlinked registry accepted", "release: registry under the mutex not checked as a regular file" |
| Sum: a malformed registry row appended mid-run | FIXED (r4 REGV at the sum) and now tested | R13s; mutant "sum: registry row grammar (REGV) not applied" |

## MAJOR and MINOR, agy read

| Finding (agy severity) | Disposition | Test / mutant |
|---|---|---|
| r3 #1 partly fixed / MINOR: the TERMINAL de-dup check ignored awk's status; a write-only ledger appended a duplicate TERMINAL row | FIXED: rc 0 = already, 1 = not yet, else refuse | R13t (no duplicate row); mutant "TERMINAL check: a ledger read error taken as 'not yet'" |
| MAJOR: `${SSH2}` / `${SSH_HOST}` matched as uses of `SSH` | FIXED: the braced reference must not continue the name | CLEAR "${SSH2}, a longer name …", "${SSH_HOST} as the host", "… in prose"; mutant "${NAME2} matched as ${NAME}" |
| MAJOR: `rsync --rsh "$RSH" -o -a` checked as an ssh use | FIXED: `--rsh` joins the test-operand exemption, like `-e` (the rsync branch judges it) | CLEAR "rsync --rsh "$RSH" with rsync's own -o / -S"; mutant "rsync --rsh "$RSH" checked as an ssh use" |
| MAJOR: `--` did not end ssh's options | FIXED: `--` ends options, as in OpenSSH (no re-parse after the host) | CLEAR "-- before the host", "-- after the host"; STOP "-- before the host: what follows is the command"; mutant "-- does not end ssh's options" |
| MAJOR: `SSH=("/usr/bin/ssh")` not a binding and flagged | FIXED: `(` may open a quoted element; the value is read from after the opener | CLEAR "an array of one quoted path"; mutants "quoted bindings not seen", "the binding value read from the tool, not after the opener" |
| MINOR: `-o` keywords with digits (`PKCS11Provider`) refused | FIXED | CLEAR "an -o keyword with a digit"; mutant "-o keyword without digits" |
| MAJOR fail-open: `SSH= ssh host` (and `env FOO= ssh`) read as a binding or a comparison | FIXED: whitespace only after an opener; a comparison is ` = ` / ` == ` / ` != ` | STOP "NAME= ssh …", "env FOO= ssh"; mutants "NAME= ssh read as a binding …", "NAME= ssh read as a comparison" |
| MAJOR fail-open: rsync checked only the first `-e` | FIXED (same as the codex probe: `rsync_rsh`, last wins) | as above |
| MAJOR fail-open: `blank()` did not track quotes inside `$( )` (`")"` ends it) | FIXED: quotes inside a quoted `$( )` are tracked | STOP "a ')' inside a quoted $( ) does not end it"; mutant "blank(): quotes inside a $( ) not tracked" |
| MAJOR fail-open: `<<<` and `>|` stopped the post-host scan | FIXED: REDIR covers `<<<`, `<<-`, `<>`, `>|`, `&>>`; `>|` is not a pipe cut | STOP "options after a here-string", "options after a >| redirect"; mutants "a here-string read as <<", ">| cut as a pipe in seg_end" |
| MAJOR fail-open: a quoted binding to a path with a space not tracked | FIXED: a quoted value may hold a path with spaces | STOP "a quoted binding to a path with a space"; mutant "a quoted binding path with a space not seen" |
| MINOR fail-open: `nohup`/`env`/`time` before a quoted tool | FIXED (QPRE) | STOP "nohup before a quoted tool"; mutant "nohup/env/time before a quoted tool not seen" |
| MINOR false STOP: a re-binding keeps the first unsafe value; an escaped quote inside a quoted binding | KEPT fail-closed (rare; the fence reads it by hand) | STOP "kept: a re-binding …", "kept: an escaped quote …" |
| §3 DECLARED: four reasons overstated ("not reproducible"); a PATH shim could reach them | REWORDED: each now says it is shim-reachable, not run by this harness, and read in the review | `DECLARED` in the driver |
| §4: reg_has mutant survived (R13h used chmod 000, so the append failed too) | FIXED: R13h and R13r use 0200 | killed in the final run |
| §4: sum REGV removal survived | FIXED: R13s | mutant "sum: registry row grammar (REGV) not applied" |
| §4: out_same `! -L`; `>&7` writes | DECLARED equivalent: macOS `stat -f %i` reports a symlink's own inode (checked); a write by name either lands in fd 7's inode, or out_same refuses, or the fd 8 read lacks GUARD CLEAR | `DECLARED` |
| §4: `[ -L ]` on the ledger/registry had no test <!-- absence-ok: a reader's test-coverage finding, not a claim that a result is absent --> | FIXED: R13u (symlink, dangling symlink, release) | mutants "regular(): a symlink to a file counts as regular", "regular(): a dangling symlink counts as absent" |
| §4: the release under-mutex `reg_has` had no test <!-- absence-ok: a reader's test-coverage finding, not a claim that a result is absent --> | FIXED: R13r at 0200 | mutant "already-registered id allowed" |
| §4 gate: `-F` after the host, 3-hop bindings, array-as-scalar binding, `"${A[*]}"`, `${A[0]}` of a string, nested `( )` in `q_state` | TESTED | STOP "-F /dev/null after the host …", "bindings to bindings in any order", "an array used as a scalar in a binding", "a quoted ${A[*]} …", "a subshell inside a quoted $( ) …"; CLEAR "${A[0]} of a string, unquoted, splits"; one mutant each |
| §4 gate: `seg_words` single-quote tails | REMOVED: with depth-tracking `seg_end`, no segment ends inside a quoted word; the 188-launcher sweep is unchanged (135 CLEAR / 53 STOP) without them; unparseable words are now always unsafe | the two lenient mutants are gone with the code |
| §4 gate: `re.S` on `-o` | DECLARED: removing it only refuses more (the fail-closed direction) | `DECLARED` |

## Found by cov2d after the reads

- **The r4 campaign's wrapper driver ran only the fast rev 11 harness.** 10 wrapper/release mutants (same token, lock
  grammar, reserve grammar, registry grammar/duplicates/malformed, resource-line count, commit reachability, tree as
  OUT, repeated id) can be killed only by rev 10 cases in the full `wl-harness.sh`. FIXED: the driver runs the fast
  harness, then the full one if the fast one passes.
- **guard-main survivor "uniqueness not shared across lists":** `r11_reg_repeats_pin_id` refused with exit 3 for a
  different reason (no sacct row). FIXED: it asserts the "repeat a pin" refusal line. A spot run on the final bytes
  killed the mutant.
- **A STATUS-ONLY window (director, from Joseph, 2026-12-09):** a zero-reserve window is not refused by the floors.
  It still needs a CLEAR fence and the closed world. R13v; two mutants.

## After the final campaign (R14)

The campaign's 10 survivors (`mutants-wrapper-final.txt`) are each killed by end-appended harness cases R14a to R14j.
The cases and the argument that earlier kills stay killed are in README.md ("Post-campaign cases"). The survivors-only
rerun is `mutants-post-survivors.txt` (10 of 10 killed), and the unmutated baseline is `baseline-post.txt`.
