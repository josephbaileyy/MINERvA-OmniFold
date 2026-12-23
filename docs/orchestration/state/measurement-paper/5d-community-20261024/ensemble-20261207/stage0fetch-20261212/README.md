# stage0fetch-20261212: the KI-113 exact rebuild's inputs, from HPSS and pscratch to the laptop

Status: **run 1 (groups a+b) merged at f67ff013 (#2111), awaiting its fence and GOs; run 2 (groups c+d) built on
lane/stage0fetch-run2-20261212, not run. Run 4 (group e, the 5B period products) merged at 6245fdce
(#2501), code and tests only, not run at NERSC (see "Run 4" at the end).** Each run goes only on the director's GOs (submit, then fetch) for the
connect's sha, its mode and M, inside cov2d windows whose FAMILIES is `enss0_fetch` (submit and fetch). The `unlock`
mode (read 5): unlock runs under its OWN director GO in its OWN cov2d window, FAMILIES `enss0_unlock` (plain release);
pair rule R3-UNLOCK-FETCH (in force). Ruled in by the director (2026-12-12). cov2d reports it INSTALLED and IN FORCE,
director-approved, at ~13:12Z: the guard refuses an unlock window while any `enss0_fetch` window is held or an
`enss0_fetch` job is unended, and the reverse.

**Asked by** the director, 2026-12-12, urgent: Joseph's v1 posting decision waits on the KI-113 exact rebuild
(ibu-chi, PR #2108).
- **Milestone:** files local at 2026-12-12T12:30Z, re-dated from 10:00Z when group (b) was added.
- **Cloned from** `tapestage-20261212` (merged #2088, run PASS 2026-12-12). Its stream, pins, promotion, rollback, gates
  and step are unchanged unless stated below.

## What it stages

| group | source | members | pins |
|---|---|---|---|
| `s0` (a) | HPSS `/home/j/josephrb/mnv-5d-stage0-inputs-20261023/stage0-inputs.tar` | 53 | rows of `5d-design-20261023/stage0/INVENTORY.sha256` |
| `a3` (b) | pscratch `/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/data/` | 103 | `a3_rounding_shifts.json` "inputs" |

**s0** is the 5D Stage 0 tar. Its record is 3,303,587,840 B, sha256 `5bd51c14…`, md5 `cb72a4b1…` (receipts-P/preserve.log
lines 5 and 8). The 53 members are selected by command (make_tapestage.py `selected`) from INVENTORY.sha256, 425 rows:
- set A's `data_b<b>_j<100+b>.npz` (b = 1..50; lines 148-158, 160-170 and 172-199);
- the central `data_b-_j-.npz` (line 220);
- `nd-unfolding/of_inputs_5d.npz` (line 424);
- `s5c-20260924/runs/p2/bkg_dump.npz` (line 425, sha256 `2addac8f…`, 16,017,201 B): REF-G1's p2 background dump, added
  by the director 2026-12-12 for the REF-G1 measurement in Joseph's 14:00Z report.

The first 52 are exactly ibu-chi's list (TSV ce7fa97d, cross-checked 2026-12-12). Each member's bytes come from a
committed record of the same sha256: RELEASE-MANIFEST.tsv for the 51 data files, the pscr-20261112 fetch record for
of_inputs_5d.npz (1,548,438,020 B), and for bkg_dump.npz the 2026-11-11 shared_inputs htar verify log
(`fd/retention-20261110/hpss-20261111/cluster/logs/htar-shared_inputs.log.txt:8`), joined by path to
`manifests/SHA256SUMS.shared_inputs:2`. All 53 are recorded; the stager would accept null and gate on sha256 alone.

**a3** is A3-r16's inputs: 3 `data_R_*.npz` and `boot/boot_b1..b100.npz`, 12,293,996 B in all. These are exactly
ibu-chi's TSV 43d624c1. They are in no HPSS tar. Plain reads are allowed (the director: a legitimate use, not an atime
refresh).

**Group (c)**, the Fig. 3 RPD files, is approved but NOT in this run. The director: build it as a second run under the
same package and fence, with its own GO, after (a)+(b).

## What changed from tapestage

`stage_tape.py`:
- One HPSS group. `pscratch_copy` must be null, and the source sha256 is required.
- Link members (the director approved this, 2026-12-12). tar printed "Removing leading `/` … from hard link targets"
  when it wrote the Stage 0 tar, but the preserve report's correction (director, 2026-10-25,
  `5d-design-20261023/STAGE0-PRESERVE-REPORT.md:52`) says there is no evidence of any hard link: GNU tar prints that
  line without one. The rule below handles either case. INVENTORY has 3 duplicate-sha groups, all outside the 53.
  - An UNLISTED hard link or symlink is read past and counted (`links_skipped`).
  - A LISTED member that is a link STOPs.
  - A device or fifo anywhere STOPs.
- An s0 member's `bytes` may be null (its sha256 is the gate). The key itself must be present.
- a3: each file is opened by a no-link walk from A3_ROOT = `/pscratch/sd/j/josephrb/` (read 2; cov2d's fence note):
  every directory below A3_ROOT is opened O_DIRECTORY|O_NOFOLLOW relative to its parent's fd, and the file
  O_NOFOLLOW|O_NONBLOCK relative to its directory's fd (a fifo cannot block). So a link anywhere below A3_ROOT (at
  A3_DIR, below it, or into a `.tape` tree) refuses, and a swap during the walk cannot redirect it. The receipt
  records `a3_dir_real`. The file must be regular and of its pinned size, is copied to `.partial` while hashing, and
  is re-read at the same inode. Accepted risk (the director): if a real directory on the a3 path is a link, all 103
  are unstaged and the run is PARTIAL; group s0 is never affected.
  - Read 3: A3_ROOT itself is reached by a walk from `/` along its real path, O_NOFOLLOW at each component, and that
    real path must be `A3_ROOT_REAL` = `/pscratch/sd/j/josephrb` (real on the login nodes, where run 1's xfer job ran;
    a link elsewhere on dtn01: `staging-20261208/run-20261208T094415Z/a.out`). No other namespace is accepted (cov2d's
    D01 gate, 2026-12-12): a node where it resolves elsewhere STOPs, closed. Run 2's receipt records the walked root as `a3_root_real`. A
    regular file with more than one name (a hard link) is refused from its lstat, before it is opened; the opened file
    must be that same inode, still with one name.
  - A file that is missing, a link, behind a linked directory, of another size or of another sha256, or that raises
    any OS error while opened, read or copied, is listed in the receipt's `unstaged` with its reason (MISSING /
    UNREADABLE / BAD), and its copy is set aside as `.REFUSED`. The run goes on.
  - The verdict is PARTIAL (exit 0) when any are unstaged, else PASS.
  - An s0 STOP still promotes nothing, a3 included.

`login_tapestage.sh`, `sbatch_tapestage.sh`:
- one mode, `submit`;
- groups `s0,a3`;
- job `enss0_fetch` (squeue gate `enss0_*`);
- TOP `/pscratch/sd/j/josephrb/ensemble-stage0fetch-20261212`;
- NEED_KIB = ceil(1.5 × (tar + a3 bytes) / 1024) = 4,857,249.

`connect_tapestage.sh` `fetch` makes two steps in one call:
- **s:** `fetch_tapestage.sh`, read-only. As before, it prints sacct, the logs, RECEIPT.json, SHA256SUMS and a MANIFEST
  re-hashing every file under TOP.
- **t:** `send_stage0.sh`, run as `exec /usr/bin/env -i PATH=/usr/bin:/bin /usr/bin/timeout -k 10 1500
  /usr/bin/nice -n 19 /bin/bash --noprofile --norc -s send` (read 2: no BASH_ENV, TAR_OPTIONS or exported function of
  the remote account reaches it). It also unsets `TAR_OPTIONS` and STOPs if that fails (readonly). It refuses unless
  RECEIPT.json has exactly one `"verdict"` line, it is the top-level line `"verdict": "PASS"` or `"PARTIAL"`, and the
  file holds no `\u` escape (which could hide an escaped key). It reads SHA256SUMS once: the rows it checks are the
  rows it sends. It writes ONE tar stream to stdout:
  RECEIPT.json, SHA256SUMS and exactly the files SHA256SUMS lists. Each row must be `<sha256>  s0/…` or `a3/…` with
  no dot-led component; each file must be regular, not a link, with no linked directory on its path. So a3 `.REFUSED`
  set-asides are never sent, and a PARTIAL arrives as a PARTIAL. That stream is piped only into the pinned snapshot of
  `recv_stage0.py`, which:
  - requires each destination to be its own physical path (no link anywhere on it) and its parent to be ours with no
    group/other access, re-checking what the launcher checked, then opens each destination ONCE as a directory fd
    (O_DIRECTORY|O_NOFOLLOW). Every mkdir, open, link, unlink and stat after that goes through a directory fd (read 2:
    another account renaming a directory above the destinations in the 0777 home, and putting a link there, cannot
    redirect a write);
  - checks every file against the pinned table (TABLE_SPEC);
  - writes each file as `<name>.partial` (O_EXCL), then links it to `<name>` and sets it 0444 at its pin, else
    renames it `.REFUSED`. A stream cut inside a file leaves only `<name>.partial`, named in `recv.json` as
    `incomplete`, and the files already received stay listed;
  - requires SHA256SUMS, whose rows must be exactly the received files and their sha256;
  - writes `recv.json`, `remote-RECEIPT.json` and `remote-SHA256SUMS` into the OUT.

  PASS / PARTIAL require every s0 file. Missing a3 files must equal the stager's `unstaged`. Else STOP: exit 2, and
  the connect exits 5.
- **Before any fetch connect,** these are checked (exit 3): the sender, receiver and table digests, and empty
  destinations (an unlistable destination refuses).
  - Each destination and its parent must be plain directories of ours without group or other write, each its own
    physical path (`pwd -P`), and the parent (`ki113-rebuild`) must have no group or other access.
  - The fetch cert gate needs WALL + step t's 1800 s + 900 s (3,900 s), and it is re-checked just before step s
    (WALL + 300 + 1800 + 300 s; a laptop suspended since the preflight), so step s never connects when step t could
    not pass its own gate afterwards.
  - Named residual: the home directory is 0777 (Joseph's call, 2026-12-08), so the inherited whole-path `safe_dir`
    walk cannot be used here. The 0700 parent bounds it.
- The products are never committed. The OUT holds only text: logs, receipts and the receiver's record.

## Run 2: groups (c) RPD and (d) res_boot (modes submit2 / fetch2)

The director, 2026-12-12: groups (c) and (d) go in a second run of this package, with their own GO, TOP
(`/pscratch/sd/j/josephrb/ensemble-stage0fetch2-20261212`) and table (`tables/stage2.json`, schema
`stage0fetch-run2/1`). The design was accepted 2026-12-12 (submit2/fetch2, stage2.json, plain no-link reads, per-file
PARTIAL, run-1 behaviour pinned by its 109 tests).

| group | source | members | pinned | unpinned |
|---|---|---|---|---|
| `rpd` (c) | pscratch `/pscratch/sd/j/josephrb/fd-rpd-20261103/` | 396 | 12 `dumps/lat_<X>.npz` | 372 `unf/<X>/rpd_<X>_b*_j-.npz`, 12 `truth/truth_<X>.npz` |
| `rb` (d) | pscratch `/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/boot_nd_5d/` | 100 | `res_boot_1.npz` | `res_boot_2..100.npz` |

- **rpd** rows are ibu-chi's TSV, committed at `setA-completeness-20261212/rebuild/fetch-group-c-rpd.tsv` (sha256
  `bec325c8…`, 396 rows; the generator refuses any other digest). Each lat pin must equal the HPSS
  `SHA256SUMS.rpd_dumps` row of the same path, and its bytes are the `htar-rpd_dumps` verify log's.
- **rb**: `res_boot_1.npz` is pinned to oi160-reproduction's `stored.sha256:1` (`5e1c42d2…`), cross-checked against its
  DECLARATION.md:62 row (92,051 B).
- **Unpinned** files are hash-and-record (the director): the stager stages a regular file of at most 64 MiB
  (`MAX_UNPINNED_FILE`) while the run's unpinned bytes stay within 2 GiB (`UNPINNED_BUDGET`), records its sha256 and
  size (`"pinned": false`), and never credits it as a pin. The receiver checks it for transport only: its sha256 must be
  its row in the stream's SHA256SUMS, and its size the stager's receipt.
  - Read 3: the receipt's sha256 for every dest must equal its SHA256SUMS row (a rewritten row STOPs). No copy is
    written past its fstat size (the check precedes each write), and an unpinned copy that is then refused is charged
    to the budget too (`unpinned_refused_bytes`), so the unpinned bytes on disk, staged or `.REFUSED`, stay within 2 GiB.
  - Read 3: a run that stages no file writes an EMPTY SHA256SUMS with verdict PARTIAL; `send2` sends the receipt and
    the empty sums (only under PARTIAL; an empty SHA256SUMS under PASS, or one of blank lines, refuses), and the
    receiver records PARTIAL.
- **Missing or bad** files (either group) are unstaged, giving PARTIAL; the receiver passes PARTIAL only when the files
  that did not arrive are exactly each group's unstaged list.
- **Exact names only** (cov2d's fence, 2026-12-12; none of these paths is among the protected 36): every path must match
  its group's pattern (`NAMES`: the playlists 1A-1G, 1L-1P fixed in code; res_boot 1..100). No directory is listed; the
  walk to `boot_nd_5d/` passes through `nd-unfolding/` by openat only and opens no sibling (read 3: nor a hard link to
  one). The deploy's `git status` (login and job) runs with `--untracked-files=no`: tracked paths by name, no
  directory read.
- **One live job across both runs** (read 3, read 4): `submit` and `submit2` have different TOPs, so their exclusive
  mkdirs do not exclude each other. Both modes take ONE lock (`/pscratch/sd/j/josephrb/ensemble-stage0fetch-submit.lock`,
  an exclusive mkdir; one that exists refuses before any squeue) before the first squeue. It is removed ONLY by the
  login's own pre-handoff cleanup (a STOP or signal before the job id is written) or by the unlock mode (below).
  squeue reads use `--all`. After sbatch, before the release, the login reads squeue again: any OTHER unended
  `enss0_*` job cancels this one (never released).
- **The lock outlives the submit; only unlock removes it** (read 5, the director's SIMPLIFY ruling): the login writes
  `LOCK/owner` (host, pid, epoch, mode, M). A STOP or a signal before the handoff cancels the held job (if any) and
  removes the lock; a signal while sbatch runs waits until the job id is registered, and a failed scancel keeps the
  lock (read 6). At the handoff the login ignores TERM/HUP/INT and drops its EXIT trap, THEN appends `jobid=` and
  releases: from then on any failure leaves the lock (and cancels the job if the release is in doubt). The job never
  touches it. The lock's parent, links resolved (newline-safe), must be `/pscratch/sd/j/josephrb`; nothing follows a
  linked lock or owner file.
- **The Slurm client environment** (read 6, the director's D01): `login`, the job, `fetch` and `send` each define the
  same `clear_slurm_env` (it unsets every exported SBATCH_/SLURM_/SQUEUE_/SACCT_/SCANCEL_/SCONTROL_ variable) and call
  it before any Slurm client call (the job reads SLURM_JOB_ID first); the stager does the same in Python, first thing
  in main. A test compares the four texts and finds any Slurm call or variable before the call.
- **Unlock: the ONLY removal after the handoff, once per run**: `connect_tapestage.sh <sha> <token> unlock <M> <epoch>`,
  under its own director GO naming the launcher sha, M and the epoch, in its own cov2d window (FAMILIES `enss0_unlock`; pair
  rule R3-UNLOCK-FETCH, in force, as above).
  `<epoch>` is the owner's `epoch=` line from the submit OUT's `lock:` line (or, for a lock with no owner file or an
  empty one, the `lock mtime` a refused submit prints). It removes the lock only if `squeue --all` shows no unended
  `enss0_*` job AND either (a) the owner names one job that `sacct -X` shows in one terminal state and squeue does not
  show at all, or (b) no job is named (or the owner file is absent or empty) and the epoch is more than 7200 s old
  (read 6: room for two login nodes' clocks to disagree). It re-reads the owner just before the removal. Never by hand.
- **Quota gate**: `NEED_KIB_SUBMIT2` = ceil(1.5 x (pinned bytes 1,548,605,963 + budget 2,147,483,648) / 1024) = 5,414,194
  KiB, about 5.16 GiB. The real need is the pinned bytes plus the unpinned files' real sizes
  (unknown before the run; no committed record lists them).
- Destinations on the laptop: `~/ibu-chi-data/ki113-rebuild/rpd` and `.../rb` (empty, physical paths, the 0700 parent).
- Procedure: as below with `submit2` and `fetch2`; the OUT dirs are `submit2-<UTC>` and `fetch2-<UTC>`.

## Procedure

1. cov2d fences this package (shas, sources, plants). Then FENCE_OUT goes to the director, and the director sends the
   submit GO naming `connect_tapestage.sh`'s sha256, mode `submit` and M. `enss0_fetch` is a new family.
2. cov2d opens a window with FAMILIES `enss0_fetch`, a reserve of about 0.05 cpu node-h (1 h walltime bound) and
   about 5 GB of pscratch.
3. curl check, then `--check-only`, then ONE connect from a checkout at M:
   `bash connect_tapestage.sh <sha> <token> submit <M>`. Commit the OUT unread. Register the job with cov2d.
4. After the job ends, in a fetch window: `--check-only`, then `bash connect_tapestage.sh <sha> <token> fetch`.
   Commit the OUT unread, then read it and check `recv.json` and the local files.

## Files

- `stage_tape.py`: the stager.
- `sbatch_tapestage.sh`: the job script.
- `login_tapestage.sh`: the login step.
- `connect_tapestage.sh`: the laptop launcher.
- `fetch_tapestage.sh`: fetch step s.
- `send_stage0.sh`: fetch step t, the remote side.
- `recv_stage0.py`: fetch step t, the laptop side.
- `make_tapestage.py`: the table and pins generator; `--check` fails on any drift.
- `tables/stage.json`: the generated table (run 1); `tables/stage2.json` (run 2); `tables/stage3.json` and
  `tables/stage3h.json` (run 3); `tables/stage4.json` (run 4).
- `test_tapestage.py`: 334 tests by the loader's count at the run-4 head (292 before run 4, +42 for run 4: see "Run 4"
  below). The run-1/run-2 breakdown when it had 199: 109 run 1, 37 run 2, 18 read 3, 5 read 4, 17 read 5, 8 read 6,
  2 for s0f2-mut-8's survivors L65/L68, 2 for the one-block pins, 1 for the `-C cron` fix. Run it with `TMPDIR` under
  a private 0700 base.
- `mutants_tapestage.py`: 296 mutants (180 run 1, 13 of them re-anchored after the run-2 refactor; 51 run 2; read 3:
  19 new, T11b added, L23/X02/X10/T11 re-anchored; read 4: 6 new, L23/L30/L47 re-anchored; read 5: 23 new,
  L49-L51 re-anchored; read 6: 14 new, L21/L60/L68 re-anchored; one block: G36/L43/C30 retired, G38/L83/L84/C38
  new; the `-C cron` fix: L85). 296 at that point; 367 after runs 3 and reads 7/8; 419 after run 4 (W01-W84, 52 new;
  R36, R37, U10, U11 and U13 re-anchored: see "Run 4" below). They run on the VM (`vm_campaign.sh`). A suite that does not end
  in 900 s under a mutant counts as KILLED (TIMEOUT): s0f2-mut-1 crashed when S63's blocking fifo hung it.
- `mutants-run1.txt`: the VM run s0f-mut-7 at b7ddf092 (2026-12-12T06:32:30Z-06:58:50Z): baseline PASS, 180 of 180
  killed. Runs s0f-mut-1..6 were at superseded heads (s0f-mut-1 left R09/R11: a test defect, fixed; read-1/
  DISPOSITIONS.txt); s0f-mut-2..6 were stopped (rc 143).
- ONE bound block (2026-12-12, the director's ruling on a gate failure): hosted record-checks runs
  check_login_pins, which refuses a path pinned twice in one login. Run 2 had added a second SUMS block
  (write_bound2) that repeated the stager and the job script, so the branch failed it. The login now has ONE block of
  4 rows: the stager, the job script, tables/stage.json and tables/stage2.json. Both modes check all 4 against M
  (`sha256sum -c`), then the login narrows the job's bound.sha256 to this run's 3 rows (it drops the other run's
  table), so the job's exactness check (sbatch_tapestage.sh, unchanged) still holds. connect checks the one block in
  both modes: blinding covers 2 table files, pins cover 4. Tests: one SUMS block with no path twice, and
  check_login_pins --rev HEAD passes (it skips in a tree with no git).
  Mutants: `mutants-run2-oneblock.txt` is the VM run s0f2-oneblock-10 at 0f6fff39 (14:42:02Z-14:51:55Z): baseline
  PASS, with G38, L84, C38 and the bound-row mutants L10, L29, L40 KILLED. L83 SURVIVED there because its edit sat
  inside the regenerated PINS region, a no-op. It now edits outside that region, and `mutants-run2-oneblock-l83.txt`
  (s0f2-l83-11 at 24fa0cac, 14:56:12Z-14:58:18Z) shows it KILLED. G36, L43 and C30 are retired.
- Signal reset by exec trampoline (hosted record-checks' guarded-run census refused a child-side subprocess hook):
  `mutants-run2-signals.txt` is s0f2-sig-12 at 005f7ef1, under the campaign's nohup. L68 and L82 KILLED. L81's
  baseline FAILED once, in Stager.test_the_member_is_re_read_from_disk_after_it_is_written: stager code unchanged
  since run 1, and the baselines either side of it at the same sha PASSED. `mutants-run2-signals-l81.txt`
  (s0f2-l81-13, same sha) gives baseline PASS, L81 KILLED, and that test 30 of 30 PASS in a loop. Named residual: a
  one-off flake in that test, not reproduced.
- `mutants-run2.txt`: the VM run s0f2-mut-8 at 06cf829c (2026-12-12T12:40:12Z-14:14:11Z): baseline PASS, 294 run,
  290 killed, 4 not killed: L65, L68, L82, X24. L65 and L68 now have tests of their own; the L68 test's INT case also
  covers L82. `mutants-run2-survivors.txt` is the VM run s0f2-surv-9 at 9419d642 (14:16:07Z-14:25:20Z): baseline PASS,
  L65, L68 and L82 KILLED. X24 SURVIVED, as expected: it is EQUIVALENT. send_stage0.sh refuses unless exactly one line
  holds "verdict" (:31-32) and that line is a full-line match for PASS or PARTIAL (:33), so the PARTIAL check at :45
  sees only that line, and a substring match there equals the full-line one. s0f2-mut-2..5 ran at superseded heads and
  were stopped; s0f2-mut-6/7 had a BASELINE FAIL in the harness only (nohup/& left HUP/INT ignored; fixed by
  resetting HUP/INT/QUIT/TERM before the login, since 06cf829c; an exec trampoline since the guarded-run census).
- Named residuals (cov2d's trial fence at b7ddf092, TRIAL CLEAR, notes not gates): A3_ROOT itself (the account's
  pscratch root) is opened without O_NOFOLLOW (closed by read 3 for the new head: see above); send_stage0.sh reads RECEIPT.json three times before tarring it (the
  receiver re-checks the bytes it receives); `a3_dir_real`'s realpath lstats the components below A3_ROOT (unprotected;
  lstat lists nothing).
- `read-1/`: the one scoped HIGH read (codex-school2, gpt-6.2-sol, high), NOT-READY with 2 BLOCKER, 8 MAJOR and 2
  MINOR; `DISPOSITIONS.txt` gives each one's fix, test and mutant.
- `read-2/`: the director's scoped DELTA read of those fixes (codex-school2, high, at e44c32bb), NOT-READY with 2
  BLOCKER (both reopened), 3 MAJOR, 1 MINOR. All six are fixed; per the director's ruling (no third read), each has a
  planted test shown to FAIL on the pre-fix files and a mutant, listed in `read-2/DISPOSITIONS.txt`.
- `read-3/`: the director's ONE scoped delta read of run 2 (codex-school2, gpt-6.2-sol, high, at 5cb6b2dc), NOT-READY
  with 3 BLOCKER, 3 MAJOR, 1 MINOR. Six are fixed, each with a test and a mutant that reverts exactly that fix; the
  MINOR is kept by design. `read-3/DISPOSITIONS.txt`.
- `read-4/`: the director's narrow VERIFY read of read 3's BLOCKER fixes (codex-school2, gpt-6.2-sol, high, at
  e13ed280), NOT-READY. B1 was reopened and is fixed (a shared submit lock, squeue --all, tolerant parsing). B2's
  MINOR gap is fixed. B3 was ruled OUT OF FENCE SCOPE by cov2d (git's own .git in the fresh deploy clone).
  `read-4/DISPOSITIONS.txt`.
- `read-5/`: the director's narrow read of the B1 lock (codex-school2, gpt-6.2-sol, high, at 44e905d5), NOT-READY
  (3 BLOCKER, 1 MAJOR, 1 MINOR). The director ruled SIMPLIFY: no job-side removal, unlock only. `read-5/DISPOSITIONS.txt`.
- `read-6/`: the narrow read of the SIMPLIFY lock (codex-school2, gpt-6.2-sol, high, at d977a69f), NOT-READY. The
  director ruled: fix A1-A5 (env clearing everywhere, sbatch signal window, empty owner, 7200 s age, signal tests);
  B (concurrent GO'd unlocks, operator requeue, operator cancel) KEPT as procedural; no read 7. `read-6/DISPOSITIONS.txt`.

## The `-C cron` fix (2026-12-13)

Run 2's submit2 at M 2b54c033 (login35, 2026-12-13T05:19Z) STOPped at `sbatch rc 1, printed []`. NERSC refused the
xfer submit: "sbatch: error: No architecture specified, cannot estimate job costs." No job was made, and the lock was
dropped by the EXIT trap (cov2d's probe at 05:22:52Z found it absent). Run 1's argv (login11, 2026-12-12) was
byte-identical, with no `-C`, and Slurm routed it to `Partition=cron Features=cron`. NERSC's xfer examples
(docs.nersc.gov/jobs/examples/#xfer-qos) name `-C cron`.

cov2d's xferprobe (director GO, login29, 05:26:25Z, out ebb32c22) ran two `sbatch --test-only` lines that submit
nothing. With `-C cron`: accepted, partition cron (rc 0). Without it: "No architecture specified" (rc 1).

The fix adds `-C cron` to the one sbatch line in `login_tapestage.sh` (the argv for both submit and submit2). The fake
sbatch in the tests now refuses an xfer submit without `-C cron`, as NERSC does. The exact-argv tests name the
constraint. `test_an_xfer_submit_without_the_cron_constraint_is_refused` reproduces run 2's STOP from a copy of the
login with the token removed. Mutant L85 drops it; its VM run (s0c-mut1 at 564832da, `--only L85`) passed the
baseline and KILLED L85: `mutants-run3-croncfix.txt`. copy-20261209 and tapestage-20261212 have the same exposure; they
get the same token in a second PR (director, 2026-12-13), and neither submits until then.

Pend rule for the re-fenced submit2 (director, 2026-12-13): the probe's test-only start estimate printed 2027-01-12.
At start+10 (cov2d) and start+60, a job still PENDING with a StartTime after the window cap is cancelled (its own job
id only, through the package's stop path), with the reason and StartTime reported, and no retry without the director.
A StartTime before the cap waits.

## D01: a STOP before sbatch no longer leaves TOP behind; run 2's TOP renamed (2026-12-13)

The retry of submit2 (DIR-GO-STAGE0FETCH2-RETRY-20261213, M 21216041, cov2d window ACK-COV2D-S0F2RETRY-20261213T194835Z,
LIVE fence CLEAR) STOPped at the login's first gate at 19:49:27Z:
`STOP /pscratch/sd/j/josephrb/ensemble-stage0fetch2-20261212 exists` (OUT `receipts/submit2-20261213T194927Z/`,
committed unread at a7dca3ef). That gate comes before the lock, squeue and sbatch, so no lock and no job were made. The
TOP was left by the 05:17Z submit2: the login made it (with work/, the deploy clone and login.log) before sbatch refused
the submit (the `-C cron` fix above), and nothing removed it.

The director's ruling (2026-12-13), in the same PR:

- Root cause (D01): a submit that STOPs after `mkdir TOP` and before a job id exists leaves TOP behind and blocks every
  retry. Now the login records TOP's inode right after it makes TOP (`TOPINO`). Any STOP while TOPINO is set renames
  that TOP aside to `<TOP>.stopped-<UTC>-<pid>`, if it is still a directory (not a link) with that inode and the aside
  name is free. Nothing is deleted, so the attempt's login.log and deploy stay as evidence. A TOP that is not the one
  this login made is left as it is ("TOP NOT set aside"). TOPINO is cleared as soon as sbatch prints anything (a job
  id, a cluster-routed id or anything else): from then on a job may exist and TOP stays, as before. A STOP before TOP
  was made touches nothing. Moving the mkdir after sbatch is not possible: `--chdir`, `-o`/`-e` and the job's deploy
  all need TOP/work at submit time.
- The director's addition (2026-12-13, on accepting the design): sbatch may exit non-zero with EMPTY output and still
  have registered a held job, which then has no id to cancel and whose `--chdir` would vanish. So once sbatch has
  been invoked (`SBRAN`), the aside first reads squeue again. If squeue fails, or shows any unended `enss0_*` job (the
  lock's first squeue showed none), TOP is NOT set aside and the lock is kept (as after a failed scancel). Nothing is
  cancelled by guess. Only the unlock mode, under a director GO, clears the lock.
- Run 2's TOP is renamed to `/pscratch/sd/j/josephrb/ensemble-stage0fetch2r-20261213` in the login, the job script,
  fetch, send and the generator's `DEST_TOP2` (tables/stage2.json regenerated: its dest_top changed, nothing else).
- The 05:17Z TOP `/pscratch/sd/j/josephrb/ensemble-stage0fetch2-20261212` stays UNTOUCHED as evidence. It is
  registered in the hub's pscratch inventory (`pscratch-registered-roots.tsv`): owner fs4-readout, purge-eligible
  after KI-113 run 2 is complete, removal only under its own GO. Its contents listing is to be added in a later status
  window. Aside directories (`<TOP>.stopped-*`) made by a future STOP get the same treatment: register, never remove
  without a GO.

Tests: `LoginD01` covers eight cases:
- a failed sbatch that printed nothing (as at 05:17Z): TOP set aside with its login.log, lock dropped, and the retry
  submits;
- the same, while squeue shows a held `enss0_fetch` job: TOP and the lock stay, no scancel, squeue read twice;
- the same with squeue failing after sbatch: TOP and the lock stay;
- the same while squeue shows only an ended `enss0_fetch` job or another name: set aside, lock dropped;
- a STOP before sbatch (dirty wrapper): set aside;
- sbatch that printed an id, garbage or a cluster-routed id: TOP stays;
- a STOP before TOP was made: no aside;
- a TOP replaced after it was made: not set aside.

Two Login tests that removed TOP by hand after a pre-sbatch STOP now assert that it was set aside. Mutants D01–D05
(no aside, no inode guard, sbatch output does not keep TOP, the guard dropped before TOP exists, delete instead of
rename) and D06–D09 (sbatch having run is not recorded; a held job seen still drops the lock; it does not keep TOP; a
failed squeue is read as empty).

Same pattern in the shared login lineage (the director's item 3):
- tapestage-20261212/login_tapestage.sh has the same exposure: `mkdir -m 0700 "$TOP"` at :68, sbatch at :97, and a
  `stop()` that removes nothing.
- copy-20261209/copy_login.sh has the same exposure under another name: `PW=$CR/<class>/<mode>` is reserved by an
  exclusive `mkdir "$PW"` at :142, sbatch is at :245, and `stop()` (:78) cancels jobs but removes nothing. A STOP
  between them blocks a retry of that class and mode with "could not reserve $PW (exists?)".

Each gets its own PR, not this one.

Mutant C36 ("the bound rows are read from every block") is retired (2026-12-14). It removed the `f &&` guard in
connect's `bound_rows`. That guard matters only when the login snapshot holds more than one SUMS heredoc, and since the
one-block login (0f6fff39, 2026-12-12) it holds exactly one, so the mutant is equivalent. The one-block runs did not
re-run C36. The laptop gate mutgate-2163 at 3d2a7ff4 (20:32:54Z-21:00:36Z, 48 run, history only) recorded it as the
one survivor. A second block is refused by C38's test `test_the_login_has_one_sums_block_and_no_path_pinned_twice`.

Two runner and test fixes (2026-12-14):
- The mutant runner's baseline censuses skips by (test id, reason) in the copy mirror and the live tree
  (DIR-RULING-POWER-SKIP-20261214). On Linux the no-git mirror had skipped every launcher test, so connect mutants
  C31-C35 "survived" at cb1573f8; they are UNSCORED there, not survivors. The one copy-only skip,
  `test_check_login_pins_passes_at_head` ("no git checkout"), is exempt only while its covering test
  `test_the_login_has_one_sums_block_and_no_path_pinned_twice` runs and passes. The mirror gets FLEET_HOSTS_REPO
  (#2187), and `--jobs` defaults to 1.
- test_tapestage.py no longer leaves fixture dirs in TMPDIR. Tests that call `self.setUp()` again replaced `self.d`,
  and tearDown removed only the last one (~41 dirs per run). Each setUp now registers `scrub(self.d)` as a cleanup.
  In-process temp dirs go under one private dir per run, and tearDownModule fails the run if anything is left there.
  A merge had left two setUpModule/tearDownModule pairs, the later silently replacing the earlier; `ModuleFixtures`
  now refuses a second definition. Plants: a dropped cleanup, a leaked file and a duplicate fixture each fail the run.

## Run 3: the gen5d group g5 and its A9-tar fallback g5h (modes submit3 / fetch3, submit3h / fetch3h)

The director (2026-12-13; due 12-17) added a third run: the five gen5d prediction npz. Two tables, each ONE group, each
generated by `make_tapestage.py` from committed records only:

- `tables/stage3.json` (schema `stage0fetch-run3/1`), group **g5**: plain pscratch files under
  `/pscratch/sd/j/josephrb/s5p-20260926/`, read by the stager's no-link walk:
  - `gen5d/{genie_cv,genie_mec,gibuu_cv,nuwro_cv}_xsec5d.npz`, pinned by `gen5d-build.json` `generators.<g>.npz_sha256`
    (the path is that record's `npz`);
  - `gen5d_fluxfix/genie_cv_xsec5d_full.npz`, pinned by `SHA256SUMS-s5p-archive-20261006.txt:14`.

  No committed record holds their sizes, so every member has `bytes: null` and its **sha256 is the gate**.
- `tables/stage3h.json` (schema `stage0fetch-run3h/1`), group **g5h**: the same five files as members
  `s5p-20260926/<rel>` of the A9 HPSS tar `/home/j/josephrb/mnv-eav139-a9-hpss-20261206/eav139-a9-raw-20261206d.tar`,
  streamed once with `hsi get -` as s0 is. The records are all in hpss-20261206d's `hpss-stdout.txt`:
  - the tar's sha256 is its "(a)" line, required to equal its stream.sha256 and back.sha256 rows;
  - its bytes (7463485440) come from the hsi-ls-after listing;
  - it has **no md5** (none was recorded): `md5: null`, and the stream is checked on bytes and sha256 only, though its
    md5 is still recorded;
  - each member's sha256 is its pinned.sha256 row (lines 315/318/321/325/357) and must equal the run-3 pin of the same
    file, or the generator refuses.

  This table is for use **only if run 3 runs after the 12-18 pscratch purge**.

The stager's rules for a member pinned by sha256 with no recorded size (`SIZELESS_GROUPS`: g5, g5h):
- g5 (a3-like): the file must be regular, at most `MAX_UNPINNED_FILE` (64 MiB) bytes, and fit what is left of
  `UNPINNED_BUDGET` (2 GiB). It is charged to that budget, and both its copy and its re-read must hash to the pin.
  Otherwise it is unstaged and the run is PARTIAL.
- g5h (a stream group): the same cap and budget apply, but any failure STOPs the run (all or nothing).
- The sizes staged are recorded.
- `NEED_KIB_SUBMIT3` and `NEED_KIB_SUBMIT3H` are both ceil(1.5 × (0 + UNPINNED_BUDGET) / 1024) = 3145728.

Wiring:
- TOP3 `/pscratch/sd/j/josephrb/ensemble-stage0fetch3-20261213` and TOP3H `…/ensemble-stage0fetch3h-20261213`.
- The job runs `--groups g5` or `--groups g5h`; send3 and send3h are one-group sends (G2 = G1).
- The receiver takes one-group runs (`--dest-g5` or `--dest-g5h`). It checks a sizeless pin on sha256 alone, records
  the received size, and holds g5h strict (as s0).
- The launcher uses DEST_G5 and DEST_G5H (`/Users/josephbailey/fs4-readout-data/gen5d-run3/{g5,g5h}`). Their parent
  must be 0700 and the destinations empty before a fetch.
- The login's ONE bound block now holds all four tables; the job gets its own run's 3 rows.

Run 3 changes the login and connect shas. Run 2's submit and fetch stay bound to their own M.

Tests: Stager3, Stager3H, Recv3, Send3, Login3, Job3, Fetch3, Launcher3 and Generator3 (the pins equal the records;
the director's line refs; drift caught, including the A9 cross-check). Until the merge of main (2026-12-15) these 32
tests sat AFTER the `__main__` block, so a direct run never ran them (KI 124's class of defect; MainBlockIsLast now
refuses it). The merge moved them before ModuleFixtures/MainBlockIsLast, gave Stager3, Stager3H and Recv3 the scrub
cleanup (the suite's private temp dir must be empty at teardown), and gave Generator3's record copy the fleet-power
files the generator renders from. On omni-fleet the merged suite runs 241 tests (= the loader's count), OK, 0 skips.

Mutants: U01–U26 are new. S02, S03, S04, S30, S54, S55, R06, R13, G38, R30 and R37 are re-anchored to the edited
lines, with the same mutations. C31–C34 resolve again. NONE of these 41 has run before (the tests that should kill
them never ran: see above). Their first run is on omni-fleet under an ops slot, with the runner's baseline census;
the connect tests run there since the fleet portability work (#2167, #2187).

Run 3 mutant receipt (2026-12-15, omni-fleet, ops slot 1, head ded2ef89):

- `mutants-run5-run3-baseline-probe.txt` is the baseline-only light probe at ded2ef89 (12:25:47–12:28:56Z), run
  with `--jobs 1 --only ZZ-NO-MATCH`. BASELINE PASS; "mutants: 0 run of 330 defined". Live tree skips: none. The
  copy tree's only skip is the director-ruled COPY_ONLY_SKIPS entry (no git checkout), whose cover test ran and
  passed. Power-predicate skips: 0. A separate count at the same head gives live direct Ran 241, live loader 241,
  and copy loader 241 (the copy built with the runner's own `build_tree`).
- `mutants-run5-run3.txt` is the mutant run at ded2ef89 (12:30:27–13:05:35Z, 2108 s, rc 0). Command:
  `--jobs 1 --only "run 3:"`, plus one `--only "<name> "` for each re-anchored name, plus `--only "D0"`. The wrapper
  pre-checked the selection with the runner's own filter: "50 330". A watcher stopped the run if the baseline or
  census lines differed from the probe's; they matched (12:32:41Z). Result: "mutants: 50 run of 330 defined, 0 not
  killed". All 50 were killed by a named test FAIL or ERROR: none generator-refused, none timed out. That covers
  the 41 first-run mutants (U01–U26, the 11 re-anchored S/R/G names, C31–C34), plus D01–D09 re-checked after the
  merge.
- The run-3 mutant claims made before this run do not stand: the tests that should kill them never ran (see above).
  This receipt replaces them.
- The flake named in run 2 has its cause found and fixed (2026-12-15). After the main merge, one live suite run
  failed `Stager.test_the_member_is_re_read_from_disk_after_it_is_written` (target of_inputs_5d.npz.partial). The
  next 3 full runs and 45 isolated runs passed. The fixture bytes are `os.urandom`, and the test's "changed in place"
  write was a fixed `b"X"` at offset 0. That write changes nothing when the random first byte is already 0x58, so
  it fails 1 in 256 per subtest, about 1 in 128 per suite run. A plant in a built copy (first byte forced to `X`)
  makes the old test FAIL on both targets and the fixed test PASS. The test now flips the first byte
  (`first[0] ^ 0xFF`). tapestage-20261212's copy of this test has the same write; it is a follow-up there.
  Mutant effect: a flake can only make a mutant look KILLED, never SURVIVED. In run 5 this test killed only S55, and
  S55 deletes the very re-read the test checks.

## Read 7 and its fixes (2026-12-15)

Read 7 (`read-7/`: codex-school gpt-6.2-sol high, through `hub/outside_read.sh`, packet `git archive` at 2d743258,
P01 filter PASS) said NOT-READY: 1 BLOCKER, 4 MAJOR, 3 MINOR. The director accepted the plan (21:31Z): fix the
BLOCKER, MAJOR 1, 3, 4 and MINOR 1-3; keep MAJOR 2 procedural (KNOWN_ISSUES 134); one scoped read 8, the LAST read;
then change-only mutants under an ops slot. Each item, its test and its mutant are in `read-7/DISPOSITIONS.txt`.

- **The run-3 senders are bound to their tables.** `send_stage0.sh` holds PINS3/PINS3H, written by the generator from
  `tables/stage3.json` and `stage3h.json`. send3/send3h send nothing unless every SHA256SUMS row is one of that run's
  pins, none twice, and `sha256sum -c` re-hashes every staged file to it. send3h also needs a PASS receipt and all
  five pins. send3 may send a pinned subset (a g5 PARTIAL).
- **fetch follows no link inside TOP.** work/, work/logs/ and logs-stage/ must be real directories at their own
  physical paths under TOP, and work/job.jobid a regular file, before any of them is read.
- **The receiver checks the receipt is this run's** (table digest, dest_top, groups, member dests), **reads the stream
  to its end** (only NUL after the tar's end marker), and **holds run-3 files** as `<name>.verified` until the whole
  stream has passed. Then they reach their final names together; on a STOP they stay held and the record lists them.
- **The destination parent must be mode exactly 0700** (connect and receiver), and the receiver opens the path one
  component at a time with O_NOFOLLOW.
- New tests: Chain3/Chain3H (the real stager, sender and receiver in sequence, both groups), EndToEnd3, Recv3Read7,
  the rewritten Send3, Fetch3's link test, Login3's held lock across run modes, and the .verified table dest.
  Fail-before: on HEAD 964efd10's five sources, every new refusal test fails (21 failures, 1 error, all on behaviour).
- New mutants V01-V24. Under ops rule FC3 (read before mutants) they first run after read 8; none is claimed yet.
- These change the sender, receiver, fetch and connect shas (connect pins all four).

## Read 8, the last read, and its fixes (2026-12-16)

Read 8 (`read-8/`: the scoped delta read of the read-7 fixes, codex-school gpt-6.2-sol high, through
`hub/outside_read.sh`, packet `git archive` at ee69a0a0) said NOT-READY: 1 BLOCKER, 4 MAJOR, 2 MINOR. The director
accepted fs4's targeted plan over a private-archive sender redesign. In the ruling's words: "The receiver re-hashing
every member against the table pin, plus all-or-nothing publish, is the real guarantee. What's left is a same-owner
race on its own read-only tree. No read 9." Each item, its tests and mutants are in `read-8/DISPOSITIONS.txt`.

- **Sender:** tar never recurses; RECEIPT.json and SHA256SUMS must be regular files; SHA256SUMS's bytes must be
  exactly the rows checked; the verdict is the top-level one (an awk bracket-depth scan), in every send mode.
- **Fetch:** STOP on any name under TOP holding a newline or a tab, and on a second hard link to job.jobid or to any
  file whose bytes it prints.
- **Receiver:** run 3's receipt must account for exactly the files received (dest, sha256, bytes), and a strict group's
  for none unstaged. From tar's next-header offset to EOF only NUL may follow, at least the two zero blocks of the end
  marker. Publishing is all or nothing: a failure after k of n final links, or a record that cannot be written, takes
  back every final name this run made, and the .verified names go only after the record is written.
- **Launcher:** the destination parent's exact-0700 check now sees the special bits (01700 refuses).
- **The residual race (KNOWN_ISSUES 135, owner fs4-readout, the director's ruling above):** between the sender's checks
  and tar's reads, the account that owns TOP could change its own read-only tree. That cannot reach a final name: the
  receiver re-hashes every member against the same table pin, refuses anything off the table, and publishes all or
  nothing.
- New tests: Recv3Read8, the three Chain3/Chain3H BLOCKER cases (stager -> sender -> receiver), Fetch3's hard-link and
  newline-name cases, the 01700 launcher case, and the V07/V17 fixtures. Fail-before on HEAD c7642605's sources: 30
  subtests fail, all on behaviour.
- Mutants: V25-V40 are new. X01, X06, X10, F02, V03, V11, V19, V20 and V23 are re-anchored to the edited lines with
  the same intent. X02 and X24 are retired as equivalent.
- Mutant receipts: `mutants-run7-read8.txt` is the change-only run at 2b6d49f9 under an ops GO: 72 run, 70 killed, 0
  by timeout. It had two survivors. V26 got a FIFO test. V18 is retired, subsumed by check_members (367 defined).
  `mutants-run8-v26-u13.txt` (FC1 light run at 9480dff8): V26 killed, and U13 killed by the coherent four-file g5h
  PARTIAL test alone (control passes).
- Any run-3 connect GO lands after 17T06:00Z (Perlmutter maintenance), whatever the date.

## Run 4: group (e) 5B period products (modes submit4 / fetch4)

The director (2026-12-21; DIR-RULING-KI113-ITEM5-1221, DIR-RULING-FDCT5B-NO-PUT-1221): KI-113 item 5, 42 files, built
as run 4 of this package. Code and tests only: nothing in this section has run at NERSC. One table,
`tables/stage4.json` (schema `stage0fetch-run4/1`, TOP4 `/pscratch/sd/j/josephrb/ensemble-stage0fetch4-20261221`),
generated by `make_tapestage.py` from committed records only (`RECORDS4`); no sha256, size or md5 is typed in code.

Sources and pins:

- **e5b** (a stream group, as s0 and g5h): 36 members of the 5B Stage 0 HPSS tar
  `/home/j/josephrb/mnv-5d-ct-5b-20261030/stage0-inputs.tar`, streamed once with `hsi get -`.
  - The tar's record is from `fd/receipts-ct/5b/run/preserve/`: sha256 from preserve.log's `[P] … tar` line, which
    must equal `stage0-inputs.tar.sha256`; bytes (1,580,871,680) from that line, which must equal the put line; md5
    `53895079…` from preserve.log's `(md5)` line. The md5 IS recorded, so the stream is checked on bytes, md5 and
    sha256.
  - Members, selected by command (`e5b_selected`) from `INVENTORY.sha256` (51 rows): `unf/{PA,PB,PC}/5b_<P>_b-_j-.npz`
    and `5b_<P>_b<boot>_j-.npz` for boots 1001-1010 (PA), 2001-2010 (PB) and 3001-3010 (PC), plus
    `truth/truth_{PA,PB,PC}.npz`. Member names are the inventory path with the leading `/` dropped (tar printed
    "Removing leading `/' from member names"). Each pin is its INVENTORY row (`pin`: `INVENTORY.sha256:<line>`).
  - Cross-checks, or the generator refuses: the 25 members that RPD's `fd/receipts-rpd/run/stage0.json` pins
    (`inputs_sha256."5b/<rel>"`: the 11 PA and 11 PB unfolds and the 3 truths) equal INVENTORY, 25 of 25; and each truth
    equals `inputs/check_<P>.json` `files.truth`. Both provenances are appended to the member's `pin`.
  - No record holds the members' sizes: `bytes: null`, sha256 is the gate (as g5h), each capped at
    `MAX_UNPINNED_FILE` and charged to `UNPINNED_BUDGET`. The tar holds no hard-link entries: `stage0_preserve.sh`
    (5d-design-20261023/stage0, :18-19) tars exactly the 51 inventoried paths and checks the member count, and the 51
    INVENTORY sha256s are distinct, so no two members share an inode (preserve.log's "Removing leading `/' from hard
    link targets" is tar's notice, as FD-CT-PRESERVE-REPORT.md says of the 3B tar). A listed member that is a link
    would STOP (the stager's rule for every tar group). The table records `non_lat_all_bytes_at_most` = the tar's bytes minus the
    inventory sizes of `lat_ALL.npz` and `lat_ALL_bkg.npz` (4,065,403 B: the 49 other entries, headers included); the
    generator refuses unless it fits `UNPINNED_BUDGET`, and checks those two inventory shas against their INVENTORY rows.
- **elat** (pscratch, a3-like, STRICT sized pins): `/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps/lat_{PA,PB,PC}.npz`
  and `lat_<P>_bkg.npz`, exact names only (`NAMES["elat"]`), read by the stager's no-link walk (a file with more than
  one name is refused). sha256 from `check_<P>.json` `files.lat_npz[1]` / `files.lat_bkg[1]` (its path must be the
  exact dumps path); size from eavail139 `inventory/run-20261201/inventory.jsonl` line 17 (the dumps directory; its
  sha256 must equal check_P's). 1,576,930,972 B in all. `INPUTS.tsv` (ensemble-inputs-inventory-20261207) lists the
  same sizes and shas (a test cross-check).

The strict elat rule (the director): run 4 is PASS only when all six elat files arrive at their pins.

- Stager: a missing or bad elat file (absent, a link, a hard link, another size, another sha256) is unstaged with its
  reason, NAMED in RECEIPT.json `groups.elat.unstaged`, and the verdict is PARTIAL. Any e5b failure is a STOP (a stream
  group stages all or nothing).
- Sender (`send4`): bound to PINS4 as send3 is. Every e5b pinned row must be in SHA256SUMS; a PASS receipt needs all
  42; a PARTIAL may lack elat rows only.
- Receiver (`--dest-e`): e5b is strict (every file must arrive); elat's missing files must be exactly the stager's
  unstaged list; both groups are held as `.verified` and published together, or not at all. recv.json records, per
  received and per bad file, `source` (`{"hpss_tar", "member"}` or `{"pscratch"}`) and `pin_provenance` (the table's
  `pin`); a bad file's `pin` stays the sha256 it was checked against. Every table dest that did not arrive is listed
  under `unreceived` with its source, provenance and the stager's reason, on a STOP too.
- PASS: all 42 arrived; recv.json `counts_for_item5: true`; the receiver exits 0 and the launcher 0.
- PARTIAL (an elat file named as unstaged): the arrived files are published, recv.json says PARTIAL with
  `counts_for_item5: false`, the receiver exits 3 and the launcher 5. **A run-4 PARTIAL does not count for item 5.**
- STOP (any e5b file missing or off-pin, an elat file off-pin, an elat file missing that the stager did not name,
  anything off the table): nothing published, exit 2 (launcher 5).

Destinations: ONE launcher destination for both groups, `DEST_E=/Users/josephbailey/ibu-chi-data/ki113-rebuild/e`
(receiver `--dest-e`). Its parent must be mode exactly 0700 and it must be empty before a fetch, as for the others. The
laptop tree mirrors the 5B run directory: `e/unf/<P>/…`, `e/truth/…`, `e/dumps/lat_*.npz`. Two table dests that would
land on one path are refused.

Quota gate: `NEED_KIB_SUBMIT4` = ceil(1.5 × (the elat bytes + `UNPINNED_BUDGET`) / 1024) = 5455686 KiB (about
5.2 GiB), computed by the generator; the login refuses below it. The job name stays `enss0_fetch`; the login's ONE
bound block now holds 7 rows (5 tables); the job gets its own run's 3 rows; the job runs `--groups e5b,elat`.

Tests (42, all before the `__main__` block): Stager4 (6), Recv4 (10), Send4 (6), Chain4 (4: the real stager, sender
and receiver for both groups, PASS, an elat-missing PARTIAL, an e5b file off the table, a truncated transfer), Login4
(3), Job4 (2), Fetch4 (1), Launcher4 (4, including the PARTIAL exit 5 and the 0700 parent case) and Generator4 (6:
the table is the generated one, every pin is its record, the stager and receiver accept the real table, and 14 drift
cases each refused with its own message). The run-1..3 unknown-mode probes moved from `*4` to `*5`, and the bound
counts from 4/6 to 5/7.

Mutants: W01-W84 (52) are new, one or more per run-4 guard (stager names, groups and sizeless rule; receiver strict,
hold, shared destination, landing, PARTIAL exit and record fields; send4's e5b and PASS checks; submit4/fetch4 wiring;
each generator cross-check). R36, R37, U10, U11 and U13 are re-anchored to the edited lines with the same intent;
`build_tree` copies `RECORDS4`. Run (`--only` the 57 run-4 mutants, at 9e9db2e8): `mutants-run9-run4-9e9db2e8.txt`,
"BASELINE PASS" and "mutants: 57 run of 419 defined, 0 not killed". Its first attempt at 6778cc74 stopped at the baseline
(`mutants-run9-run4-6778cc74-baseline-fail.txt`: "BASELINE FAIL" on Generator4's
`test_the_elat_pins_and_sizes_are_the_records`, which reads `INPUTS.tsv`); 9e9db2e8 makes `build_tree` copy `INPUTS.tsv`.
