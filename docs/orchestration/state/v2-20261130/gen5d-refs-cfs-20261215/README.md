# gen5d validation references → CFS (login route)

**State: RAN on 2026-12-15** (DIR-GO-GEN5D-REFS-CFS-20261215): the copy at 21:41Z, the check of the copies at 21:47Z. Records:
`receipts/copy-20261215T214140Z/` and `receipts/verify-20261215T214713Z/`. The rest of this paragraph is from before the run. Read 1 (codex-school HIGH) gave FAIL. Read 2, the scoped final read,
also gave FAIL, on races in read 1's fixes. Both reads' findings are FIXED or DECLARED (`reads/read1-dispositions.txt`,
`reads/read2-dispositions.txt`). Under the read loop's rule read 2 was the LAST read: there is no read 3. Next steps:
PR and hosted record-checks. Mutant run 6 at 99395fc4 killed 74/74. A launch needs the director's GO (the launcher's
sha256) and a cov2d rev-13 window with `families=-`.

## What and why

`gen5d-build.json` (`docs/orchestration/state/s5p/gen5d/`) pins 8 `validation_references`, which are the generator
cross-section files in `/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/` (118,998 B in all). None of them
has a CFS or HPSS copy. A grep of the whole tree for each pin's sha256 finds only the gen5d records. The four tracked
`note-figfix-20261120/runs/eavailw/inputs/*_eavailW.root` files share names with four of them but have different
bytes. pscratch is purged. On 2026-12-12, order 3's stage `refs.json`
(`../eavail139/binding-order3/receipts/stage-20261212T075510Z/refs.json`) recorded `genie_cv_xsec3d.root` with an
atime age of 66.94 days.

This package copies the 8 files to a new directory,
`/global/cfs/cdirs/m3246/josephrb/gen5d-validation-refs-20261215/`, verifies each copy against its pin, and records it.

## Rulings it follows

- The director's milestone "gen5d validation refs package" (2026-12-14) and route ruling (2026-12-15): port
  cfs_fdct5b's LOGIN route (`../../2d-closeout/cov2d-purge-audit-20261206/cfs-fdct5b/`, which ran DONE twice on
  2026-12-08 under DIRECTOR-GO-20261208-CFSB-36af8aa3). The ruling sets four conditions:
  - the connect and the script never name, open or list any of cov2d's protected paths (the 36 plus the union at M,
    as `fence_cfsb.py` does);
  - the script opens no CFS path outside its fresh DEST, which must not exist before the run;
  - the sources are the 8 pscratch refs only, read with O_NOATIME;
  - certleft is carried in its current form.
- **Scope of the ban:** login × CFS is banned for **protected** reads (the director's ruling of 2026-12-01, on rev 3's
  REPRO UNSAFE, job 62363884; `../../2d-closeout/cov2d-noatime-probe-20261201/README.md`, "Re-classification (rev 3.1)
  and the lift"). This copy reads no protected path. Its CFS reads are only of files it wrote itself, inside its own
  new DEST.
- The sources' atime: login × pscratch `read_noatime` under root_6_28's python 3.11.14 is SAFE at 2 GiB/39 days (the
  rev 3.1 table, as lifted on 2026-12-01). The launcher runs that interpreter. The 8 sources are not protected, so an
  atime move is recorded (step `atime-moved`, counted in the final line) and does not stop the run. A change of
  ino, dev, size, mtime or ctime does stop it.
- The probe's DTN realpath defect (`/global/pscratch`) does not apply: this runs on a login node, where `/pscratch/...`
  is its own realpath. The script refuses with rc 9 if it is not.

## Files

| file | role |
|---|---|
| `gen5d_refs_copy.py` | the remote script, sent on stdin: `python3 -I -B -S - copy\|verify` |
| `connect_gen5d_refs.sh` | the launcher, GENERATED: `make_gen5d_refs.py` fills `SCRIPT_SHA` and renders the fleet blocks |
| `make_gen5d_refs.py` | the generator; `--check` exits 1 on drift, CR, or missing exec bits (for `hub/gen_check.sh`) |
| `test_gen5d_refs.py` | the tests (no network, no NERSC) |
| `mutants_gen5d_refs.py` | the mutant runner (named-target scoring, as `../eavail139/binding-2k/mutants_2k.py`) |

## Modes and exits

- **Descriptors:** every directory is reached by a walk from `/`. Each component is opened with O_NOFOLLOW|O_DIRECTORY
  through the previous component's descriptor. Intermediates are opened O_PATH, so they are searched, never read or
  listed. A symlink at, or a swap of, any component therefore refuses (rc 9) instead of redirecting.
  - DEST is made with `mkdir` through DEST_PARENT's descriptor and opened through it. SRC_DIR is opened through its
    parent's descriptor.
  - Every later lstat, open, listing, link and unlink goes through those descriptors, with a relative name.
  - Every DEST file is checked on its own descriptor (regular, ours, one link) before a byte is read.
  - Every read re-checks, after reading, that the descriptor is unchanged and that the name still holds it.
- `copy`: DEST must not exist. The script makes DEST, then for each file:
  - copies it to its own `.partial.<host>.<pid>` (O_EXCL);
  - checks source sha256 == pin == the CFS re-read;
  - writes `<name>.sha256` (the sha line plus the source key);
  - links the partial to the final name (never a rename);
  - re-reads the final, which must be the pin, the size and the verified inode. If that fails and the name still holds
    the inode this run verified, the final is withdrawn (unlinked) before rc 1.

  Then it writes `SOURCE.SHA256SUMS` and runs the whole verify pass, closing check included, on what it wrote. There is
  no resume: after a partial copy, DEST exists and `copy` refuses.
- `verify`: DEST must hold exactly the 18 names, and the lock must already exist (verify creates nothing). Each final is
  re-hashed against its record and the pin, each source key is re-checked, and the SUMS bytes are compared. It writes
  nothing.
- **Closing check (both modes):**
  - DEST is listed again.
  - Every final, every record and the sums file must still have the key of the DESCRIPTOR that was read.
  - A fresh walk must reach the same DEST_PARENT, with DEST in it the directory the run used. A DEST renamed away or
    replaced mid-run is rc 1, never DONE.
- Final line: `CFS-GEN5DREFS DONE mode=<m> files=8 bytes=118998 atime_moved=<n>`, or `CFS-GEN5DREFS FAIL <reason>`.
  Exit 0 = done; 9 = stopped before writing anything; 1 = stopped after writing, or a verify mismatch; 2 = usage.

The launcher's exits: 2 = usage, GO-sha form or token form; 3 = a gate (GO sha, snapshot pin, power, window, a receipt
that cannot be written or has a blank time, or the window closing before the connect); 4 = the cert; 6 = `.tape` in the
snapshot, or a snapshot grep cannot scan; otherwise ssh's own rc (the remote `timeout 600`, the local perl alarm
`WALL=900`). A failed end receipt turns an ssh rc of 0 into 3. In the step, the window re-check is the last command
before the connect.

**DECLARED, not fixed here (the PR body carries both, with their reasons):**
- The GO sha is taken of the launcher's path while bash reads its open file, so a rename of the launcher during a run
  is not detected. Every sibling launcher has this form, so it goes to the director as a template item (read 1, item 7
  in read 2).
- A process with our uid racing inside the fresh 0750 DEST this run created is not covered. For example, it could make
  an alias at a sidecar name and unlink it between our open and our fstat (read 2, item 4). The checks bound accidents
  and stale state, not an adversary with our uid, who could read any protected path directly.

## Commands (run from this directory)

```
python3 -B make_gen5d_refs.py --check
python3 -I -B test_gen5d_refs.py -v                 # the launcher tests run on the fleet VM or the laptop; elsewhere they skip
python3 -I -B mutants_gen5d_refs.py OUT.json        # a fleet host, under an ops slot GO only
./connect_gen5d_refs.sh <launcher sha256 from the GO> ACK-COV2D-GEN5DREFSCOPY-<YYYYMMDDTHHMMSSZ> copy --check-only
./connect_gen5d_refs.sh <launcher sha256 from the GO> ACK-COV2D-GEN5DREFSCOPY-<...> copy
./connect_gen5d_refs.sh <launcher sha256 from the GO> ACK-COV2D-GEN5DREFSVERIFY-<...> verify
```

Each launch writes `~/gen5d-refs-cfs/<mode>-<UTC>/`, containing `preflight.txt`, `remote-commands.txt`,
`script-sha256.txt`, `launcher-sha256.txt`, `window.txt`, `utc.txt`, `copy.jsonl`, `s.err.txt` and `s-rc.txt`. Commit
that OUT before reading it.

## The siblings' fixes since cfs_fdct5b (2026-12-08), carried here

Compared with `connect_cfs_fdct5b.sh` (SCRIPT_SHA e80c8332…):

1. **Fleet portability block** (`fleet-power/render_portable.py`, via `render_power.apply`): `umask 077`;
   `pf_epoch` and `pf_stat_mp` on Linux; LOCK and SNAPROOT mapped to the fleet's paths; CAFF becomes `/usr/bin/env`.
2. **Fleet power predicate** (`fleet-power/render_power.py`): on Linux, the machine-id must be listed exactly once in
   the committed `fleet-hosts.txt` and no battery may be present. On Darwin, the pmset check.
3. **cov2d window rev 13** (2026-12-11): a 7-line block with `families=`, found exactly once by its token, with
   `launch_by_utc` still ahead. This copy submits nothing, so `families` must be `-`. The token family is per mode:
   `ACK-COV2D-GEN5DREFSCOPY-…` or `…VERIFY-…`. fdct5b only grepped for a `token=` line.
4. **certleft, Option A** (the director, 2026-12-13, with C10):
   - `ssh-keygen -L` runs unpiped, so its rc gates. fdct5b piped it through sed, which lost the rc.
   - The expiry comes from one whole line of the exact form `Valid: from … to …`, and `Valid:` occurs exactly once.
   - The gate is WALL+900 s, and the step re-checks wall+300 s before its one connect.
5. **Snapshot:** the script goes to a fresh `mktemp -d` under a `safe_dir`-checked SNAPROOT (0700, root or ours,
   no group/other write). It is hashed there, and that copy is what ssh reads. fdct5b used `${TMPDIR:-/tmp}`.
6. **`.tape` blinding scan** of the snapshot (exit 6).
7. **ssh hardening** as in connect_fs4_t0.sh: `-F /dev/null`, ProxyJump/ProxyCommand none, ForwardAgent no, explicit
   User/IdentityFile/CertificateFile, IdentitiesOnly.
8. **NERSC env:** `env -i PATH=/usr/bin:/bin` clears the login node's `PYTHONPATH=/opt/nersc/pymon` (the 12-11
   finding). fdct5b already had `env -i`; it is kept. `python3 -I -B -S`.
9. **Remote timeout 600 s** (118,998 B), down from fdct5b's 3600.

None of the sbatch-side fixes (`--gres=none`, `--input-root`) apply, because this route submits no job.

## Tests

`test_gen5d_refs.py` has 80 tests, all OK on omni-fleet with 0 skips (2026-12-15, after read 2's fixes):

- **Records:** each FILES row equals `refs.json`'s copied row (name, size, mtime, sha) and gen5d-build.json's
  `validation_references` (path, sha).
- **Fence:**
  - The list: cov2d's 36, from the tracked `pscratch-listing-20261212/package/prot.txt` pinned by sha256
    (9de02274…), must be 36 unique absolute paths, all present in the union of `cov2d_protected_paths` over
    tracked JSON at HEAD.
  - No path read, listed or written is equal to, under or above any path in the 36 or the union. That covers the
    sources, SRC_DIR, the interpreter and its env, the login rc files, DEST, DEST_PARENT and their ancestors.
  - Neither file names one. The launcher names no `/global/cfs`, and the script names only DEST_PARENT.
  - **Structural (ast):**
    - Directories are reached only by `walk()` and `open_dir()`, whose flags and callers are pinned.
    - Every other open, lstat, unlink, mkdir and link names a RELATIVE member name through one of the run's
      descriptors. An absolute first argument would make Python ignore `dir_fd`, and a planted one makes the check
      fail.
    - `os.listdir` is called twice, on DEST only. NOATIME is on the one source open.
    - No subprocess, socket or other filesystem call.
  - The launcher makes exactly one connect, with the exact remote command. The fake ssh counts its calls.
- **Copy script on fixtures:**
  - Copy: copy then verify; every pass-1 refusal, including a linked SRC_DIR and a linked ancestor; the pin; a source
    grown, touched or changed at each stage; a replaced partial; a partial edited in place after its hash; a
    partial's name taken before the open; a final that appears early; a final replaced after its link or while its
    post-link hash reads; a verified final edited after its link (withdrawn); DEST renamed away or replaced; a stray
    name after the first listing (copy runs the closing check); a DEST_PARENT component swapped to a link after the
    realpath pre-check; the lock; the usage.
  - Verify: a changed final; an extra name; missing or malformed records; a final and record that agree with each
    other but not with the pin; the sums file, and a hard-linked one with the exact bytes; two links; a source changed
    since the copy; a missing lock (not recreated); a final deleted or rewritten while verify runs; a final replaced
    while it is hashed; a record replaced during its final's hash or after its read; the sums file replaced after its
    read; DEST renamed away; a source changed during the closing check; a record with a third line.
- **Launcher:** usage, the GO-sha and token forms.
  - Behind the fleet checkout, so a missing refusal shows as a connect: the GO sha, the snapshot pin, power, and a
    battery on Linux.
  - With a fake ssh, ssh-keygen and date: check-only; the exact argv and stdin of the copy, and one call; verify mode,
    and one call; ssh rc passthrough; a failed end receipt (rc 3, not 0); a blank receipt time (refused, no connect); a
    snapshot that cannot be scanned (rc 6).
  - Each window refusal: missing, short, past, an impossible date, reordered or extra fields, wrong families, two
    blocks, the other mode's token, and a symlinked lock. Also the window closing before the connect.
  - Each cert refusal (a short validity, a failing ssh-keygen, two `Valid:` lines, one malformed `Valid:` line, and
    a real future expiry on a line that is not the whole form, at either end) and the step's wall+300 re-check.
  - SNAPROOT as a symlink or group-writable, and `.tape` in four forms.
- **Generator:** `--check` passes on the committed launcher, and refuses drift, CR and a lost exec bit.

## Mutants (fleet slot runs under ops GOs, 2026-12-15)

The runner lists 74 mutants after read 2 and run 5 (63 after read 1, 49 before), each anchor occurring exactly once. Its `Not mutants, by design` comment lists the
equivalent and unreachable cases. Each run's gates were: ls-remote equal to the head, baseline-only in the clone and
in the live tree, and a census (Ran equal in both, 0 skips, 0 power skips).

| run | head | result | receipts |
|---|---|---|---|
| 1 | d21eb014 | STOP at the census before START: clone 51, live 52. Copy and Launcher both had `test_usage`, and results are keyed by method name. Fixed in c7af886e; the runner now refuses a repeated name. | `receipts/mutants-d21eb014/` |
| 2 | c7af886e | 48/49. GO_SHA SURVIVED: off the fleet checkout, the power gate refused next with the same rc 3. SNAP_PIN was killed only by its wording. Both cases moved behind the fleet checkout in 7fa81988. | `receipts/mutants-c7af886e/` |
| 3 | 7fa81988 | **49/49 killed**, census Ran 53=53, 0 skips, clone clean after. START 07:17:53Z, END 07:18:39Z rc 0. | `receipts/mutants-7fa81988/` |
| 4 | 1911fe68 | NOT RUN. The self-gated slot opened at 08:41:14Z, and the pre-check refused (rc 9) because the live tree was dirty with read 2's fixes in progress. Nothing ran. | none (the log line is in the ops relay) |
| 5 | 9469550b | 72/76. Census Ran 79=79, 0 skips. START 11:33:23Z, END 11:39:17Z rc 1. STILL_RELSTAT and STILL_RELSTAT_COPY SURVIVED: equivalent to the closing check, removed and listed. END_KEY SURVIVED: copy's verify pass checks each source first; it was re-targeted at a new test. RENAME INVALID (ERROR); its test asserts the rc first. | `receipts/mutants-9469550b/` |
| 6 | 99395fc4 | **74/74 killed**, census Ran 80=80, 0 skips, clone clean after. START 11:43:36Z, END 11:49:04Z rc 0. Why 76 became 74 is in the receipt's README.txt. | `receipts/mutants-99395fc4/` |

## Open

- The director adds `make_gen5d_refs.py` to `hub/gen_check.sh` GENS (the director owns that file).
- A ledger row: copy done by 2026-12-16T12:00Z (accepted by the director).
