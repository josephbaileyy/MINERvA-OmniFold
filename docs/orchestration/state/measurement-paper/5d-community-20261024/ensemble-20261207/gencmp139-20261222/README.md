# Table IV's generator rows at DEF 139: the rebuild

**Status, 2026-12-22: built and tested locally. Nothing submitted yet.**

**Any DEF 139 value committed here is preliminary and not released.**

Table IV compares the data with generators in the analysis's own definitions: the angle to the beam with the 0.0015 rad per
plane smearing, and W from the struck nucleon. At 135 those rows came from `nd-unfolding/fd_gencmp_rebuild.py`. This package
runs that file unchanged at DEF 139 (E_avail with the 139.57 MeV pion mass) for GENIE, GENIE with MEC, NuWro and GiBUU.
Tune v1 comes from order 3. Hydrogen is not covered: whether its raw files still exist is a separate question.

## Steps

1. **Submit** (NERSC: one connect, one debug GPU node, at most 0.5 node-h; needs the director's GO for the launcher's sha and
   a cov2d window): `bash connect_gencmp139.sh <sha> <token> submit --check-only`, then the same without `--check-only`. It
   writes the code into one new folder `/pscratch/sd/j/josephrb/gencmp139-<UTC>` (no clone, about 26 files) and submits job
   `gencmp139`. The 135 run took 4 minutes on a CPU node; the limit here is 30 minutes.
2. **Fetch** after the job ends (one read-only connect, its own window): the same with `fetch gencmp139-<UTC>`. It prints the
   logs, the output digests and `rebuild.json`. It prints no npz.
3. **Commit each OUT** under `receipts/` before reading it.

The comparison itself (`fd_gencmp.py` with the 139 data and covariance) is a later step and not in this package.

## Rules fixed before the run

- **Each generator must first reproduce order 3's 139 product bit for bit** in the generator's own definitions (the driver's
  B0). If it does not, no variant of that generator is written, and the job exits 3. There is no fallback to order 3's
  versions, which use other definitions.
- **Both converters must hold the pion mass 0.13957**, or nothing is read.
- **Every file read has a pinned sha256** (`INPUTS-139.sha256`), checked by the driver when it reads the file. The login step
  only checks that the files exist: order 3's staged raw copies, its 139 products and NuWro flat files, MP-5's six direction
  pools (they hold no pion mass, so the 135 ones serve), and the GiBUU flux on CVMFS.

## Not tested here

There is no ROOT on this machine. The GiBUU path ran end to end on synthetic events through its B0. The GENIE and NuWro paths
read ROOT files, so their first test is the job's own B0 against order 3. The environment is the one the 135 run and order 3
used (`root_6_28`).

## Files

`mk_gencmp139.py` writes `INPUTS-139.sha256`, `submit_remote.sh` (from `submit_head.sh`, the sent files, and
`submit_tail.sh`) and `connect_gencmp139.sh`; `--check` compares them. `job.sh` and `rebuild139.py` run on the node. Tests:
`python3 -B tests/test_gencmp139.py` (needs numpy).

**Cannot authorize:** a connect, a job, or any claim.
