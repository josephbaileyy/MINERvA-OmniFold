# Note: running the full ensemble as batch jobs or as interactive (salloc) allocations

**Status: DRAFT.** The pilot slots are empty until the readout lands; then one codex-school read.

Draft by ibu-chi for the director, 2026-12-09. One page. Citations are to origin/main b3e7373b. Slots marked
`[PILOT: …]` are filled from the pilot readout once the fetch lands.

## The job shapes (ENSEMBLE §4, fixed after the pilot)

- One array per class, one GPU node per task, 4 lanes × 32 CPUs, on `m3246_g`.
- Each task's wall time = the pilot's measured time per member × items × 1.25, under the queue limit.
- The director sets the concurrency cap.
- C-REPEAT reruns one member of every task in a separate job on another node (§0.1).
- EST totals at step wall, from the data proxy (§4): (A) 81.3–84.7, held-out tunes 140.8–146.7, (B) 359.5–374.4 GPU
  node-h. That is **581.6–605.8 GPU node-h** per definition (my sum), and production runs on both definitions.

## The limits that matter

| | batch (`sbatch`, as the pilot ran) | interactive (`salloc`) |
|---|---|---|
| Wall per job | MaxWall 2-00:00:00 on the regular QOSes (`DECISION-20261106-joseph-relax-12h-job-limit.md:26`). The pilot used gpu_regular with TL 01:30:00. | `shared_interactive` MaxWall 04:00:00 (`phase0/receipts/mp1/sacctmgr_qos.txt:9`, 2026-10-19). The GPU interactive QOS limits (wall, nodes per user) are **not on record**; one `sacctmgr show qos` read, which is a connect, would give them. |
| Job id | Returned at submit, so the guard can record it, meter it and cancel it (`AUTHORIZATION-20260908-attended-batch-route.md` §4). | "No scheduler identity until it is granted". The guard's shim does **not** wrap `salloc`, so the interactive route has no guarded spelling (same record, §4). |
| Survives the laptop session | Yes. The jobs ran after the connect closed (62899491/2). | No. salloc-based validations "died at session teardown" (`FINDINGS-ARCHIVE-2026-08.md` BEN-024). |
| Fit with our gates | It is the route that is built and tested: cov2d fence and window, GO by launcher sha, OUT committed unread, sacct receipts. | Needs a held connect for the whole allocation. That means a cov2d window held for hours, and none of the launchers support it today. |
| Capacity | Arrays across many nodes at once, up to the director's cap. | At 4 h each, about 600 GPU node-h is about 150 node-allocations of 4 h (my arithmetic), each one attended. |

## When interactive would be worth building

Interactive cannot carry the production: the wall limit, the attended connect and teardown losses rule it out. It
could help only with a **short step on the critical path that waits in the queue for much longer than it runs**:
a pilot, a C-SAMECODE validation member, or a single C-REPEAT witness. It is worth building only if all three hold:

1. the measured batch queue wait for that job shape is several times its run time:
   the pilot measured it: Start − Eligible was **192 s** for the main job (62899491) and **321 s** for the repeat
   (62899492), one GPU node each, gpu_regular, TL 01:30:00, submitted 2026-12-08 16:58:57 NERSC local (sacct in
   `pilot-run-20261208/rerun-20261209T100829Z/s.out` and `fetch-20261209T101112Z/s.out`, branch
   `receipts/ensemble-pilot-rerun-20261209`). Both jobs FAILED at their first step, so the per-member run time
   comes from the next pilot: `[PILOT: step wall per member, from the next pilot]`. One evening's wait of 3 to 5 minutes is
   well below any run time an interactive route would save;
2. the wait falls on the critical path. That means a gate that blocks a class's array, not a wait that overlaps
   other arrays;
3. the build fits within the time it saves. It needs a guarded `salloc` spelling (the 09-08 record says the shim leaves `salloc` unwrapped), a launcher
   that holds a cov2d window for the allocation, a teardown-safe receipt, tests, mutants, a read and CI. Unpriced;
   by analogy with the pilot's launcher, several lane-hours.

## Suggested default

Batch for everything, as declared. Revisit only if the pilot readout shows the queue wait for a short job above
`[DIRECTOR: threshold, e.g. 4 × its run time]` and a gate on the critical path waits on such a job. If so, first try
the cheaper batch-side levers (a smaller TL, a debug QOS for a ≤ 30 min validation member: the CPU `debug`
QOS is 00:30:00 at `sacctmgr_qos.txt:6`, and the GPU one is not on record), before building an interactive route.
