# Fix study step (iv) T0 SMOKE: connect receipts (cov2d)

These are cov2d's receipts for the three connects of the T0 smoke, plus any status checks and the fetch that follow.
They were committed UNREAD on `run/fs4-t0-smoke-receipts-20261210`. tier3-design merges that branch into #1978.

- **GO:** DIR-GO-FS4T0SMOKE-20261210. The director, on claude-bailey, approved it and the compute-director on
  claude-school carried it over unchanged on 2026-12-10.
- **Plan:** `649832b52bc68567bae41b2faa921c102108f2ad:.../step4/t0-run/CHAIN-PLAN.txt`, sha256
  `afd1dfb361334e57e072bb36f5f702f521bd08fab4fcb262a2f2ca057cbcb3c3`. Its commit M is
  `ce85acbeb54ba9b50c19e9befcc021a39101cbaf`.
- **Fence:** cov2d's FENCE CLEAR (FENCE_OUT sha256 `381ec6eaa0a86f362c52398452544c945d2bb08cc8712bd6ecbc393beb4c00e5`;
  fence_fs4.py `aae79748`; 12/12 plants caught).
- **Launch driver:** `fs4_connect.py`, sha256 `cdfa9ba6a2b19da2d8c72a4f8e3b2724be3f013709110e2f1d21ef78e1025b49`.
  The director approved it before it ran. Any change to it means a new sha goes to the director first.
  - It reads the plan from git at 649832b5 and gates it on the sha above.
  - It extracts each step's lines exactly and fills only `<TOKEN>`.
  - It sends one ssh with the plan's options, passing the filled text as one argv element, with stdin `/dev/null`.
  - It refuses before any contact unless the window lock holds the token, the NERSC cert has at least
    wall + 900 s left, and NERSC's status API answers HTTP 200 with perlmutter `active`.
- **C3 readback ruling** (the director, 2026-12-10; tier3-design concurred from committed receipts). PASS is:
  - sbatch_rc 0, exactly one submitted id, and JobId equal to that id;
  - JobName exactly `fs4_t0_smoke`;
  - QOS `debug` or `^debug_[a-z0-9]+$`;
  - NumNodes `1` or `1-1` (a pending 1-node job reads back `1-1`);
  - TimeLimit exactly `00:30:00`.

  Any other readback means scancel at once and STOP.
- **Family notice for fs4_:** LR, ens-build, ibu-chi and eav139 all acked, with no conflicts, before C3.

Each `cN-*/` directory holds:
- `command.txt`: the exact remote text run;
- `command.sha256`: its sha, plus the sha of the unfilled plan text;
- `plan.sha256`;
- `preflight.txt`: the cert and NERSC status checks;
- `s.out`: the full output;
- `rc.txt`: the start and end time (UTC) and the ssh rc.

| step | window token | connect (UTC) | ssh rc | PASS |
|---|---|---|---|---|
| C1 deploy | ACK-COV2D-FS4C1-20261210T113621Z | 11:36:30–11:37:58Z, login15 | 0 | yes: porcelain_ignored=0; the 13 sha256 rows equal M's blobs; deploy 1.6G; no STOP |
| C2 queue + pre-check | ACK-COV2D-FS4C2-20261210T114121Z | 11:41:27–11:41:41Z, login02 | 0 | yes: queue_rc=0; sums_rc=0 (13 OK); pins_rc=0 (npz, bkg, F0b) |
| C3 sbatch | ACK-COV2D-FS4C3-20261210T114157Z | 11:42:03–11:42:10Z | 0 | yes: job 62955291; JobName fs4_t0_smoke; QOS debug; TimeLimit 00:30:00; NumNodes 1-1 (per the ruling); PENDING (Priority) |

## After the smoke

- **Status check:** sacct at 11:54:07Z, window ACK-COV2D-STATUS-20261210T115407Z. Job 62955291 fs4_t0_smoke
  COMPLETED 0:0, from Start 11:42:26Z to End 11:52:07Z, elapsed 00:09:41 of 00:30:00. sacct gives PST; +8 h gives UTC.
- **Fetch:** `fetch-62955291/`, window ACK-COV2D-FS4FETCH-20261210T115543Z, zero reserve, on FENCE_OUT 381ec6ea.
  - **Driver:** `fs4_fetch.sh`, sha256 `7d6ab90567c656b24b63084b7eba1543f9b442ab2a2d8305e7c2a5bcce79b25c`. The
    compute-director approved it before it ran.
  - **The call:** one ssh, 11:55:48–11:55:51Z on login34, ssh rc 0. The remote side was read-only: it listed and
    tarred the plan's AFTER-THE-SMOKE list, regular files only.
  - **What is committed:** `command.txt`, `preflight.txt`, `rc.txt`, `fetch-stderr.txt` (the log and listing),
    `tar-list.txt`, `FETCH-SHA256.txt` and `root/` (the unpacked members). The tar itself is not committed; its sha
    is `cd1728e8ef9968bb2a23b20a392049ac09bb1e0f084c00d32c6b86ef0df1cd3c`.
  - **The director's two post-run checks, both PASS, run by command before anything was read:**
    - `fetch-stderr.txt` holds exactly one `tar_rc=` line, and it is `tar_rc=0`;
    - "== fetch 27 files" equals the 27 lines of `tar-list.txt`.

## Also here: the §8 run-2 cancel (not part of the smoke)

`../../../../lateral-redump-20261209/run2-cancel-20261210T113827Z/` holds the receipt for
GO DIR-GO-LATREDUMP2-CANCEL-20261210 (compute-director).

- **Command:** `scancel 62951480 62951483` only, with a squeue listing before and after and a sacct readback.
- **Window:** ACK-COV2D-LATREDUMP2CANCEL-20261210T113827Z.
- **Result:** both jobs CANCELLED (main after 00:20:11). The dump 62951478 is untouched (COMPLETED 0:0), and no other job was in the queue.
