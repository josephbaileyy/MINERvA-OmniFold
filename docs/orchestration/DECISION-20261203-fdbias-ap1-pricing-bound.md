# DECISION 2026-12-03: FDBIAS Amendment A-P1 (the pricing addendum) is bound at draft 2

**Signed** by the director, 2026-12-03. Joseph may veto it at any time.

**Builds on:**
- DECISION-20261130c: this is the director's.
- FDBIAS Amendment A rev 2, bound at `105d826a`. A-P1 does not reopen it.
- DECISION-20261202-joseph-freeze-posting-ledger-readability item 4, Joseph: "yes let's use delta or gpu for now".
- The balance read, receipt PR #1641 (run commit `4efbced1`).

## What is bound

`AMENDMENT-A-P1-PRICING-DRAFT-20261202.md`, **draft 2**, sha256
`af5fdc41743ca6542aa0c01b55dbc358529b8e14ce213a3cdb32cc98a3aea3c0`, as committed in limitation-resolver's drafts PR #1660
(head `3fd825d3`). The DRAFT header stays, so the sha stays stable; this record is the binding.

What it fixes:
- **The binding CPU budget** is the m3246 PROJECT remainder: 108.2 node-h at 2026-12-02T15:37Z, shared by every lane.
- **A3's bulk runs on m3246_g,** as rev 2 §8 already chose. Delta is used only through its own future package.
- **Rev 2 stands as written** for the CPU compute-node prepass, A2's CPU fallback and §8's N = 100 rule.
- **Taken out of A-P1:** V3 and the adapter split.

## How it was read

- **One two-family read of draft 1:** codex-school (`9ce5a9d5…`) and agy (`e9bf31bf…`). Both said READY AFTER FIXES,
  and both found that draft 1 went beyond rev 2 (it made Delta selectable, moved the prepass and covered V3).
- **The director approved draft 2's narrowing plan.** That plan removes the overreach and adds the 5% retry cap, the
  fallback cap, the overlap note, the citation fix and the bridge between the column names. Because draft 2 only
  narrows A-P1 and adds caps, the director binds on the d1→d2 diff (`reads/ap1-1/d1-d2.diff`, sha256 `8a2ddadc…`) plus
  a recomputation of every new figure, with no second read.

The director recomputed each new figure (r = 0.031298 node-h per item, B = 108.2 node-h):

| item | value | share of B |
|---|---|---|
| primary retries (5% × 6,644 = 332.2 items) | 10.40 node-h | |
| primary cap with retries (259.93 + 10.40) | 270.33 | 249.8% |
| fallback cap (2,244 × r × 1.25) | 87.79 | 81.1% |
| fallback retries (112.2 items) | 3.51 | |
| fallback cap with retries | 91.30 | 84.4% |
| pilot + C-SIGN + prepass (1.03 + 0.63 + 7.11) | 8.77 | 8.1% |
| central-unfold overlap (11 × r) | 0.34 | |
| A2's CPU reference arm (123 × r) | 3.85 | 3.6% |

All of them match the dispositions (`reads/ap1-1/DISPOSITIONS.md`, sha256 `579b10d5…`). The primary does not fit on
CPU, which is why A3's bulk runs on m3246_g. Every inference about the units of iris's columns, and about which column
name maps to which, is labelled as an inference in the text.

## Conditions

- A-P1 lands on `main` through PR #1660. This record merges after it.
- Binding authorizes no run. A3 still needs its own binding, the director's GO and cov2d's ack.
