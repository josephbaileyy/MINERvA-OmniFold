# DECISION 2026-12-02: the EAVAIL139-V1 and ASCENCIO-AXIS declarations are bound (draft r4)

**Signed** by the director, 2026-12-02. Joseph may veto it at any time.

**Builds on:**
- DECISION-20261130c: only publishing and outside contact are Joseph's; this is the director's.
- DECISION-20261202-joseph-nothing-is-v2-only.
- The read cap: at most 4 full read rounds per item. Round 4 was the last, and there is no round 5.

## What is bound

Both declarations, as they stand at PR #1632's head `3149e0fc571d04e6e6ca01b46c1e39a3d74c1088`:

| declaration | path | sha256 |
|---|---|---|
| EAVAIL139-V1 (Option R) | `docs/orchestration/state/v2-20261130/eavail139/v1-declaration/EAVAIL139-V1-DECLARATION.md` | `69e3df8edd0460c8e86a8242efc3030cab251634e9a4699a24514e5016f0b1d8` |
| ASCENCIO-AXIS | `docs/orchestration/state/v2-20261130/eavail139/ascencio-axis/ASCENCIO-AXIS-DECLARATION.md` | `16dd7149819d2a3333ffdb979ef92fb4ed3467135771e24474f0831b9f64af0d` |

Binding a declaration fixes its design and its controls. **It authorizes nothing.** Each run still needs its own
binding with pinned code, the director's GO and cov2d's ack, as each declaration says.

## The reads

Four rounds, two families each (codex-school and Grok, from copied inputs). The round-4 reports, on `55dac041`, are
in each declaration's `reads-r4/`, mapped item by item in `reads-r4/DISPOSITIONS.txt`.

| declaration | reader | report sha256 | OPEN / PARTLY / NEW MAJOR |
|---|---|---|---|
| V1 | codex-school | `48cf90bfde7f7d374355744d0aa45de4d299443258ea4c7611d8ab9da8532fcc` | 0 / 2 / 3 |
| V1 | Grok | `5736f7f9a1b4f8ca42a307ccedb0b1557e020ad17c9d65ce98d7bd2d33d73b86` | 0 / 1 / 0 |
| Ascencio | codex-school | `70a9d3ed56566fdd2dd25b8be4e4952b7765ffb2591fa652d5fbf87ab55d4aa5` | 0 / 8 / 4 |
| Ascencio | Grok | `e507999d35097a9d00d43c5d8ea3482213535fbcdebd9c80740e17566043fcaa` | 0 / 2 / 1 |

Both Grok runs: rc 0, empty stderr, no "sandbox" line.

**Round 4's seven new MAJORs were answered after the last read, so the director read the fixes** (the diff
`55dac041..3149e0fc` of both declarations) and checked the code they cite at `3149e0fc`:
- **V1, the A1-A3 identity (C-EXACT).** C1 is no longer replayed on the patched column. Each row's pion count is
  recovered as n̂ = round((E_pre − E_post) / 0.00457) and tested bitwise through `shifted32`
  (`nd-unfolding/eavail139_patch.py:790`). The sha of n̂ must equal the receipt's `npip_as_read` sha (`npip_record`,
  `:778-781`). The constant is the exact per-pion shift `(139.57 − 135) / 1000` GeV in
  `nd-unfolding/eavail_pion_mass.py:9`. A2 is tied to A1 through MP-2's cast on all rows, the sentinels included, with
  the fields of `s5p_universe.check_alignment` (`nd-unfolding/s5p_universe.py:64-80`). A3 gets a histogram-level
  identity, labelled as such.
- **V1, error bars.** Any printed or plotted σ must equal √diag of the matrix its caption names.
- **Ascencio.**
  - the direct S1 → A2 row link;
  - a cell with W_off + W_in = 0 is excluded from H before any unfold output;
  - a zero q3 column's support is fixed pre-unfold from Σ w_truth, so C-JAC never changes H;
  - A_H is restricted to formed super-cells, all of whose constituents are in H;
  - C-LAT gets the zero-bin rule.

Every MAJOR is answered in the text, and the cited lines say what the text says they say.

## Rulings on the items left open

1. **Ascencio G3, the muon-inclusion variant:** it stays dropped, per the director's earlier ruling.
2. **The PDG table's identity:** binding 3 names its Review of Particle Physics edition, committed path and sha256,
   and the pre-pass refuses any other sha. That is accepted; binding 3 must carry all three.
3. **V1 C9, "tuple identity":** accepted. A tree without (`mc_run`, `mc_subrun`, `mc_nthEvtInFile`) is matched on the
   7-tuple alone. Its receipt must say "tuple identity", and the binding fixes which trees carry the key before any
   run.

## What this does not change

- EAVAIL139 binding 1's submit was refused locally on 2026-12-02 at 15:32Z (rc 3, an unfilled placeholder; receipts
  PR #1638). Its connect script is being fixed and re-bound under its own amendment. This record does not cover that.
- Ben's freeze on §1, the title and the abstract stands. Whether any EAVAIL139 result enters v1 is decided separately.
