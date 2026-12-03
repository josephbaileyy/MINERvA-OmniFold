# FDBIAS Amendment A-P1: pricing addendum (draft 2, 2026-12-02; for the director's binding on the d1→d2 diff)

**By** limitation-resolver, on the director's rulings of 2026-12-02. Draft 2 applies the A-P1 read (codex-school
`9ce5a9d5…`, agy `e9bf31bf…`; both READY AFTER FIXES) and the director's approved plan. **It does not reopen Amendment A
rev 2** (bound `105d826a`, file `AMENDMENT-A-DRAFT-20261202.md`). The following stand as written in rev 2:
- §8's rate (0.031298 node-h per item), items per truth (2N + 4), and the cap rule (expected × 1.25 plus retries capped
  at 5% of items);
- **the account (A3 on m3246_g, gated on A2)**, the CPU compute-node prepass, §7 A2's CPU fallback, and §8's N = 100
  funding rule.

This addendum adds only:
- the balance read that §8 left to the balance package ("re-read by the bound balance package … before A3's binding");
- the director's ruling on which limit binds;
- the re-pricing against it;
- Joseph's instruction on where the bulk runs.

## 1. The balance read (receipt PR #1641, merged; run commit 4efbced1)

Run once on ACK-COV2D-LRBALANCE-20261202T153658Z: ssh-rc 0, 2026-12-02T15:37:20Z to 15:37:24Z (`balance-20261202/run-1/
connect.log:1–3`). iris ran on login33 at 15:37:23Z with rc 0 (`run-1/listing.out:1–3`). Verbatim (`run-1/listing.out:4–6`):

```
HDR Project      Charged(user)    Allocated(user)     Charged    Allocated
ROW m3246               2630.5            10000.0     19891.8      20000.0
ROW m3246_g             1296.2            90000.0    157986.3     180000.0
```

Computed remainders, Allocated minus Charged:
- m3246, project 20000.0 − 19891.8 = **108.2**; user 10000.0 − 2630.5 = 7369.5;
- m3246_g, project 180000.0 − 157986.3 = **22013.7**; user 90000.0 − 1296.2 = 88703.8.

**The change since the last reading** (`ptmc-20261127/receipts/replicas-hold-20261130/README.md:64–65,73–74`, the same
columns, 2026-11-30T17:51Z):
- m3246 project 141.6 → 108.2, so 19891.8 − 19858.4 = 33.4 charged. The user column moved only 2621.7 → 2630.5 (+8.8),
  which shows why the project remainder, not the user's, binds.
- m3246_g project 23031.8 → 22013.7, so 157986.3 − 156968.2 = 1018.1 charged.

## 2. Units: the citations, and what is inferred

- https://docs.nersc.gov/jobs/policy/: "The unit of accounting for these charges is the "Node Hour", based on the
  performance of the nodes on Perlmutter." and "Charge factors on Perlmutter are based on the performance of the
  Perlmutter nodes and are therefore equal to one."
- https://docs.nersc.gov/iris/iris-for-pis/: a user quota is "the percentage or the number of CPU/GPU Node Hours of a
  project's allocation that a user is allowed to use". Only the unit is taken from this; the CLI prints absolute values.
- https://docs.nersc.gov/jobs/troubleshooting/: the `iris` table's columns, "Project, Used(user), Allocated(user), Used,
  Allocated", and "If your account incurs a negative balance, your project will be restricted to the **overrun** and
  **xfer** QOSes".
- **Column bridging:** the receipt's CLI prints "Charged(user)" and "Charged" where the
  documentation's example prints "Used(user)" and "Used". They are taken as the same columns by position (the second and
  fourth columns, each beside its Allocated column). That identification is an inference too.
- **Inferred, not stated by NERSC:** that the four numeric columns of row m3246 are CPU node-hours, and of row m3246_g
  GPU node-hours. The repository supports this mapping: the PTMC receipt submits `-A m3246 … -C cpu` and calls m3246_g
  "the GPU route" (`ptmc-20261127/receipts/replicas-hold-20261130/README.md:12, 43–44`), and rev 2 §8 prices CPU on
  m3246 and GPU on m3246_g (rev 2 lines 382, 396–400). `RECORD-20261031-close-items-waiting-joseph-triage.md:46` says
  only that an iris reading is "the CPU and GPU node-hour allocation". It is not cited for the row mapping.

## 3. The ruling, and Joseph's instruction

- **The director, 2026-12-02:** the binding CPU budget is the **project** remainder, 108.2 node-h on m3246 at 15:37Z,
  shared by every lane. New CPU jobs are priced against it. Nothing is priced off the user column.
- **Joseph, 2026-12-02 (relayed by the director): "yes let's use delta or gpu for now".** No request to NERSC for more
  CPU. Under rev 2 this means **A3's bulk runs on m3246_g, as §8 already binds**. Delta is not selectable under this
  addendum. It would come only through its own future package, with its own authorization, reproduction test, balance
  read and measured cost.

## 4. Amendment A re-priced against 108.2 (computed; every figure from rev 2 §8)

| item (rev 2) | items | node-h | share of 108.2 |
|---|---:|---:|---:|
| A3 primary, N = 300 (2N + 4 = 604 per truth × 11) | 6,644 | 207.94 | 192.2% |
| its cap before retries (× 1.25) | — | 259.93 | 240.2% |
| its retry allowance (5% of items) | 332.2 | 10.40 | — |
| **its cap with retries** (259.93 + 10.40) | — | **270.33** | **249.8%** |
| A3 fallback, N = 100 (204 per truth × 11) | 2,244 | 70.23 | 64.9% |
| its cap before retries (× 1.25) | — | 87.79 | 81.1% |
| its retry allowance (5% of items) | 112.2 | 3.51 | — |
| **its cap with retries** (87.79 + 3.51) | — | **91.30** | **84.4%** |
| pre-bulk prepass, N = 300 (CPU compute node, rev 2 §7 A3) | — | 13.17 | 12.2% |
| pre-bulk prepass, N = 100 | — | 7.11 | 6.6% |
| pilot (3 items × 11) | 33 | 1.03 | 1.0% |
| C-SIGN (A4) | 20 | 0.63 | 0.6% |
| pilot + C-SIGN + prepass, N = 300 | — | 14.83 | 13.7% |
| pilot + C-SIGN + prepass, N = 100 | — | 8.77 | 8.1% |

- **The overlap note:** rev 2 counts each truth's central unfold both in the pilot's 3 items and in 2N + 4, so 11 items
  (0.344278 ≈ 0.34 node-h) appear twice if the two lines are added. A3's binding states whether the pilot's unfold is
  reused, and books it once.
- **The arithmetic result (rev 2 §7 A2's CPU fallback is kept as written):** at 108.2, neither A3 primary (207.94) nor
  the fallback plus rev 2's V3 allowance (70.23 + ≈77 = 147.23, 136.1%; rev 2 line 399) fits on m3246 CPU. If A2 fails on
  m3246_g, rev 2 §7 A2 leaves the term pending unless a re-read balance covers §8's price. N = 100 stays funding-only,
  on the director's ruling, under rev 2 §8.
- **The GPU price** is still filled in from A2's measured m3246_g cost per item (rev 2 §8). m3246_g's 22013.7 is a
  remainder, not a price.
- Not repriced here (each has its own package or binding): A0-N, A2 (whose CPU reference arm is 123 unfolds × 0.031298 =
  3.85 node-h, 3.6% of 108.2, informational), V3, and rev 2's explicit exclusions (117.48, 132.33).

## 5. What this addendum does not do

- It does not change rev 2 §8's rate, items, cap rule, account, prepass, A2 fallback or N rule.
- It does not route V3.
- It does not re-read the balance. **Both** m3246 and m3246_g are re-read through a bound package before A3's binding
  (rev 2 §8), because both move: m3246_g fell by 1018.1 node-h in about 46 h.
- It closes on the director's binding of its sha. It authorizes no run.
