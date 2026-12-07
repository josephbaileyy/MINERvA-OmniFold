# cov2d fence and window for the CFS copy of set 2, 2026-12-07

<!-- absence-ok: this README records fence verdicts and a window; each has its source file in this folder -->

Launch commit M is `59a23124acd1d849e732f9d4db60d5b834524968`, the merge of #1819. The launch worktree is
`~/cov2d-set2-launch-wt` at M, clean. The launcher is `connect_cfs_set2.sh` (`eaca47c7…`) and the script
`cfs_set2_copy.py` (`0714a789…`).

**Fences.**
- `fence-cfs2-out-59a23124.txt` is `fence_cfs2.py` (`2d00e1a3…`, at M in `cfs-set2/`) run on M's script and launcher.
  It gives FENCE CLEAR: path 7 is never named, and no protected path is opened, listed or looked up.
- **The removal rule** (the director, 2026-12-07):
  - `fence-removal-rule-out-59a23124.txt` is `fence_run2remove.py` (`77977d9e…`, copied from
    `ibucovf-run2-remove-e0f25b7e/`) run at M. It gives FENCE CLEAR. cov2d's six sources are all in HELD.tsv and none
    is in REMOVAL-MANIFEST.tsv. Set 2's source, read from `cfs_set2_copy.py` at M, is
    `ibucov-f-run2/stage/runEventLoopOmniFold_MEFHC_universes_full.root`.
  - `out-check-991e9ded.txt` is `out_check_991e9ded.py`, run on tier3-design's removal OUT. It gives OUT CHECK
    CLEAR. `remove.tsv` matches its SHA256SUMS line and holds 43,951 rows. None of the six sources,
    `stage/g2r_map.npz`, `stage/` or `.` was removed, or sits under a removed path.

**Window.** The guard (`guard-cfs2-…txt`, `wrapper-cfs2-…log.txt`) gave GUARD CLEAR. The window token is
`ACK-COV2D-CFS-SET2-20261207T182043Z`, lane cov2d, launch_by 2026-12-07T19:20:43Z. `check-only-cfs2.txt` holds the
launcher's `--check-only` output (rc 0, no connect).

**Use and release (GO `CFS-SET2-eaca47c7`).**
- W-A ran in the window above, from 18:22:49Z to 18:28:28Z on login09, and ended DONE. The window was released at
  18:30:18Z (`release-cfs2-wa.txt`).
- W-B had a fresh guard (`guard-cfs2-wb-…txt`, `wrapper-cfs2-wb-…log.txt`, GUARD CLEAR on login32) and token
  `ACK-COV2D-CFS-SET2-WB-20261207T183134Z`. It ran from 18:31:46Z to 18:33:58Z on login01 and ended DONE with one
  resume-skip. Its window was released at 18:35:25Z (`release-cfs2-wb.txt`).

The OUTs are in `../../cov2d-purge-audit-20261206/cfs-set2/copy-20261207T182249Z/` and `copy-20261207T183146Z/`.
