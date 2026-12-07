# cov2d fence and window for tier3-design's IBUCOV-F run-2 removal, phase 1, 2026-12-07

<!-- absence-ok: this README records a fence verdict and a window; each has its source file in this folder -->

The fence ran at #1820's merge commit `e0f25b7e083c0f3802ecc83998a3845a9c87a35f`.

**Files.**
- `fence_run2remove.py` is the fence. Its usage is `<commit>`; exit 0 means CLEAR, 3 means NOT CLEAR.
- `fence-out-e0f25b7e.txt` is its output, ending `FENCE CLEAR`. `fence-rc.txt` holds rc 0.

**What the fence checks** at that commit, from the code there:
- the driver, payload, REMOVAL-MANIFEST.tsv and HELD.tsv equal tier3-design's stated sha256s
  (`8074f6ed…`, `124e289c…`, `e61d9361…`, `6e446b4b…`);
- the payload's embedded manifest and held list equal the committed TSVs byte for byte;
- the payload's only absolute path constant is the root; it never lists a directory and names no CFS or home path;
- the driver makes one ssh, to saul, with the pinned payload on stdin;
- every manifest row is kind f, l or d, a size, and a plain relative path. The 43,951 rows hold 542,639,999,029 B;
- there is no `.` row, so the root is not removed, and no manifest path is held;
- none of cov2d's six planned sources (set 2's stage copy and the small tape job's five stage files) is a manifest path
  or under one, and each is in HELD.tsv;
- no removed path, opened directory or looked-up ancestor relates to the 36 protected paths or to the union of
  `cov2d_protected_paths`. No atime-named file at the commit names `ibucov-f-run2`.

A trial at #1820's head `55db3d79` was also CLEAR. Six planted defects, run against that head, each gave NOT CLEAR
(rc 3):
- a cov2d source in the manifest;
- a source's parent directory in the manifest;
- a `.` row;
- a protected path removed;
- a stated sha that differs;
- an atime-named file that names the root.

**Window.** The guard ran through the wrapper (`guard-run2remove-…txt`, `wrapper-run2remove-…log.txt`) and gave GUARD
CLEAR. The window token `ACK-COV2D-IBUCOVF-RUN2REMOVE-20261207T173532Z` (lane tier3-design) has launch_by
2026-12-07T18:35:32Z. cov2d's set-2 copy and tape jobs do not share this window. The release is recorded at tier3's
END.

**Use and release.** Under the director's GO `IBUCOVF-RUN2-REMOVE-8074f6ed`, tier3-design made one connect from
17:38:24Z to 17:41:01Z, rc 0. Its OUT was committed unread at `991e9dedb75e874256f8326fc7e53088c8d76383` (PR #1822,
`receipts/connects-20261207/run2-remove-20261207T173824Z/`). Before releasing, cov2d checked that OUT from git:
- `SHA256SUMS` verifies, 8 of 8;
- `ssh-rc.txt` holds `ssh_rc=0`, and `remove.err` is empty;
- `code.txt` names the GO's driver and payload and this token;
- `check.txt` reads "CHECK OK: 43951 done, 0 absent, 0 stopped, of 43951; complete True";
- `remove.tsv` matches REMOVAL-MANIFEST.tsv at `e0f25b7e` row for row (43,951 DONE, same kinds and paths, manifest
  order, and END 43951 0 0 43951);
- no HELD.tsv path appears in `remove.tsv`, and neither does `.`. None of cov2d's six sources, `stage/g2r_map.npz` or
  `stage/` appears.

The window was released at 17:43:36Z (`release-run2remove.txt`).
