# A3R16-BINDING-1: one login-node fetch for the 16-cell rounding check

This is the director's binding for `A3R16-DECLARATION.md` in this folder (ibu-chi). The work answers the external
review's concern 4: the rounding shift on the sixteen reported cells, relative to their total uncertainty. Joseph
approved it on 2026-11-28 ("yes"). It runs before the scratch purge of its inputs, which falls around 2026-12-03.

## What is bound

The package merged in #1466 (head `ae45fdb98dab166c64c485f1e7fce67f257295a5`, main
`3b5c93cca7853d3d23ba1a02d8f4bcbe4c9e8a43`), unchanged on main at this binding's parent, `2e1efdb2a374375cb0e07bdb6deb69ef5f4a678d`. Each sha256 was computed by
the director with `git show 3b5c93cca:… | shasum -a 256`:
- `A3R16-DECLARATION.md` `79c806acb2c4cfd66441472cd1f7c3a7bffe372a6b93bee4c4f9522d44120a32`
- `a3r16_fetch.sh` `811deb9dc17324a8caf4a280b3e5f7482843ce16bba3bb79982c3978af223051`. It pins the next two.
- `a3r16_remote.py` `ec5d1332051732e680d0874207fbbc9d7bc3dca406e5c6436f202d1c69641611`
- `a3r16_verify.py` `27dfa8a40397d278ad50a2eab64bc4d34a38e6b24d1885bbdbf6b5d5dfb051d8`
- `a3r16_analyze.py` `037d80e1b3c952efc193736fd45a28efac728480deb0995010ab6a15a12cd6f2`
- `test_a3r16.py` `8e85734107e51096137dc04bfa72203a5e2f4b202ebf1e47e7675a250aba99f1` (35 tests)
- `mutants_a3r16.py` `b224f5d752088fe41c34bfb00a7c2962d3bae940f74d651e4cccd1bb47b39211` (33 of 33 killed)
- `power_a3r16.py` `cbb9e2010139699e59c5085b8c9d63755375c7f3954ce3675a12366b85aabe6c` (POWER OK 4)

The independent read is Grok, run from a directory holding only a git archive of the package. It found 2 BLOCKERs, 2
MAJORs and 5 MINORs, and all are fixed (`reads/grok-20261128/`).

**M** is this binding's merge commit. The fetch and the analysis run from a clean, detached checkout of M. Any changed
byte in a bound file goes back to the director before it runs.

## Review

The director read `a3r16_fetch.sh` at M.
- **Local gates:** the helper shas, the committed pins blob `455ec80a`, and a cert with more than 30 minutes left.
- **The fence:** sacct and squeue, `&&`-chained, with an end marker that must be present. It refuses on any `s5e*` or
  `a3r16*` job.
- **The fetch:** one ssh. The remote reader is fed on stdin under `env -i`, `nice 19` and `ionice 3`. It opens with
  O_RDONLY|O_NOATIME|O_NOFOLLOW, checks lstat and fstat before and after, and writes nothing on the cluster.
- **Verification:** the laptop verifier checks each of the 103 files against the remote manifest and the 11-09 pins.
- **Exit codes:** distinct codes from 2 to 7, and no signals.
- **Noted, not a blocker:** `sacct -s PD,R,RQ,S` also lists jobs that held those states earlier in the window. That
  can only over-refuse, so it fails closed.

## What the GO covers

1. From a clean, detached checkout of M: `bash docs/orchestration/state/s5e/cand/a3-r16-rounding-20261128/a3r16_fetch.sh ~/a3r16-data/run1`.
   This is one login-node session on `saul.nersc.gov`.
2. `a3r16_analyze.py` on the same checkout, laptop only, with threads at 1. Its readings go to the director first.

**Preconditions on 2026-11-29, in order:**
- PTMC's post-pilot check goes first.
- `TZ=UTC ssh-keygen -L` with at least 30 minutes left. The cert is valid until 2026-11-29T17:10:16Z, so the session
  starts by about 16:40Z.
- cov2d's fresh ack, with its condition-(b) guard run (`cov2d_condb_guard.sh`, main `0dcef9a4`).
- The director's GO.

**Not covered:** a second fetch after a refusal, any read outside the 103 pinned files, any write on the cluster or
CFS, and HPSS.

## Budget

0 node-h: a login-node read of about 12.3 MB.

## Receipts

A receipt PR carries:
- the wrapper outputs (fence, code, manifest, verify, start and end UTC, rc);
- the 3 data npz (`data_R_upcast`, `data_R_jitteredge1`, `data_R_jitteredge2`), committed per the director's ruling;
- `SHA256SUMS` and `MANIFEST.tsv` for all 103 files. The 100 bootstrap files stay local at `~/a3r16-data/run1/`;
- the analysis record, R1–R4, with the pseudo-data reading beside it, labeled as pseudo-data.
