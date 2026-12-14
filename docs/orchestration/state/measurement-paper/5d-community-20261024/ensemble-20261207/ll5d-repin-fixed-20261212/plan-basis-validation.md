# Plan basis: set `validation` (RS5), the LL5D re-pin (ens-build, 2026-12-12)

The fields of `ll5d-launch-20261209/plan.json` `sets.validation`, and where each number comes from. Measured rows are
RS4's, in `../ll5d-pilot-part-run-20261211/fetch-smoke-20261212T054149Z/s.out` (the sacct block, lines 4-20, and the
attempt records); RS4 ran the same writer, inputs and node type (`-C gpu`, 4 lanes of 32 CPUs) at the pre-fix producer.

| field | value | basis |
|---|---|---|
| `members_per_task` | 1 | `validation_pass` needs a main AND a repeat record for each of the five members; the repeat pass runs one witness per task, so one member per task repeats every member |
| `time_limit` | `00:45:00` | one task = the driver's gates before the first member step (RS4: job start 19:57:59 to the first step 20:02:14, 255 s) + one member (RS4 max step ElapsedRaw 1006 s, the toy's repeat) + its check (fixval-check for the three fix-route members: one writer-input load plus seconds, tier3; cbind-check for the two cbind members: two product reads and the run's evidence, seconds; both bounded by RS4's toy attempt time outside the unfold, 994.353 − 922.965 = 71.4 s main, 1005.758 − 927.636 = 78.1 s repeat) ≈ 1,350 s = 22.5 min; doubled |
| `repeat_time_limit` | `00:45:00` | the repeat array runs ONE witness per task; with one member per task that is the main task's work, so the same limit (the director, 2026-12-12: the reservation floor charges each repeat at this limit, no longer at `time_limit`) |
| `first_time_limit` | `00:30:00` | the first pass hashes the pinned files and the bank tags and loads the world once; the debug pass's 30 min limit (rev 4.6 §6), which covers the same gates and a dry member |
| `array_max_concurrent` | 5 | all five tasks at once |
| `reservation_node_h` | 8.0 | the driver's own floor: 5 tasks × (0.75 h main + 0.75 h repeat) + the first step 0.5 h = 8.0 |
| `scratch_need_kib` | 21000000 | the debug pass's 20 GiB overhead (`DEBUG_NEED_KIB` 20,971,520: the deploy, the regenerated table, the references) + 5 members × 2 passes × (RS4's product 1,675,403 B + 256 KiB for its records) = 18,920 KiB; rounded up |
| `scratch_need_inodes` | 5000 | the sparse deploy (two sparse checkouts: 1,079 files and directories at the deploy commit and 1,050 at M', measured 2026-12-12 after `sparse-wrapper.txt`; ll5d-repin-r1) + git metadata + 5 references + 5 members × 2 passes × 12 (RS4's 8 per member + 4 for the fixval-check record and manifest) + tables and logs ≈ 2,400; doubled |
| `check_concurrency` | 1 | how many member checks run at once after a wave (ll5d-repin-r1, MAJOR: several fixval-checks at once hold several writer-input loads in memory at once; RS5 measures one). One member per task means one check per wave, so 1 costs nothing here; RS5's records give the checker's time and the node's MaxRSS that a rerun plan needs before it binds more than 1 |
| `run_tag` | `rs5` | |

Resources (for the GO): QOS `regular` (the debug smoke: QOS `debug`, 1 node, 30 min, 0.5 node-h), account
`m3246_g`, `-C gpu --gpus-per-node=4 -N 1 --exclusive`, five array tasks of one node each, at most 8.0 node-h
reserved (the login refuses if that is above half the balance).

GPU balance (the director, 2026-12-12: from cov2d's next status pass, not a connect of ours): `m3246_g` 16,168.5
node-h at ~13:23Z, cov2d's window guard's iris balance line (`guard-main.sh` :203-211) in window
ACK-COV2D-PSCRATCHDRYRUN2-20261212T132259Z ("balance cpu=30.1 gpu=16168.5 pscratch=2263.0 cfs=8209.0"), in the
guard log cov2d commits with its pscratch dry-run receipt. RS5's 8.0 node-h is 0.05% of it, far under the login's
half-balance refusal (8,084.25). The login re-reads the balance itself at submit time; this line is the plan's
record, not the gate.
