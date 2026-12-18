pscratch delete, round 4: DIR-GO-PSCRATCH-DELETE-R4-20261218 (director), run by ops-director on omni-fleet.
- Package 39cd31de (wt-ops porcelain 0). Shas measured at START: connect 9c7b53ee, deleter 03de95a0, local_gate f7f17678, allow ac31f13d, fence 9042b978.
- (1) 12:41:58Z fetch: origin/main d58cd9906e64 == ls-remote main.
- (2) GO-time FENCE_OUT 12:42:02Z (py3.9 -I -B, 44 s): rc 0, RESULT: CLEAR, LOCAL-GATE-REAL rc 0 / 0 HIT / 11 ALLOWED. File fence-out-go.txt, sha256 06bdbda9a64d989a460278914531069f4fb381447fdae5ec9166c3636f29a868.
- Window: cov2d SOLE lock, token ACK-COV2D-PSCRATCHDELETE-20261218T124311Z (families pscratch_delete, reserve 0).
- (3) ONE connect: connect_pscratch_delete.sh <token> <OUTDIR> delete, START 12:43:41Z, END 12:55:28Z, rc 0, "PSDEL OK (delete)". No retry.
- Result: delete-receipt.tsv has DELETED 42 (no other states).
- showquota pscratch: before 17.85TiB / 89.2%, inodes 8.96M (89.6%); after 17.80TiB / 89.0%, inodes 8.08M (80.8%).
- deleter.json is committed as deleter.json.txt, the same as the run-20261212T160424Z receipt.
