# Receipt: the loop tests' first job, submitted on 26 December 2026

**State:** ended after 27 minutes, `COMPLETED` with exit code 0:0 (cov2d's look at the queue). The logs came home on 26 December, 12:52 UTC. The job's times, memory and controls are added once they are read.

| | |
|---|---|
| Job | 63932442, `loop_first`: one CPU node, account m5425, limit 1:00:00, 9 runs |
| Signature | GO-LOOP139-SUBMIT1-1231, the director, 26 December, 02:57 UTC; form 1, sha256 `37fb23dae55c1ec95adecf31902754c54ee4da4f6b5dd38b9d20802a592f9452` |
| Window | cov2d, `ACK-COV2D-LOOPFIRST-20261226T080912Z` |
| Connection | one, 08:09:46 to 08:14:19 UTC, no repeat; `--check-only` before it passed |
| Launcher | `connect_loop_first.sh`, sha256 `d972451fbcb9c5291999201771bd2a877358d57d947f929be356555d16b56161`, from merge commit f8aa7154e9273a12ab4a1f32aec92f9706f89b19 |
| Code at NERSC | commit 0b3b4b55e62a881079455f7b4001a5053a36a2dd |
| Folder at NERSC | `/pscratch/sd/j/josephrb/loop139-20261226T080948Z` |
| Output | committed by cov2d before anyone read it: e7a9e940c582389832e6be288367f202187c0f95, `docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/loop139-submit-20261226T080946Z` |

**What the login step showed:** no fenced job was queued. The six test files passed with NERSC's Python (72 tests). All six inputs and the old cluster file were in their places. The queues hold 9 runs for this job and 61 for the next one.

## A fault that was known before the submit

**The fault:** if a run fails, the job script lets it end with exit code 255. If no other run is left to start, `xargs` then leaves at once and doesn't wait for the runs still going. The job ends, and Slurm kills them. review found this on 26 December in the script of the test without W; the signed script of this job has the same lines.

**Checked before the submit:** in a small example with five runs in eight places, one failing, none of the four good runs ended.

**Why the job went ahead all the same,** by the director's decision of 26 December: the fault can cost running time, but it can't give a wrong result.
- A run that is killed leaves no end mark. The job then writes `FAILED` and no `DONE`, and neither the later jobs nor the reader accept a job without `DONE`.
- If no run fails, the fault has no effect.

**If a run fails for a technical reason:** the log is fetched and read first, then the director is asked. A repeat gets its own signed line and the corrected script.

**The later jobs** get the corrected job script, which waits for the runs still going (`launch/README.md`).
