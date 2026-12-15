# ENSEMBLE §7 item 3: the class copy (pscratch → CFS → HPSS)

The authority is `../ENSEMBLE-DECLARATION.md` §7.3:

> to CFS, through a cov2d-reviewed copy tool on a dtn or compute node … never a login × CFS read. Then to HPSS by
> streamed `tar | hsi put`, with a manifest and a retrieval check.

Its erratum says `ibucov_f_remote.py` is not the copy route, and that file stays unread. This package copies ONE
class at a time, after the class verifier (`../class-verifier-20261209/`) has passed it. Nothing here has run on NERSC.

## The three phases

Each phase is one submit on its own director GO, inside a cov2d rev 11 window, and each is ONE xfer-QOS job, which
charges no CPU or GPU node-h. The connect is attached, and the OUT is committed before it is read.

| phase | job | reads | writes | pinned by |
|---|---|---|---|---|
| `list` | `ensemble_copy_list.py` | the class stage on pscratch | `$CR/<class>/list/list.tsv` | the class verifier's report, manifest and repeats (the class row) |
| `copy` | `ensemble_copy.py` | the stage (pscratch) | a NEW CFS dir `$DEST_PARENT/<dest_name>`, plus pscratch copies of `COPY.SHA256SUMS` and `COPY-RECORD.json` | the list's sha256 (the GO) |
| `hpss` | `ensemble_hpss.sh` + `ensemble_hpss.py` | the CFS copy | `<hpss_dir>/<archive_name>.tar` on HPSS | the list's and the sums' sha256 (the GO) |

`$CR` is `/pscratch/sd/j/josephrb/ensemble-copy-20261209`. `$DEST_PARENT` is `/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209`.

- **CFS is touched only inside the jobs.** The login step reads only pscratch: the earlier phases' `list.tsv`,
  `COPY.SHA256SUMS` and `copy.out`, at the GO's shas. The fetch reads only pscratch. The copy job writes the two record
  files back to pscratch at the digest its DONE line printed, so no later step needs CFS.
- **xfer-QOS jobs run on xfer nodes,** which are login-class hosts on the cron partition
  (`RECEIPT-20260820-oi50-hashverify.md`: login06; `RECEIPT-20260925-d3-hpss-backup-of-nine-sole-copy-objects.md`:
  login16). An xfer job is NOT a compute job; cov2d corrected its earlier label. cov2d's #1922 fence review (2026-12-09)
  **allows xfer × CFS for the copy and HPSS phases**. The CFS I/O is a write to a NEW directory and a read-back of that
  same copy, both unprotected, and fence() refuses all 36 before any open. The login × CFS ban (director, 12-01) covers
  reads of the 36. If the package ever read a CFS path it did not create, that read would fall back under the ban.
- **The CFS parent is `/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209`.** `.../josephrb` itself is ABOVE a
  protected path, so the fence would refuse every copy; this was cov2d's B1. The copy job creates the parent with one
  `mkdir` (not `-p`) when it is absent. A test fences the REAL literals: this parent and `$CR` in `copy_login.sh` and
  `copy_fetch.sh`. `copy_spec.py` fences every row path, including `hpss_dir`.
- **The login makes no filesystem call on a class row's values.** `copy_spec.py` fences them lexically only
  (`resolve=False`), and the stage must lie under the pscratch root, passed as its third argument: the login passes
  `$P`, the job `${CR%/*}`. A CFS-rooted row is refused before anything is looked up. The job's tools then re-fence
  everything by realpath.

## The files layout (inputs139, 2026-12-11)

The director approved (2026-12-11) copying to CFS the only v2 139 inputs that have no copy anywhere off pscratch:
`bank_v2/cv.npz` (`a91ada46…`, 2,163,649,648 B) and the 8 recomputed `bank_detector_v2/*_denom_nd.npy` (526,976 B
each), 2,167,865,456 B in all. They sit in eav139's binding-1 `out/` (`/pscratch/sd/j/josephrb/eav139-b1-run2/out`),
beside about 70 GB of other files. HPSS is skipped while it is full; the `hpss` phase is not GO'd for this row.
Search: a91ada46, 166d840b (full sha256s) in tracked paths matching hpss|copy|cfs|archive|tar @ 84b2b063e55095467c15703d414e8851aa1b118c: no hits
(43 and 6 files name them: receipts, manifests and records of the files on pscratch).
These files have no class verifier, so the row `inputs139` says `layout: files`:
- `manifest`, `report`, `repeats` and their sha256s are all `null`, and `skip` is `[]`; giving any refuses;
- `stage` = `root` = that `out/`; `context` pins each file to copy by exact relative path at
  `{"sha256": …, "size": …}`; the pinned sizes may not exceed `cap_bytes` (2,200,000,000);
- the pins are the sha256 and size that EVERY committed U-A/U-C verify step (`binding-u1/receipts/fetch-u[ac]-*/out/
  lane*/out/steps.json`, `expect == sha256`) gives each path, and the sha256 `../inputs-139-20261211/inputs-139.json`
  gives the same name. The test `test_the_committed_inputs139_row_is_the_verify_receipts_files` re-derives them.

The list builder takes NO census there (it is another lane's directory) and needs no write lock. It lists exactly the
pinned files as `context` rows. The stage is fenced LEXICALLY first (no lookup before its chain is proven
link-free), then every directory of the stage's chain and of each pinned file's path is lstat'd before any lookup
through it (read 1, B1 list half). Each file must be a regular file of this uid with one link, of the pinned size,
unchanged while it is hashed, at the pinned sha256. A file that is absent, linked, resized or at other bytes refuses.
The job passes no receipts for a files row. The list is fully determined by the row: `copy_spec` computes
`files_list_sha256`, the sha256 of the row's canonical list, and the copy phase refuses unless the GO's list sha256
equals it (read 1, M1). The copy phase re-checks each digest against the list, opens each source with O_NOATIME,
O_NOFOLLOW and O_NONBLOCK (a FIFO swapped in cannot block it), stops before writing past a file's listed size (a
growing source refuses; read 1, M2), and writes a NEW CFS directory, `$DEST_PARENT/inputs139-nocopy-20261211`. The
local gates take `-` for the fetch: `bash gates_local.sh <M> inputs139 -`.

**Accepted residuals for this one copy (the director, 2026-12-11).**
- B2: a same-uid directory swap between the lstat walk and the open was not closed when inputs139 was copied. It
  was accepted for that 2.17 GB copy only, on eav139's written confirmation that nothing of theirs writes under
  `eav139-b1-run2/out`. For every later copy, s7.3 (2026-12-13; HIGH read 1 at f51f7e30 VERDICT FAIL,
  `reads/s73-read1-*.txt`, then the fixes below on the director's rulings of 13T16:2xZ) changes the following.
  - **`ensemble_copy.py`** (see its "DIRECTORY DESCRIPTORS" section).
    - Every source and destination directory is opened from `/` one component at a time with O_DIRECTORY |
      O_NOFOLLOW, and must be the (ino, dev) pass 1 lstat'd or this run made.
    - `lstat_dirs` refuses a re-observed directory whose key differs. It never re-baselines.
    - The `--list` ancestry is keyed. A DEST_PARENT this run makes has its key bound from the descriptor that made
      it.
    - Every open, mkdir, link, unlink and stat after pass 1 goes through those descriptors. A directory swapped for a
      link refuses instead of being followed, and one swapped for another directory refuses at that directory.
  - **`ensemble_copy_list.py`.**
    - The receipts, the specs and each context file are opened through their directory's descriptor, held to the
      lstat's keys.
    - After the read or hash, each is reached afresh from `/` and must still be the file that was read
      (`still()`).
    - `--out` is created through its directory's descriptor and re-reached the same way after the write. If its
      directory moved, the run refuses.
  - **`sbatch_ensemble_copy.sh`.**
    - The job no longer mkdirs DEST_PARENT: `ensemble_copy.make_dest_parent` does (one mkdir, never -p, through its
      parent's descriptor).
    - The job no longer re-reads the list by path before the copy. `--expect-list-sha256` in `ensemble_copy.py` is
      the check, shown to fail closed on a one-byte change (`test_b4_a_list_one_byte_off_*`, mutant C8).
    - The job no longer reads `COPY.SHA256SUMS` or `COPY-RECORD.json` back from CFS. `ensemble_copy.py` writes both
      into the job's PW through its descriptor (`--record-dir`, NEW files, refused up front if either exists).

  **ACCEPTED residuals (the director, 2026-12-13T16:2xZ).**
  - *An empty substitute directory* (read 1 BLOCKER 1). POSIX has no mkdir that returns a descriptor. Between this
    run's mkdir and its O_NOFOLLOW open, a process of this uid can rename the new directory away and put another
    directory of its own in its place. `open_new_dir` refuses any substitute that is not ours, not empty, or not
    nlink 2 (`test_b1_*`, mutants B1a, B2n). An empty substitute of ours is indistinguishable: the copy then writes
    into it, and the data still lands at this run's own destination path.
  - *A held directory renamed INTO a protected tree* (read 1 BLOCKER 3). A descriptor pins the inode, not its place.
    A checked directory moved under a protected tree on the same filesystem during the run would receive the later
    relative opens there. No descriptor scheme in userspace prevents this. It rests on two invariants, enforced
    where code can:
    - (a) One enscopy_ job at a time. The copy login refuses while an enscopy_ job is queued (G4,
      `test_the_single_writer_invariant_a_queued_enscopy_job_stops_the_login`). cov2d's window guard row
      `R4-COPY-SINGLE-WRITER` (`^enscopy_` vs `^enscopy_`) is INSTALLED (DIR-GO-PAIRX-ENSCOPY-20261213,
      2026-12-13T19:59:30Z): row 4 of cov2d's `rev11-installed/pair-exclusions.tsv`, table sha256
      8eaf6874cff46c5671088d32844c1f4b8eec869717eaf099fb8eac02ad0bf719, guard `cov2d-window-guard.sh` sha256
      97ef337fa16cf08baa70d62291f2777047366d5bc03a7a11d5abe07d994bd344 (cov2d harness `test_pair_excl_enscopy.sh`
      303/0). An enscopy_ window is refused while another enscopy_ job is unended or another block declares an enscopy_
      name; several enscopy_ members in one window are not a self-conflict. G4 stays the job-side half.
    - (b) Only this lane writes these trees. This is cov2d's fence on the protected trees, as today.

  **What stays path-based** (metadata, or outside the copy):
  - The list's census walk: `listdir` and `lstat` by path after a separate fence (MAJOR 4 above).
  - The realpath fences, which run before the keyed walks (the B1 copy half below).
  - Pass 1's full-path `lstat`/`realpath` of each source leaf, held afterwards by its key.
  - The verifier's own walk (`v.Root`, `v.load_hashed`), outside this package.
  - Not the list or copy phase's own artifacts any more (s7.3 read 2, B2 and MAJOR): the job prints the digests
    `ensemble_copy.py` and `ensemble_copy_list.py` print, which they take through their own descriptors (the lister
    hashes the exact bytes it writes). Since read 3 the job takes those lines from the child's own stdout, not by
    reopening its phase log, and checks the log by its descriptor's ino/dev.
  - Still by path (s7.3 read 3, MAJOR README): the hpss phase checks the earlier phases' `list.tsv` and
    `COPY.SHA256SUMS` by path (`pfile`, then `sha256sum <`, `sbatch_ensemble_copy.sh` hpss branch) against the GO's
    shas; the hpss phase's own last line is shown by `tail` for display only.

  Tests: `test_b1_*`, `test_b2_*`, `test_b4_*` in `test_ensemble_copy.py`. The first 7 fail against the pre-rewrite
  code, and 4 of them copied through the swap with rc 0. The F7 tests in `test_ensemble_copy_launch.py` follow the
  PW-written records. Mutants: B1a, B2a–B2y, B4a–B4d, and D5 (now the Python mkdir). Re-anchored on the new code:
  C10/C16/C19/C20/C26/C27, A8c/A8e/A22/A24/A24b/A26, R1/R6/R32/R33, B2n/B2o. J3 is retired (the shell list
  check is gone; C8 holds it), and R21 with read 2 (below).

  **Read 2 (codex-school2 gpt-6.2-sol high at 0feb44aa, 2026-12-13T20:51-20:55Z, rc 0; VERDICT FAIL, 2 BLOCKER,
  4 MAJOR, 2 MINOR; report sha256 d4c0b74d…, on the laptop, to land with laptop-final): dispositions.** All
  FIXED on the fleet (lane/ens-copy-dirfd-20261213), on the plan the director took at 13T20:58Z; no design change.
  - B1, an existing DEST_PARENT keyed by the caller's later walk: FIXED. `make_dest_parent` opens it O_NOFOLLOW
    through its parent's descriptor and keys it from that descriptor; both branches setdefault-and-compare, never
    re-baseline; a link refuses (rc 9). Tests `test_b1_an_existing_dest_parent_*`, `test_b1_an_absent_*`; mutants
    B1b, B1c.
  - B2, the job's `pfile` then `sha256sum` of the PW records (two path lookups, the last status unchecked): FIXED.
    The job no longer reads them: the DONE line carries `sums_sha256=` and `record_sha256=`, and the job echoes those.
    R21 (the job's `pfile` of the records) is retired. Tests `test_b2_the_done_line_*`, the rewritten
    `test_f7_a_pw_record_swapped_for_a_link_after_the_copy_is_reported_by_pythons_digest` (the link names other
    bytes); mutants M1c, J8.
  - MAJOR, no keyed re-reach of `--record-dir` after the writes: FIXED. After the writes `ensemble_copy.py` re-reaches
    it by its keys and re-hashes both records through that descriptor against the text it wrote (rc 1 otherwise).
    Tests `test_major1_*`; mutants M1a, M1b.
  - MAJOR, the list phase hashed `PW/list.tsv` by path: FIXED. The job takes the digest from the lister's closing
    `ENS-COPY-LIST <path> rows=N sha256=<hex>` line, which must name `$PW/list.tsv`. Tests
    `test_read2_the_list_digest_*`, `test_read2_a_list_phase_without_*`; mutants J9, J10.
  - MAJOR, B2s/A8c vs B2t called equivalents: AGREED, a coverage gap. Two tests now separate them:
    `test_read2_a_context_file_replaced_in_its_own_directory_*` (the leaf) and
    `test_read2_a_context_directory_replaced_while_hashed_*` (the keyed directory).
  - MAJOR and MINOR, README overstatement and R21/J3 wording: FIXED here (the path-based list above; R21 retired).
  - MINOR, a `read_regular` descriptor leak when `fdopen` fails: FIXED. Test
    `test_read2_minor_read_regular_closes_its_descriptor_when_fdopen_fails`; mutant C28.

  **Read 3 (codex-school2 gpt-6.2-sol high at 0c695ef6, 2026-12-14T10:33:16-10:36:34Z, rc 0; VERDICT FAIL, 1 BLOCKER,
  2 MAJOR, 1 MINOR, README PARTIAL; report `reads/s73-read3-codex-school2-report.txt`, sha256 e638acc6…, record
  `reads/s73-read3-run.txt`): dispositions.** Read 2's B1, B2, both MAJOR fixes, the coverage gap and C28: FIXED per
  the reader. Read 3's own findings, all FIXED (the director approved ONE narrow delta read of these fixes, read 4):
  - BLOCKER, the job read its verdict line back from the phase log by path (`tail` after the child exits): FIXED.
    `child()` runs each phase with its stdout teed to the log through an fd opened noclobber and takes the last line
    from the pipe itself. A Python check then opens the log path O_NOFOLLOW|O_NONBLOCK, requires a regular file with
    the fd's ino/dev, and requires its last line to be the line the phase printed; otherwise STOP. The copy DONE line
    must match the whole canonical form (`^ENS-COPY DONE files= bytes= sums_sha256= record_sha256= atime_moved=$`).
    Tests `test_read3_a_replaced_*_log_*`, `test_read3_an_appended_*_log_*` (list and copy),
    `test_read3_a_done_line_with_trailing_junk_is_refused`; mutants J11 (back to the tail-by-path read, killed by the
    appended-log tests), J12 (the log check ignored), J13 (trailing fields accepted).
  - MAJOR, the record read-back could block on a FIFO or verify a detached file: FIXED. `hash_file` opens O_NONBLOCK
    and checks the record against what `write_new` returned (ino/dev, uid, nlink 1, size); after the read-back the
    record dir is re-reached by its keys and both names are lstat'd against the same identity. Tests
    `test_major1_a_record_swapped_for_a_fifo_refuses_without_blocking`, `..._with_a_second_link_refuses`,
    `..._grown_in_place_refuses`, `..._rewritten_in_place_same_size_refuses_at_the_hash`,
    `..._moved_after_the_read_back_refuses`, `test_major1_the_record_dir_moved_after_the_read_back_refuses`; mutants
    M1d, M1e, M1f. An O_NONBLOCK mutant is not made: it would hang to the runner's suite timeout; the FIFO test guards it.
  - MAJOR, the list written in the locale encoding but hashed as UTF-8: FIXED. The lister encodes once
    (`text.encode("utf-8")`) and parses, writes and hashes those bytes. Test
    `test_major2_the_list_is_written_as_the_exact_bytes_given`; mutant M2a (a latin-1 write).
  - MINOR, `make_dest_parent` leaked the leaf descriptor when `fstat` failed: FIXED (close in a `finally`). Test
    `test_minor_make_dest_parent_closes_the_leaf_descriptor_when_fstat_fails` (the planted failure fires on the leaf's
    own fstat only); mutant C29.
  - README PARTIAL: FIXED here (the path-based list above, (v) scoped, R21/J3 history marked, the obsolete "no DONE
    digest" residual removed); the `ensemble_copy.py` docstring now says what is re-read with and without
    `--record-dir`. Re-anchored with read 3: D5, B2v (0 matches since read 2), and B4a–B4c, B1b, M1a on the new code.

  **Read 4 (codex-school2 gpt-6.2-sol high at cd3ded53, 2026-12-14T11:10:12-11:12:27Z, rc 0; the director's ONE
  narrow delta read of read 3's fix diff, no read 5; report `reads/s73-read4-codex-school2-report.txt`, sha256
  8445b9c9…, record `reads/s73-read4-run.txt`): VERDICT FAIL, no new BLOCKER.** Read 3's BLOCKER and both MAJORs:
  FIXED (J11 judged a faithful revert, killed by the appended-log tests; J12, J13, M2a killed). Its one NEW MAJOR:
  - The log check compared decoded text (UTF-8 with replacement, Unicode `splitlines()`) to a `tail` line that is
    bytes split at LF, so a genuine last line with a non-UTF-8 path or U+2028 turned success into STOP 2, or lost a
    failing child's status: FIXED. The check takes the log's last LF line as bytes, as `tail -n 1` and `$(...)` give
    it (NULs dropped), and compares it to `os.fsencode` of the line the job captured. Tests `Read4Child` (the job's
    own `child()` text in a bash harness: a Latin-1 line passes with rc 0, a U+2028 line keeps rc 3, no trailing
    newline and an empty last line pass); mutant J14 (the decoded compare), killed by the first two.
  - A planted `$PW/<mode>.out` now STOPs (rc 2) where the old redirect failed with rc 1: deliberate. The job refuses
    before the phase runs with the STOP code; `test_f7_a_planted_phase_log_in_pw_is_not_overwritten` and
    `test_read4_a_planted_log_stops_with_rc_2_before_the_phase_runs` assert rc 2 and the STOP line.
- B1 copy half (the copy resolves source and destination paths before its directory walk): covered by cov2d's fence
  for this copy, not by code here.
- A failed copy leaves its NEW destination directory in place: files copied and verified before the failure keep
  their final names, and the failing file stays `.partial.`. A retry refuses that directory. No file is linked to its
  final name before its own digest check passes (ensemble_copy.py steps 3-6), and the copy's run record (PASS) is the authority for a completed
  copy; nothing may consume the directory without it. A retry needs a GO with a new destination name (closure read 2,
  MAJOR 2's retry half: proposed as a residual for the director).

## The arrays-a layout (universes, 2026-12-11)

The (A) arrays classes (`../arrays-a-20261210/`) were verified on their production work directory (PW) itself
(`../verify-arrays-20261211/`), so their row says `layout: arrays-a`, and `stage` = `root` = the PW. The original
census walked the whole class root and would have refused the PW's own records. The director approved this delta
(2026-12-11). After read 3 (below) the row PINS everything the list may take besides the evidence:
- **`skip`: the exact top-level directory names the census does not enter.** For universes they are `deploy` (the
  clone at M) and `verify-20261211T071438Z` (the class verification). A pinned name must be a real directory (lstat;
  a file or a link refuses), and the job prints the skipped names. Nothing else is skipped: a file anywhere else that
  is not evidence, rejected or a pinned context path refuses the list (test `ArraysA`, 29 planted places, including
  an impossible-timestamp verify name and three lookalikes of real record names). A later verification directory in
  the PW (e.g. LR's §7.2 second-reader job) is NOT skipped until a new row names it, so the list refuses until then.
- **`context`: every other file of the PW, by exact path, at its sha256.** The 453 pins come from the committed
  production fetch's MANIFEST (`../arrays-a-run-20261211/fetch-20261211T051000Z/s.out`: every PW file but deploy/);
  the one file over its 64 MiB hash limit, `first/table/of_inputs_5d.table.npz`, is pinned at the producer's own
  sha256sum line in the same fetch. Attempts are taken from the pinned manifest and repeats table, not from names
  (test `ArraysARealPW` re-derives the pins and must equal the row). A pinned path that is absent refuses.
- **How a context file is read.** Every directory to it is lstat'd; the leaf is opened O_NOFOLLOW and O_NONBLOCK (a
  FIFO cannot stall the list) and, before any byte is read, must be a regular file of this uid with one link (a hard
  link to a protected inode is never read) and the census's identity (ino, dev, size, mtime, ctime). The identity is
  re-checked on the descriptor after the hash and on the path; the digest must equal the pin.
- **The PW must be write-locked** (the verification's `verify_guard.lock`: no write bit on the root or any entry the
  census enters), and the list refuses an entry with a write bit. This is a mitigation, not writer exclusion (read
  4): a process of this uid can restore a bit, change the PW and relock it. The GO's sequencing coordinates the named
  jobs; it is not exclusion of every process of this uid. The census of a locked PW also refuses any file that is
  not this uid's with one link.
- **Attempts** (accepted, witness and rejected) must have the shape `<main|repeat>/task-N/<name>`, so none lies
  inside another. arrays-a takes NO rejected attempt (read 4); under reruns a rejected attempt must hold a
  `rejected` row.
- **The row must agree with the job's arguments**: the list reads `--specs` (copy-specs.json, a bound blob; fenced,
  every directory lstat'd, read by `read_own`) BEFORE any receipt, validates the row with the job's `--stage-root`,
  and refuses unless its layout, stage, root and every receipt path and sha256 are the arguments'. `--out` may not
  lie inside `--root`. The receipts and the specs are read by `read_own` (O_NOFOLLOW, O_NONBLOCK; a regular file of
  this uid with one link before any byte is read). The census, and so the write-lock check, runs before any done
  marker is read.
- **The receipts** are the verification's `out/` files (`receipt` rows at the row's pins). They lie in a skipped
  directory, so they are never also census files.
- **Under `layout: reruns`** the row pins `skip: []` and `context: {}` (anything else refuses), no lock is required,
  and the root must lie strictly under the stage. The specs, row-agreement and `read_own` receipt checks apply to
  both layouts.

The universes row is `copy-specs.json` `universes`. Its receipts are verify-20261211T071438Z's `out/`, at the
digests the committed verify fetch printed (`../verify-arrays-run-20261211/fetch-20261211T074107Z/s.out`; a test
checks them). The copy is 1,116 attempt files (186 attempts, 24,580,767,963 B) plus 453 context files
(1,218,257,881 B) plus the three receipts: 25,799,261,794 B, under `cap_bytes` 26,000,000,000 (read 3 re-derived
these). The copy and hpss time limits are 02:00:00 (the director, 2026-12-11; read 3: an hpss hour needed about
14.3 MB/s across both HPSS transfers; read 5: the copy's hour moved about 77.4 GB of I/O). The
director's reserves: 0.1 CPU node-h per phase, 0 GPU, cfs 25 GiB, pscratch 4. Each phase gets its own fence and GO.
The list and LR's §7.2 second-reader job are never live on the PW together (cov2d sequences them).

### The director's GO terms (2026-12-11, after read 5)

- The hpss limit is 02:00:00, with a status check scheduled at start + 10 min.
- A retry after any timeout needs the director's separate recovery GO naming exactly what is removed (phase PW,
  CFS destination, `.tar.part`).
- The copy limit is 02:00:00 (in the row).
- The copy LIST runs BEFORE LR's §7.2 second-reader job on the PW. The row pins the exact skip names, so a later
  verification directory would make the list refuse until the row names it.
- Read budget: read 6 is the last, unless it finds a NEW BLOCKER outside the ruled classes (a race, the toolchain,
  a pre-existing PW link). Every other finding is recorded here as KEPT. A read 7, if needed, runs at MEDIUM and is
  scoped to that fix only.
- Mutant run 10 (85 mutants) is approved in full. It runs only on the ops-director's slot GO.

### Read 3 (codex-school2 gpt-6.2-sol HIGH at 5880571d, NOT GO-READY): dispositions

codex-school refused with "Your workspace is out of credits", so the read went to codex-school2 (`reads/read3-*`).
1. BLOCKER, context names were filename families: FIXED, exact path pins at sha256 (above); tests plant
   `tables/arrays-a-planted.json`, `main/task-999/arrays-run.json`, `logs/env-main-0-999.log` and more.
2. MAJOR, `verify-20261399T999999Z/` skipped: FIXED, the skips are exact names in the row.
3. MAJOR, a rejected container could exempt files: FIXED, the attempt shape (no nesting), accepted/rejected
   disjoint, and the presence check counts `rejected` rows only.
4. MAJOR, the walk relies on a frozen PW: MITIGATED, not FIXED. The list now requires the write lock (only the owner
   can change an entry, by first restoring a write bit), checks each context file's identity before and after it is
   read, and refuses `--out` inside `--root`. The walk itself is still path-based, not dirfd-relative. The verify
   directory is not locked (the guard skips its own VDIR); `login_verify.sh` makes it `mkdir -m 0700` (its live
   mode is not recorded), and every receipt is checked against its pin. Residual: the owner's own processes, which
   the GO sequencing coordinates for the named jobs only (read 4's wording).
5. BLOCKER, a hard link read before copy refuses it, and a FIFO could block: FIXED, uid and nlink and type are
   checked on the descriptor before any read, with O_NONBLOCK. The uid check has no test (a test cannot chown). <!-- absence-ok: a statement about this package's own test coverage, not a result -->
6. MAJOR, a same-size edit while hashing: FIXED, the identity key at the open, after the hash, and on the path, and
   the digest must equal the pin.
7. MAJOR, A15 survived: FIXED, `JobArraysA` runs the job's list phase on an arrays-a fixture PW and a planted
   lookalike (run 7 recorded A15 SURVIVED at 5880571d; the next run must kill it).
8. MINOR, `"arrays-a\n"` accepted: FIXED, every row pattern uses `fullmatch` (tested).
9. MAJOR (before this delta), the HPSS read-back's tee into `tar -tvf`: NOT CHANGED. A broken pipe fails closed
   (the archive keeps its part name, see Premises), and the `.part` stream can be re-read by hand. The wall time:
   the limit is now 02:00:00. (Corrected by read 4: the pilot does NOT measure throughput; see below.)

### Read 4 (codex-school2 gpt-6.2-sol HIGH at 1ee3bd19, closure of read 3: NOT GO-READY): dispositions

codex-school was still out of credits (`reads/read4-*`). Read 4 re-derived the 453 pins, both skip names, all 186
attempts' SHA256SUMS and the 1,572-row, 25,799,261,794-byte list from the packet, and found every pin correct.
- R3 #1, #2, #6, #8: confirmed FIXED.
- R3 #3, PARTLY FIXED. Read 4 found that a reruns-style rejected attempt whose STOP marker was deleted after
  verification still exempts a planted file below it. FIXED for this delta: arrays-a now takes NO rejected attempts
  (universes has none), so the case cannot arise under arrays-a. RESIDUAL (reruns, pre-existing): a rejected
  attempt's files are not bound to an inventory or marker. The kind check on the presence test narrows this.
  Mutant A20, which drops that kind check, has no killing test and is recorded as surviving. <!-- absence-ok: a statement about this package's own mutant coverage, not a result -->
- R3 #4, PARTLY FIXED. The README's earlier wording overstated the fix. The write-lock check is a mitigation, not
  writer exclusion. A process of this uid can restore a write bit, change the PW and relock it, and a descriptor
  already open for writing survives chmod. The verify directory is created `mkdir -m 0700` by
  `../verify-arrays-20261211/login_verify.sh`, but the packet does not record its live mode. The walk is still
  path-based. RESIDUAL, accepted for the director's decision: the GO's sequencing (no other job of ours on the PW
  while the list runs) is the exclusion. --out inside --root refuses.
- R3 #5, PARTLY FIXED. The receipts and the specs now go through `read_own` (O_NOFOLLOW, O_NONBLOCK; regular, this
  uid, one link before any byte is read; tests for a hard-linked receipt, a FIFO receipt and a hard-linked specs
  file). RESIDUAL: the attempts' done markers are read by the class verifier's own `Root` reader, a bound blob of
  another package. They sit under the write lock, which is now checked BEFORE any marker is read, and each is
  pinned by its manifest digest.
- R3 #7, PARTLY FIXED. A15 is covered by `JobArraysA`. `ArraysARealPW` still counts every file below an attempt
  as evidence and does not rebuild the SHA256SUMS sets. Read 4 did that rebuild by hand from the packet and found
  1,116 evidence files.
- R3 #9, NOT FIXED (pre-existing). The earlier README sentence "throughput is measured by the hpss phase's own
  pilot" was WRONG: the pilot is a tiny put/get round trip and records no throughput. 02:00:00 needs at least about
  7.17 MB/s across put and get, before hashing. OPEN for the hpss GO: the director sizes the limit, or a timed
  transfer measures throughput first.
- NEW #11, BLOCKER: the `--specs` read came before the fence. FIXED. --specs is fenced, every directory to it is
  lstat'd, and it is read by `read_own` before any receipt. The row must also agree with every receipt path and
  sha256. The census, and with it the write-lock check, now runs before any done marker is read.
- NEW #12, MINOR: FIXED. `skip: [[]]` now refuses cleanly; the list takes `--stage-root` (the job passes the same
  `${CR%/*}` as copy_spec.py) instead of deriving it; the usage example shows an absolute --specs.
- NEW #13: A7 (`return pin` after `got == pin`) is equivalent and is retired. The uid check and the context open's
  O_NOFOLLOW now have tests (a mocked fstat of another uid, with no `os.read` of the file; a leaf swapped for a link
  after the census). A20: see R3 #3.
- #14: no defect. The live PW's entry types, uids and links are first checked by the list phase itself; its GO is
  that check.

### Read 5 (codex-school gpt-6.2-sol HIGH at d37106ef, closure of read 4: NOT GO-READY): dispositions

codex-school had credits again (`reads/read5-*`). Read 5 replayed `build()` on the real row and receipts with
reconstructed markers. It got the expected 1,572 rows and 25,799,261,794 bytes, with 0 unclassified files, and
confirmed that R3 #1, #2, #6 and #8 and read 4's #10 are fixed.
- R4 #13, the mutant runner: A8d, A8e and A22 matched twice and R1 matched zero times, so run 9 (begun at
  d37106ef) was STOPPED as void. FIXED: the context and receipt readers now have distinct text, and every one of
  the 185 anchors matches exactly once (checked before run 10). Two more mutants survived by inspection:
  - the uid check in `read_own` alone;
  - the report sha256 alone.
  Each now has a test (A23b, A27b).
- R4 #11, the specs read. FIXED:
  - The specs are fenced lexically before any lookup, then every directory to them is lstat'd (the walk no
    longer builds `//pscratch`).
  - The list hashes the bytes it parses and compares them with `--expect-specs-sha256`, which the job takes from
    its checked `bound.sha256`.
  - A row/receipt mismatch names the field.
  - `read_own` reports the real open error.
- R4 #5, the done markers. FIXED for arrays-a: the census of a locked PW now refuses any file that is not this
  uid's with one link, and it runs before any marker is read (tested with a hard-linked marker, with no
  `load_hashed` call). RESIDUAL: a FIFO swapped in for a marker after the census, by this uid, can still block the
  verifier's own reader. This needs the owner, and the job's time limit ends it.
- New #15, a reruns regression: the census could enter a linked root before `v.Root` refused it. FIXED: the
  root's whole chain is lstat'd before the census (a test checks that no `listdir` runs under the link).
- R4 #4, the write lock: the wording is now "coordination of the named jobs", not exclusion. Unchanged otherwise
  (RESIDUAL, as above).
- R4 #3 (reruns rejections, A20), R4 #7 (`ArraysARealPW` does not rebuild the SHA256SUMS sets; read 4 and read 5
  each did it by hand: 1,116 evidence files) and R4 #12 (a standalone caller supplies `--stage-root`): RECORDED, as
  before.
- R4 #9 and new #16, OPEN for the GOs, not code:
  - The hpss time limit needs a measured throughput.
  - A copy or hpss timeout leaves its phase PW, the CFS destination or `.tar.part` occupied, so a retry refuses.
  - The copy phase's hour moves about 77.4 GB of I/O.
  - If `hsi mv` succeeds but the next `hsi ls` fails, the archive is reported under its part name.
  The director decides each GO's limit and a recovery path for occupied names.
- R4 #14: no defect. Read 5 expects the real list to pass. It asks that the authorized list run record the
  canonical paths and the eligibility (uid, links) of the three receipts and the deploy specs on the xfer node. A
  symlinked ancestor there refuses, which is the intended outcome.

### Read 6 (codex-school gpt-6.2-sol at 91905a21, the last read under the director's budget): dispositions

The first attempt at HIGH was stopped by the reader's content filter while it was modelling a link change after
the census (`reads/read6-attempt1-run.txt`). Its partial output had already rebuilt the expected 1,116 + 453 + 3
rows and 25,799,261,794 bytes. The retry ran at MEDIUM, with the director's ruled classes (timing windows, the
toolchain, pre-existing PW links) marked out of scope. Verdict: NOT GO-READY, with **no BLOCKER**. Under the
budget there is no read 7, and the items below are FIXED or KEPT:
- #5, MAJOR: a bound row that adds `main` to `skip` let the verifier read a marker before the missing-evidence
  refusal. FIXED: every done marker must be a census file (eligible, not skipped) before any marker is read. Tested
  with no `load_hashed` call.
- #13, MAJOR: four more mutants survived by inspection. Each now has a test:
  - the census uid alone (A30b: a marker of another uid, by a mocked lstat);
  - the specs fence resolving (A25b: `realpath` is never called on the specs);
  - the manifest path alone (A27c);
  - the repeats path alone (A27d).
  A31 covers the new marker check. A20 is KEPT, as recorded.
- #11, MINOR: the job now stops if reading the specs digest fails. KEPT:
  - the refusal-order details (a missing specs file is reported before a malformed receipt argument);
  - the shared directory walker's `PASS 1` prefix in list messages.
- #12, MINOR: KEPT. A standalone caller's `--stage-root` is trusted configuration; the job passes `${CR%/*}`.
- #4, NIT: FIXED. The older read-3 wording ("excludes", "mode 0700") is corrected below to match read 4's.
- #16, NIT: KEPT for the director's GO terms (above). The hpss `fin` line can name the part name after a successful
  `hsi mv` whose `hsi ls` fails; the recovery GO checks both names.
- #1-#3, #6-#10, #14 and #15: confirmed fixed or accurately recorded.

## The latredump layout (laterals, 2026-12-11)

The laterals class is to be verified on §8 run 3's PW (`ensemble-latredump-20261210b`) by verify-arrays-20261211's
`--mode latredump` (pending: that job has not run). That PW has the arrays-a shape, with the class root being the PW, a write lock, pinned `skip`
and `context`, and no rejected attempt. Only its attempts differ: they are `<main|repeat>/<endpoint>` (two
components, one directory per endpoint and pass), so the layout `latredump` is the arrays-a layout with that attempt
rule (`ensemble_copy_list.PW_LAYOUTS`; copy_spec accepts it with the same skip and context rules). Its class row
in copy-specs.json (skip: `deploy` and the `verify-<UTC>` directories; context: every other PW file at its sha256
from run 3's fetch) is added with the verification's receipts, after a class PASS. <!-- absence-ok: the scope of a pending job, not a claim that a result does not exist -->

## Commands (laptop, from this directory, on the director's GO)

Before each phase's fence, at that phase's M (register row L06, the director 2026-12-11):

```
TMPDIR=<a private dir> bash gates_local.sh <M> <class> <repo path of the class's committed verify fetch s.out>
```

It runs every gate that depends ONLY on committed files on `git archive M`: the login's (L1a–L5), the job's before
the builder (J1–J3), and the list builder's before it touches the PW (J4–J8: `row_of` on the job's exact argv, the
committed receipts). Exit 0 only when all 17 pass; 1 on any FAIL; 2 on a usage or setup error. Its output, with the
command and the script's sha256, goes into that phase's pre-record under `pre/`, committed before the fence. Live
state (the window, squeue and sacct, the quota, the PW mkdir, the clone, the scontrol readback, the census of the
live PW) is checked only in the window.

```
connect_ensemble_copy.sh <this file's sha256> <cov2d token> submit <M> <class> list   [--check-only]
connect_ensemble_copy.sh <sha> <token> fetch <class> list                              # commit the OUT unread
connect_ensemble_copy.sh <sha> <token> submit <M> <class> copy <list sha256>
connect_ensemble_copy.sh <sha> <token> fetch <class> copy
connect_ensemble_copy.sh <sha> <token> submit <M> <class> hpss <list sha256> <sums sha256>
connect_ensemble_copy.sh <sha> <token> fetch <class> hpss
```

Every row names its `layout` (`reruns`, `arrays-a` or `files`, above). `<class>` is the class's launch slug: the declaration's name in lowercase, with each run of other characters turned
into one `-` (`C_PL,5D` is `c-pl-5d`, `model spread` is `model-spread`). `ensemble_copy_list.py` resolves it to exactly
one class, and the slug keys the class's row. M is a commit holding this package and the class's row in
`copy-specs.json`. The committed table holds two rows, `universes` and `inputs139` (above); each further class's row
is added, from its class verifier's receipts, once that class has landed. After each submit:
- register the job id with cov2d (`cov2d-window-release.sh TOKEN --register 'ID:enscopy_<phase>' --fence FENCE_OUT
  --out COMMIT:PATH`);
- schedule a status check at start + 10 min (the director's rule for every submit).

Each fetch's OUT gives the sha the next GO names:
- `list.tsv` from the list fetch;
- `COPY.SHA256SUMS` from the copy fetch, which equals `sums_sha256=` in its DONE line.

## Files

| file | what it is |
|---|---|
| `ensemble_copy_list.py` | (a) the copy list (`ensemble-copy-list/1`) of one verified class: its evidence, rejected attempts and receipts. A census must equal the list exactly. |
| `ensemble_copy.py` | (b) the copy: the fence; pass 1 (lstat only); then, per file, O_NOATIME/O_NOFOLLOW open, the key check, an exclusive partial, fsync, a re-read, and a link. `COPY.SHA256SUMS` and `COPY-RECORD.json` are written exclusively. |
| `ensemble_hpss.sh`, `ensemble_hpss.py` | (c) the archive, on cov2d's b2 stream: GNU tar into `hsi put -`, each member at its sums digest; hashcreate and hashverify; a read-back teed into `tar -tvf -` while the stream and every member are re-hashed; then `hsi mv` from the part name to the final name. |
| `sbatch_ensemble_copy.sh` | (d) the job script for the three phases: the deploy at M (clean, bound blobs), the class row, then one phase. It fills `ensemble_hpss.sh`'s value block in the job. |
| `copy_login.sh`, `copy_fetch.sh`, `connect_ensemble_copy.sh` | (d) the login step (gates, deploy, one sbatch), the read-only fetch, and the laptop launcher. The launcher's gates, snapshot and ssh step are `connect_latredump.sh`'s (#1898) unchanged. |
| `copy_spec.py`, `copy-specs.json` | one strict row per class, printed as `S_*=` lines that are safe to eval |
| `gates_local.sh` | the L06 replay of the committed-file gates at a GO's M (above) |
| `fill_pins.py` | writes the bound blobs into `copy_login.sh` and the two script pins into the launcher; `--check` fails on drift |

## cov2d's fences (2026-12-09), and where each is met

- **(i) The read set is disjoint from the 36, with no `.tape` component, and no login × CFS.**
  - The 36 are embedded in `ensemble_copy.py`, from the committed `production-config.ready.json`, at a pinned sha256
    (test: `Protected`).
  - `fence()` refuses EQUAL, UNDER and ABOVE, first by spelling, then by realpath. The lexical pass ends before
    `realpath()` runs, so a written path that names a protected tree is refused without a lookup inside it. It covers
    the stage, every listed path, the receipts, `--list`, `--out`, each census directory before it is listed,
    DEST_PARENT, DEST and every HPSS member, before any open.
  - Every path argument of the list builder must be absolute and already normalized as written: `alias/../x` is
    refused, not folded.
  - `clean_parts()` refuses an empty, `.`, `..` or `.tape` component; `copy_spec.py` refuses the same in every row
    path.
  - At M, cov2d gets the exact source list: the list phase's `list.tsv`, which is the copy's whole read set.
- **(ii) cov2d_ssh_gate CLEAR.** `cov2d_ssh_gate.py` on the five shells gives "SSH GATE: CLEAR (0 finding(s) in
  5 file(s))". The one ssh runs with `-F /dev/null -o ControlPath=none -o ProxyJump=none -o ProxyCommand=none`.
- **(iii) A rev 11 window.**
  - The launcher refuses without the held token in `~/.cov2d/window.lock`.
  - Reserves, per cov2d's ruling: `pscratch=4` for ALL three phases (`NEED_KIB` is 4 GiB); `cfs=0` for list and
    hpss; for copy, `cfs` = ceil(cap_bytes / 2^30) GiB. The copy refuses a list whose total exceeds `cap_bytes`.
  - `cpu=0 gpu=0` holds only if the GO request cites a receipt showing an earlier xfer job charged 0 node-h (sacct or
    iris for oi50 or a b2 HPSS job). Without one, reserve the wall in node-h.
  - FENCE_OUT is cov2d's own fence output, written at M under `cov2d-fences-20261207/ens-copy-<M8>/`:
    - list: the code at M plus the class row;
    - copy: the same, plus the class's `list.tsv`;
    - hpss: the same, plus the copy's record members.
- **(iv) Register the job ids** with `cov2d-window-release.sh --register` after each submit (Commands, above).
- **(v) `..` and symlinked components are refused before anything opens** (the Python phases; the shell guards below are
  lstat-then-open checks, two lookups each, s7.3 read 3). Pass 1 lstats every component of the stage
  and of each path. A link is refused, and each file must be its own realpath. The opens are O_NOFOLLOW.
  - The receipts are lstat'd down from the root and opened O_NOFOLLOW; `--list` is opened O_NOFOLLOW; the HPSS
    `--dest` must be its own realpath before its sums are read.
  - The login, the job and the fetch refuse a symlink anywhere from `$CR` down, top-down (each name is lstat'd, nothing
    is followed). Every guard tests `-L` BEFORE `-d`/`-f`, so a link's target is never stat'd. Every pscratch file
    they read must be a regular file. The fetch prunes and reports a `.tape` directory, ignores a symlinked job id,
    STOPs (exit 3) on a linked `logs/`, `lane/` or `lane/hpss/` rather than glob it, and lstats every component of a
    manifest record before hashing it.
  - `--out` (the list builder), `--list` (copy, HPSS) and the HPSS `--dest` are fenced lexically, then their
    directories are lstat'd from the root, before any `realpath()` or open.
  - The job's `bound.sha256` must name exactly the nine bound files. The record files it exports must be regular, and
    it writes under `noclobber`.

## Premises to confirm on the real entrypoint (the smoke)

The director requires a real-entrypoint smoke before the first submit. Its natural form is the first class's `list`
phase: it is read-only on pscratch and runs every link of the chain except CFS and HPSS. The `hpss` phase carries its
own put/get pilot. These premises are measured there, not assumed:
- root_6_28's python (`-I -B`, without `-S`) imports numpy, which the class verifier needs. The job checks this and
  records the version.
- `sbatch -q xfer --licenses=SCRATCH` is accepted (the repo's precedent: `hpss_preserve_negweight.sh`), and the job
  sees pscratch and, for copy and hpss, CFS.
- GNU tar's `-tvf -` line format is the one `ensemble_hpss.py tvf` parses (cov2d's b2 parsed the same format).
  - If tar stops reading before the stream's end, tee fails and the archive keeps its part name (fail-closed).

## Tests

- `test_ensemble_copy.py` (85 at the files-layout commit): the list and the copy, on the class verifier's fixture,
  verified by the real verifier first; `Files` (8): the files layout's list and copy.
- `test_ensemble_hpss.py` (37): the filled `ensemble_hpss.sh` under bash, with stub hsi and hpssquota (a fake HPSS
  dir) and a GNU-style `tar -tvf`. It covers the happy path, every refusal before HPSS, and every failure after the
  stream (the archive is not renamed).
- `test_ensemble_copy_launch.py` (76 at the files-layout commit; the 50 counted at `e583a814` held 7 inherited
  duplicates, 43 unique). `JobFiles` runs a files row through the real job script, list then copy:
  - `copy_spec`; the pins; the ssh options;
  - **list → copy → hpss end to end through the real job script** on the fixture, with a fake CFS and stub hsi;
  - the job's, the login's, the launcher's and the fetch's refusals;
  - `Read1*` and `Read2*`: one STOP test per read-1 and read-2 fix, each built from the reader's own reproduction, and the single-writer
    invariant's own test (`test_the_single_writer_invariant_a_queued_enscopy_job_stops_the_login`).
  - GNU `sha256sum -c --quiet`, `find -printf` and `stat -c` are Python stand-ins (macOS has none of them).

```
python3 -B test_ensemble_copy.py && python3 -B test_ensemble_hpss.py && python3 -B test_ensemble_copy_launch.py
python3 -B fill_pins.py --check
```

## The login revision after tier3-design's parity review (2026-12-11; before the HPSS GO)

tier3-design's parity review of the package at `b48ac6c1` found PARITY OK, with 0 blockers and notes N1–N7. The
director's ruling: the copy phase runs at `b48ac6c1`, with cov2d's start+10 checking the job's fields as a
compensating term, and N1, N3, N4 and N5 land in ONE revision before the HPSS GO. That revision:

- **N1**: `copy_login.sh` refuses, before any Slurm call, if a Slurm input variable is set in the login environment:
  SBATCH_*, SALLOC_*, SRUN_*, SLURM_JOB_ID/JOBID, SLURM_CLUSTERS, SLURM_CONF or SLURM_CONF_SERVER. These are the
  siblings' list. **N2**: PYTHONPATH, PYTHONHOME, PYTHONSTARTUP and PYTHONUSERBASE are shown, not refused, because
  every python here runs `-I`.
- **N3**: the submit is `sbatch --hold`, with a bare job id only. A cluster-routed `id;cluster` stays held and is
  never released; a non-id refuses. The job's ONE `scontrol show job` record is then parsed as verify-arrays parses
  it: whole-line free-text fields are kept out of the token parse; a comment-type field refuses; each checked key
  occurs exactly once. It must show PENDING with Reason JobHeld or JobHeldUser, the asked JobName, Account m3246,
  QOS xfer, the row's TimeLimit, one node, and no array. Only then is the job released. `Licenses=` is printed but
  not asserted, because its real format is not yet on record; cov2d's start+10 of the copy phase records it, and a
  later revision may pin it.
- **N4**: the cancel is verify-arrays': by id and by the armed job name (`enscopy_<phase>`, checked against
  `^enscopy_(list|copy|hpss)$`). Each scancel and the squeue after run under `timeout 20`, and sbatch under
  `timeout 60`. What is still queued is reported, and a failed cancel says CANCEL FAILED, in the output and in
  `logs/cancel.log`. TERM, INT, HUP and PIPE traps stop and cancel; EXIT cancels unless the release completed.
- **N5**: on Linux, `ensemble_copy.py` and `ensemble_copy_list.py` refuse when the python has no `os.O_NOATIME`
  (rc 3 for the copy, 2 for the list), as `pfb_s_copy_remote.py` does, instead of falling back to a plain open.
  Off Linux (these tests) the rule is off, and `test_need_noatime_is_exactly_linux` pins the switch.
- **N6** (creates by path string, not `dir_fd`) and **N7** (no fsync of the parent directories after the
  link/unlink) are kept as residuals. The destination is a new 0750 directory this job made, and the per-file
  re-read and the DONE line make a lost directory entry detectable.

Tests: `LoginJobGates` (launch suite) and `NoAtime` (copy suite, 2 tests). Mutants V1–V28 and W1–W26 cover each new
check; G10 is re-anchored to the jobcheck's TimeLimit. The signal traps are ported unchanged from verify-arrays and
are not exercised by a test here.

### Revision read 1 (codex-school2 HIGH, at `a0db28ea`): NOT READY, 8 blockers, all fixed

`reads/rev-read1-*.txt`. The director accepted the triage (2026-12-11).
- **B1**: the query and cancel clients read their own settings, so a state filter could hide a held job. Now
  SQUEUE_*, SCANCEL_*, SACCT_*, SCONTROL_* and SLURM_TIME_FORMAT are unset and shown, and SLURM_HINT (read by sbatch)
  joins the refused list.
- **B2**: the by-name cancel could hit another launch's job of the same name. Now the cancel looks at this user's
  queue (`squeue -o '%i|%j|%T|%Z'`) and takes only an armed id, or the armed name whose working directory is THIS PW.
  The job is submitted with `--chdir "$PW"`, so its WorkDir is the PW.
- **B3**: an id that sbatch printed before failing or timing out was never armed. Now any numeric id is armed before
  sbatch's rc is read. The cancel always cancels the armed ids, even when squeue fails, and takes a second look after
  a pause (PAUSE, 5 s) for a job the controller registered late. A survivor on that look is cancelled again and
  reported as CANCEL FAILED ... still queued.
- **B4**: a cluster-routed `id;cluster` was left held. Now it is cancelled on its cluster (`scancel -M`) and
  reported; it is still never released.
- **B5**: plain `timeout` waits forever on a client that ignores TERM. Every Slurm client call now runs under
  `timeout -k 5`.
- **B6**: the record parse pooled tokens, so a fragment with no header could pass. Now the first non-blank line must
  be `JobId=<the id>`, and exactly one line may start `JobId=`.
- **B7**: with no `--chdir`, a login cwd holding a space failed a good submit. Now the job runs with `--chdir "$PW"`
  (a plain absolute path, checked), and the record's WorkDir must equal it.
- **B8**: DONE was set before the receipt was delivered. Now verify-arrays' publish is used: the log tee is drained
  (`logs/tee.rc`), RELAYED and SUBMITTED are written straight to the connection and checked, and only then is DONE
  set. A dead tee ends rc 4 with the job kept and an AFTER SUBMITTED line.
- The read's NOTEs became tests: a stateful queue fake (sbatch queues, scancel marks CANCELLED, the look lists it);
  the preflight and the cancel's look are separate; the array keys are tested singly; a failed `scontrol show`; the
  good path's timeouts, release included; another launch's same-name job is never cancelled. N5's `list.tsv` open
  without O_NOATIME stays a NOTE (a pscratch metadata file).
- **Untested**: the order of DONE after the SUBMITTED write (needs a connection that fails mid-write).
  <!-- absence-ok: a statement about this package's own test list (LoginJobGates), not a claim about other files -->

### Revision read 2 (codex-school2 HIGH at `ec205676`, the LAST read per E06): NOT READY; findings classified

`reads/rev-read2-*.txt`. Read 2 judged B1, B5, B7 and B8 FIXED and B2, B3, B4 and B6 PARTIAL, and raised two new
BLOCKERs and a NOTE. Following E06, class (i) items (real behaviour) are fixed here, each with a test and a mutant,
and get no read 3. Class (ii) items (a same-account adversary, a hypothetical, or impossible on Perlmutter) go to
KNOWN_ISSUES.
- (i) **A tee dying after the release**: the following `echo end=` raised SIGPIPE and cancelled a released, checked
  job. Now nothing is written to the tee after the release. `end=` is written by publish, after fd 3 is restored.
  Test: a tee that dies after the parsed record (`T_TEEDIE`). Mutant W24.
- (i) **An id found on the first look was lost when the second look failed**. The report now names every id acted on
  (`scancelled=[…]`). Test: `T_LOOK_RC_FROM=2`. Mutant W22.
- (i) NOTE **The second look's finding was reported as "still queued"**, even when its re-cancel succeeded. The
  report now gives `second look=[…] rescancel rc=N`, still under CANCEL FAILED, which says to check by hand. Test:
  `T_HIDE_FIRST`. Mutant W23.
- (i) B6 **A record extended past a blank line**: an interior blank line now refuses (Slurm separates records with
  one). Test: `T_REC_EXTRA` with a newline. Mutants W25, W26.
- (ii)+hardened B2 **A WorkDir holding `|` posing as this PW**: needs a same-account job with a crafted directory.
  Hardened anyway: a name row must have exactly 4 fields. Test and mutant W21.
- (ii) B3 **TERM during the sbatch assignment, with the job visible only after the second look (5 s)**: the looks
  find the job by name and PW. A registration later than 5 s after sbatch was signalled is hypothetical. Test
  strength fixed: the printed-id test now hides the job from both looks, so only arming can cancel it (W4 is killed).
- (ii) B4 **`scancel -M` timing out on a routed id**: Perlmutter is one cluster, and sbatch prints `id;cluster` only
  under a federation or `-M`, which this script never passes. The STOP wording no longer claims a cancel; it points
  at the cancel line.
- B1 NOTE (test strength): the cancel's scancel is now checked to run without SCANCEL_STATE.
- B8 NOTE: moving DONE before the receipt write would still pass the tests. That is listed as untested above.
  <!-- absence-ok: a statement about this package's own test list (LoginJobGates), not a claim about other files -->

From cov2d's raw `scontrol show job -o 63018083` (the real copy job): Slurm lower-cases the requested `SCRATCH`, adds
`u2:1,hpss:1`, and prints an `AdminComment=` JSON. The parse refused any comment-type field outside a whole line. In
the multi-line format, Slurm prints `Comment=` and `AdminComment=` each on a line of its own, so a good xfer submit
would have been cancelled. Now a comment-type field alone on its line is whole-line free text (at most once, never
parsed). In a token line it still refuses. Licenses must occur once and hold `scratch:N` (case-insensitive).
Test: `test_nerscs_real_xfer_record_fields_pass`. Mutants W17–W20.

## Mutants

`mutants_ensemble_copy.py` defines 321 mutants across the nine files; each one removes or weakens one check.
- It runs on a mirror, with a baseline first.
- After each mutation, `fill_pins.py` refills the mirror's pins, so the pins test alone cannot kill a mutant.
- It runs all three suites.
- The baseline counts every skip BY REASON, in the mirror and in the live tree (unmutated, read-only), and is BAD
  (rc 2, no mutants run) on any power-predicate skip, a mirror total unequal to the live tree's, or a skip whose
  reason it cannot parse (DIR-RULING-POWER-SKIP-20261214: a mirror without `.git` skips the Launcher tests on Linux
  and still passes). The mirror carries the worktree's `.git` file. Plant receipt: `skipgate-plant-20261214.txt`.

- **Run 1** at `6facaf16` (`mutants-ensemble-copy-run1.txt`): baseline PASS; 88 of 98 killed.
  - Eight survivors were test gaps. Tests for them landed at `a5f25ae4`: C19, C20, C23, L13, H3, H8, G7, K5.
  - Two are **declared equivalent**, and their checks are kept as defence in depth:
    - **C13** (pass-1 realpath): `lstat_dirs` already refuses a symlinked component, and the path is normalized by
      the fence;
    - **C16** (the copied size): pass 1 fixes the size, and the unchanged key after the read fixes it again.
- **Run 2** at `2884f32a` (`mutants-ensemble-copy-run2.txt`, `--only` the eight): baseline PASS, **8 of 8 killed**. All 98 are
  now killed except the two declared equivalents.
- **Run 3** at `e795d560` (`mutants-ensemble-copy-run3.txt`, `--only` D1–D5 and J3): baseline PASS, **6 of 6 killed**.
  - D1–D5 are new with cov2d's B1 fix: DEST_PARENT back at the old parent, which is ABOVE protected paths; CR at the
    pscratch root in the login step and in the fetch; the class row's paths not fenced; DEST_PARENT never created.
  - J3's anchor moved with the B1 edit, so it was re-run.
  - All 103 are killed except the two declared equivalents.
- **Run 4** at `878e4ea7` (`mutants-ensemble-copy-run4.txt`, `--only` 29): baseline PASS, **29 of 29 killed**, each by its own read-1 test. All 129 are killed except C13 and C16, the two declared equivalents.
  - R1–R23 (plus R16b) are new, one per read-1 fix. H9 and S8 were compound, and each is split: H9a/H9b
    (the read-back's stream digest / its members), S8a/S8b (hashverify / hashcreate).
  - C7's anchor moved with F3.
- **Run 5** at `d7facedc` (`mutants-ensemble-copy-run5.txt`, `--only` R1–R37 and R16b, 38): BASELINE PASS (copy 42, hpss 36, launch 50); 35 of 38 killed; R13, R29 and R35 survived and got STOP tests (run 6).
  - R24–R37 are new with read 2: N1 (`-L` first, in each guard), N2 (the fetch's globs, its record walk, its `/TAPE`
    marker), N3 (the lstat walks and the lexical-first fences). R3, R7, R16, R16b and R17 have new anchors.
- **Run 6** at `b9160fb3`, after the run-5 survivors got STOP tests (`mutants-ensemble-copy-run6.txt`, `--only` R13
  R29 R29b R35): BASELINE PASS (copy 42, hpss 37, launch 52); 4 of 4 killed, each by its intended test.
  - R13: a dangling class-directory link (no `-e`, so `pdir` never sees it). R29/R29b: the fetch now STOPs on a
    linked `logs/` or `lane/hpss/`. R35: an unprotected `--dest` link, with `realpath` mocked to raise.
- **Run 7** at `5880571d`, the arrays-a delta before read 3 (`mutants-ensemble-copy-run7.txt`, `--only` L7 A1–A15):
  BASELINE PASS (copy 53, hpss 37, launch 52); 15 of 16 killed. **A15 SURVIVED** (the job passes a fixed
  `--layout`), which read 3 also found (its finding 7). Read 3 rewrote the A series; run 8 tests it.
- **Run 8** at `1ee3bd19`, after read 3 (`mutants-ensemble-copy-run8.txt`, `--only` L1–L13 and the A series, 42):
  BASELINE PASS (copy 62, hpss 37, launch 53); 40 of 42 killed, A15 included. A7 survived because it is equivalent
  (`return pin` after `got == pin`) and is retired. A20 survived; see read 4, R3 #3. Read 4's fixes add A19
  (rewritten) and A21–A27; run 9 tests them.
- **Run 9** at `d37106ef`: STOPPED early and VOID. Read 5 found that 3 anchors matched twice and R1 matched none, and
  the code was about to change. No OUT is committed.
- **Run 10** at `f06a70b2`, the final head (`mutants-ensemble-copy-run10.txt`, `--only` every list, copy_spec and job
  mutant, 90, on the ops-director's slot GO): BASELINE PASS (copy 75, hpss 37, launch 53); **89 of 90 killed**. The
  one survivor is A20, the recorded reruns-only case. A first start at 09:50Z, on the head before read 6's fixes,
  was stopped after about 4 mutants and is not committed.
- **Run 11** at `a0db28ea`, the login revision (`mutants-ensemble-copy-run11.txt`: every `copy_login.sh` mutant
  plus V26–V28, 46 in all, on the ops-director's slot GO, laptop): BASELINE PASS (copy 77, hpss 37, launch 61);
  **46 of 46 killed**, in 39 min. The D17 VM dry run FAILED for a recorded reason: the VM's mawk prints the quota
  arithmetic as 2.14748e+10, so the existing quota gate STOPs in every login test. One Launcher test also refuses the
  VM's / ownership. Neither is this revision's.
- **Run 12** at `781a22a0`, after reads 1 and 2 (`mutants-ensemble-copy-run12.txt`). It ran the change-only set on
  the ops-director's slot GO (laptop; the D17 reason is the VM's Launcher / ownership, recorded with ops 14:2xZ):
  W1–W26, plus every G/D/R/V mutant whose anchor overlaps a `copy_login.sh` line changed since run 11's `a0db28ea`
  (`git diff -U0`). That is 41 in all. BASELINE PASS (copy 77, hpss 37, launch 72); **40 of 41 killed**, in 68 min.
  The other 28 `copy_login.sh` mutants sit on lines unchanged since run 11, which killed them all.
  The one survivor, **W11** (`== 1` → `>= 1` on the count of lines starting `JobId=`), is EQUIVALENT. Any line
  starting `JobId=` matches no whole-line or free-text key, so it goes through the token parse. Its first token adds
  a `JobId` value, and the CHECKED rule then requires exactly one `JobId` value. A second header therefore refuses
  with or without the count, and no input tells the two apart. The count stays as a guard of its own: it names the
  failure.
- **Run 16** at `263cd67c`, s7.3's launch-suite change-only set (`mutants-ensemble-copy-run16-s73-launch19.txt`;
  laptop, ops-director self-gated slot GO, 2026-12-13 20:02–20:32Z). It ran all 19 `sbatch_ensemble_copy.sh`
  mutants with the three suites. `copy_login.sh`, `connect_ensemble_copy.sh` and `copy_fetch.sh` changed only in pin
  lines in s7.3. BASELINE PASS (copy 125, hpss 37, launch 77); **17 of 19 killed**. R21 (`pfile` on the PW
  records) and R22 (`noclobber`) survived. s7.3 moved the records into Python (`--record-dir`, O_EXCL in PW), so the
  F7 tests that had killed them now stop in `ensemble_copy.py` first. Both guards then still protected the job. `pfile`
  guarded the `sha256sum` reads of the PW records, which follow links (historical: s7.3 read 2 removed those reads
  and retired R21). `noclobber` guards the job's own `$PW/<mode>.out`,
  `.err` and the filled hpss launcher. Two tests were added for them:
  `test_f7_a_pw_record_swapped_for_a_link_after_the_copy_refuses` and
  `test_f7_a_planted_phase_log_in_pw_is_not_overwritten`.
- **Run 17** at `263cd67c` plus those two tests, uncommitted (the header shows the porcelain), in the runner's temp
  mirror (`mutants-ensemble-copy-run17-s73-r21r22.txt`, `--only R21 R22`, launch suite only): BASELINE PASS (launch
  79); **R21 and R22 killed**, each by its new test.
- **Run 18** at `cee1578d`, s7.3's FULL table after reads 3 and 4 (`mutants-ensemble-copy-run18-s73-full321.txt`;
  omni-fleet, Linux, ops-director slot 1 GO, self-gated; 2026-12-14 16:21:21–18:51:19Z; 1 worker, nice 19). 321 rows:
  (a) the 181 rows of `ensemble_copy.py`, `ensemble_copy_list.py`, `ensemble_hpss.py`, `ensemble_hpss.sh` on copy+hpss;
  (b) the other 140 on launch+copy; (c) every survivor on all three suites. Each baseline PASS (copy 142, hpss 37,
  launch 90) with 0 skips in the mirror and in the live tree (DIR-RULING-POWER-SKIP-20261214), mirror with the
  worktree's `.git` file and `FLEET_HOSTS_REPO`. No NOT APPLIED. **(c) is the final verdict: 315 of 321 killed; six
  survived (c)**, each already on record or now classified:
  - **C13, C16**: the declared equivalents (Run 1).
  - **A20**: the recorded reruns-only survivor, KEPT (read 4, R3 #3).
  - **W11**: EQUIVALENT (Run 12's analysis above).
  - **V13** (`assert kv["JobId"] == jid` → `pass`): EQUIVALENT since the login revision's B6 fix (`ec205676`). The
    first line must be `JobId=<jid>` (`copy_login.sh` line 193), and `JobId` is token-parsed and CHECKED to occur
    exactly once, so `kv["JobId"]` is `jid` whenever the assert is reached. Run 11 killed V13 at `a0db28ea`, before
    B6; the later change-only runs did not select it. The assert stays as a guard that names the failure.
  - **K4** (battery power accepted): NOT EXERCISABLE on Linux. Its line is in the Darwin (`pmset`) arm of the rendered
    power predicate, which a Linux run never enters. Run 1 killed it on macOS (`test_gates`, fake pmset). The Linux
    arm is the fleet-power render (`power_linux.sh`), outside this table.
- **Past-run coverage gap: A14, A18 and J3** (found 2026-12-13 by ens-build during s7.3; owner ens-build, D02). Run
  10 at `f06a70b2` killed all three. Three later commits then changed the code under their anchors, and the anchors
  stopped matching:
  - A18, from `6e1a2bcf3` (latredump: the attempt check became `PW_LAYOUTS[a.layout]`);
  - J3, from `36aa41522` (read-1 M1: a files-row line was inserted after the list-sha check);
  - A14, from `a9636bac3` (the merge that put `latredump` and `files` together in `LAYOUT`).

  No later campaign selected them. Runs 11, 12, 13, 14-c27 and 15-croncfix and the LR run were all `--only`
  subsets, so none printed NOT APPLIED, and the three silently left coverage. From those commits until s7.3, no
  mutant checked the latredump/files `LAYOUT` regex, the per-layout attempt shape, or the copy job's list-sha check.
  Any copy launched from this package in that interval relied on the tests alone for those three checks.
  s7.3 re-anchors A14 and A18 on the current code, and its full-table campaign runs them. J3 was re-anchored too,
  then retired with read 2 (the shell list check is gone; C8 holds it).
- **A VM-only flake, fixed in s7.3.** `Files.test_a_pinned_file_edited_while_it_is_hashed_refuses` failed 3 of 8
  full-suite runs on the hub VM at main `55b9cc33` (alone: 0 of 20). Its in-place edit lands on bytes already read,
  so only mtime/ctime can show it. On ext4's coarse clock, an edit in the same tick as the file's creation moves
  neither. The test now backdates the file's mtime first. The code's residual on a coarse-timestamp filesystem
  stays: a same-tick in-place edit of a context file after its bytes were read is not seen by the list. The copy
  phase still re-hashes every file that has a listed digest and checks it against that digest (C17).

## Read 1 and its triage (2026-12-09)

codex-school (gpt-6.2-sol, high, read-only) read the package at `abe194e3`: **NOT READY**, 12 BLOCKER, 3 MAJOR
(`reads/read1-codex-school-report.txt`; prompt, packet sums and run record beside it). The director accepted this
triage on 2026-12-09.

| fix | finding | what changed |
|---|---|---|
| F1 | a receipt spelled `alias/../x` was fenced as normalized but opened as written; `--out` was not fenced | the list builder's paths must be absolute and normalized as written; the receipts are lstat'd down from the root and opened O_NOFOLLOW; `--out` is fenced first |
| F2 | the census walked into a `.tape` directory | each directory is fenced before it is listed |
| F3 | `fence()` called `realpath()` before the lexical check; `--list` was opened following a symlink | the lexical pass ends first; `resolve=False` makes no filesystem call; `--list` is fenced and opened O_NOFOLLOW |
| F4 | a symlinked HPSS `--dest` was read; the record's `dest` was not checked | `--dest` must be its own realpath; the record's `dest` and `files` must be this copy's |
| F5 | the filled `ensemble_hpss.sh` accepted `..` and `.tape` in H | refused |
| F6 | the login and the fetch could follow a pscratch symlink to CFS; `copy_spec` realpath()ed row values on the login | no symlink from `$CR` down, and regular files only, in the login, the job and the fetch; `copy_spec` is lexical, with the stage under the pscratch root; the fetch prunes `.tape` |
| F7 | one valid line in `bound.sha256` passed the job's `sha256sum -c`; the record exports followed symlinks | exactly the nine names; regular-file exports; `noclobber` |
| F8 | the launch chain's class pattern refused 10 of the 12 declared classes | the launch slug, resolved by the list builder |
| H9, S8 | compound mutants | split (Mutants, run 4), with a test for each half |

**Residuals** (accepted by the director, 2026-12-09), each with the invariant it relies on:

| residual | why it is accepted | invariant | where the invariant is held |
|---|---|---|---|
| a concurrent writer of this uid changes a partial's bytes, in place, between its re-read and `link()` (a source or destination directory swapped after pass 1 is no longer a residual: it refuses, B2 above) | only this lane writes these trees; the partial is a new O_EXCL file in a NEW directory this run holds open | the stage is frozen once the class verifier passes; the destination is a NEW directory the copy creates; one enscopy_ job at a time | the class verifier's report and manifest pins; `ensemble_copy.py` refuses an existing destination (C10); the login refuses while an enscopy_ job is queued (G4, `test_the_single_writer_invariant_a_queued_enscopy_job_stops_the_login`) |
| `members.json` swapped between `check` and `stream` | it is written exclusively, in the job's own new lane directory, by the same job | one writer of `$LANE` | `ensemble_hpss.sh` refuses an existing `$LANE` (S3); one enscopy_ job at a time (G4) |
| a second HPSS writer claims the part or final name, or replaces the part before `mv` | only enscopy_hpss writes `<hpss_dir>`, one job at a time | one enscopy_ job at a time; the names are absent when the job starts | G4 and its test; the before-listing refuses a held name (S5) |
| the launcher's file replaced while bash reads it | the launcher runs from the lane's own checkout | the lane's checkout is not edited while a launch runs | the lane's rules (no edit during a run) |
| a rejected attempt's file listed with `-`, so a same-length change after the list phase is copied | the grader sets rejected attempts aside unread, by design; the copy's own sums bind what HPSS archives | the copy's `COPY.SHA256SUMS` is the archive's authority for every file | `ensemble_hpss.py` streams each member at its sums digest (H7) |
| a file added under the class root after the list phase is not copied | it is not verified evidence; the list's census is the gate | the census equals the list at the list phase | `ensemble_copy_list.py`'s census (`List.test_an_extra_or_special_file_in_the_class_root_refuses`) |
| the copy CLI run by hand on a login node | the sanctioned route is the launcher; `SLURM_JOB_ID` is an accident guard | copies run only through `connect_ensemble_copy.sh` on a director GO | the director's GO; the launcher's gates |

## Delta read 2 (2026-12-09), the last read

codex-school (gpt-6.2-sol) read the read-1 fixes (`reads/read2-delta-*.txt`): **NOT READY**. The director ruled it
the last read: anything left is a residual for the director.

Fixed (each with a STOP test and a killed mutant, run 5):
- **N1:** the new guards ran `-d`/`-f` before `-L`, so a link's target was stat'd before the refusal. Every guard now
  tests `-L` first, with split messages (a dangling link says "is a symlink").
- **N2:** the fetch globbed `logs/*` and `lane/hpss/*` through a linked directory; a name holding a newline could forge
  a manifest record that hashed a link (`decoy\ntrap\tignored` plus `trap -> CFS`); a file named `TAPE` gave a false
  report. All three are closed.
- **N3:** `--out` and the HPSS `--list` were fenced by realpath before the old `lexists` / O_NOFOLLOW refusal. They and
  the copy's `--list` and the HPSS `--dest` are now lexical first, then lstat-walked.

Further residuals from read 2, for the director (added to the table above in substance):

| residual | why | invariant |
|---|---|---|
| `realpath()` of a path whose unprotected spelling passes through a link into a protected tree does lstat/readlink lookups inside it before the refusal (metadata only, no read) | a realpath-based fence must resolve to compare; every path the package names is first lstat-walked where it is opened | the stage, receipts and destinations hold no links (pass 1 and the lstat walks refuse them) |
| a protected path that is itself a symlink: naming its canonical target is not refused | the 36 are cov2d's list, taken as canonical | cov2d's `prot.txt` lists canonical paths |
| the record's `stage` and `slurm_job` are not checked by the HPSS phase; a regular replica of the copy with matching sums passes | the sums and the list bind every archived byte; the record is archived and its pscratch copy is fetched and committed, so an edit is visible | `COPY-RECORD.json`'s pscratch copy is committed with the copy fetch |
| `copy_login.sh`'s `sha256sum -c` follows a bound path that is a symlink in the clone | the clone is a fresh `git clone` at M | the bound blobs are mode 100644 at M (cov2d checks blob modes at M) |
| a static link above an absent `DEST_PARENT`; `SLURM_JOB_ID` as job proof; a FIFO pre-placed in PW | fixed system paths and single-writer directories | `/global/cfs/cdirs/m3246/josephrb` is cov2d-validated; PW is new (exclusive mkdir); one enscopy_ job at a time |
| a full replacement `bound.sha256` with matching digests for an edited, assume-unchanged helper | needs a writer inside the job's own clone | the clone is new and written only by the login |
| two logins for different classes can both pass the `squeue` snapshot | launches are serialized | one cov2d rev-11 window at a time (`~/.cov2d/window.lock`) and one director GO per submit |
| a file added under a scanned directory while the list phase runs is missed | the stage is frozen once the class verifier passes | the verifier's pins (as above) |
| `hpss_dir` is fenced lexically only | it is an HPSS namespace path; a local realpath of it means nothing | HSI resolves it; the before-listing refuses held names |

## Still to do

- cov2d's look at the read-2 deltas N1–N3 (F1–F7 re-review: OK at `e583a814`).
- Hosted record-checks SUCCESS at the head, then PR:head to the director.
- Per class: its row in `copy-specs.json` (a merge); then the three GOs.
- inputs139 (files, the director 2026-12-11): mutants (ops slot), a HIGH read, PR:head; then cov2d's fence and the
  director's GOs for `list` and `copy` only (no `hpss`).
- universes (arrays-a): merged as #2044 (`b48ac6c1`). The L06 replay at that M passes 17/17
  (`pre/universes-list-b48ac6c1/`). Next: cov2d's fence at M, then the list GO. ens-build's parity review gates the
  COPY GO, not the list (the director, 2026-12-11). Each later phase reruns `gates_local.sh` at its own M.

## The `-C cron` fix (2026-12-13)

NERSC now refuses an xfer sbatch that names no constraint: "sbatch: error: No architecture specified, cannot estimate
job costs." stage0fetch's run-2 submit hit this at 2026-12-13T05:19Z. cov2d's xferprobe (director GO, 05:26:25Z, out
ebb32c22) confirmed it with two `sbatch --test-only` lines: with `-C cron` the job was accepted (partition cron); without
it, rc 1. NERSC's xfer examples (docs.nersc.gov/jobs/examples/#xfer-qos) name `-C cron`. stage0fetch was fixed in #2150.
This package gets the same token by the director's ruling (b), 2026-12-13.

- `copy_login.sh`: `-C cron` on the xfer sbatch line; the connect's pins are regenerated (`fill_pins.py`).
- `test_ensemble_copy_launch.py`: the fake sbatch refuses an xfer submit without `-C cron`, as NERSC does; the exact-argv tests name it.
- `mutants_ensemble_copy.py`: G11c drops the token; G11 is re-anchored on the new text. It runs on the VM.

## D01: a STOP sets this login's PW aside (2026-12-14)
Found in stage0fetch on 2026-12-13: a submit refused before sbatch (no `-C cron`) left its TOP behind, and the retry
STOPped on it. copy_login.sh reserves PW with an exclusive `mkdir` (step 4), so it had the same exposure. The director's
rule (2026-12-13/14) is:
- After a STOP (or a trapped signal), `stop()` runs `cancel_all` and then `setaside`. `setaside` renames PW to
  `<PW>.stopped-<UTC>-<pid>`, only if PW is still the directory this login made (the inode recorded at the `mkdir`, not a
  link, the target name free), and only when either:
  - (i) the STOP came before the sbatch call; or
  - (ii) sbatch ran and printed nothing, AND `cancel_all` came back clean: both of its looks read the queue, and the
    second found no live job of this launch (armed id, or armed name with this PW as WorkDir).
- Once sbatch printed anything (an id, a routed id, an error line), PW stays: a job may exist. A failed look or a
  failed cancel also keeps PW. Nothing is ever deleted; the aside keeps the attempt's logs (login.log, cancel.log).
- Known limit: the log tee writes `$PW/logs/tee.rc` by path when it exits. If PW was just renamed, that write fails, and
  the aside lacks tee.rc. The login exits right after `setaside` and a retry needs a new connection, so a retry's fresh
  PW cannot plausibly receive it.
- Tests: `LoginD01` (6), plus `Login.test_a_changed_bound_blob_or_missing_row_refuses_before_sbatch`, which now asserts
  the aside instead of removing PW by hand. Mutants D01–D06.
- Runner fix: `mirror()` now copies `docs/orchestration/fleet-power/` whole. `fill_pins.py` has rendered from it since
  #2167, and without it every mutant was NOT APPLIED and the baseline failed (DIR-RULING-MIRROR-FLEETPOWER-20261214).
