# DECISION 2026-11-30 — Joseph: switch E_avail's charged-pion constant to 139.57 MeV in v2; v1 keeps 135

**Recorded by** the director.

**What led to it.** Joseph asked whether the 135 MeV constant is a v2 item or permanent, and noted that calling it
the charged-pion term while subtracting the neutral-pion mass reads as contradictory. The director's answer, from
`docs/EAVAIL_DEFINITION.md` §3 and PR #622:
- `CVUniverse.h:364` uses `mass_pion = 135` MeV, the π⁰ mass, where the charged-pion mass 139.57 MeV is meant. It
  is one inherited copy, from a 2021-07-28 import from the MINERvA 101 tutorial. Public `GENIEXSecExtract` now
  reads 139.57.
- `DECISION-20261101-joseph-eavail-keep-135.md` kept 135 for v1 because of the switch's measured first-order size
  (at most 0.21σ per cell and 0.42σ coherent, #622 §7) and because changing only the constant matches no published
  definition. That is a reason not to change v1. It is not a reason 135 is right.
- The price, from #622: about 15 node-h measured (cap about 35) for the 16-cell result, its covariance and the 3D
  and 4D central values, with no event loop rerun. Re-making the A7 calibration and power products is optional, at
  207.9 node-h measured. The constant lives at seven sites (#622 §1).

The director asked: "Put the switch to 139.57 MeV on the v2 list?" Joseph's answer, verbatim:

> yes

## What is decided

1. **v2 uses 139.57 MeV** for truth E_avail's charged-pion term, at all seven sites of #622 §1. It will be priced
   and bound inside v2's own plan, and it gets its own declaration.
2. **v1 is unchanged.** It keeps 135 MeV, with §2's disclosure ("Following the MINERvA analysis software, the
   charged-pion term subtracts 135 MeV, the neutral-pion mass …"). For v1,
   `DECISION-20261101-joseph-eavail-keep-135.md` (UD-002) stands. This decision supersedes it for v2 only.
3. **No code, product, number or note text changes now.** Nothing is submitted, deposited or tagged.
