# RE1F-BINDING-1: one login-node fetch of the four RE-1 3D/4D products

This is the director's binding for the RE1F fetch package (minerva-lib). It copies the refined 3D and 4D products of
RE-1 run 2 (P3 and P4: two npz files and their two converted ROOT files) from pscratch to the laptop. They exist only
on pscratch, with a purge exposure from about 2026-12-17.

**Why:** Joseph approved releasing the plotted refined-3D projection arrays in the deposit draft, rc11 ("yes lets just
do the plotted 3D arrays", 2026-11-29). The fetch is operational and costs 0 node-h, and it preserves the inputs
whatever the deposit's final scope.

## What is bound

**M** = `f84b54ccd24add4d4ca16f00cbebf0aafbd5e79a`, the merge of #1483 (lane head
`ba807084182f572446e34be2daf8034db3c89ce5`). The director computed each sha256 with `git show f84b54cc:… | shasum -a 256`:
- `re1f_fetch.sh` `32d325075b2104363105ecbbacf3b615d63e0b9a7fb5de051313441ee66270be`. It pins the next three.
- `re1f_remote.py` `dfa2a1f3c3ec81a71373aa6b3e6fa23ec323039297501890dec1c2baf07871a5`
- `re1f_verify.py` `dc7324434114f858f0d72c2454e79c80c4e3dc87745533f73368634067212980`
- `re1f_fence.py` `ee696ee63877cd2ee52719d42fa63fcfa79dee8d1b6f5c3d9c8cd7fa588db9d6`, byte-identical to center2d_fence.py.
- `test_re1f.py` `f2eb2745494b9ce16998baf9971c90d08aef8778f1a9f976df1ddbf46f52769a`: 58 tests OK.
- `receipts/mutants_spot.py` `c96a877297ce7291ed1cc422f4a886ab0692d0ac14a16cdecb5af6dc2c7708f3`: 23 of 23 spot
  mutants killed, each with its named test FAIL and no ERROR.
- `README.md` `0d50f4405bcd0be62e36e4dcddaf858f9712f14541ef5495885bc1a00b115f98`. It states two residuals: an
  intermediate-directory symlink, and the race between the fence and the read.

## Review

**Reads.** There were two independent Grok reads (grok-4.7, high, read-only, each from an isolated git archive).
- The first, at e2405bf9, found 5 MAJOR and 6 MINOR.
- The second, at 643dd1cd, found all 11 closed and 4 new MINORs.
- The director checked the fix commit (ba807084) for those 4 himself:
  - the sender runs to completion and its copy is re-hashed before ssh starts;
  - the pin blob ids are computed in Python, not by `git hash-object`;
  - a test changes st_dev only;
  - the verifier docstring is corrected.

**Gates (all fail closed).**
- Local:
  - the helper shas;
  - the pin-file blob ids on origin/main, read with `--no-replace-objects`, then each pin's bytes re-hashed;
  - the cert read in two steps, refusing on ssh-keygen's own status, with more than 30 minutes needed;
  - the key and cert files present;
  - an exclusive mkdir, and a FAILED stamp on any refusal after it.
- The fence:
  - sacct with no -s, plus squeue;
  - the families are center2d's list plus re1, ibucovf_ and a3r16.
- The read:
  - one ssh, `env -i`, `nice -n 19`, `ionice -c 3`, `/usr/bin/python3 -I -B`, with IdentitiesOnly and an explicit
    identity and certificate;
  - O_RDONLY|O_NOATIME|O_NOFOLLOW;
  - stat checks before and after (size, mtime, inode, device, atime);
  - nothing written on the cluster.
- The verifier:
  - each file matched against both committed pins;
  - `data/` written under a temporary name and renamed into place last.
- Exit codes are distinct, with no trap, kill or signal.

## What the GO covers

One login-node session on `saul.nersc.gov`, from a clean, detached checkout of M:
`bash docs/orchestration/state/re1-3d4d-fetch-20261129/re1f_fetch.sh ~/re1-3d4d-data COV2D_ACK`.

**Preconditions, in order:**
- A cert check, `TZ=UTC ssh-keygen -L`, with at least 30 minutes left.
- No session on 2026-11-29 that would crowd PTMC, B3 run 6, A3R16 or geanttw. The fetch is expected on the next cert,
  and in any case before about 2026-12-17.
- cov2d's fresh ack under its condition-(b) guard, rev 2 (#1489).
- The director's GO.

**Not covered:**
- a second fetch after a refusal;
- a read of any other path. If a file is missing, it refuses at exit 6. The second npz copy under gencmp-e2a1-20261102
  would need a rebind.
- any write on the cluster, CFS or HPSS.

## Budget

0 node-h: a login-node read of four files.

## Receipts

A receipt PR carries the wrapper outputs (fence, ack, pins, manifest, verify, start and end UTC, rc), `SHA256SUMS` and
the MANIFEST. The four products stay local at `~/re1-3d4d-data/` until the rc11 export (Joseph's scope: only the
refined-3D projection arrays that Figs. 6 and 19 plot) binds them.
