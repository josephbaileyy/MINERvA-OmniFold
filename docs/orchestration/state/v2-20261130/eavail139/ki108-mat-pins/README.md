# KI-108 closing connects (ruling (b); MILESTONE 2026-12-22T18:00Z; owner eav139)

**What it is:** the driver for KNOWN_ISSUES row 108's closing step: two read-only login connects (cov2d's two-connect class, 2026-12-20; see "Two connects" below). Together they re-hash the installed MAT libraries against S0's pins and records how the S0 binaries resolve their libraries. Ruling (b) reads: "re-hashes `opt/lib/*.so` against S0's libMAT.so `5901f18a` / libMAT-MINERvA.so `db29dd6e` (`docs/orchestration/state/measurement-paper/phase1/mp1/receipts/s0_cluster_hashes.txt:27-30`) and reads the production binary's `readelf` RUNPATH".

**It authorizes no run.** It needs the director's GO for `connect_ki108.sh`'s sha256 and a cov2d window token. DIR-RULING-KI108-NOT-PULLED-1220 keeps its date at 2026-12-22T18:00Z.

## Files

| file | role |
|---|---|
| `connect_ki108.sh` | the fleet launcher: `connect_ki108.sh <its own sha256> <cov2d token> <meta\|read> [--check-only]` |
| `ki108_meta.sh` | connect 1 (`meta`), metadata only: `readlink -f` on each `opt/lib/*.so` (no content read) and `readelf -d -W` on the two binaries; pinned as `PIN_META` |
| `ki108_remote.sh` | the remote script, sent as `bash -s` under `env -i PATH=/usr/bin:/bin HOME=/tmp timeout -k 10 300 nice -n 19`; connect 2 (`read`), pinned in the launcher (`PIN_READ`) |
| `test_connect_ki108.py` | 16 tests against a fake ssh, lock and validity file: every gate refuses before any connect; a run sends only the pinned snapshot and records the OUT |
| `mutants_ki108.py` | the mutant runner for DIR-OK-KI108-DRIVER-1220 (a): each mutant a neutered gate, phase or record, in ONE `git archive` copy; the remote and meta mutants re-pin their script's pin, so only the read-only tests can kill them. Run 1 (one connect, 35 mutants): 35/35 killed, rc 0, `receipts/mutants-20261220-b7e77c61/`. Two-connect version: run 2 at fb29e028 45/47 (2 test gaps, `receipts/mutants-20261220-fb29e028/`); after the test-only fix, run 3 (counted) at 115189c7: 47/47 killed, rc 0, `receipts/mutants-20261220-115189c7/` |

## What the remote scripts read (connect 2, `read`; connect 1 reads a subset: see "Two connects")

All reads are on pscratch. There is no CFS read and no write, and nothing is submitted.

- `/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/lib/*.so`: link targets, stat, and `sha256sum` (which follows links, as S0's `build_mp1_s0.sh:47` did).
- `/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s0/build/bld_{mod,base}/runEventLoopOmniFold`, the binaries the MP-1 S1 jobs ran:
  - recorded md5s: mod `15b4789fbd8e9c1fc5aeb14c1b4626b0` (`receipts/checks/mp1s0_zero_60017653.out:1`) and base `a6b85ec3068536b0cb278b68d6f40359` (`mp1s0_base_cv_60017651.out`);
  - this script reads their stat, md5, sha256, `readelf -d -W` (NEEDED, RUNPATH, RPATH) and `env -i ldd`.

These reads move the files' atime. cov2d's fence decides whether any path is protected.

## The launcher's gates

Any failure refuses, and nothing connects. In order:

1. Usage (the phase is `meta` or `read`), and the launcher's own sha256 equals the GO sha.
2. `EAV139_EXEMPT_JOBS` is not set at all.
3. The token's form, and `token=<TOKEN>` is a whole line of a regular (not linked) cov2d `window.lock`.
4. The phase's remote script is copied once into a private 0700 snapshot directory. That copy's sha256 must equal the phase's pin (`PIN_META` or `PIN_READ`), and only the copy is sent.
5. The cert end is read from the desk file `hub/nersc-cert-validity.txt` and must be at least WALL + 900 s away. The launcher never reads the cert itself.

`--check-only` stops after the gates. A run writes `OUT=/home/agent/lr-runs/eav139-ki108/ki108-<phase>-<UTC>/`: `s.out`, `s.err`, `s-rc.txt`, `utc.txt`, `window.txt`, `script-sha256.txt`, `launcher-sha256.txt` and `remote-commands.txt`. It never prints the output.

## Two connects (cov2d, 2026-12-20)

cov2d's count-only look: neither read root is or holds a protected entry, but the parent tree `MINERvA101` holds one (outside `opt/lib`). `sha256sum` follows links, and `ldd` opens the binaries' RUNPATH/NEEDED resolution, so the real read set is unknown until it runs. Hence:

1. `meta`: resolve names only (`readlink -f`), and read the two binaries' dynamic sections (`readelf -d`; both unprotected). Its OUT is committed unread; cov2d count-checks the resolved targets, NEEDED and RUNPATH/RPATH against the protected list.
2. `read` (only if 1 is CLEAR): the content read. cov2d's fence pins the resolved set from 1's committed OUT and gates, post-run and count-only, on any path `ldd` names outside it.

A new fence class: its sha + diff go to the director before any window.

## After the connect

1. The OUT is committed unread and END goes to cov2d.
2. Wait for cov2d's count-only CLEAR, then read.
3. Compare the 8 `.so` rows with `s0_cluster_hashes.txt:23-30` and the binaries with their recorded md5s.
4. Record RUNPATH/RPATH and the resolution, then close or re-scope KI-108 on a lane PR.

Tests: `python3 -I -B -m unittest discover -s . -p test_connect_ki108.py`
Mutants (in a copy, on an ops slot): `python3 -I -B mutants_ki108.py --rev <commit> [--check] [--out results.tsv]`
