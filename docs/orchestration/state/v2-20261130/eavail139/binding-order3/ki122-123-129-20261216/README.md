# KI 122, 123 and 129: fixes for the eav139 connects (DRAFT, 2026-12-16)

The director's pull-forward of 2026-12-16 asked for these fixes while Perlmutter is down, on ONE lane branch,
`lane/ki122-123-129-20261216`. Each fix has a STOP test and a mutant. They change order 3's bound connect bytes, so the
PR stays a DRAFT. Nothing is re-pinned (no cov2d fence, login or GO pin moves) until order 3 r7 is TERMINAL. After that,
the merge needs a read, a mutant run and a re-pin, in that order.

The fixes are self-contained shell functions (`ssh_live`, `rec`), each with tests that take the function out of the
generated connect and run it on its own. That way they can lift unchanged into the launcher lib's Phase 2 (fs4's
launcher-lib memo, which the director accepted).

## Where the change is made

| file | change |
|---|---|
| `make_connect_order3.py` | new blocks over binding 3's template: start_utc (template line 128), `ssh_live` + `alive` (141-142), code.txt (143-145), the submission (311-312), jobid (317), the STOP scan (341-344), the STOP refusal (384-387) and the final end_utc (493); awake.txt inside the AWAKE block; the stage body's STOP scan, `get-*.rc`/GRC and end_utc. `SPAN_PINS` gains 8 + 4 spans (job 24 -> 32, stage 16 -> 20), computed by the generator. |
| `eav139_order3_connect.sh`, `eav139_order3_stage_connect.sh` | regenerated (`--check` OK): sha256 `8a4ec7f9…` (was `521422ec…`; `6ee4cf59…` at the draft before read 1) and `a571e75e…` (was `c411030a…`; `dbe10938…` before read 1) |
| `../binding-2k/make_connect_2k.py` | `PARENT_SHA256` moves to the new order 3 connect, which the 2k connect inherits all three fixes from; its submit line keeps the parent's `; s=$?` form. Also the pre-submit input re-hash (KI 129), whose input-rows program is now one constant, `INPUT_ROWS`, shared with the post-job re-hash (read 1: a path with two pins refuses). |
| `../binding-2k/make_prep139.py`, `sbatch_pvl_prep139.sh` | E7's prefix probe checks its own status; E8 also refuses assume-unchanged or skip-worktree index entries, matched case-sensitively (`shopt -u nocasematch`); new E10 makes `python -V` exact. Launcher sha256 `8855d61c…` (was `12671001…`; `414341b7…` before read 1). |
| binding 3's template | **not changed.** Binding 3, U-1, the defratio asc connect and fdbias a0n have all run, and their bytes are records of what ran. The fixes enter as order 3 generator blocks. |

## KI 122: `ssh_live` supervises its ssh child

Before: `kill -0 "$CAF"`, then ssh started as a separate step. A launcher (or caffeinate) that died in between left an
already-forked ssh that still ran its remote command.

Now: ssh runs as a background child, with stdin passed through. A watcher polls every 0.5 s and ends the child as soon
as CAF (Darwin's caffeinate, or on Linux the launcher itself) or the launcher is gone: TERM, then CONT (a stopped ssh
keeps TERM pending), then KILL after 2 s. "Gone" is `alive PID`: `kill -0` AND `ps` shows the pid in a state other than
Z, so a killed but unreaped launcher or caffeinate counts as dead (read 1). After the child ends, CAF is checked again,
and a CAF that died during the call refuses (3) whatever the call returned. A submission call that fails after sbatch
printed a job id logs that id before refusing 6, so the next fence counts the job (read 1).

**Residuals, stated:** killing the local ssh does not recall a remote command it had already started, such as an
sbatch; the cov2d fence and the post-run census remain the containment for that. A SIGKILL of the launcher in the
microseconds between the ssh fork and the watcher fork leaves that one ssh unsupervised. A pid reuse inside one poll
interval is not guarded (Linux and macOS assign pids sequentially over the whole pid space). After a STOP, a caffeinate
loss in a later ssh call exits 3, not 8; the STOP lines are printed above it.

Tests (`TestSshLiveSupervision`, `TestSubmitLog`): stdin and status pass through; a dead CAF starts no ssh; CAF dying
mid-call kills the child and refuses; a SIGKILLed launcher kills the child (Linux arm, CAF = launcher); a SIGKILLed
launcher with CAF still alive kills the child (Darwin arm); a live CAF lets a long call finish; the functions are the
same in both connects; `alive` is false for a zombie; a zombie CAF starts no ssh; a killed launcher left unreaped still
kills the child; a stopped child is still ended; a printed id from a failed submission call is logged; a failed call
with no id is the plain refusal; a good call goes on.

## KI 123: every record write through `rec FILE CMD...`

<!-- absence-ok: describes rec's fail-closed behaviour (no file on failure), not a result's absence -->
`rec` runs CMD with its stdout going to a temp file beside FILE, made by `mktemp` (exclusive and unique; rec removes
only its own temp). It links the temp into place only if CMD and the write both succeeded and the link is FILE itself
(`-ef`: a directory that appeared at FILE is refused); otherwise it returns 1 and FILE does not exist. A FILE that
already exists, or a link, is refused. A record of several lines is one function whose commands are chained with `&&`,
so a failure in the middle is not lost (awake.txt and code.txt are such functions since read 1).
If a record fails before any remote work, the run refuses (3). If one fails after remote work began, it is named in
`RECFAIL`, the steps the run still owes run anyway (the job's registration, after jobid.txt), and the run ends in exit 7
instead of OK. The spent o3r7 cleanup script (approved bytes `dc8732f2`) is not changed, per the director.

The STOP decision is the scan, not its receipt (read 1): `STOPS=$(grep -a ...)` over job.out and job.err (the stage:
stage.out). `-a` keeps a NUL from hiding a `[STOP]` line; grep's 1 is no STOP; its 2 (a log it cannot read) adds a
`[STOP-UNKNOWN]` line and counts as a STOP. A STOP-LINES.txt that cannot be written is named in `RECFAIL` and the STOP
still refuses 8. In the job's fetch, after a STOP every later refusal prints its reason and exits 8. The stage's PASS
checks read each download's own status (GRC), not its `.rc` receipt.

Tests (`TestRec`, `TestRecordEnd`, `TestStopScan`, `TestStageRc`): a good record; a failing command; a failing middle of
a group; a directory appearing at FILE; rec removes only its own temp; an existing file or link is refused and kept; an
unwritable directory; usage (also no argument under `set -u`); the same function in both connects. A static check finds
no bare or grouped `> "$OUT/..."` record, exactly 7 `rec` calls per connect, and no `rec` call without its own `||`.
The end-of-run cases: a clean end, an earlier failed record ending in 7, a failed end_utc ending in 7, and a failed
jobid.txt that is named while the run goes on. The STOP scan, in both connects: no STOP is an empty record; a STOP
after binary bytes is found; an unreadable log counts as a STOP; an unwritable receipt keeps the STOP; after a STOP the
fetch exits 8. The stage: a failed `.rc` receipt does not stop the PASS checks; a failed download still refuses.

## KI 129: five of read 2's 2k residuals closed

| residual (2k README, read 2 dispositions) | fix | STOP test |
|---|---|---|
| a probe that prints the exact prefix and exits nonzero passes | E7: `pfx=$(python -I -c …) && [ "$pfx" = "$ENV_PREFIX" ]` | `EnvChecks.test_a_prefix_probe_that_prints_the_prefix_and_fails_is_refused` |
| the inherited `python -V` substring gate | E10: `python -V` succeeds and prints exactly `Python 3.11.<n>` | `EnvChecks.test_the_version_must_be_exactly_3_11` |
| a deploy edited behind `assume-unchanged` looks clean | E8: any `git ls-files -v` tag other than `H` counts as dirty, matched case-sensitively; a failed `ls-files` counts as dirty | `test_assume_unchanged_or_skip_worktree_counts_as_dirty`, `test_nocasematch_does_not_hide_an_assume_unchanged_entry`, `test_a_failed_ls_files_counts_as_dirty` (+ the clean control, which must reach E7) |
| a recent wrong-bytes input is refused only by the job itself | the 2k connect re-hashes every input on the remote at its config-139.json pin before `--test-only` and sbatch, after the purge-age stat listing; a path with two pins refuses | `test_input_rehash_before_the_job` (+ coverage of exactly the inputs read; `test_input_rows_refuse_two_pins_for_one_path`) |
| a stderr `[STOP]` gives exit 7, not 8 | order 3's STOP scan reads job.out AND job.err, so the 2k connect inherits it | order 3 `test_stop_line_on_stderr_is_a_stop`; 2k `test_stop_line_on_stderr_is_a_stop` |

Kept as stated in KI 129: an input replaced and restored before the final re-hash; a hand-built order 3 receipt, once
committed (procedural: the receipt must be order 3's FETCH commit); an inventory append failure after `SystemExit(0)`,
which fails closed; and a newline name, `find -size` MiB rounding and the missing aggregate cap, all of which fail closed.
Read 1 #13, kept: E7/E10 establish the reported prefix and version; a wrapper at the expected `bin/python`, or a hook
failure that a later command masks, is outside what the launcher can see (the deploy itself is pinned and clean by E8).

## Read 1 (FC3)

codex-school, gpt-6.2-sol, effort high, through `outside_read.sh`, of the draft head `cd03e01e`: SAFE-WITH-FIXES, 18
findings (6 BLOCKER, 10 MAJOR, 2 MINOR). Record and every disposition: `reads/read1/record.txt`. Fixed: 1, 2 (the
stopped child), 5, 6, 7, 8, 9, 10, 11, 12, 14, 15, 16, 17. Residuals stated above: 2 (the fork window), 3, 13. No change:
4 (no `set -e`). 18 is the slot run below.

## Mutants (added, not yet run)

`mutants_order3.py` gains 38 (target `connect`, the jobc/stagec rows named KI 122/123/129 and read 1; total 204), and
two pre-existing stage rows are re-anchored on the new lines (STAGE_RC_IGNORED, RECORDS_OPTIONAL). `mutants_2k.py`
gains 8 (6 `prep_sh`, 2 `connect`; total 95), and E8_FAILED_STATUS_CLEAN is re-anchored on its unique line. Every
anchor occurs once and every named test exists (checked against the generated files). One mutant stays dropped: `rec`
without its destination check before `ln` (`ln` refuses an existing path, and the `-ef` check covers the directory case
read 1 found). FC3 applies: read 1 covers the change; both runs go under an ops slot.

## Run state at the draft

<!-- absence-ok: this lane's own run state at the draft head, not a claim that a result does not exist -->
At the draft (`cd03e01e`) the new function classes ran in short light runs, with the module's clone fixture stubbed,
and passed: TestSshLiveSupervision 6, TestRec 9 and TestRecordEnd 4; `test_binding_2k.py` (28) also passed. These runs
overlapped ibu-chi's slot-1 run, which FC1 does not allow; this is disclosed to ops in the slot ask. The read 1 fixes
have **not** run any test yet: the full order 3 connect suite, the 2k connect suite, `test_binding_2k.py` and both
mutant runs wait for an ops slot. Generator `--check`, `bash -n` and the mutant anchor census pass.
