# cov2d fence of CFS set 3 at M 4797ff5a, 2026-12-07

<!-- absence-ok: this README records a fence verdict; the source of each verdict is the fence output in this folder -->

This folder holds condition (1) of GO `DIRECTOR-GO-20261207-CFS-SET3-97c7ae82`: cov2d's own fence on the three set-3
files at M `4797ff5ace67c5c68466b24bea0198631319030f`.

Fenced files (paths under `docs/orchestration/state/2d-closeout/cov2d-purge-audit-20261206/cfs-set3/` at M):

| file | sha256 |
|---|---|
| `cfs_set3_copy.py` | `0d6640350b37b457c0ecbdfc1498a02fb3e864c89732b27543025df8a956626d` |
| `connect_cfs_set3.sh` | `97c7ae82a7dd728d0a47c37e0335c4e3f4af2231844866eec3a280773e13d2a4` |
| `check_vs_listing_set3.py` | `ad14da3885f053e305cc9c91e0e3e23eaadc7d01f9f2ad03e91aa9620c72d162` |

- `fence_cfs3.py` (sha256 `847953d8…`) is the fence. It classifies every read rather than requiring "no relation",
  because set 3 is meant to read path 11 (prot.txt line 11).
  - INTENDED: the 701 source files UNDER path 11, read by `read_noatime`; SRC_DIR EQUAL to path 11, lstat and
    realpath only.
  - GATED: every other relation, for every other remote path, ancestor, `cov2d_protected_paths` entry, and
    atime-named tracked file at M.
- `fence-out-4797ff5a.txt` (sha256 `e848b2c2…`) is its output at M. Exit 0, verdict `FENCE CLEAR`.
- `report-agy-rev2.txt` (sha256 `f7adb968…`) is agy's rev-2 read ("ACCEPT WITH MINOR"), on which the director accepted rev 2.

## Window
| token | guard | check-only | connect | released |
|---|---|---|---|---|
| ACK-COV2D-CFSSET3WA-20261207T124541Z | CLEAR login31 12:45:44Z (`guard-cfs3wa-…txt`, `wrapper-cfs3wa-…log.txt`) | rc 0 (`checkonly-wa.txt`) | OUT `copy-20261207T124607Z`, ssh_rc 0 | 12:56:23Z (`release-cfs3wa.txt`) |

The OUT and its listing check are in `../../cov2d-purge-audit-20261206/cfs-set3/copy-20261207T124607Z/`.
