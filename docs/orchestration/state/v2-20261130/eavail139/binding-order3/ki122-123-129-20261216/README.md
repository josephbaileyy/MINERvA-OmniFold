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
| `eav139_order3_connect.sh`, `eav139_order3_stage_connect.sh` | regenerated (`--check` OK): sha256 `d73632b0…` (was `521422ec…`; `6ee4cf59…` at the draft, `8a4ec7f9…` after read 1) and `995287c4…` (was `c411030a…`; `dbe10938…` at the draft, `a571e75e…` after read 1). **Refresh 2026-12-17:** after merging main (order3 rev 11, #2264/#2269), the job connect is `b39bf579…` (main had `041221ff…`) and the stage connect stays at `995287c4…` (main still had `c411030a…`). login-pins and the 2k `PARENT_SHA256` are pinned to these. |
| `../binding-2k/make_connect_2k.py` | `PARENT_SHA256` moves to the new order 3 connect, which the 2k connect inherits all three fixes from; its submit line keeps the parent's errexit-safe `&& s=0 || s=$?` form. Also the pre-submit input re-hash (KI 129), whose input-rows program is now one constant, `INPUT_ROWS`, shared with the post-job re-hash (read 1: a path with two pins refuses). |
| `../binding-2k/make_prep139.py`, `sbatch_pvl_prep139.sh` | E7's prefix probe checks its own status; E8 also refuses assume-unchanged or skip-worktree index entries, matched case-sensitively (`shopt -u nocasematch`); new E10 makes `python -V` exact. Launcher sha256 `8855d61c…` (was `12671001…`; `414341b7…` before read 1). |
| binding 3's template | **not changed.** Binding 3, U-1, the defratio asc connect and fdbias a0n have all run, and their bytes are records of what ran. The fixes enter as order 3 generator blocks. |

## KI 122: `ssh_live` supervises its ssh child

Before: `kill -0 "$CAF"`, then ssh started as a separate step. A launcher (or caffeinate) that died in between left an
already-forked ssh that still ran its remote command.

Now: ssh runs as a background child, with stdin passed through. A watcher polls every 0.5 s and ends the child as soon
as CAF (Darwin's caffeinate, or on Linux the launcher itself) or the launcher is gone: TERM, then CONT (a stopped ssh
keeps TERM pending and takes it on resuming); no KILL follows (read 2: a KILL after a grace could reach a recycled
pid). "Gone" is `alive PID`: `kill -0` AND `ps` shows the pid in a state other than
Z, so a killed but unreaped launcher or caffeinate counts as dead (read 1). After the child ends, CAF is checked again,
and a CAF that died during the call refuses (3) whatever the call returned. A submission call that fails after sbatch
printed a job id logs that id before refusing 6, so the next fence counts the job (read 1). The status is taken as
`x=$(...) && s=0 || s=$?`, which an inherited errexit does not stop (read 2).

**Residuals, stated:** killing the local ssh does not recall a remote command it had already started, such as an
sbatch; the cov2d fence and the post-run census remain the containment for that. A SIGKILL of the launcher in the
microseconds between the ssh fork and the watcher fork leaves that one ssh unsupervised. A pid reused inside one
0.5 s poll could receive the watcher's TERM (never a KILL); Linux and macOS assign pids sequentially over the whole pid
space. After a STOP, a caffeinate loss in a later ssh call exits 3, not 8; in all three connects the STOP lines are
printed before that call (the stage since read 2).

Tests (`TestSshLiveSupervision`, `TestSubmitLog`): stdin and status pass through; a dead CAF starts no ssh; CAF dying
mid-call kills the child and refuses; a SIGKILLed launcher kills the child (Linux arm, CAF = launcher); a SIGKILLed
launcher with CAF still alive kills the child (Darwin arm); a live CAF lets a long call finish; the functions are the
same in both connects; `alive` is false for a zombie; a zombie CAF starts no ssh; a killed launcher left unreaped still
kills the child (with a separate live CAF, so only the launcher check can act); a stopped child is still ended; a
printed id from a failed submission call is logged, also under errexit; a failed call with no id is the plain refusal;
a good call goes on.

## KI 123: every record write through `rec FILE CMD...`

<!-- absence-ok: describes rec's fail-closed behaviour (no file on failure), not a result's absence -->
`rec` runs CMD with its stdout going to a temp file beside FILE, made by `mktemp` (exclusive and unique; rec removes
only its own temp). It links the temp into place only if CMD and the write both succeeded and the link is FILE itself
(`-ef`: a directory that appeared at FILE is refused, and the link `ln` made inside it is removed again); otherwise it
returns 1 and FILE does not exist. A FILE that
already exists, or a link, is refused. A record of several lines is one function whose commands are chained with `&&`,
so a failure in the middle is not lost (awake.txt and code.txt are such functions since read 1).
If a record fails before any remote work, the run refuses (3). If one fails after remote work began, it is named in
`RECFAIL`, the steps the run still owes run anyway (the job's registration, after jobid.txt), and the run ends in exit 7
instead of OK. The spent o3r7 cleanup script (approved bytes `dc8732f2`) is not changed, per the director.

The STOP decision is the scan, not its receipt (read 1): `STOPS=$(grep -a ...)` over job.out and job.err (the stage:
stage.out). `-a` keeps a NUL from hiding a `[STOP]` line; grep's 1 is no STOP; its 2 (a log it cannot read) adds a
`[STOP-UNKNOWN]` line and counts as a STOP; the status is taken errexit-safe. The stage prints a STOP as soon as it is
found, before its download ssh calls (read 2). A STOP-LINES.txt that cannot be written is named in `RECFAIL` and the STOP
still refuses 8. Residual (read 2 #5): a NUL inside a STOP line is dropped from the receipt and the terminal by command
substitution; the line still counts, and the fetched log keeps the original bytes. In the job's fetch, after a STOP every later refusal prints its reason and exits 8. The stage's PASS
checks read each download's own status (GRC), not its `.rc` receipt.

Tests (`TestRec`, `TestRecordEnd`, `TestStopScan`, `TestStageRc`): a good record; a failing command; a failing middle of
a group; a directory appearing at FILE; rec removes only its own temp; an existing file or link is refused and kept; an
unwritable directory; usage (also no argument under `set -u`); the same function in both connects. A static check finds
no bare or grouped `> "$OUT/..."` record, exactly 7 `rec` calls per connect, and no `rec` call without its own `||`.
The end-of-run cases: a clean end, an earlier failed record ending in 7, a failed end_utc ending in 7, and a failed
jobid.txt that is named while the run goes on. The STOP scan, in both connects: no STOP is an empty record; a STOP
after binary bytes is found; an unreadable log counts as a STOP; an unwritable receipt keeps the STOP; the scan is
safe under errexit; after a STOP the fetch exits 8; the stage prints a STOP before its downloads, and its STOP branch
refuses 8 from the scan with the receipt unwritable. The stage: a failed `.rc` receipt does not stop the PASS checks; a
failed download (partial bytes, status 1) still refuses.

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

## Read 2 (the one delta read)

codex-school, gpt-6.2-sol, effort high, of the read-1 fixes at `96917cb1`: SAFE-WITH-FIXES, 8 findings (2 BLOCKER, 5
MAJOR, 1 MINOR). Record and dispositions: `reads/read2/record.txt`. Fixed: errexit-safe status captures (BLOCKER), the
stage prints a STOP before its downloads (BLOCKER), no KILL escalation, the nested link removed, two surviving mutants
and three mis-credited mutants made to exercise their behavior, the stage STOP branch tested through its refusal.
Residual: a NUL inside a STOP line (MINOR). This was the last read; the slot run's tests and named mutants verify these
fixes.

## Mutants

`mutants_order3.py` gains 44 (target `connect`, the jobc/stagec rows named KI 122/123/129 and reads 1-2; total 210), and
two pre-existing stage rows are re-anchored on the new lines (STAGE_RC_IGNORED, RECORDS_OPTIONAL). `mutants_2k.py`
gains 8 (6 `prep_sh`, 2 `connect`; total 95), and E8_FAILED_STATUS_CLEAN is re-anchored on its unique line. Every
anchor occurs once and every named test exists (checked against the generated files). One mutant stays dropped: `rec`
without its destination check before `ln` (`ln` refuses an existing path, and the `-ef` check covers the directory case
read 1 found). FC3 applies: read 1 covers the change; both runs go under an ops slot. Results: the receipt run below.

## Run state at the draft

<!-- absence-ok: this lane's own run state at the draft head, not a claim that a result does not exist -->
At the draft (`cd03e01e`) the new function classes ran in short light runs, with the module's clone fixture stubbed,
and passed: TestSshLiveSupervision 6, TestRec 9 and TestRecordEnd 4; `test_binding_2k.py` (28) also passed. These runs
overlapped ibu-chi's slot-1 run, which FC1 does not allow; this is disclosed to ops in the slot ask. The read 1 fixes
ran (ops slot 2, the three test files at `96917cb1`, 23:13:37Z-23:37:09Z, peak 14 descendants): test_connect_2k 62 OK
(1 skipped), test_binding_2k 30 OK, test_connect_order3 122 run with 2 FAIL. Both failures were in the tests: a
shared-gate block still ended at the replaced start_utc line, and the stopped-child stand-in's orphaned `sleep 30`
held the captured pipe past the timeout. Both are fixed in the read-2 commit. That run was a diagnostic: the receipt
run of (1)-(3), then the named mutants, is at the post-read-2 head.

## Receipt run (ops fleet slot 2, head `965ed64c`)

| part | window (UTC, 2026-12-17) | peak descendants | result |
|---|---|---|---|
| tests | 01:37:41-02:01:00 | 14 | `test_connect_order3.py` 126 OK (1 skipped: the Darwin keep-awake, macOS only; this is Linux), `test_connect_2k.py` 62 OK (1 skipped: the committed-derivation check; config-139.json is not committed yet), `test_binding_2k.py` 30 OK |
| named mutants | 02:01:01-02:48:25 | 16 | `mutants_order3.py --only connect`: 46/46 killed (control 123 tests, no not-ok); `mutants_2k.py`: 9/9 killed (baselines 30 and 62, no not-ok); both clones clean after |

Receipts: `receipts/tests-965ed64c-run.txt`, `receipts/mutants-965ed64c-run.txt`, `receipts/mutants-order3-965ed64c.json`,
`receipts/mutants-2k-965ed64c.json`. The runs before this one were not receipts. At `3fe3e120` the 2k test file
failed one test (a kept-line literal still in the old `; sgrc=$?` form; fixed at `1ff21ec9`). At `1ff21ec9` the tests
passed and the mutants killed 45/46 + 9/9, but REC_RM_OTHERS was INVALID: its test read the file the mutant deleted,
which raised an ERROR before any assertion. The test now asserts the file exists first (`965ed64c`).

These are the named KI rows only. The merge, after order 3 r7 is TERMINAL, still needs the full mutant runs of both
runners at the PR head and the re-pin, as the opening paragraph says.
