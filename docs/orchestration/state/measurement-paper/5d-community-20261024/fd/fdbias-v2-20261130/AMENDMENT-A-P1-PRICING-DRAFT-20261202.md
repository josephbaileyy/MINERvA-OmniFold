# FDBIAS Amendment A-P1: pricing addendum (draft 1, 2026-12-02; for its own read before the director binds it)

**By** limitation-resolver, on the director's ruling of 2026-12-02. **It does not reopen Amendment A rev 2** (bound
`105d826a`). §8's rate (0.031298 node-h per item), items per truth (2N + 4), cap rule, fallback rule and account
choice (A3 on m3246_g, gated on A2) stand as written. This addendum supplies only what §8 left to the balance package
("Both are re-read by the bound balance package (`balance-20261202/`) before A3's binding"), the director's ruling on
which limit binds, and the re-pricing against it.

## 1. The balance read (receipt PR #1641; run commit 4efbced1)

Run once on ACK-COV2D-LRBALANCE-20261202T153658Z, ssh-rc 0, 2026-12-02T15:37:20Z to 15:37:24Z. Verbatim:

```
HDR Project      Charged(user)    Allocated(user)     Charged    Allocated
ROW m3246               2630.5            10000.0     19891.8      20000.0
ROW m3246_g             1296.2            90000.0    157986.3     180000.0
```

Computed remainders:
- m3246, project 20000.0 − 19891.8 = **108.2**; user 10000.0 − 2630.5 = 7369.5;
- m3246_g, project 180000.0 − 157986.3 = **22013.7**; user 90000.0 − 1296.2 = 88703.8.

The earlier 141.6 (`ptmc-20261127/receipts/replicas-hold-20261130/README.md:73`, 2026-11-30) was the same project
columns. 33.4 node-h of project CPU was charged between the two reads.

## 2. Units: the citations, and what is inferred

- https://docs.nersc.gov/jobs/policy/: "The unit of accounting for these charges is the "Node Hour", based on the
  performance of the nodes on Perlmutter." and "Charge factors on Perlmutter are based on the performance of the
  Perlmutter nodes and are therefore equal to one."
- https://docs.nersc.gov/iris/iris-for-pis/: a user quota is "the percentage or the number of CPU/GPU Node Hours of a
  project's allocation that a user is allowed to use".
- https://docs.nersc.gov/jobs/troubleshooting/: the `iris` table's columns ("Project, Used(user), Allocated(user), Used,
  Allocated"), and "If your account incurs a negative balance, your project will be restricted to the **overrun** and
  **xfer** QOSes", with its example "project m0001 has a negative balance since it used 75,000 node hours … whereas the
  project limit was 50,000."
- **Inferred, not stated by NERSC:** that the CLI's columns are CPU node-hours for m3246 and GPU node-hours for m3246_g.
  The repository's own earlier reading agrees (`RECORD-20261031-close-items-waiting-joseph-triage.md:46`).

## 3. The ruling (the director, 2026-12-02)

- The binding CPU budget is the **project** remainder: **108.2 node-h on m3246 as read at 15:37Z**, shared by every
  lane charging m3246 CPU.
- New CPU jobs are priced against it.
- Bulk work goes on m3246_g (Joseph, 2026-11-29, with a repro test per move) or on Delta.
- Nothing is priced off the user column.
- **Joseph, 2026-12-02 (relayed by the director): "yes let's use delta or gpu for now".** No request is made to NERSC
  for more CPU.

## 4. Amendment A re-priced against that budget (computed; §8's numbers unchanged)

| item (§8) | node-h | share of 108.2 | fits on m3246 CPU? | where |
|---|---:|---:|---|---|
| A3 primary, N = 300 | 207.94 | 192.2% | **no** | **PLAN: m3246_g or Delta**, each with a reproduction test; priced from A2's GPU cost per item |
| A3 primary cap (× 1.25, before retries) | 259.93 | 240.2% | **no** | PLAN: m3246_g or Delta (as above) |
| A3 fallback, N = 100 | 70.23 | 64.9% | arithmetically yes, but most of a shared budget | PLAN: m3246_g or Delta, with a reproduction test; not CPU |
| fallback + V3 (≈ 77) | 147.23 | 136.1% | **no** | **PLAN: m3246_g or Delta**, each with a reproduction test |
| pre-bulk prepass, N = 300 (§7 A3, compute node) | 13.17 | 12.2% | yes | CPU as bound, or m3246_g/Delta if the director prefers to keep the CPU remainder for other lanes |
| pre-bulk prepass, N = 100 | 7.11 | 6.6% | yes | as above |
| pilot (33 items; adapter (i) 0.19 and (ii) 0.47 are shares of it) | 1.03 | 1.0% | yes | CPU or GPU equivalent |
| C-SIGN (20 items) | 0.63 | 0.6% | yes | CPU |

- **Pilot + C-SIGN + prepass (N = 300): 14.83 node-h (13.7% of 108.2).**
- **The plan (Joseph, 2026-12-02):** A3's primary (207.94) and the fallback plus V3 run on m3246_g or Delta, never on
  m3246 CPU. Each move to a backend carries a reproduction test against the CPU reference before any bulk item counts
  (Joseph, 2026-11-29). §8 already put A3 on m3246_g. Its GPU price is still filled in from A2's record (§8), and A2 is
  priced in its own package. Whether a given piece goes to m3246_g or Delta is decided at A3's binding, from A2's
  measured cost and Delta's read balance.
- m3246_g's 22013.7 is the project remainder. No GPU figure here is a price until A2's measured GPU cost per item exists.
- Delta needs a repro test per move (Joseph, 2026-11-29). Its accounts and balances are not read or cited here. A Delta
  binding would read them through its own package.

## 5. What this addendum does not do

- It does not change §8's rate, items or cap rule. It does not choose N: the fallback is bound in rev 2 §8 and decided at
  A3's binding.
- It does not re-read the balance. Every later CPU binding re-reads iris through a bound package, because the
  remainder is shared and moves.
