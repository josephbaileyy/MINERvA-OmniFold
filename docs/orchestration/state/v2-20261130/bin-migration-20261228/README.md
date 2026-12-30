# Purity and stability in the fine bins, at 139.57 MeV

**Simulation only.** Asked for by director-note on 28 December 2026; run once the same day by ibu-chi, on the director's yes. The output was committed before anyone read it.

- **Program:** `nd-unfolding/pv-ladder/bin_migration_139.py`, sha256 `5e6157c1272bf97cc3145477bd43271b730098ab2a06326ee6342fd4171e1e46`. Its head explains the definitions, the weights and the support rule.
- **Input:** version 2's event file, sha256 `3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f`; five simulated arrays.
- **Output:** `bin_migration_139.json`, sha256 `d232cebea383e4d8f2ecb8f72dacb8e82e9eff8f886ef45fcd87c987ac95ea03`.
- **Control:** the sixteen regions' purity and stability equal the committed ones (`../sec2-139-20261223/sec2_counts_139.json`), relative 1e-9.
- **To compare grids,** use the `in_regions` rows: there all grids see the same part of the range. `overall` and the median over bins with at least 10 effective simulated events answer different questions; give both.
- **Still to come:** the recalculation by a second lane, before a number goes into the note.
