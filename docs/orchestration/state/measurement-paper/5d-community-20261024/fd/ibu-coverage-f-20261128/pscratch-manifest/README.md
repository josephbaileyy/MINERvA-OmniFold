# The pscratch removal manifest (read-only)

**Why.** IBUCOV-F's stage stopped at its quota gate (`../receipts/connects-20261129/RECEIPT.md`). pscratch was at
17.96 of 20.00 TiB; staging adds 0.492 TiB, which would take it to 92.3% against the 90% limit. Two read-only
surveys found the candidates:

- `../receipts/pscratch-survey-20261130/`
- `../receipts/pscratch-survey2-20261130/`

**Approval.** On 2026-11-30 Joseph approved removing three directories ("yes lets do it", to the director), each
subject to the checks:

| Item | Size (GiB) | Verified CFS copy | Its manifest |
|---|---|---|---|
| `pet-final-design-20260925` | 325.0 | the PET preservation, job 59411014 | `nd-unfolding/pet/final_design/resources/preservation-cfs-20261006/` |
| `pet-improvement-20260922` | 37.7 | the same | the same |
| `MINERvA-OmniFold/nd-unfolding/active_universe_5d/standard/merged` | 501.5 | the stage-C input copy of 2026-10-12, `2d-closeout-stageC-inputs-20261012/active_universe_5d_standard_merged/` | `docs/orchestration/state/2d-closeout/stageB/diagnostics/copy/` (`SHA256SUMS.active.{src,dst}`, both `73775251…`) |

Together they are 0.844 TiB. An item may be removed only once this manifest proves, path by path, that its scratch
copy equals what the CFS manifests record. Any mismatch takes that item off the list.

**What this package does not do.** It removes nothing. Removal is a separate package with its own review, ack and
GO, taking literal paths from this package's committed output. These stay untouched:

- `r4slim`, `theirs_inputs`;
- `p3f_pet_fullevent/final` and the other survey-v2 candidates;
- `w2-recoil-20261006`, `MINERvA-OmniFold-l2-20260921`;
- cov2d's protected entries.

## What it checks, per item

The job is `ibucovf_manifest_job.py`, standard library only and Python 3.6-safe. It prints the Python version and
refuses below 3.6. Each item in `config.json` names:

- its scratch directory `src_dir`, under `src_area`;
- its CFS copy `cfs_dir`;
- the CFS `manifest` (a sha256sum listing) and, for the PET items, the CFS `links_list` (find's `%p\t%l`), all
  under `cfs_area`;
- the `prefix` that the manifest puts before a path below the directory: `<item>/` for PET, nothing for A;
- the committed manifest digest and file and link counts;
- the `unlisted` policy.

**Every absolute path is opened from `/`.** Each directory on the way is opened
`O_RDONLY|O_DIRECTORY|O_NOFOLLOW` relative to its parent (`open_anchored`), so a symlinked ancestor anywhere fails.
That covers the two trees' tops, the manifest, its twin and the link lists. Traversal opens read no directory, so
they need no `O_NOATIME`. The config and the job's `out/` are opened the same way. Before writing anything, the
driver checks with `realpath -e` on NERSC that every configured path, and `/pscratch/sd/j/josephrb`, is canonical. A
path that isn't stops the submit, rather than every item failing in the job. `realpath` only stats and reads links:
it lists no directory and opens no file, so it changes no directory or file atime.

**1. The manifest.** It is read `O_RDONLY|O_NOFOLLOW|O_NOATIME`.

- Its sha256 and the file and link counts must equal the committed ones.
- For the PET items, the copy's own destination lists (`.dst.sha256`, `.dst.links`, which the preservation
  compared with the source lists) must equal the source lists byte for byte. Otherwise the problem is
  `MANIFEST_TWIN` or `LINKS_TWIN`.
- Every key must be a plain relative path below the prefix (`MANIFEST_PATH`).
- A key in both the manifest and the link list is `LIST_CONFLICT`.

**2. Both trees, from directory descriptors.** The scratch directory and the CFS directory are each walked the
same way.

- Every directory is opened `O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_NOATIME` relative to its parent's descriptor.
- Every entry is lstat'ed relative to its directory.
- Every regular file is opened `O_RDONLY|O_NOFOLLOW|O_NOATIME` relative to its directory and hashed.
- No path component is ever followed through a symlink, on either side. So a CFS subdirectory replaced by a
  symlink is seen as a link, not walked through.
- A file whose device, inode, size or mtime differs between the listing, the open and after the read is
  `CHANGED`. So is a directory replaced between its listing and its open.
- For A, the manifest itself sits inside the CFS directory. It stays in both CFS walks, so the re-walk sees any
  change to it, and is then taken out of the comparison. It must still be a regular file with the digest just read;
  otherwise the problem is `MANIFEST_CHANGED`.

**3. The re-walk.** After hashing, both trees are walked again, lstat only. An entry that appeared, vanished, changed
kind or identity, or that the second walk could not stat, list or open, is `WALK_CHANGED` (or `CFS_WALK_CHANGED`).

**Special names refuse the whole job** (exit 7, no `SHA256SUMS`). That covers a name holding a tab, newline or
backslash, and a link target holding a tab or newline. They can't be written faithfully to the TSV outputs, and
sha256sum escapes them in its listings. An escaped key could also collide with a real sibling's name.

**4. The comparison**, key by key.

- Every manifest file must be a regular file with the manifest digest on scratch **and** on CFS. Otherwise:
  `CFS_ONLY`, `HASH_DIFF`, `CFS_MISSING`, `CFS_NOT_FILE` or `CFS_HASH_DIFF`.
- Every listed link must be a link with the same target on both sides: `LINK_CFS_ONLY`, `LINK_TARGET_DIFF`,
  `CFS_LINK`.
- Every other scratch directory must be a directory on CFS, and every other CFS entry must exist on scratch:
  `DIR_SCRATCH_ONLY`, `DIR_CFS_ONLY`, `CFS_EXTRA`.
- Any other link is `LINK_SCRATCH_ONLY`, and any other type is `OTHER_TYPE`.
- Any other regular file is `SCRATCH_ONLY` under the `problem` policy (the PET items).
- Under `hash-cfs` (A), any other regular file must be a regular file with the same digest on CFS: otherwise
  `UNLISTED_DIFF`, `CFS_MISSING` or `CFS_NOT_FILE`. The stage-C copy script copied `merge_*.log` beside the ten
  listed ROOT files without listing them (`copy_stageC_inputs.sh:33`); A's scratch directory holds 20 entries.

An item is **ELIGIBLE** only when there is no problem at all. **ELIGIBLE means:**

- the scratch copy and the CFS copy each hold, byte for byte, what the committed manifest records;
- each holds nothing else, apart from matching directories and, for A, matching unlisted files;
- neither changed during the job.

The survey's 62- and 44-entry PET gaps (338,346 and 131,292 non-directory entries, against 338,284 and 131,248
manifest files) should equal the symlink counts that `preserve_59411014.out` records (`links=62`, `links=44`). The
summary prints `regular`, `links` and `other` separately for each side.

**Outputs** go to `<namespace>/out/`, each created `O_EXCL|O_NOFOLLOW` relative to `out/`'s descriptor:

- `<item>.entries.tsv`, `<item>.scratch.sha256`;
- `<item>.cfs.entries.tsv`, `<item>.cfs.sha256`;
- `<item>.unlisted.tsv`;
- copies of the CFS manifest and link list;
- `<item>.problems.tsv`, `summary.json` (which records each item's `src_dir` and `cfs_dir`);
- `SHA256SUMS`, written last.

**The local re-check** is `ibucovf_manifest_check.py`. It shares only the config loader and the two list parsers
with the job, and uses its own classification.

- It verifies `SHA256SUMS`.
- It redoes every comparison from both sides' fetched entries and digests, the manifest and the link list. These
  must agree exactly with the job's `problems.tsv`, `unlisted.tsv` and `summary.json`.
- Every walked regular file must have a digest, unless the job reports a read or change problem for it.
- The summary's problem count must equal the problems file's line count.
- The summary's `src_dir`, `cfs_dir` and manifest digest must equal the config's and the fetched manifest's, because
  the removal package takes its paths from this output.
- Read, change and re-walk problems need the trees themselves, so they are carried over.

This makes it a consistency check of the job's reported measurements, not a second measurement of the trees. The
second measurement comes at removal: the removal package re-hashes each scratch file and its CFS copy immediately
before unlinking it.

**Known limits, accepted:**

- The PET link lists have no committed digest. `manifest_digests.tsv` records only the file manifests. They are bound
  by the committed link counts (62, 44), by equality with the copy's own destination lists, and by both trees'
  links matching them. Substituting a list would also mean retargeting the links in both trees.
- Matching directories, and for A matching unlisted files, are allowed by design. They are on both sides with the
  same digest, so removing scratch loses nothing.
- Hard-link identity is not compared, only per-path bytes.
- The absolute symlink in `pet-improvement-20260922` (into `campaign-20260920`) is compared by its target text,
  and its target's bytes are not checked.
- A writer that rewrites a file to the same size and restores its mtime after the job read it is outside what an
  lstat-based check can see.
- A manifest name that sha256sum had to escape makes the job refuse (exit 7, no `SHA256SUMS`), so no proof is
  produced.
- Read 4's MINOR 1, accepted by the director (2026-11-30): the fence asks squeue for `%j` without a width. Per the
  squeue documentation, a format field with no width is not padded, so a squeue-only row's name has no leading
  spaces, and the fence's prefix match sees it. The bound bytes keep `%j`.
- Read 4's MINOR 2, accepted by the director (2026-11-30): the open-time identity check is defense in depth. The
  post-read check reports `CHANGED` for the same tests, so it is what kills `j-open-check-off`. No test isolates the
  open-time check.

## The connects (driver `ibucovf_manifest.sh`, rendered from the template by `make_driver.py`)

Run from a clean detached checkout of the bound commit M, each command on its own GO, after cov2d's ack:

    IBUCOVF_LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log /bin/bash <this dir>/ibucovf_manifest.sh \
        submit /Users/josephbailey/ibucov-data/connects/manifest-submit-<UTC> M
    IBUCOVF_LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log /bin/bash <this dir>/ibucovf_manifest.sh \
        fetch <JOBID> /Users/josephbailey/ibucov-data/connects/manifest-fetch-<UTC> M

**The cert.** Submit refuses with under 2 h left on the NERSC cert, and fetch refuses with under 30 min. The job
itself needs no cert, because it runs under Slurm on NERSC. If the cert ends while the job runs, the fetch waits for
the next cert.

**submit**

1. Local gates:
   - the job, the check, the config, IBUCOV-F's decide and its jobs module (the fence), each pinned by sha256;
   - the checkout at M, clean, with M on origin;
   - the log not a symlink;
   - more than 2 h left on the cert.
2. `--check-only` stops here.
3. IBUCOV-F's bound fence.
4. `sbatch --test-only` of the job script, from stdin. The scheduler must accept the QOS, constraint, licenses and
   memory before anything is written on NERSC.
5. `test ! -e` and `mkdir -m 700` of the namespace `/pscratch/sd/j/josephrb/ibucovf-manifest-20261130` and its
   `out/`.
6. The job, the config and the job script are written with `set -C`. Each must be a regular file and not a
   symlink, and their remote sha256s must equal the local ones.
7. `sbatch --parsable`. The job id goes into the IBUCOV-F submission log as `JOBID 86400 ibucovf_manifest`.

Every remote command runs under `/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c`,
including sacct, squeue and the fetch's reads.
- The login shell's PATH and exported functions don't reach the commands it runs: a command named by absolute path
  is never looked up as a function, and `env -i` clears the rest.
- `set -e` holds.
- Committed records show `sacct` and `squeue` at `/usr/bin` on the login nodes.

**fetch**

1. The same gates, plus: the job must be a logged `ibucovf_manifest` submission.
2. Its sacct row and its stdout and stderr are saved first. The namespace and both files must not be symlinks.
3. It must be one row: `COMPLETED`, exit `0:0`, QOS `xfer`, account `m3246`.
4. Its stdout must have a `RESULT` line.
5. A tar of `out/` is taken, with neither the namespace nor `out/` a symlink. It is extracted locally: regular files
   only, flat names, created `O_EXCL`.
6. The re-check runs.
7. The `RESULT` line must name every configured item with the verdict in `summary.json`.

Exit codes: 0 OK (for fetch, every item ELIGIBLE); 2 usage; 3 a local gate; 4 the cert; 5 the fence; 6 a connect;
7 a remote or local check; 8 for fetch, every check agrees and some item is INELIGIBLE. That item comes off the
removal list.

**The job script** (`#SBATCH`):

    -J ibucovf_manifest -A m3246 -q xfer -C cron -t 24:00:00 --mem=4G --licenses=scratch,cfs --no-requeue --export=NONE

It uses `--export=NONE` and `export PATH=/usr/bin:/bin`. It checks that the namespace is a directory and not a
symlink before `cd`. It checks the job's and the config's sha256 with `sha256sum -c --strict`, then runs
`env -i PATH=/usr/bin:/bin nice -n 19 ionice -c 2 -n 7 /usr/bin/python3 -I -B`. That is the best-effort class at its
lowest priority, not the idle class, which can starve under load.

## The xfer QOS (NERSC documentation, read 2026-11-30)

- <https://docs.nersc.gov/jobs/policy/>, Perlmutter Login table, xfer row:
  `xfer | 1 (login) | 48 | 100 | 15 | low | - | 0`. The columns are Max nodes, Max time (hrs), Submit limit,
  Run limit, Priority, QOS Factor, **Charge per Node-Hour**. So the charge is 0 per node-hour.
- <https://docs.nersc.gov/jobs/examples/>: "`xfer` jobs run on one of the system login nodes and are **free of
  charge**." The example uses `#SBATCH --qos=xfer`, `#SBATCH -C cron` and `#SBATCH --licenses=SCRATCH`. The page's
  other examples write `scratch` and `cfs` in lower case, so the casing is inconsistent.
- The same page says: "**Do not run computational jobs in the `xfer` QOS.**" This job only reads and checksums
  files, the same work as the PET preservation job 59411014, which ran in xfer on 2026-10-06.
- "By default, `xfer` jobs get 2GB of memory." The job asks for 4 GB, because it holds about 470k entries.

**Effect on IBUCOV-F's charge gate.** The job is in the `ibucovf_` family so that cov2d's guard (rev 2) and
IBUCOV-F's fence see it. IBUCOV-F's gate counts it at `max(1, billing/256)` nodes: at its 24 h limit while it
runs, and at its elapsed time once it ends. The gate can't tell that xfer is free, so this over-counts against the
56.4 node-h cap.
- While the job runs, the gate would refuse an IBUCOV-F pilot, which in any case comes after the re-stage.
- Once it ends, the over-count is its elapsed time.

**Cost.** Both copies of every item are read once: about 865 GiB on pscratch (363 GiB PET, 501.5 GiB A) and the same
on CFS, about 1.7 TiB in all. That is 469,532 PET files plus A's 20 entries, on each side. Serially at nice 19,
that is roughly 1 to 3 h, longer under load, within the 24 h limit. 0 node-h are charged (xfer).

## Tests

`test_ibucovf_manifest.py` has 118 tests in five classes (Job 48, Config 2, Sums 18, Check 16, Driver 34):

- **Job:** every problem kind; open flags; nothing changes on scratch or CFS; `SHA256SUMS` last; a refusal leaves
  no sums; the Python gate.
- **Config:** the bound config equals the committed PET digests and counts and A's committed `SHA256SUMS.active.src`
  (digest `73775251…`, ten files, equal to the `.dst` list); every schema refusal.
- **Sums:** A's form: unlisted logs matched, differing, missing, resized or too large; the `problem` policy; a
  listed file differing; a link; a key outside the prefix; only the unlisted CFS files are opened; re-check
  agreement and forged or dropped unlisted rows.
- **Check:** agreement, carried-over problems, tamper detection.
- **Driver:** under `/bin/bash`, against a fake NERSC, with all three items at their own rewritten paths.

`mutants_ibucovf_manifest.py` applies each mutant to a copy of the package and refuses (`CLASS-LIST`) unless the
test file's classes are exactly the ones it runs. Run 5 killed all 102 mutants on the final sources
(`receipts/mutation.txt`); the suite passes 118 of 118 (`receipts/tests.txt`). Four Grok reads are in `reads/`; the
fourth found no blocker and no major.

## Record

- 2026-11-30T00:23:17.811Z–00:23:25.113Z: while drafting this package, I ran
  `ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR saul.nersc.gov true` by
  mistake, with no GO. Nothing ran remotely besides `true`. I self-reported it to the director, cov2d and LR.
  Since then, drafting shells shadow ssh, scp, sftp and rsync with stubs that refuse (exit 97).
- 2026-11-30T16:50:42Z–16:51:21Z: the submit, on the director's GO under cov2d's
  ACK-COV2D-IBUCOVFMANIFEST-20261130T164944Z, at M = `5c4568d9f0664bbbcd2e1d2f84496a7507de44c5` (the merge of
  this package), from a clean detached checkout. Slurm job 62306686. The submit directory is in
  `receipts/submit-20261130/` (see its `RECEIPT.md`). The fetch receipt follows when the job is terminal.
- 2026-11-30, the director's ruling on status connects (option (a), no new code). The fetch is the status check:
  at most one read-only fetch connect per cert, each on its own cov2d ack and director GO, after cov2d's pin of
  62306686 has merged. The bound fetch reads `sacct -j` and then the job's stdout, before its State check, so on a
  job that has not started it refuses at the stdout read. Such a connect is an expected **status outcome**, not a
  STOP, only if all of these hold:
  1. it exits 6 at the stdout read (`REFUSED: the job's stdout could not be read`);
  2. `sacct-job.txt` holds exactly one allocation row, for JobID 62306686, with JobName `ibucovf_manifest` and State
     `PENDING` or `RUNNING`;
  3. nothing was fetched and nothing was written remotely.

  Its connect directory is committed as a status receipt, and the next try is on a later cert with a fresh ack and
  GO. Any other exit code, any other State (including `COMPLETED` with a nonzero exit code, `FAILED`, `TIMEOUT` or
  `CANCELLED`), or a sacct row that does not match exactly is a terminal STOP, reported to the director.
- 2026-11-30, the director's amendment: a fetch that exits 7 at the State check, with `sacct-job.txt` holding exactly
  one row for JobID 62306686, JobName `ibucovf_manifest`, State `RUNNING`, is also a status outcome, provided nothing
  was fetched beyond that row and the job's stdout and stderr (no `out/` tar) and nothing was written remotely. Every
  other exit-7 case stays a terminal STOP.
- 2026-11-30T18:14:10Z–18:14:23Z: status connect 1, exit 7 with one `RUNNING` row (elapsed 4968 s). The director
  accepted it as a status receipt (`receipts/status-20261130T181410Z/`). The next try is on a later cert.
- 2026-11-30T20:03:29Z–20:05:26Z: the fetch, exit 0, after job 62306686 COMPLETED (8246 s). This was the director's
  exception: a second connect of the cert, allowed because the job was terminal per cov2d's guard. Every item is
  ELIGIBLE with 0 problems, and the local re-check agrees. The receipt is `receipts/fetch-20261130T200328Z/`; the large
  per-item files are pinned by digest and kept in two local copies, as listed in its `RECEIPT.md`.
