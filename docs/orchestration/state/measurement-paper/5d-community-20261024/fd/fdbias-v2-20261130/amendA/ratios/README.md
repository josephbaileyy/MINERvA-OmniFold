# FDBIAS Amendment A: committed ratio files not otherwise in the tree (package v2.3 draft; NOT BOUND)

**By** limitation-resolver, 2026-12-04, under the director's rulings of 2026-12-04 on the closure_nuwro dispatch:
"(b) The stable path amendA/ratios/L-5D-PV/nuwro.json, with the three-way pin test you describe."

| file | sha256 | source |
|---|---|---|
| `L-5D-PV/nuwro.json` | `38e47eb6b6ac63f6657022ae0cc5a2b5eaffc6a2e503735ce7222275771fea6e` | closure_nuwro's ratio. The same git blob (`f5be6ed5`) as `../closure-fetch/run-1/out-cnf.GuD9MD/nuwro.json`, from the closure fetch's run 1 (VALID PASS, record `7409cfe0`). |

The path mirrors the name in `nd-unfolding/pv-ladder/prep-SHA256SUMS` (line 25, `./ratios/L-5D-PV/nuwro.json`).
Its sha256 is checked against three independent records by `../manifest/make_ratio_manifest.py` (v2.3) before the
manifest names it:
1. `nd-unfolding/fd_f0_regrade.py`, `RATIO["closure_nuwro"]`;
2. `nd-unfolding/pv-ladder/prep-SHA256SUMS`, the `./ratios/L-5D-PV/nuwro.json` line (the producer's sums);
3. the fetch record's `SHA256SUMS`, the `nuwro.json` line.

The file has schema `pvl-ratio/1`. In package v2.3 (not bound yet), adapter (iii) weights it (`../adapters/adapter_iii.py`)
and A0-L v2.3 classifies it ADAPTER-III (`../a0l/a0l.py`); fd_1b_toys itself has no route for it.
