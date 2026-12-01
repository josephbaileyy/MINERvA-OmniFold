# EAVAIL139 Part 1: the read-only input inventory (2026-12-01)

**What.** The precondition of EAVAIL139's binding (declaration §3; the director's two-part plan, 2026-12-01): which of
Route A's inputs exist on NERSC, with their sizes, inodes and mtimes, and the sha256 of the small unprotected ones.
**It writes nothing on NERSC**, submits no job, and changes no input. Part 2 (the patch and rerun binding) is built
from its output.

**The script.** `eavail139_inventory.py`. It uses only the standard library, and its embedded path list (52 entries)
is part of the file, so one sha256 pins both. The policy is applied in code (see its docstring):
- The never-path (cov2d's NuE constraint file directory) is refused.
- cov2d's protected inputs are lstat-only, never opened:
  - `of_inputs_5d.npz`, `bank_sweep_5d_bkgaware/` and `s5c-20260924/runs/p2/bkg_dump.npz`;
  - added after cov2d's check of 2026-12-01: `s5p-20260926/bank_detector/` and `fd-f1-20261027/f1b3/prep/` (exact
    protected entries), and `2d-unfolding/baseline_flux/` (a protected directory);
  - for each protected directory, a readdir and a per-entry lstat (cov2d agreed).
- `NO_HASH` is lstat-only:
  - the two 170 GB omnifiles, which the Part 2 job hashes as it reads them (the director, 12-01);
  - the CFS laterals, which #1561 verified against `73775251…` on 11-30.
- Everything else gets sha256 under O_RDONLY | O_NOATIME | O_NOFOLLOW if it is a regular file of at most 5 GiB,
  and lstat otherwise. Directories go one level deep, and links are not followed.

**The connect** (one, on cov2d's ack and the director's GO on the script's sha256), from this directory:

```
ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 dtn01.nersc.gov \
  'env -i PATH=/usr/bin:/bin nice -n 19 ionice -c 3 /usr/bin/python3 -I -' \
  < eavail139_inventory.py > inventory.jsonl 2> inventory-err.txt
```

**Tests.** `test_eavail139_inventory.py` has 12 tests, which pass on macOS and on Linux (`python:3.12.16-slim-bookworm`,
where O_NOATIME is the real flag). They cover:
- hashing and the recorded-sha comparison (full or prefix);
- protected files and directories never opened (an `os.open` spy);
- no-hash and oversize entries stat-only;
- never-paths refused before any open;
- directory entries following the rule, with links not followed;
- a missing path failing its entry while the run continues;
- malformed entries refused;
- a file changing during its read failing;
- the refusal without O_NOATIME;
- the shipped list never hashing a protected or no-hash path.

## Where each entry comes from

The paths are as committed records state them. `{CM}` is `state/measurement-paper/5d-community-20261024`.

| step | entries | source records |
|---|---|---|
| A1 | `nd-unfolding/runEventLoopOmniFold_5D_MEFHC.root` (b6d2651c); `of_inputs_5d.npz`; `…_universes_full.root` (its recorded producer input) | `measurement-paper/phase1/mp2/mp2_s1_dump.py:45-50`; `nd-unfolding/sbatch_nn_dump_5d.sh:13-15`; `{CM}/FD-CT-5B-INPUTS.md:22-24` |
| A2, A3 | `bank_sweep_5d_bkgaware/`; `…_universes_full_bkgaware.root`; `s5p-20260926/bank_detector/`; `s5c-20260924/runs/p2/bkg_dump.npz` | `nd-unfolding/sbatch_sweep_bank_5d_dump_bkgaware_gpu.sh:20-27`; `state/s5p/s2-dump2-tasks.tsv:2`; `state/2d-closeout/stageF/methods/sf1/manifest/inputs-sha256.txt:1-2,110,751-783` |
| A4 | CFS `2d-closeout-stageC-inputs-20261012/active_universe_5d_standard_merged/`; `s5p-20260926/runs/s3/{latunf,latdump}`. **The s5p lateral dumps themselves were removed on 2026-09-27**, so A4 is a re-dump | `state/2d-closeout/stageB/diagnostics/copy/SHA256SUMS.active.src`; `state/s5p/s3-latdump-tasks.tsv:2-10`; `state/s5p/s3-latunfold-tasks.tsv:2-11`; `state/s5p/campaign-state.json:295` |
| A8, A11, A14 | `measurement-paper/phase1/mp1/s1/{lateral,merged,evloop/zero}`; `fd-ct-5b-20261030/{flux,merged,dumps}`; `w2-recoil-20261006/w2b/{lateral,merged}` | `{CM}/fd/receipts-ct/preserve/INVENTORY.sha256:1-22`; `{CM}/fd/receipts-ct/5b/5b-inputs-steps.tsv`; `{CM}/fd/receipts-ct/3b/3b-steps.tsv:2-14` |
| A12 | `fd-f1-20261027/f1b3/{gst,gen5d,prep}` | `{CM}/fd/receipts-f1/run/cluster/f1b3/f1b3-SHA256SUMS`; `{CM}/fd/receipts-f1/run/f1c/f1c-steps.tsv:2-3` |
| A9 | GENIE CV and MEC gst, normalisation and flux files; `s5p-20260926/gen5d/nuwro_flat5d`; `work_nuwro_p{1..8}`; `work_gibuu_arr` (listed, not descended); `gen5d_fluxfix` and its `supp/`; `mnvtune_v1_xsec5d.npz` | `state/s5p/gen5d/gen5d-build.json`; `gen5d-fluxfix-2.json`; `state/2d-closeout/stageD-inputs/evidence/remote_reads_20261014.txt:36-43` |
| A13, A10 | RE-1's 3D and 4D omnifiles and flux (`7db0c27c`, `5a1a7b9d`, `d40aea69`); `methods-paper/re1-20261022/out/{3d,4d,5d}`; `pv-ladder-20261024/prep/ratios` | `state/2d-closeout/stageF/methods/re1/run2/launch/re1_env.sh:3-9`; `nd-unfolding/pv-ladder/config.json:10-65` |
| O2, O5 | `s1-20261024/s1_assembly.npz`; `minos_rescaled.npz` (8912376e); `fd-f1-20261027/f1c`; `s5p-20260926/runs/s2/num/data` | `{CM}/FD-1B-STAGE2-DECLARATION.md:54-63`; `state/s5p/s2-num-tasks.tsv:2` |

**Not in the list:**
- the GENCMP raw generator samples (`fd/gencmp{,-e}/INPUTS.sha256`, 313 lines), which Part 2 inventories only if
  Stage G's grids are remade from raw;
- the 12 per-playlist bkgaware loops and their CFS copy (`DECISION-20261101-joseph-eventloops-copy-to-cfs.md`), which
  Route A does not read.
