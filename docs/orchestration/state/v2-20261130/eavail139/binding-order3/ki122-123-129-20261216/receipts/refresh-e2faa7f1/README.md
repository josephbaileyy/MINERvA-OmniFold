# #2250 refresh: the ops-slot run at e2faa7f1 (KI 122/123/129 merged with order3 rev 11)

Head `e2faa7f1d46c01a4298584f8c374a77e2cd80bda` (lane/ki122-123-129-20261216, pushed; ops ls-remote match). This is
the merge of main `81e89c66` (order3 rev 11, #2264/#2269) into KI 122/123/129. It also holds the re-pins: login-pins
job connect `b39bf579`, stage connect `995287c4`, and the 2k `PARENT_SHA256` set to `b39bf579`. The director
accepted these re-pins on 2026-12-17. The run took fleet slot 2, side by side with cov2d's s0f3, under the ops clear
of 2026-12-17. D17 is recorded as DRY-FAIL: the test-only VM route is an ops item due 12-22.

- **Driver.** `refresh_slot_run.sh.txt`, sha256 `ff2f69ca…`, approved by the director. It ran under the chain
  `refresh_chain.sh.txt` (sha256 `d5903edb…`): tests under `timeout -k 30 2400`, then mutants under
  `timeout -k 30 4800` only on tests rc 0. Both ran serially with nice 19, BLAS/OMP/MKL 1 and no NERSC. The log is
  `chain-log.txt`.
- **Tests:** START 2026-12-17T18:45:00Z, END 19:08:25Z, rc 0, clean (`tests-run.txt`).

  | suite | result |
  |---|---|
  | order3 build | 93 OK (2 skipped: no ROOT) |
  | order3 stage | 27 OK |
  | order3 connect | 126 OK (1 skipped) |
  | 2k connect | OK (1 skipped; derivation of the order3 connect at `b39bf579`) |
  | 2k binding | 30 OK |
  | `make_connect_order3.py --check` | rc 0 |
  | `check_login_pins.py` | rc 0 |

- **Mutants:** START 19:08:25Z, END 20:00:21Z, rc 0, clean (`mutants-run.txt`). **146/146 killed.** Every control
  and baseline had not_ok [], and every clone was clean after.

  | run | killed | control / baseline |
  |---|---|---|
  | order3 `--only build,sbatch` (all rows) | 91/91 | build 93 tests |
  | order3 `--only connect`, the 46 named rows of the KI slot run (names read from `../mutants-order3-965ed64c.json`) | 46/46 | connect 123 tests |
  | `mutants_2k.py`, the 9 named rows (names from `../mutants-2k-965ed64c.json`) | 9/9 | binding 30, connect 62 |

  The run was taken in the FIXTURE state, before `config-139.json` is committed, as `binding-2k/README.md` requires.

## Why the other rows were left out (director-accepted scope, 2026-12-17)

The merge's two sides touch disjoint code. Main's side (order3 rev 11) changed `eav139_order3_build.py`,
`eav139_order3.sbatch`, their tests and mutant rows. In the order3 connect, it changed only the two FILES_SHA lines
that pin those files. The KI side changed the connect generators, the 2k launcher and their tests.

- So every build and sbatch row ran: all 91.
- The connect rows that test the KI changes ran: the same 46 as at `965ed64c`.
- The 2k rows that test the KI changes ran: the same 9.
- The remaining rows ran last at these points:
  - order3 stage group, 23 rows: unchanged on both sides.
  - the other connect rows: they test template code that neither side changed; last full runs are in
    `binding-order3/mutants-connect*.json`.
  - the other 72 2k rows: at `3184767c`/`31cfbbff`, `binding-2k/README.md`.
- The merge adds no code under any of the rows left out. A full run of all rows would take about 3 to 4 h.
