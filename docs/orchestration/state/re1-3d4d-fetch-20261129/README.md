# RE1F: a read-only fetch of RE-1's refined 3D/4D products (prepared and run 2026-11-29)

The director asked for this package on 2026-11-29. RE-1 run 2's four refined 3D/4D products exist only on pscratch,
and the purge could reach them from about 2026-12-17. This package copies them to the laptop. It does not decide
whether they go into the Zenodo deposit; that is Joseph's decision, and the export script and rc11 wait for it.

**Status: run once, landed and verified.** Under RE1F-BINDING-1 (#1494), on the cert valid to 2026-11-30T20:32:17Z,
after cov2d's ack `ACK-COV2D-RE1F-20261129T203319Z` (guard rev 2: GUARD CLEAR) and the director's GO, the wrapper ran
once from a clean detached checkout of f84b54ccd24add4d4ca16f00cbebf0aafbd5e79a (`~/re1f-M`), from 2026-11-29T20:33:49Z
to 20:33:59Z, exit 0. The four files are on the laptop at `~/re1-3d4d-data/data/`. The landing records are in
`landing/` (below); the data files and `fetch.tar` are not committed.

## Landing (2026-11-29)

`landing/MANIFEST.tsv`, the remote side's manifest (host login29; each file's atime is the same before and after its
read, so the read left no trace):

| file | size | sha256 |
|---|---|---|
| `3d/p3.npz` | 13522 | 8bc7e2d3bae0f14b2f4d87f326e262993d8c14281d37f88c391306fda3d268cb |
| `4d/p4.npz` | 42363 | 2a18599f952eb497acddaad596668a04b32b1bf7f6ac3842a4475e8dbdfb2bdf |
| `f/new/xsec_3d_p3.root` | 20246 | c16b622b4970800121b1d92dad91407878e0f4546375bfe27cdd3257d46d8c63 |
| `f/new/xsec_4d_p4.root` | 45836 | ece4055e29756eeef81932b93199d507ca69296bbe7a90b2776c0c39a330998e |

Each equals both of its committed pins (the verifier's check; `landing/verify.out`: `VERIFY OK 4`), and the laptop
copies pass `shasum -a 256 -c SHA256SUMS` (`landing/shasum-c.txt`: 4 OK). The rest of `landing/`:

- `wrapper.out`: the wrapper's whole stdout (local gates, cert 86307 s left, fence clear at 20:33:56Z with 117 sacct
  and 0 squeue rows, `RE1F FETCH OK`); `rc.txt` 0; `start_utc.txt`, `end_utc.txt`.
- `code.txt`: the wrapper's and helpers' sha256, the four pin blob ids, and origin/main at the run (b216af901).
- `ack.txt`: cov2d's ack token and the time it was recorded.
- `fence_sacct.txt`, `fence_squeue.txt` and their `.err` files (empty), `fence_hits.txt` (empty): the fence's inputs.
- `remote.err` (`FETCH-DONE 4 files`), `send.err` (empty).
- `SHA256SUMS`: the four files' sha256 as written on the laptop.
- `fetch.tar.sha256` (b0fa0390…), `sent_remote.py.sha256` (dfa2a1f3…, the pinned `re1f_remote.py`, so the bytes sent
  were the reviewed helper), `pins.sha256`: the four pin files as written, each the sha256 of its committed blob.

cov2d was told the end time (20:33:59Z) and confirmed its ack spent. `~/re1f-M` is removed with `git worktree remove`
once this record merges.

## What it fetches

From `/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out` (RE-1 run 2; `RE1-REPORT-2.md`):

| file | what it is | committed pins (two each, which must agree) |
|---|---|---|
| `3d/p3.npz` | P3, the refined 3D unfold (job re1-nd 60129318) | `run2/receipts/SHA256SUMS.nd`; `run2/f/new/conv3.json` `product_sha256` |
| `4d/p4.npz` | P4, the refined 4D unfold (same job) | `run2/receipts/SHA256SUMS.nd`; `run2/f/new/conv4.json` `product_sha256` |
| `f/new/xsec_3d_p3.root` | P3's ROOT conversion (`re1_to_root.py`) | `run2/f/SHA256SUMS.f1`; `conv3.json` `out_sha256` |
| `f/new/xsec_4d_p4.root` | P4's ROOT conversion | `run2/f/SHA256SUMS.f1`; `conv4.json` `out_sha256` |

The four shas are 8bc7e2d3…, 2a18599f…, c16b622b… and ece4055e…. The verifier reads them from the committed records
(fetched from `origin/main` and checked by blob id), not from this README.

## How to run it (after the binding and the GO)

```
bash docs/orchestration/state/re1-3d4d-fetch-20261129/re1f_fetch.sh ~/re1-3d4d-data COV2D_ACK
```

Run it from a clean checkout of the binding's commit. `~/re1-3d4d-data` must not exist. `COV2D_ACK` is cov2d's
fresh ack token for this connect, and it is recorded in `ack.txt`. `--check-only` as a third argument runs every local
gate, the cert included, and stops before any `mkdir` or ssh.

## What it does, in order

1. **Local gates (exit 3).** The sha256 of each of the three helpers must equal the value in the wrapper. The key
   `~/.ssh/nersc` and the certificate `~/.ssh/nersc-cert.pub` must exist. After `git fetch origin`, the four pin files on
   `origin/main` must have the blob ids written in the wrapper (`git --no-replace-objects rev-parse`).
2. **Cert (exit 4).** `ssh-keygen -L` must succeed on the certificate (its own exit status counts; it is not a
   pipeline), and the certificate must have more than 30 minutes left.
3. **Claim the output directory (exit 3).** It runs a plain `mkdir`, so an existing directory refuses. From here on,
   every refusal also writes `OUT_DIR/FAILED` with its exit code and reason. Each pin is written with
   `git --no-replace-objects cat-file blob <id>`, then its git blob id is computed in Python (sha1 of
   `blob <len>\0` + bytes, so no git binary or configuration vouches for it); it must equal its id.
4. **Fence (exit 5).** It runs `sacct -X -n -P -u josephrb -S now-14days -o JobID,JobName,State` and `squeue -h -u josephrb`,
   and records both outputs. `re1f_fence.py` decides; it is byte-identical to `center2d_fence.py` (sha ee696ee6…). The fence refuses on a
   row of a fenced family that is not in a terminal state, on any fenced-family row in squeue, and on a malformed row.
   The families are `re1 cov2d t2a rpd precharge_c geanttw_ oofvc_ covfix_ ibuchi_ ptmc_ rdx_ center2d ibucovf_ a3r16`:
   center2d's list plus `re1`, `ibucovf_` and `a3r16` (the director's ruling, 2026-11-29). The list is the wrapper's
   `FAMILIES`, passed to the fence as an argument, so `re1f_fence.py` stays byte-identical to `center2d_fence.py`.
5. **Fetch (exit 6).** One ssh to `saul.nersc.gov` streams `re1f_remote.py` to `/usr/bin/python3 -I -B -` under
   `env -i`, `nice -n 19` and `ionice -c 3`. First a sender reads the helper once, checks its sha256 and writes exactly
   those bytes to `OUT_DIR/sent_remote.py`; a refusal there, or a sent copy that is not the pin, stops the run at
   exit 3 before any fetch connect. Only then does ssh start, with that file as its stdin. Every ssh pins `IdentitiesOnly=yes`, `IdentityFile=~/.ssh/nersc`
   and `CertificateFile=~/.ssh/nersc-cert.pub`, so the key and certificate used are the ones the timer read. The reader opens each file with `O_RDONLY|O_NOATIME|O_NOFOLLOW` only. It
   refuses a missing, non-regular, symlinked, foreign-owned or empty file, a size, mtime or inode change, or an atime
   change between its first and last `lstat`. It writes to stdout and stderr only, and nothing on the cluster.
6. **Verify (exit 7).** `re1f_verify.py` checks the tar's members against the remote manifest and the committed pins.
   Only then does it write the files under `data.partial-<pid>/`, then `MANIFEST.tsv` and `SHA256SUMS`, and last renames
   the temporary directory to `data/`, so `data/` exists only complete. The wrapper then reruns `shasum -a 256 -c SHA256SUMS`.

**Residuals, accepted by the director (2026-11-29):**
- An intermediate directory on the path (for example `out/3d`) that is a symlink is followed; `lstat` and `O_NOFOLLOW`
  act on the last component only. A file reached that way still has to equal its committed pin, so other bytes cannot
  land in `data/`.
- The fence and the read are separate ssh calls, so a fenced-family job that starts after `squeue` returns is not seen.
  The bound sibling fetches (A3R16, center2d) have the same gap; cov2d's fresh ack and the director's GO name the window.

Exit 0 prints `RE1F FETCH OK: 4 files, fetch.tar <sha>, SHA256SUMS <sha>, <start> to <end>`. Exit 2 is a usage error.
There is no trap, kill or signal: every refusal is a plain exit with its code.

## What lands

`~/re1-3d4d-data/` holds:
- `data/3d/p3.npz`, `data/4d/p4.npz`, `data/f/new/xsec_3d_p3.root` and `data/f/new/xsec_4d_p4.root`;
- `SHA256SUMS`, `MANIFEST.tsv` (host, sizes, shas, atime before and after, mtime) and `fetch.tar`;
- `pins/`, `ack.txt`, `code.txt`, the fence outputs, `start_utc.txt`, `end_utc.txt`, `rc.txt`, `verify.out` and
  `shasum-c.txt`.

The files are owner-only (umask 077). Nothing goes to CFS.

## Tests

`python3 -I -B test_re1f.py` runs 58 tests in about 30 s. The receipt is `receipts/test_re1f.txt`.
- The reader is tested on a fake tree. The harness alone injects O_NOATIME, which macOS lacks, and freezes atimes.
- The verifier is tested on fetched tars and on tampered pins, tars and manifests.
- The wrapper runs **unmodified** end to end against a fake `ssh` first on PATH and a real OpenSSH certificate from
  `ssh-keygen` in a temporary HOME. The fake ssh accepts only the three exact remote commands (the fence's two and
  the fetch's, with `env -i`, `nice -n 19`, `ionice -c 3` and `/usr/bin/python3 -I -B`) and only with the three
  identity options; the success test asserts the three commands verbatim and that the streamed reader is the helper.
  A fake `ssh-keygen` that prints a valid line and exits 1, a fake `git` whose `cat-file` output differs from the
  blob, and a `git replace` of a pin blob each test one of the new gates. Its repo is temporary, with a local bare `origin` that carries the four pin files at
  their committed paths. Git blob ids depend only on content, so the real pins keep their real blob ids.
  - With the real pins, the gates pass, and fake bytes are refused at exit 7.
  - The two tests of the success path need pins on fake bytes. They change only the `PIN_BLOBS=` line of the wrapper's copy in
    the temporary repo, and say so.
- The wrapper itself has no test door. <!-- absence-ok: a statement about this package's own wrapper code (no test-only environment variable or branch), checked by reading re1f_fetch.sh; not a claim that a result does not exist -->

A spot check of twenty-three hand-made mutants of the guards was also run (`receipts/mutants_spot.py`, output in
`receipts/mutants_spot.txt`). A mutant counts as killed only if its named test reports FAIL and the run has no ERROR
(a setup crash is not a kill); the tests run from a copy of the package, with `RE1F_REPO` naming this repository. The
twenty-three cover the reader's atime, owner, O_NOFOLLOW, inode, device and mtime checks; the verifier's pin, pin-agreement, atime and
temporary-directory write; and the wrapper's cert threshold, ssh-keygen status, fence decision, squeue rc, exclusive
mkdir, replace-proof pin read, pin re-hash and its Python blob id, identity options, remote command, sender check,
sender-before-ssh status and FAILED stamp. All twenty-three are killed. This is not a full mutation run.

The real `--check-only` was run on the Mac on 2026-11-29 at the prepared head. The local gates passed, with
30,771 s left on the cert, and it made no connect and no directory.
