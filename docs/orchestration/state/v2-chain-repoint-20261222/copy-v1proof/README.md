# Copying the version 1 proof's eight missing inputs home, read-only (infra-247, 2026-12-22)

The local proof that the chain driver reproduces version 1 (`V1-PROOF-LOCAL-1222`) needs 17 input files. Nine are already on the fleet machine. This package brings the other eight home in one connect. **Not run.** Each run needs the director's GO for the launcher's sha256, a cov2d window and a line in the day's NERSC plan.

| Files | Read from | Pinned by |
|---|---|---|
| `genie_cv_xsec5d_full.npz`, `genie_mec_xsec5d_full.npz`, `gibuu_cv_xsec5d_fluxfix.npz`, `nuwro_cv_xsec5d_full.npz` | CFS, `s5p-archive-20261006/gen5d_fluxfix/` | sha256 and size, `2d-closeout/stageF/methods/m2-archive/inputs_sha256.tsv` |
| `genie_cv_ch_ana.npz`, `genie_mec_ch_ana.npz`, `gibuu_ch_ana.npz`, `nuwro_ch_ana.npz` | HPSS, `mnv-gencmp-e-20261101/gencmp-e-20261101.tar`, sent whole (137,320,448 bytes) | the archive's size and md5, `fd/gencmp-e/rerun1/hpss/`; each file's sha256, `fd/gencmp-e/rerun1/pred/SHA256SUMS` |

Both places hold second copies, as the director asked; no original on scratch is read.

```
bash connect_v1proof.sh <launcher sha256> <token> v1proof --check-only
bash connect_v1proof.sh <launcher sha256> <token> v1proof
python3 -I -B unpack_v1proof.py <OUT>/s.out <new directory>
```

- **On NERSC,** `fetch_v1proof.sh` first checks all four CFS files and the archive's listed size. If anything differs, nothing is sent. It writes, submits and deletes nothing on scratch, CFS or HPSS, and the CFS files' access times stay as they were.
- **At home,** `s.out` is the archive and then a tar of the four CFS files. `unpack_v1proof.py` checks the total size (143,945,728 bytes), the archive's md5, each of the eight files, and that nothing else is in the stream. Only then does it write them, and a failed write leaves no folder. It reads the names of the archive's other files but doesn't open them.
- **The launcher** is made by `mk_connect.py` with `copyhome-20261222`'s own generator. Its gates, its single connect and its limits (55 minutes on NERSC, 75 minutes left on the key) are those of `connect_covcmptape.sh`; `mk_connect.py --diff` prints every changed line.
- **Not tried yet on NERSC:** sending an archive with `hsi -q "get - : ..."` from a login node into an ssh connection. If `hsi` printed anything into the stream, the size and md5 checks at home would refuse it.

**Tests:** `python3 -B tests/test_v1proof_copy.py` (14 tests, with made-up files and a made-up `hsi`) and `python3 -B tests/mutants_v1proof_copy.py` (22 broken copies, all caught).
