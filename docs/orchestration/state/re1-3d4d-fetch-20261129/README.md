# RE1F: a read-only fetch of RE-1's refined 3D/4D products (prepared 2026-11-29, not run)

The director asked for this package on 2026-11-29. RE-1 run 2's four refined 3D/4D products exist only on pscratch,
and the purge could reach them from about 2026-12-17. This package copies them to the laptop. It does not decide
whether they go into the Zenodo deposit; that is Joseph's decision, and the export script and rc11 wait for it.

**Status: prepared, not run.** It runs only under the director's binding, on a cert window, after cov2d's fresh ack
and the director's GO. No connect has been made.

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

1. **Local gates (exit 3).** The sha256 of each of the three helpers must equal the value in the wrapper. After `git fetch origin`,
   the four pin files on `origin/main` must have the blob ids written in the wrapper.
2. **Cert (exit 4).** `~/.ssh/nersc-cert.pub` must have more than 30 minutes left.
3. **Claim the output directory (exit 3).** It runs a plain `mkdir`, so an existing directory refuses. The four pins are written to
   `pins/` with `git show`.
4. **Fence (exit 5).** It runs `sacct -X -n -P -u josephrb -S now-14days -o JobID,JobName,State` and `squeue -h -u josephrb`,
   and records both outputs. `re1f_fence.py` decides; it is byte-identical to `center2d_fence.py` (sha ee696ee6…). The fence refuses on a
   row of a fenced family that is not in a terminal state, on any fenced-family row in squeue, and on a malformed row.
   The families are `re1 cov2d t2a rpd precharge_c geanttw_ oofvc_ covfix_ ibuchi_ ptmc_ rdx_ center2d ibucovf_ a3r16`:
   center2d's list plus `re1`, `ibucovf_` and `a3r16` (the director's ruling, 2026-11-29). The list is the wrapper's
   `FAMILIES`, passed to the fence as an argument, so `re1f_fence.py` stays byte-identical to `center2d_fence.py`.
5. **Fetch (exit 6).** One ssh to `saul.nersc.gov` streams `re1f_remote.py` to `/usr/bin/python3 -I -B -` under
   `env -i`, `nice -n 19` and `ionice -c 3`. The reader opens each file with `O_RDONLY|O_NOATIME|O_NOFOLLOW` only. It
   refuses a missing, non-regular, symlinked, foreign-owned or empty file, a size, mtime or inode change, or an atime
   change between its first and last `lstat`. It writes to stdout and stderr only, and nothing on the cluster.
6. **Verify (exit 7).** `re1f_verify.py` checks the tar's members against the remote manifest and the committed pins.
   Only then does it write `data/`, `MANIFEST.tsv` and `SHA256SUMS`. The wrapper then reruns `shasum -a 256 -c SHA256SUMS`.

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

`python3 -I -B test_re1f.py` runs 48 tests in about 30 s. The receipt is `receipts/test_re1f.txt`.
- The reader is tested on a fake tree. The harness alone injects O_NOATIME, which macOS lacks, and freezes atimes.
- The verifier is tested on fetched tars and on tampered pins, tars and manifests.
- The wrapper runs **unmodified** end to end against a fake `ssh` first on PATH and a real OpenSSH certificate from
  `ssh-keygen` in a temporary HOME. Its repo is temporary, with a local bare `origin` that carries the four pin files at
  their committed paths. Git blob ids depend only on content, so the real pins keep their real blob ids.
  - With the real pins, the gates pass, and fake bytes are refused at exit 7.
  - The two tests of the success path need pins on fake bytes. They change only the `PIN_BLOBS=` line of the wrapper's copy in
    the temporary repo, and say so.
- The wrapper itself has no test door. <!-- absence-ok: a statement about this package's own wrapper code (no test-only environment variable or branch), checked by reading re1f_fetch.sh; not a claim that a result does not exist -->

A spot check of ten hand-made mutants of the guards was also run: the atime, owner and O_NOFOLLOW checks in the
reader; the pin, pin-agreement and atime checks in the verifier; and the cert threshold, the fence decision, the squeue
rc and the exclusive mkdir in the wrapper. The tests killed all ten (`receipts/mutants_spot.txt`). This is not a full
mutation run.

The real `--check-only` was run on the Mac on 2026-11-29 at the prepared head. The local gates passed, with
30,771 s left on the cert, and it made no connect and no directory.
