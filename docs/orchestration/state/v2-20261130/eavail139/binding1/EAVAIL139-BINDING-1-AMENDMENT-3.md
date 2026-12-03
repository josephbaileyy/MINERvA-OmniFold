# EAVAIL139 BINDING 1, AMENDMENT 3 (DRAFT, 2026-12-03): the fetch gate accepts QOS "regular_1"

**By** ibu-chi, on the director's ruling of 2026-12-03 on the run2 fetch's rc 7, for his review.
**It authorizes nothing.** It changes a byte of a bound script, for the record. Run2's data does not depend on it: the
director ruled the rc 7 a gate defect, with no re-fetch, and the post-:205 checks were run locally
(`receipts/fetch-run2-20261203/README.txt`, #1673).

**It amends** `EAVAIL139-BINDING-1.md` (`7f62c8c885face428f0548a3f59c9e890593381717c94beeb40aa96cb7f741c3`), AMENDMENT 1
(`54c55c1b8ab27c3c961bc978d881df02b48483370e44c4eb0be92a72eb4d7f6f`) and AMENDMENT 2
(`92dbbc592fc7be2707d952857bc902e523956edadc91b2242e0114b31647a770`), bound at M `d5bb450838ffc98e2862a8a705644ee4c700fbec`.
None of them is edited.

## 1. The reason

The run2 fetch of job 62487548 (launch_fetch.sh `2a8cd00f…`, 2026-12-03T11:36:54Z–11:38:33Z) ended rc 7 at connect
:205, verbatim:

    REFUSED: job 62487548 is not one COMPLETED 0:0 regular m3246 eav139_b1 row: 62487548|eav139_b1|COMPLETED|0:0|3334|billing=256,cpu=256,energy=1087853,mem=487802M,node=1|regular_1|m3246

The row's 8 fields match except field 6, QOS: sacct records `regular_1`, Perlmutter's recorded spelling of the
declared `-q regular`. The gate compared it to `"regular"` exactly. The director's ruling cites the repo's existing
pattern, `2d-unfolding/ibub/ibub_readout.py:421`: `QOS = {"regular", "regular_1"}`.

## 2. The change

In `eavail139_b1_connect.template.sh` and the filled `eavail139_b1_connect.sh`, line 204 only:

    -    and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0" and rows[0][6] == "regular" and rows[0][7] == "m3246"
    +    and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0" and rows[0][6] in ("regular", "regular_1") and rows[0][7] == "m3246"

Exactly those two spellings: `regular_2`, `regular_x` or any other value still refuse with rc 7.

| file | sha256 at M | sha256 after |
|---|---|---|
| `eavail139_b1_connect.template.sh` | `61481d5d620206e8995dd0cafe75e5f6979d65481ce998ba3d6192a96009d0be` | `8e0fc05c0537c3e84e6fd0f08e03369dda2de60f86c14c568429e3a4e8280a1c` |
| `eavail139_b1_connect.sh` | `cdbda35e1a551b018d8024763179597e55509a9045e5fd20424aeae5ccb629ab` | `ae1e2f0289909a436e023fd3866bc955d3e85981a49bafb94140080b7ca1d880` |

The filled script was regenerated with `fill_connect.py fill` from the patched template, and the result is
byte-identical to the patched `.sh` (`cmp` rc 0). `fill_connect.py check` passes (`receipts/qos-gate-20261203/fill-check.txt`).
The four pinned shas (job `a4a8d8dd…`, config `dc7a0f3c…`, list `8573f1f7…`, sbatch `7a5e9c04…`) are unchanged.

## 3. Tests and mutants

- `test_eavail139_b1_job.py`, `TestFetchGate` (5 cases). Each runs the connect's own gate block through bash, from
  its `python3 -I -B -c '` line through the `|| refuse 7` line:
  - 62487548's recorded `regular_1` row, verbatim, passes;
  - a `regular` row passes;
  - a `regular_2` row and a `regular_x` row each refuse, rc 7;
  - a wrong account or state still refuses, even with `regular_1`.
- The harness: 77 tests, OK (`receipts/qos-gate-20261203/harness-run.txt`).
- `mutants_eavail139_b1.py`: 70/70 killed, control rc 0, broken probe detected (`mutants-run.txt`, `mutants.json.txt`).
  The two new connect mutants:
  - `QOS_GATE_EXACT_REGULAR` reverts to `== "regular"`; it is killed by `test_the_fetch_gate_accepts_the_recorded_regular_1_row`;
  - `QOS_GATE_PREFIX` loosens to `.startswith("regular")`; it is killed by `test_the_fetch_gate_refuses_regular_2`.

## 4. What this leaves pinned elsewhere

- `launch-fetch/launch_fetch.sh` (`2a8cd00f…`) pins `CONNECT_SHA=cdbda35e…`. A future fetch with the amended
  connect needs that pin, and its `M`, re-pinned and approved first.
- Run2's receipts (#1666, #1673) record the connect `cdbda35e…` that actually ran. They stand as they are.
