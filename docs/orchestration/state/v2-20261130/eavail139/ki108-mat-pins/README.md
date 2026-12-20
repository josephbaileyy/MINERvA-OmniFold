# KI-108 closing connect (ruling (b); MILESTONE 2026-12-22T18:00Z; owner eav139)

**What it is:** the driver for KNOWN_ISSUES row 108's closing step. It is ONE read-only login connect that re-hashes the installed MAT libraries against S0's pins and records how the S0 binaries resolve their libraries. Ruling (b) reads: "re-hashes `opt/lib/*.so` against S0's libMAT.so `5901f18a` / libMAT-MINERvA.so `db29dd6e` (`docs/orchestration/state/measurement-paper/phase1/mp1/receipts/s0_cluster_hashes.txt:27-30`) and reads the production binary's `readelf` RUNPATH".

**It authorizes no run.** It needs the director's GO for `connect_ki108.sh`'s sha256 and a cov2d window token. DIR-RULING-KI108-NOT-PULLED-1220 keeps its date at 2026-12-22T18:00Z.

## Files

| file | role |
|---|---|
| `connect_ki108.sh` | the fleet launcher: `connect_ki108.sh <its own sha256> <cov2d token> [--check-only]` |
| `ki108_remote.sh` | the remote script, sent as `bash -s` under `env -i PATH=/usr/bin:/bin HOME=/tmp timeout -k 10 300 nice -n 19`; pinned in the launcher (`PIN`) |
| `test_connect_ki108.py` | 13 tests against a fake ssh, lock and validity file: every gate refuses before any connect; a run sends only the pinned snapshot and records the OUT |
| `mutants_ki108.py` | the mutant runner for DIR-OK-KI108-DRIVER-1220 (a): 35 mutants, each a neutered gate or record, in ONE `git archive` copy; the 5 remote mutants re-pin `PIN`, so only the read-only test can kill them. Not run yet: it needs the director's OK of its sha and an ops slot (or ops' under-2-minute NOTE rule) |

## What the remote script reads

All reads are on pscratch. There is no CFS read and no write, and nothing is submitted.

- `/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/lib/*.so`: link targets, stat, and `sha256sum` (which follows links, as S0's `build_mp1_s0.sh:47` did).
- `/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s0/build/bld_{mod,base}/runEventLoopOmniFold`, the binaries the MP-1 S1 jobs ran:
  - recorded md5s: mod `15b4789fbd8e9c1fc5aeb14c1b4626b0` (`receipts/checks/mp1s0_zero_60017653.out:1`) and base `a6b85ec3068536b0cb278b68d6f40359` (`mp1s0_base_cv_60017651.out`);
  - this script reads their stat, md5, sha256, `readelf -d -W` (NEEDED, RUNPATH, RPATH) and `env -i ldd`.

These reads move the files' atime. cov2d's fence decides whether any path is protected.

## The launcher's gates

Any failure refuses, and nothing connects. In order:

1. Usage, and the launcher's own sha256 equals the GO sha.
2. `EAV139_EXEMPT_JOBS` is not set at all.
3. The token's form, and `token=<TOKEN>` is a whole line of a regular (not linked) cov2d `window.lock`.
4. The remote script is copied once into a private 0700 snapshot directory. That copy's sha256 must equal `PIN`, and only the copy is sent.
5. The cert end is read from the desk file `hub/nersc-cert-validity.txt` and must be at least WALL + 900 s away. The launcher never reads the cert itself.

`--check-only` stops after the gates. A run writes `OUT=/home/agent/lr-runs/eav139-ki108/ki108-<UTC>/`: `s.out`, `s.err`, `s-rc.txt`, `utc.txt`, `window.txt`, `script-sha256.txt`, `launcher-sha256.txt` and `remote-commands.txt`. It never prints the output.

## After the connect

1. The OUT is committed unread and END goes to cov2d.
2. Wait for cov2d's count-only CLEAR, then read.
3. Compare the 8 `.so` rows with `s0_cluster_hashes.txt:23-30` and the binaries with their recorded md5s.
4. Record RUNPATH/RPATH and the resolution, then close or re-scope KI-108 on a lane PR.

Tests: `python3 -I -B -m unittest discover -s . -p test_connect_ki108.py`
Mutants (in a copy, on an ops slot): `python3 -I -B mutants_ki108.py --rev <commit> [--check] [--out results.tsv]`
