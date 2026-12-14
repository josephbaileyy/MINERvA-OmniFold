# Plan basis: set `rerun`, LL5D production (ens-build, 2026-12-14)

The fields of `ll5d-launch-20261209/plan.json` `sets.rerun`, and where each number comes from. Measured rows are
RS5's (set `validation`, 2026-12-13): the sacct block of `fetch-20261213T203715Z/s.out` (lines 6-49) and the five
products in its file list. RS5 ran the same writer, producer, inputs and node type as production (`-C gpu`, member
steps of 32 CPUs and 56G each, `--gres=none`), one member per array task.

Set `rerun` in the launch table (`ll5d-launch.json` sha256 2d2492da…, `table-regen-receipt.txt`): **1,657 members**:
1,298 route `fixval` (1,199 LL5D toys, 99 LL5D null roles) and 359 route `cbind` (353 null roles, 6 extras). RS5 ran
each of these classes and routes: toy_all and stat_1 (fixval-route classes, as route `validation`), data_control_setA_b1
(extras), central_T (cbind, null roles) and clipmean_all (cbind, extras). **UNMEASURED**: a g18 member (RS5's five
members are all ar23; set rerun is about half g18) and the 4/node wall; the time limit below leaves room for both.
<!-- absence-ok: scoping of a method parameter (which walls RS5 measured), not a claim that a result does not exist -->

RS5, measured (seconds, ElapsedRaw; MaxRSS of the member step):

| member | main step | main task | repeat step | repeat task | step MaxRSS |
|---|---|---|---|---|---|
| ll5d_ar23_toy_all_4761060 | 972 | 1013 | 961 | 1002 | 38,569,200K |
| ll5d_data_control_setA_b1 | 728 | 804 | 682 | 735 | 28,847,148K |
| ll5d_ar23_stat_1 | 724 | 801 | 681 | 734 | 29,101,252K |
| ll5d_ar23_central_T | 880 | 902 | 865 | 882 | 24,034,280K |
| ll5d_ar23_clipmean_all | 952 | 972 | 945 | 962 | 26,187,692K |

A task's time outside its member step (the driver's gates, then the member's check): 17-77 s, most for the two
fixval-check members (76, 77 s; the batch step's MaxRSS 9.76 GB there, the writer-input load), least for cbind
(17-22 s). The first step: 39 s (`63124004`).

## Packing: 4 members per node (one wave)

<!-- absence-ok: the time-limit and concurrency rows scope what RS5 did not measure (4/node walls, queue time); no result is claimed absent -->
| field | value | basis |
|---|---|---|
| `members_per_task` | 4 | one wave of `run_pilot.LANES` = 4 member steps per node: 4 × (32 CPUs, 56G) = 128 CPUs and 224G of the node's 128 CPUs and 229,802M (RS5's AllocTRES); the largest step MaxRSS, 38.6 GB, is under its 56G. 1,657 members → **415 tasks** (the last holds one) |
| `time_limit` | `01:00:00` | gates (≤ 77 s) + one wave + its checks. The wave is bounded by the slowest step, 972 s, times a contention allowance of 1.5 for four steps sharing one node's memory bandwidth (UNMEASURED: RS5 ran one step per node; the debug pass stops at the first estimator step, so the first production tasks are the first 4/node walls) = 1,458 s; four checks at once (`check_concurrency` 4), 2 × 77 s = 154 s. Total 1,689 s = 28.2 min, doubled 56.3 min, so 1 h. Before the limit kills a task, the wave may run 3.4× RS5's slowest step ((3,600 − 154 − 77) / 972) |
| `repeat_time_limit` | `00:45:00` | the repeat runs ONE witness per task, alone on its node: RS5's slowest repeat task, 1,002 s (16.7 min), is under half of it |
| `first_time_limit` | `00:30:00` | the first step hashes the pins and the bank tags and loads the world: 39 s in RS5; the debug pass's limit |
| `array_max_concurrent` | 64 | the wall-clock target (rerun done before 15T00:00Z, after a 14T17:00Z submit): 415 tasks / 64 = 7 rounds × 0.36-0.52 h main (contention 1.0-1.5), the repeat array's tasks starting as main's end (`aftercorr`), 7 rounds × 0.28 h: about 4-5.5 h plus queue time (unmeasured) |
| `reservation_node_h` | 727.0 | the driver's own floor: 415 × (1.0 h + 0.75 h) + 0.5 h = 726.75 |
| `check_concurrency` | 4 | RS5 measured what the re-pin's read (ll5d-repin-r1, MAJOR) asked for before binding more than one: a fixval-check takes ≤ 77 s and holds 9.76 GB; four at once, after the wave's last step has ended, hold ~39 GB of the node's 224 GiB |
| `scratch_need_kib` | 28000000 | the 1/node fallback's need, so the fallback leaves this field unchanged: the debug pass's 20 GiB overhead (`DEBUG_NEED_KIB` 20,971,520 KiB) + (1,657 main + 1,657 repeat witnesses) × (1,675,403 B, the validation basis's per-member product, above RS5's largest product plus union file, 338,364 + 1,290,558 = 1,628,922 B; + 256 KiB records) + 1,657 references × 338,408 B (RS5's largest reference) = 27,789,658 KiB; rounded up. At 4/node it needs 25,439,626 KiB |
| `scratch_need_inodes` | 90000 | the 1/node fallback's need, doubled: the sparse deploy and git metadata (2,129, the validation basis) + 1,657 references + (1,657 + 1,657) × 12 (RS5: 12 files in `main/task-0`) + 200 logs and tables = 43,754; × 2 = 87,508; rounded up |
| `run_tag` | `rerun1` | |

## Fallback: 1 member per node (if the packing check fails)

If `check_packing.py` FAILs on the first production fetch, or the debug pass shows four steps cannot share a node,
the fallback is RS5's own layout, already measured. It changes TWO fields, by one commit named in the GO, with no new
basis:

| field | 4/node (bound) | 1/node (fallback) |
|---|---|---|
| `members_per_task` | 4 | 1 |
| `reservation_node_h` | 727.0 | 2901.0 (1,657 × (1.0 h + 0.75 h) + 0.5 h = 2,900.25) |

The other fields stand: `time_limit` 1 h covers RS5's slowest main task (1,013 s) 3.5×; the scratch and inode needs
above are the fallback's.

## Node-h (cost against the cap)

| | tasks | reservation (the login's charge) | estimated use |
|---|---|---|---|
| 4/node | 415 | 727.0 | main 130-186 (415 × (972 s × 1.0-1.5 + 154 s)) + repeat 116 (415 × 1,002 s) = **245-301** |
| 1/node fallback | 1,657 | 2,901.0 | main 466 (1,657 × 1,013 s, RS5's slowest main task) + repeat 461 (1,657 × 1,002 s) = **~928** |

GPU balance: `m3246_g` 15,550.6 node-h, the latest committed iris line (cov2d's window guard,
`docs/orchestration/state/cov2d-fences-20261212/s0fetch2-submit2-incident-20261213/lockprobe/guard-20261213T052243Z.txt`
line 7, 2026-12-13T05:22:43Z). The login's half-balance refusal is then 7,775.3 node-h per submit: the bound
reservation is 9.4% of it, the fallback 37.3%. Rerun plus new at 4/node reserve 2,190.0 and are estimated to use
682-836 node-h (4.4-5.4% of the balance). The login re-reads the balance itself at submit; this is the plan's record,
not the gate. Caps are the director's (Joseph, 2026-12-10).

## For the GO (not plan fields the launcher reads)

- **Route-A key**: fetch connects after **2026-12-14T19:30Z need Joseph's renewal** of the route-A key (its renewal is
  due ~19:58Z; the director carries it to Joseph). The rerun set is estimated done ~15T00:00Z, so its end-of-job fetch
  falls after the renewal.
- Resources: QOS `regular`, account `m3246_g`, `-C gpu --gpus-per-node=4 -N 1 --exclusive`; the debug pass at the plan's
  merge commit (QOS `debug`, 1 node, 30 min) runs at the bound 4/node plan.
