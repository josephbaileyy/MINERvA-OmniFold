# Tape-stage package (2026-12-12): set A references, C_resp inputs, data-central fallback

Status: **package built, not run.** It runs only on the director's GO for the connect's sha, its mode and M, inside
a cov2d window whose FAMILIES is `enstape_stage`.

- **cov2d's fence answers (2026-12-11):**
  - no archive member or destination overlaps the protected set;
  - streaming is fine;
  - htar must not be used;
  - the destination is clear;
  - the family name must be `[a-z0-9_]+`, hence `enstape_stage`.
- **Read 1** (codex-school2, high): NOT-READY with 14 items. Each is fixed or disposed in `read-1/DISPOSITIONS.txt`.
- **Read 2** (codex-school2, medium): NOT-READY. It closed 3 of read 1's items, accepted 1, and found 7 new ones.
  Each is fixed or disposed in `read-2/DISPOSITIONS.txt`. The shared answer to the same-account races is a 0700 top.
- **Read 3** (codex-school2, medium): NOT-READY. It accepted the 0700-top argument and found 5 new items, all fixed.
  Items 5 (stage0's link headers) and 12 (binding the window family and the GO before connecting) are left for the
  director at GO. Item 6 is now a recorded check, not a gate. See `read-3/DISPOSITIONS.txt`.
- **Read 4** (codex-school2, medium): NOT-READY. It closed read 3's BLOCKER and three MAJORs, and confirmed the
  dispositions of items 5, 6 and 12. Its new MAJOR (the StdOut/StdErr check accepted `logs/../`) and three MINORs are
  fixed; one MINOR is accepted. See `read-4/DISPOSITIONS.txt`. The connect matches the window token only: the
  director checks the window's FAMILIES, the launcher sha, the mode and M at GO.
- **Read 5** (codex-school2, medium): NOT-READY on one item: a StdOut value followed by a stray word passed. It is
  fixed, with one MINOR. Everything else is closed or accepted. See `read-5/DISPOSITIONS.txt`.
- **Read 6** (codex-school2, medium): NOT-READY on one item, fixed on the director's condition: a reported StdOut or
  StdErr path that runs on past whitespace or a newline refuses. **Named residual:** a continuation that itself looks
  like `Key=` cannot be told from the next field in scontrol's unquoted text. Its test-gap MINOR is fixed. See
  `read-6/DISPOSITIONS.txt`.

## What it does

One xfer job (`enstape_stage`) streams three HPSS tars and stages the pinned members to a NEW pscratch top,
`/pscratch/sd/j/josephrb/ensemble-tapestage-20261212/`. ibu-chi reads the staged files for its set A and C_resp tables.

| group | tar (HPSS, read only) | members staged | staged as |
|---|---|---|---|
| `cstat` | `/home/j/josephrb/mnv-at-risk-20261111/cstat.tar` (2,849,280 B, md5 `d8461e0d…`) | C_stat set A's 30 references, b21–b50 (RELEASE-MANIFEST.tsv rows 22–51) | `cstat/data_b<N>_j<M>.npz` |
| `cresp` | `/home/j/josephrb/mnv-5d-ct-3b-inputs-20261028/stage0-inputs.tar` (22,076,692,480 B, sha256 `32c8b826…`, md5 `2e1b9b2b…`) | INVENTORY.sha256 lines 1–33: the 22 MP-1 S1 lateral dumps and the 11 MP-1 S1 unfolds | `cresp/lateral/lat_*.npz`, `cresp/unf/mp1s1_*_b-_j-.npz` |
| `central` | `/home/j/josephrb/mnv-at-risk-20261111/central.tar` (99,328 B, md5 `00171622…`) | the data-central result `data_b-_j-.npz` (RELEASE-MANIFEST.tsv row 52) | `central/data_b-_j-.npz` |

- **Scope (the director, 2026-12-11):**
  - stage all 33 cresp files;
  - the 11 unfolds are a byte-check against git's records;
  - W2b (INVENTORY lines 34–42) is excluded;
  - streaming is approved, subject to cov2d's OK, which cov2d gave.
- **central** is staged only in mode `submit-central`. That mode is the director's bind, used if LL5D re-smoke 3's
  data-central capture fails. The default mode `submit` stages cstat and cresp.

## Where every pin comes from

`make_tapestage.py` writes `tables/stage.json` from committed records. Its `--check` fails on any drift.

- **cstat and central rows:** RELEASE-MANIFEST.tsv. Each row's sha256 is cross-checked against its pin line in
  `fd/retention-20261110/hpss-20261111/manifests/SHA256SUMS.{cstat,central}`.
- **The two at-risk tars:** bytes from `hsi-ls-after.txt`, md5 from `hashcreate-{cstat,central}.log.txt`.
- **cresp:**
  - digests: `fd/receipts-ct/preserve/INVENTORY.sha256`;
  - the 22 lateral sizes: the eavail139 inventory (`v2-20261130/eavail139/inventory/run-20261201/inventory.jsonl`, whose sha256 must equal INVENTORY's);
  - the 11 unfold sizes: `ben-b-20261124/blocks5d-20261124/vf-input-check-20261125/run/vf_inputs_check.tsv` (pinned and found sha256 equal INVENTORY's, status EXISTS);
  - the tar's bytes, sha256, md5 and pscratch-copy path: `preserve.log`.

Staged bytes, from those records:

| mode | files | bytes |
|---|---|---|
| `submit` | 63 | 17,348,724,071 (cresp 17,345,902,805 + cstat 2,821,266) |
| `submit-central` | 64 | 17,348,819,635 |

## The quota gate (the director's condition)

The login refuses unless the pscratch soft-quota headroom (`lfs quota`, soft limit minus used) is at least
**NEED_KIB = ceil(1.5 × the requested tars' bytes / 1024)**:

| mode | NEED_KIB | about |
|---|---|---|
| `submit` | 32,343,079 KiB | 33.12 GB |
| `submit-central` | 32,343,225 KiB | 33.12 GB |

- The tars' bytes bound the staged bytes from above, so this is stricter than 1.5 × the staged total (26.02 GB).
- The login also refuses below 1,000 files of headroom.
- **Last measured** (refree-leg-20261210 `receipts/submit-20261211T133825Z/s.out`, 2026-12-11T13:38Z):
  - used 18,980,818,016 KiB of a 21,474,836,480 KiB soft limit (88.39%);
  - headroom 2,494,018,464 KiB, about 77 × NEED_KIB;
  - files: 8,011,188 of 10,000,000.
- No tar is written to pscratch: each one is streamed.

## The fail-closed points (stage_tape.py)

- The table is pinned by sha256 and parsed from the hashed bytes. Every member carries a sha256 and a positive size;
  the stage0 source carries a sha256.
- Member and dest paths must be relative, with no `.`, `..` or `.tape` component. Each dest lies under its group's
  directory.
- The tar paths must be absolute paths of `[A-Za-z0-9_.+-]` components, so nothing in them can be read by hsi as a
  second command, and they may have no `.`, `..` or `.tape` component. A pscratch copy is read only if its resolved
  path has no `.tape` component.
- The login creates the top (exclusive `mkdir`, mode 0700, umask 077) and refuses if it exists. No other account can
  write under it; the stager also runs with umask 077. The stager creates `logs-stage/`
  exclusively before anything else, so no two runs share the top. Every group directory is created exclusively,
  one component at a time; each component must be a real directory (not a link) resolving inside the top.
- Each tar is read ONCE as a stream:
  - from its pscratch copy, if the table names one and it is a regular file (not a link) of exactly the record's
    size. Only stage0 has one: `/pscratch/sd/j/josephrb/fd-ct-preserve-20261028/stage0-inputs.tar`, kept on the
    retention list (FD-CT-PRESERVE-REPORT.md §2 and §4);
  - else from `hsi -q "get - : <tar>"`. That form passed on 12-11: `copy-20261209/ensemble_hpss.sh:99`, receipt
    `runs/universes-hpss/universes-hpss-fetch-20261211T190357Z/s.out:72`.

  The stream goes through Python tarfile's `r|` mode; htar is never used (stage0 is a plain tar).
- Listed members are written to `.partial` (O_EXCL, O_NOFOLLOW) and hashed while written; the inode is recorded.
  Unlisted members are never written.
- The bytes after the end-of-archive marker (those tarfile buffered, and the rest of the stream) are checked for
  zeros. The result is recorded as `end_of_archive`, `trailer_bytes` and `trailer_zero` (all zero and at least the
  two 512-byte end blocks) per group, but it is **not a gate**:
  cstat.tar and central.tar are htar archives (`.idx` files, hsi-ls-after.txt:3-4,7-8), and how htar pads its tail
  is unrecorded. The guarantee is per staged file.
- The stager refuses (exit 2), promoting nothing, unless:
  - the whole stream's bytes and md5 (and sha256 for stage0) equal the record, end padding included, and hsi exited 0;
  - no member header tarfile reads (up to the end-of-archive marker) is a link, device or fifo;
  - every listed member appears exactly once, as a regular file of its pinned size;
  - its sha256, while written and re-read from disk (O_NOFOLLOW, the same inode), is its pin.
- Promotion happens only after EVERY requested group passes:
  - each file is hard-linked to its final name (refuses if the name exists; the link must be the verified inode),
    then set 0444;
  - `SHA256SUMS` is written, then the group directories become 0555, then `RECEIPT.json` is written last, 0444.
    Each of the two is written and set 0444 under an exclusive `.tmp` name, then hard-linked to its final name, so a
    failed write or chmod never leaves the final name. A failed `.tmp` cleanup after the link is a leftover, listed
    in the receipt (SHA256SUMS) or on stderr (RECEIPT.json), never a rollback. Nothing after the PASS receipt can
    roll back or change the exit code.
- On a STOP:
  - every name this run promoted is removed again, if it is still the inode the run made (any other is kept and
    listed);
  - RECEIPT.json gives the reason and the cleanup errors;
  - every `.partial` becomes `.REFUSED`, never replacing an existing name.
- `lat_zero.npz` (INVENTORY:22) and W2b's `lat_w2b_rrzero.npz` (INVENTORY:39) have the same sha256 but different
  inodes (eavail139 inventory, 12-01), so the tar should hold no hard link between them. If it does, the stager
  STOPs (any link member refuses) and promotes nothing; the top keeps its logs, the STOP receipt and `.REFUSED`
  files.

## Procedure (cov2d's process)

1. This package is fenced by cov2d (shas, sources, plants). Then FENCE_OUT goes to the director, and the director
   sends the GO naming `connect_tapestage.sh`'s sha256, the mode and M (the merge commit). The GO reaches every
   fenced lane: `enstape_stage` is a new family.
2. cov2d opens a window with FAMILIES `enstape_stage` and a reserve of about 0.05 cpu node-h (1 h walltime bound),
   plus 33.12 GB of pscratch.
3. ONE connect from this checkout at M:
   `bash connect_tapestage.sh <sha> <token> submit <M>` (or `submit-central <M>` on the director's bind).
   - The login clears every inherited `SBATCH_*`, `SLURM_*`, `SQUEUE_*`, `SACCT_*` and `SCANCEL_*` variable. It
     refuses while any `enstape_*` job (`squeue -t all`) is not in a terminal state. Then it gates, clones at M, and
     checks the bound blobs.
   - It copies the job script and the stager privately (each checked against its pin), and submits ONE held xfer
     job: `-A m3246 -q xfer --licenses=SCRATCH --no-requeue -t 01:00:00 -J enstape_stage`, with stdout and stderr
     under `work/logs/`. This is the request form copy-20261209's job 63027160 ran with on 12-11. sbatch's output is
     kept in `work/job.jobid` as printed. The job gets both digests and checks its own bytes and all three bound rows
     against them.
   - It reads the job record back as tokens: exactly one record, and each of JobId, JobName, QOS xfer, TimeLimit,
     PENDING, Reason=JobHeldUser, StdOut and StdErr exactly once, with StdOut and StdErr under `work/logs/`; not an
     array. Then it releases the job. If `work/job.jobid` cannot be written, it cancels instead.
   - After the release it prints `scontrol show job -o <id>` unfiltered: ONE NERSC-printed line naming the job id and
     `enstape_stage`, which the cov2d guard's `--register` (rev 13) requires in the OUT. A cluster-qualified id is cancelled on its cluster and
     never released; a failed cancel is reported with its rc.
4. Commit the OUT unread. Register the job with cov2d.
5. After the job ends, in a fetch window: `bash connect_tapestage.sh <sha> <token> fetch`. This is read-only: sacct,
   the logs, RECEIPT.json, SHA256SUMS, and a manifest re-hashing every staged file on the login. Commit it unread,
   then read it.

Exits: 2 usage, 3 gates, 4 cert, 6 blinding (a `.tape` path or a changed table), 7 pins (a bound file is not M's
blob).

**A retry needs a decision.** The login refuses while the top exists, and a STOPped run leaves the top (logs, the
receipt, `.REFUSED` files). Before another submit, the director rules either to remove the top, by a GO naming its
path, or to use a new top name, which needs a new table and pins.

## Files

- `stage_tape.py`: the job's stager.
- `sbatch_tapestage.sh`: the job script. It checks the deploy, then makes one stager call.
- `login_tapestage.sh`, `connect_tapestage.sh`, `fetch_tapestage.sh`: adapted from `refree-leg-20261210`.
- `make_tapestage.py`: the table and pins generator.
- `tables/stage.json`: the generated table.
- `test_tapestage.py`, `mutants_tapestage.py`: the tests and the mutant runner.
  - Run both with `TMPDIR` under a private 0700 base: the connect's `safe_dir` refuses a 1777 `/tmp`.
  - On macOS the fetch test uses stand-ins for GNU `stat -c` and `find -printf`. The login has GNU.

## The `-C cron` fix (2026-12-13)

NERSC now refuses an xfer sbatch that names no constraint: "sbatch: error: No architecture specified, cannot estimate
job costs." stage0fetch's run-2 submit hit this at 2026-12-13T05:19Z. cov2d's xferprobe (director GO, 05:26:25Z, out
ebb32c22) confirmed it with two `sbatch --test-only` lines: with `-C cron` the job was accepted (partition cron); without
it, rc 1. NERSC's xfer examples (docs.nersc.gov/jobs/examples/#xfer-qos) name `-C cron`. stage0fetch was fixed in #2150.
This package gets the same token by the director's ruling (b), 2026-12-13.

- `login_tapestage.sh`: `-C cron` on the xfer sbatch line; the connect's pins are regenerated (`make_tapestage.py`).
- `test_tapestage.py`: the fake sbatch refuses an xfer submit without `-C cron`, as NERSC does; the exact-argv tests name it.
- `mutants_tapestage.py`: L37 drops the token. It runs on the VM.

## D01: a STOP before sbatch no longer leaves TOP behind (2026-12-13)

Found in stage0fetch-20261212, whose login is cloned from this one. Its 05:17Z submit2 made TOP, sbatch refused the
submit, and the TOP blocked the 19:49Z retry ("TOP exists"). The director ruled the same fix for this package in its
own PR (2026-12-13). The fix and its tests mirror stage0fetch's (PR #2163):
- The login records TOP's inode right after `mkdir -m 0700 "$TOP"`.
- Any STOP while that inode is recorded renames the TOP aside to `<TOP>.stopped-<UTC>-<pid>`, if it is still that
  directory and not a link. Nothing is deleted.
- The recorded inode is cleared once sbatch prints anything, so TOP stays whenever a job may exist.
- The director's addition on #2163 (2026-12-13), carried here: sbatch may exit non-zero with EMPTY output and still
  have registered a held job, which has no id to cancel. Once sbatch was invoked (`SBRAN`), the aside first reads
  squeue again. If squeue fails, or shows an unended `enstape_*` job (the first squeue showed none), TOP stays. Nothing
  is cancelled by guess; this package has no lock. The squeue call and its filter are now the functions `sqtape` and
  `tapelive`, shared by the first check and the aside. The text is the same, so the existing mutants L04, L23, L24 and
  L30 cover both uses.

Tests: `LoginD01`, eight cases:
- a failed sbatch that printed nothing: set aside, then the retry submits;
- the same while squeue shows a held `enstape_stage`: TOP stays, no scancel;
- the same with squeue failing: TOP stays;
- the same with only an ended job or another name: set aside;
- a pre-sbatch STOP: set aside;
- any sbatch output: TOP stays;
- a STOP before TOP exists: nothing;
- a replaced TOP: not set aside.

Two Login tests now assert the aside instead of removing TOP by hand. Mutants D01–D08 (D06–D08: sbatch having run is
not recorded; a held job does not keep TOP; a failed squeue is read as empty). An aside directory is registered in the
hub's pscratch inventory and never removed without a GO.
