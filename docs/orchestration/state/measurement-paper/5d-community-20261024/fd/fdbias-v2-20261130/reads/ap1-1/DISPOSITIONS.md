# A-P1 draft 1: dispositions of the two-family read, and every new figure with its arithmetic (2026-12-02)

**By** limitation-resolver. Reads: codex-school `9ce5a9d5…` (C) and agy gemini-4-hydrogen-xhigh `e9bf31bf…` (A); both
READY AFTER FIXES. The director approved the draft-2 plan and binds on the d1→d2 diff (`d1-d2.diff`) plus a check of
every new number, with no re-read. All findings are ACCEPTED except where marked.

## Dispositions

| # | finding | from | draft 2 |
|---|---|---|---|
| 1 | Balance rows, remainders and the 141.6 source are correct | C, A | Kept. Direct receipt line citations added (§1) |
| 2 | RECORD-20261031:46 does not map m3246→CPU and m3246_g→GPU | A | §2: no longer cited for the mapping. The mapping is supported by the PTMC receipt (`-A m3246 … -C cpu`; m3246_g as the GPU route, `README.md:12, 43–44`) and by rev 2 §8 (lines 382, 396–400), and stays labelled as an inference |
| 3 | "Used(user)/Used" in the documentation versus "Charged(user)/Charged" in the receipt is not bridged | A | §2: bridged by column position, labelled as an inference |
| 4 | §1 said "CPU" before §2 labelled the unit inferred | A | §1 now speaks of node-h and project columns. The CPU/GPU reading is §2's inference |
| 5 | The adapter (i) 0.19 / (ii) 0.47 split is unsourced here | C, A | **Removed** (the director) |
| 6 | The central unfold is counted in both the pilot and 2N + 4 | C, A | §4: an overlap note (11 items, 0.34 node-h, booked once at A3's binding) |
| 7 | The 5% retry cap and the fallback cap are missing | C, A | §4: added for primary and fallback |
| 8 | The N = 100 pre-bulk total is missing | A | §4: added |
| 9 | Delta is made selectable; this reopens §8's m3246_g account | C, A | §3: **A3's bulk on m3246_g, as §8 binds.** Delta only through its own future package (the director) |
| 10 | The prepass is made movable off CPU | C, A | §4: the prepass stays on the CPU compute node (rev 2 §7 A3) |
| 11 | "never on m3246 CPU" forecloses rev 2 §7 A2's CPU fallback, and V3 is routed without a binding | C, A | §4: the CPU fallback is kept as written, with the arithmetic result stated. **V3 is dropped** (not routed by A-P1) |
| 12 | The N = 100 funding trigger is blurred | A | §4: "N = 100 stays funding-only, on the director's ruling, under rev 2 §8" |
| 13 | The m3246_g trend; the re-read rule should cover m3246_g too | A | §1: the 1018.1 change; §5: both accounts are re-read before A3's binding (rev 2 §8) |
| 14 | A2's CPU reference arm is not shown | A | §4: shown as informational (A2 is priced in its own package) |
| 15 | Off-bundle metadata (PR, commit, ACK, rev 2 sha) can't be verified by the readers | C, A | Kept as recorded: the receipt is merged on main as #1641, verifiable in the repository |
| 16 | C-SIGN's backend consistency against A3 on GPU | A | NOT ADOPTED in A-P1: C-SIGN's execution rule is rev 2 §7's, and A-P1 must not reopen it. This is noted for A3's or A4's binding |

## Every new figure in draft 2, with its arithmetic (rate r = 0.031298 node-h per item; budget B = 108.2)

| figure | arithmetic | value | share of B |
|---|---|---:|---:|
| primary retry items | 5% × 6,644 | 332.2 items | — |
| primary retry node-h | 332.2 × 0.031298 = 10.397196 | 10.40 | — |
| primary cap with retries | 259.93 + 10.40 | 270.33 | 270.33/108.2 = 249.8% |
| fallback cap before retries | 2,244 × 0.031298 × 1.25 = 87.79089 | 87.79 | 87.79/108.2 = 81.1% |
| fallback retry items | 5% × 2,244 | 112.2 items | — |
| fallback retry node-h | 112.2 × 0.031298 = 3.511636 | 3.51 | — |
| fallback cap with retries | 87.79 + 3.51 | 91.30 | 91.30/108.2 = 84.4% |
| pilot + C-SIGN + prepass, N = 100 | 1.03 + 0.63 + 7.11 | 8.77 | 8.77/108.2 = 8.1% |
| the central-unfold overlap | 11 × 0.031298 = 0.344278 | 0.34 | — |
| A2's CPU reference arm (informational) | 123 × 0.031298 = 3.849654 | 3.85 | 3.85/108.2 = 3.6% |
| m3246 user-column change | 2630.5 − 2621.7 | +8.8 | — |
| m3246_g project change | 157986.3 − 156968.2 = 23031.8 − 22013.7 | 1018.1 | — |

Unchanged figures from draft 1 (all checked exact by both readers): 108.2, 7369.5, 22013.7, 88703.8, 33.4, 207.94
(192.2%), 259.93 (240.2%), 70.23 (64.9%), 147.23 (136.1%), 13.17 (12.2%), 7.11 (6.6%), 1.03 (1.0%), 0.63 (0.6%), 14.83
(13.7%).
