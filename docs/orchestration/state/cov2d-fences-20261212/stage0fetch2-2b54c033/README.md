# stage0fetch run 2 fence, plants and MISS proof at M 2b54c033 (cov2d, 2026-12-12/13)

M = 2b54c033e69656e5c6a390aee5c372b110dce0f8. Groups (c)+(d) of the KI-113 second fetch. Python for the fence and
plants: /opt/homebrew/bin/python3 (3.14). The GO-time LIVE fence is a separate receipt, not this directory.

| file | what |
|---|---|
| fence_stage0fetch2.py | the fence, sha256 a2e2969f… (adds `--jobs-snapshot`, the order3 map, the order3 repo exemption, U-B data root) |
| fence-out-trial-2b54c033.txt | the fence at M before the plant run (sha256 da2d274b…): `RESULT: CLEAR` |
| plants_stage0fetch2.py | the plants file AFTER the MISS fixes, sha256 3527d53c… (537 plants) |
| run_plants_4.sh | 4-shard runner, sha256 4033dfd2… |
| jobs-snapshot-status-20261212T224804Z.txt | live-job list for every plant-run fence call: a cov2d status pass, login09, captured 2026-12-12T22:48:16Z, sha256 6f8cf35b… (one live job, 63090886 eav139_u1b) |
| plants-run-20261212T225154Z/ | full run with plants 72c96be8…, 22:51:54Z–00:56:34Z: own-gate 518/537, 19 MISS, `RESULT: STOP` |
| run_missproof.sh | the proof driver, sha256 bf1dd201… |
| proof-20261213T045310Z/ | the proof, 04:53:10Z–05:03:48Z, rc 0: `RESULT: PROOF PASS` (console sha256 d8d010f7…) |

The jobs snapshot is accepted by the director for the plant run only. The submit GO needs a LIVE fence at GO time.

## The 19 MISSes: plant defects, not fence holes

- 231: wrong want-string (a gate row split in the fence).
- 78: the plant's `live or [job]` dropped its own job when the live list was non-empty.
- 370: stale line number (TOP moved from send_stage0.sh:12 to :19; the gate fired at :19).
- 452–497 (16 R4/R5 login-probe plants): the `mute(R2MUTE)` filter matched "R4"/"R5" inside their own want
  "R4/R5 login probe …" and silenced it. r45diag-20261213T044927Z/: the unplanted probe ran 32/32 ok in 2.1 s;
  plant 496 MISSes with 72c96be8 and is OK with the fix.

## Proof (run_missproof.sh)

- R1: the UNCHANGED plants (72c96be8, kept as proof-…/plants_stage0fetch2-72c96be8.py), plant 78, on the SYNTHETIC
  snapshot status-SYNTHETIC-63052658-live.txt (329f42b5…; 63052658 eav139_b3p live). Its b row is OK. The R1 file's
  overall line says MISSES because the synthetic baseline STOPs by design (a live job); the pass test is the b row.
- R1b: the FIXED plants (3527d53c), plant 78, same synthetic snapshot: b row OK.
- R2: the FIXED plants, the 19 former MISS ids, on the REAL snapshot 6f8cf35b: baseline CLEAR, ALL PLANTS TRIPPED,
  19/19 rows OK.

The fence copy used by R1/R1b was byte-identical to fence_stage0fetch2.py (a2e2969f) and is not duplicated here; the
protected list it read is prot.txt 9de02274 (already pinned in the tree).
