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
| `make_connect_order3.py` | new blocks over binding 3's template: start_utc (template line 128), `ssh_live` (141-142), jobid (317), the STOP grep (341), the STOP-path end_utc (385) and the final end_utc (493); the stage body's STOP grep, `get-*.rc` and end_utc. `SPAN_PINS` gains the 6 + 3 new spans, computed by the generator. |
| `eav139_order3_connect.sh`, `eav139_order3_stage_connect.sh` | regenerated (`--check` OK): sha256 `6ee4cf59…` (was `521422ec…`) and `dbe10938…` (was `c411030a…`) |
| `../binding-2k/make_connect_2k.py` | `PARENT_SHA256` moves to the new order 3 connect, which the 2k connect inherits all three fixes from. Also the pre-submit input re-hash (KI 129). |
| `../binding-2k/make_prep139.py`, `sbatch_pvl_prep139.sh` | E7's prefix probe checks its own status; E8 also refuses assume-unchanged or skip-worktree index entries; new E10 makes `python -V` exact. Launcher sha256 `414341b7…` (was `12671001…`). |
| binding 3's template | **not changed.** Binding 3, U-1, the defratio asc connect and fdbias a0n have all run, and their bytes are records of what ran. The fixes enter as order 3 generator blocks. |

## KI 122: `ssh_live` supervises its ssh child

Before: `kill -0 "$CAF"`, then ssh started as a separate step. A launcher (or caffeinate) that died in between left an
already-forked ssh that still ran its remote command.

Now: ssh runs as a background child, with stdin passed through. A watcher polls every 0.5 s and TERMs the child as soon
as CAF (Darwin's caffeinate, or on Linux the launcher itself) or the launcher is gone. After the child ends, CAF is
checked again, and a CAF that died during the call refuses (3) whatever the call returned. **Residual, stated:** killing
the local ssh does not recall a remote command it had already started, such as an sbatch. The cov2d fence and the
post-run census remain the containment for that.

Tests (`TestSshLiveSupervision`): stdin and status pass through; a dead CAF starts no ssh; CAF dying mid-call kills the
child and refuses; a SIGKILLed launcher kills the child (Linux arm, CAF = launcher); a SIGKILLed launcher with CAF
still alive kills the child (Darwin arm); a live CAF lets a long call finish; the function is the same in both connects.

## KI 123: every record write through `rec FILE CMD...`

<!-- absence-ok: describes rec's fail-closed behaviour (no file on failure), not a result's absence -->
`rec` runs CMD with its stdout going to a temp file beside FILE. It links the temp into place only if CMD and the write
both succeeded; otherwise it returns 1 and FILE does not exist. A FILE that already exists, or a link, is refused. A
record of several lines is one function whose commands are chained with `&&`, so a failure in the middle is not lost.
If a record fails before any remote work, the run refuses (3). If one fails after remote work began, it is named in
`RECFAIL`, the steps the run still owes run anyway (the job's registration, after jobid.txt), and the run ends in exit 7
instead of OK. The spent o3r7 cleanup script (approved bytes `dc8732f2`) is not changed, per the director.

Tests (`TestRec`, `TestRecordEnd`): a good record; a failing command; a failing middle of a group; grep's 1 is a good
empty record but its 2 is not; an existing file or link is refused and kept; an unwritable directory; usage; the same
function in both connects. A static check finds no bare `> "$OUT/..."` record and no `rec` call without its own `||`.
The end-of-run cases: a clean end, an earlier failed record ending in 7, a failed end_utc ending in 7, and a failed
jobid.txt that is named while the run goes on.

## KI 129: five of read 2's 2k residuals closed

| residual (2k README, read 2 dispositions) | fix | STOP test |
|---|---|---|
| a probe that prints the exact prefix and exits nonzero passes | E7: `pfx=$(python -I -c …) && [ "$pfx" = "$ENV_PREFIX" ]` | `EnvChecks.test_a_prefix_probe_that_prints_the_prefix_and_fails_is_refused` |
| the inherited `python -V` substring gate | E10: `python -V` succeeds and prints exactly `Python 3.11.<n>` | `EnvChecks.test_the_version_must_be_exactly_3_11` |
| a deploy edited behind `assume-unchanged` looks clean | E8: any `git ls-files -v` tag other than `H` counts as dirty | `test_assume_unchanged_or_skip_worktree_counts_as_dirty` (+ its clean control) |
| a recent wrong-bytes input is refused only by the job itself | the 2k connect re-hashes every input on the remote at its config-139.json pin before `--test-only` and sbatch, after the purge-age stat listing | `test_input_rehash_before_the_job` (+ coverage of exactly the inputs read) |
| a stderr `[STOP]` gives exit 7, not 8 | order 3's STOP grep reads job.out AND job.err, so the 2k connect inherits it | order 3 `test_stop_line_on_stderr_is_a_stop`; 2k `test_stop_line_on_stderr_is_a_stop` |

Kept as stated in KI 129: an input replaced and restored before the final re-hash; a hand-built order 3 receipt, once
committed (procedural: the receipt must be order 3's FETCH commit); an inventory append failure after `SystemExit(0)`,
which fails closed; and a newline name, `find -size` MiB rounding and the missing aggregate cap, all of which fail closed.

## Mutants (added, not yet run)

`mutants_order3.py` gains 19 (target `connect`, the jobc/stagec rows named KI 122/123/129). `mutants_2k.py` gains 5
(4 `prep_sh`, 1 `connect`). Two mutants were dropped while drafting because their named test cannot fail on them:
`rec` without its link test (`ln` already refuses an existing path), and E8 with an `ls-files` failure read as clean
(no test makes `ls-files` fail). FC3 applies: a read covering the change comes before the mutant run, and both run under
an ops slot.

## Run state at the draft

<!-- absence-ok: this lane's own run state at the draft head, not a claim that a result does not exist -->
The new function classes ran in short light runs, with the module's clone fixture stubbed, and passed:
TestSshLiveSupervision 6 (its 7th case, the CAF-alive one, was added after and has not run), TestRec 9 and
TestRecordEnd 4. `test_binding_2k.py` (28) also passed. These runs overlapped ibu-chi's slot-1 run, which FC1 does not
allow; that was reported to ops. The full order 3 connect suite, the 2k
connect suite and both mutant runs have **not** run: they wait for an ops slot.
