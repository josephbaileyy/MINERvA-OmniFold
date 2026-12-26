# KNOWN_ISSUES 108: the installed MAT libraries and the two S0 programs, checked on 26 December 2026

The question was whether the MAT and MAT-MINERvA libraries installed on the cluster are the ones the project has
recorded, and whether the S0 event-loop programs load them. Both are now shown. The rule for reading the output was
fixed on 24 December, before any output existed.

## Result

`check_ki108.py` on `s.out.txt`, exit code 0:

    SAME YES: 7 files at S0's sha256
    BINARIES YES: both at the recorded md5
    RESOLVES YES: both libraries, both programs

- **SAME:** all seven `opt/lib/*.so` names have the sha256 that S0 recorded. `libMAT.so` is
  `5901f18ab069824b04c90e89ade74405a3336c827215a41dfaabdf9d2d66dc48`, `libMAT-MINERvA.so` is
  `db29dd6edce3dcd45603f8cd6266ed018b809d62ae5123221e557a5f039de8ea`.
- **BINARIES:** the S0 programs `bld_mod` and `bld_base` have the md5 in the logs of the S0 jobs.
- **RESOLVES:** with an empty environment, `ldd` finds both libraries in `opt/lib` for both programs.

## Library path in a job

Both programs carry an RPATH and no RUNPATH (lines 39 and 94 of `s.out.txt`, the same text):

    0x000000000000000f (RPATH)              Library rpath: [/global/homes/j/josephrb/.conda/envs/root_6_28/lib:/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/lib:]

In that case the loader searches the RPATH before `LD_LIBRARY_PATH` (`man ld.so`). A library path set by the job can't
redirect the two libraries. A preload (`LD_PRELOAD`) or an audit library (`LD_AUDIT`) still could.
`setup_salloc_env.sh` and `measurement-paper/phase1/mp1/sbatch_mp1_s1_evloop.sh`, read in full at
fb4414a94083e3a7f5a09e4066fa577d50f325dc, set neither.

## Not shown

- How the installed libraries were built, and the state of their source checkout at that time. That they match the source
  pins rests on the functional check of 19 December (KNOWN_ISSUES 108), which used playlist 1L.
- Any playlist other than 1L in that functional check.
- The full environment of a job. The setup script also sources conda's hook and two setup files on the cluster, which
  were not read, and the job takes over the environment of the shell that submits it.

## Files

| file | what it is |
|---|---|
| `s.out.txt` | the output of the login step, sha256 `e6db0257382b27337bb4878eb4794e96ab6288a0c431b714b83834964db84ec2`; read-only step of 2026-12-26T08:22:59Z, no job |
| `check_ki108.py` | the rule, sha256 `ec01e46e8d3ea204d32d42d0dfaf8216954aa04d74ba4d11b88f3ff33517e748` |
| `check.txt` | what it printed |

The complete output folder is at commit 6298e7a3e69bc85cda201ae0f1a4d3564523dc2d, under
`docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/ki108-read-20261226T082256Z`. A first step that
only listed names and link targets is at f738728600fdf0384430b7132fff922732cb9bbf, in `ki108-meta-20261226T080350Z`
beside it.

To repeat, from this folder:

    R=../../../measurement-paper/phase1/mp1/receipts
    python3 -I -B check_ki108.py s.out.txt $R/s0_cluster_hashes.txt $R/checks/mp1s0_base_cv_60017651.out $R/checks/mp1s0_proton_p1_all_60017713.out
