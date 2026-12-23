# The stand-in weight inside the unfolding: what is left after dividing by completeness (2026-12-22)

**Read `STANDIN-PRICING.md`.** It answers section 3 of ruling COMPLETENESS-1222. The director accepted it at sha256 e0291e05…; the decision is in
`../period-truth-union-20261222/receipts/build-20261222/RULING-COMPLETENESS-1222-AMENDMENT-1.md`. PRELIMINARY.

| path | what it is |
|---|---|
| `STANDIN-PRICING.md` | the note |
| `standin-fs4/as-run/` | **NOT TO BE RUN before the line "V2-PROJ FIRST NUMBER GO"**: the exact code of the first 12 synthetic runs, as text |
| `standin-fs4/out/`, `analyse.py`, `analyse.txt` | those runs' outputs and the table made from them |
| `standin-fs4/records.py` | the note's section 2; it refuses to run, for the same reason |
| `standin-fs4/HARD-PLAN.md`, `hard.sh`, `toy.py`, `out-hard/`, `analyse_hard.*` | the harder case: plan, code, outputs, numbers. It reads no measured result |
| `exact-tier3/` | tier3-design's exact calculation, one and two truth variables |

Paths inside the scripts point at the machine they ran on. Empty `*.err.txt` files mean that a run printed no error.
