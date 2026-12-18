# Plan basis: set `new`, LL5D production (ens-build, 2026-12-14)

The fields of `ll5d-launch-20261209/plan.json` `sets.new`, and where each number comes from. Measured rows are RS5's,
as in `plan-basis-rerun.md` (beside this file): `fetch-20261213T203715Z/s.out`, the sacct block (lines 6-49) and the
file list.

Set `new` in the launch table (`ll5d-launch.json` sha256 2d2492da…): **3,900 members**, all route `refree`
(`ens_ll5d_fix.py run --reference-free`), all stat members: 1,950 `ll5d_g18_stat_N` and 1,950 `ll5d_ar23_stat_N`. A
`new` member's check is the product's `pins_sha256` and the census's file set and lstat, not a fixval-check or
cbind-check (run_ll5d_launch's docstring), so its post-wave time is seconds.

RS5's stat member, `ll5d_ar23_stat_1`: main step 724 s (task 801 s), repeat step 681 s (task 734 s), step MaxRSS
29,101,252K. **UNMEASURED**: a g18 stat member (RS5's five members are all ar23), the 4/node wall (RS5 ran one step per
node; the debug pass stops at the first estimator step), and the census first step on the new set's real inputs (the
new set's debug pass records its `dir_census`). The time limits below leave room for each of these.
<!-- absence-ok: scoping of a method parameter (which walls RS5 measured), not a claim that a result does not exist -->

## Packing: 4 members per node (one wave)

<!-- absence-ok: the time-limit and concurrency rows scope what RS5 did not measure (4/node walls, queue time); no result is claimed absent -->
| field | value | basis |
|---|---|---|
| `members_per_task` | 4 | one wave of 4 member steps per node (128 CPUs, 224G; the stat step's MaxRSS 29.1 GB is under its 56G): 3,900 members → **975 tasks** |
| `time_limit` | `00:45:00` | gates (≤ 77 s, RS5) + one wave, 724 s × 1.5 contention allowance = 1,086 s + its checks, bounded at 2 × 77 = 154 s (seconds in fact) = 1,317 s = 22.0 min, doubled 43.9 min. Before the limit kills a task, the wave may run 3.4× RS5's stat step ((2,700 − 154 − 77) / 724), so a g18 member slower than ar23 stays inside it |
| `repeat_time_limit` | `00:45:00` | one witness alone per task: RS5's stat repeat task, 734 s, is 27% of it |
| `first_time_limit` | `00:30:00` | the first step adds set new's directory census (`run_census`) to the pins and world load (39 s in RS5); the debug pass's limit. The new set's debug pass times the census before any submit |
| `array_max_concurrent` | 64 | 975 tasks / 64 = 16 rounds × 0.24-0.34 h main (contention 1.0-1.5), the repeat array following each main task (`aftercorr`): about 5-6.5 h plus queue time (unmeasured). Set new needs `rerun_class_pass`, so it submits after the rerun set's end-of-job fetch and class verdict |
| `reservation_node_h` | 1463.0 | the driver's own floor: 975 × (0.75 h + 0.75 h) + 0.5 h = 1,463.0 |
| `check_concurrency` | 4 | a new member's check reads one product's pins digest: no writer-input load (the fixval-check's 9.76 GB in RS5 is set rerun's), so four at once cost nothing measurable |
| `scratch_need_kib` | 36000000 | the 1/node fallback's need, so the fallback leaves this field unchanged: the 20 GiB overhead (20,971,520 KiB) + (3,900 main + 3,900 repeat witnesses) × (1,675,403 B + 256 KiB records; RS5's stat product plus union file is 94,195 + 647,860 B) = 35,730,179 KiB; rounded up. At 4/node it needs 30,195,682 KiB |
| `scratch_need_inodes` | 195000 | the fallback's need, doubled: the deploy (2,129) + (3,900 + 3,900) × 12 + 200 = 95,929; × 2 = 191,858; rounded up |
| `run_tag` | `new1` | |

## Fallback: 1 member per node (if the packing check fails)

As for set rerun: if `check_packing.py` FAILs on a production fetch, or the debug pass shows four steps cannot share a
node, the fallback changes TWO fields, by one commit named in the GO, with no new basis:

| field | 4/node (bound) | 1/node (fallback) |
|---|---|---|
| `members_per_task` | 4 | 1 |
| `reservation_node_h` | 1463.0 | 5851.0 (3,900 × (0.75 h + 0.75 h) + 0.5 h = 5,850.5) |

`time_limit` 45 min covers RS5's stat main task (801 s) 3.4×; the scratch and inode needs above are the fallback's.

## Node-h (cost against the cap)

| | tasks | reservation (the login's charge) | estimated use |
|---|---|---|---|
| 4/node | 975 | 1,463.0 | main 238-336 (975 × (724 s × 1.0-1.5 + 154 s)) + repeat 199 (975 × 734 s) = **437-535** |
| 1/node fallback | 3,900 | 5,851.0 | main 868 (3,900 × 801 s) + repeat 795 (3,900 × 734 s) = **~1,663** |

GPU balance: `m3246_g` 15,550.6 node-h (the committed iris line named in `plan-basis-rerun.md`, 2026-12-13T05:22:43Z):
the login's half-balance refusal is 7,775.3 node-h per submit. The bound reservation is 18.8% of it, the fallback
75.3%: the fallback still submits, but with little room; if the balance has fallen by then, the director raises it or
splits the submit (Joseph, 2026-12-10: caps are the director's). The login re-reads the balance at submit.

## For the GO (not plan fields the launcher reads)

- **Route-A key**: fetch connects after **2026-12-14T19:30Z need Joseph's renewal** of the route-A key (due ~19:58Z;
  the director carries it to Joseph). Every set-new connect falls after it.
- Resources: QOS `regular`, account `m3246_g`, `-C gpu --gpus-per-node=4 -N 1 --exclusive`.

## Measured 2026-12-17 (rerun of tasks 169 and 224, 4 members per node)

The LL5D rerun (`ll5d-launch-run-20261217/`, END fetch `fetch-20261217T182611Z/s.out`) ran two set-`rerun` tasks
with the same packing as set `new` (`members_per_task` 4, `repeat_time_limit` 00:45:00); its main `time_limit` was
01:00:00, set `new`'s is 00:45:00. sacct Elapsed, every job, task and member step COMPLETED 0:0:

| step | task 169 | task 224 |
|---|---|---|
| main (4 members) | 1285 s | 1201 s |
| repeat (one witness) | 1244 s | 1150 s |
| first (once per submit) | 260 s | |

These replace the RS5-stat estimate above for costing. The repeat is 1.57-1.69× RS5's 734 s (mean 1.6×). Task 169's
main (1285 s) is above the old range's top, 724 s × 1.5 + 154 s = 1240 s; task 224's (1201 s) is inside it.

| | per task | × 975 tasks |
|---|---|---|
| main | 1201-1285 s | 325.3-348.0 node-h |
| repeat | 1150-1244 s | 311.5-336.9 node-h |
| total (+ first 260 s) | | **636.8-685.0, expected ≈661 node-h** (mean of the two tasks) |

Unchanged: `reservation_node_h` stays 1463.0 (the driver's own floor, 975 × (0.75 h + 0.75 h) + 0.5 h). The
measured expectation is 45% of it. The longest measured step, 1285 s, is 48% of the 00:45:00 `time_limit`, and the
longest repeat, 1244 s, is 46% of `repeat_time_limit`. No plan field changes.

Balance: `balance_node_h=12028.1` in the 2026-12-17 rerun submit's `submit-20261217T142201Z/s.out`; the login's
half-balance refusal is then 6,014.1 node-h, and the 1463.0 reservation is 24.3% of it.
