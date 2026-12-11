# ENSEMBLE second reader, §7 item 2 (limitation-resolver, 2026-12-11)

ENSEMBLE-DECLARATION.md §7 item 2: "a second reader re-derives the 16 cells and the published-grid projection from
the stored columns and the side files, by its own code." `second_reader.py` does that for one class at a time, from
the class manifest the class verifier reads (§7 item 6, `class-verifier-20261209/`). It is local code with tests.
Running it on the arrays is a separate launch package per class, with its own fence and GO; nothing here runs on NERSC.

    python3 -I -B second_reader.py --manifest M.tsv --expect-manifest-sha256 SHA --root DIR \
        --definition nd-unfolding/pv-ladder/readouts/h2_definition.json [--tables T.npz ...] --out record.json
    python3 -I -B test_second_reader.py                 # 36 tests
    python3 -I -B mutants_second_reader.py              # 46 mutants; works on temporary copies only

Exit 0: every member passed. 1: a member failed or was refused, or the class was refused; the record says which.
2: the record file exists. The record is written exclusively.

## Independence

The reader imports only the standard library and numpy. A test parses its imports, and another refuses `importlib`,
`__import__`, `exec(`, `eval(` and `sys.path` in its text. It does not use `ensemble_common`, `s5e_trace`,
`s1_assemble`, `s5p_stage1_inspect`, `evw5d`, `ll5d_b`, `v2_f2d_grade`, `fd_1b_score` or the class verifier. It takes
each convention from the declaration or from the stored files:

- **The grids.** The union pT edges are §3.3's list, written out in the file. Our pT edges are that list without
  0.075/0.325/0.475, and MINERvA's are that list without 0.07/0.33/0.47. The other four axes are the side file's own
  `union_edges_1..4`. Both grids must hash to the side file's `fine_edges_sha256` and `union_edges_sha256`. The hash is
  re-implemented here: per axis, the length as int64 LE, then the edges as float64 LE.
- **The binning.** Each bin is [lo, hi), except the last, which also holds its upper edge. The tests check that this
  gives the same counts as `np.histogramdd` on both grids, and the same index as `s5e_trace.flat_index`.
- **The 16 cells.** Each fine cell goes by its centre into the one reporting cell whose `box` in `h2_definition.json`
  contains it. The definition must be `b6790761…` (`s1_assemble.DEFINITION_SHA256`). The map, as int32 LE, must hash
  to the definition's own `fine_map_sha256_int32le`. A test checks that it equals `s1_assemble.fine_map`, and that U16
  equals `s1_assemble.functional_matrix` applied to `xsec_flat`.
- **The union histogram** (§3.3): φ_f = xsec_flat_f · vol_f / Σ_{r∈f} w_r where xsec_flat_f ≠ 0, and 0 elsewhere.
  union_xsec_u = Σ_{r∈u} w_r φ_{f(r)} / vol_u. A cell with a value but no row weight is refused.
- **The published projection:** the union density is integrated over the three hadronic axes and over the union pT
  bins inside each published pT bin, then divided by ΔpT·Δp∥ (14 × 16). A test checks it against
  `ensemble_common.project_pt_pz`. The per-hadronic-cell 5D grid on the published pT edges (14 × 16 × 7 × 7 × 6) is
  also compared. A test checks that it integrates to the 2D projection.
- **The class manifest** (`ensemble-class-manifest/2`) is read by this file's own parser: the first two lines, 13
  tab-separated cells per row, members unique, the product and side digests 64 hex, `column` and `column_sha256`
  both `-` or both set. Every path must be relative, with no `.`, `..` or empty component and no symlink at any
  level. Every file is hashed and compared with the manifest's sha256 before it is read. The manifest's own sha256 is
  required.

**The estimator's good mask is not needed.** The data writer passes `good_flat=maps["good"]` to `union_histogram`
(`ensemble_data.py:864,870`). In `cell_factors` (`ensemble_common.py:155-176`), `good_flat` is used only to refuse a
non-zero `xsec_flat` outside the mask (`:170`). φ is non-zero exactly where `xsec_flat` is. So the reader's rule
(φ_f ≠ 0 iff xsec_flat_f ≠ 0) gives the writer's union for any good mask the writer accepts.

## What it checks, per member

| check | what | bound |
|---|---|---|
| `IDENTITY column` | The column holds exactly `w` and `meta`. These must match: `n_rows` (meta, array and table); `entry_sha256` (the table's `entry` as uint32 LE); `table_sha256` (the table file); `definition` and `input_npz_sha256` (the table's meta); `dtype` (the array's); `product_identity_sha256` (the side file's). | equal |
| `FINE-INDEX` | This file's fine index of every table row against the table's `fine_index` | exact |
| `UNION-ROWS rows vs side` | the union histogram re-derived from the table's rows and the stored column, against the side file's `union_xsec` | 1e-12 rel per cell |
| `CELLS-16 side vs product` | U16 on the side file's `union_xsec` against U16 on the product's `xsec_flat` | 1e-12 rel |
| `CELLS-16 rows vs product` | U16 on the re-derived union against U16 on `xsec_flat` | 1e-12 rel |
| `CELLS-16 xtrue side vs product` | the same for `union_xtrue` and `xtrue_flat`, where the product saves one; one without the other is refused (`ens_capture.py`'s rule) | 1e-12 rel |
| `PUBLISHED-2D rows vs side` | the 14 × 16 projection from the re-derived union against the side file's | 1e-12 rel per bin |
| `PUBLISHED-5D rows vs side` | the same, per hadronic cell | 1e-12 rel per bin |

Without a column (a (B) member, `column` `-`), only the side-file checks run: CELLS-16 and its xtrue pair. A
column's table is found among `--tables` by the column's `table_sha256`. Each table is read, hashed and binned once
per class and shared by every member on it.

The relative difference is |a − b| / max(|a|, |b|) over elements where either is non-zero. A non-finite value or a
shape difference fails. 1e-12 is §5's C-UNION bound. The 16-cell comparisons sit well inside §5's C-F float32 bound
(1e-9): φ re-sums to the fine cell for any row weights, so the stored dtype does not enter them.

The record keeps, per member: the input paths and sha256; every check with its `max_rel`, `rtol` and `n_nonzero`; the
16 cells from the product, the side file and the rows; and the 14 × 16 projections from the side file and the rows.
Later comparisons can read the projections from it.

**Not here, by design.** C-LINK's recomputation of `product_identity_sha256` from the product, C-COMPLETE and
C-REPEAT belong to the class verifier (§7 item 6). C-KEY's ordered association and C-F against the captured
unfolding need the capture, so they belong to the writer. This reader compares the column's and the side file's
identity with each other and does not recompute it.

## Tests and mutants

The fixtures are written with the writers' own code: `ensemble_common.union_histogram` with `s5e_trace.flat_index` on
the real fine grid (65,856 cells; union 79,968). The rows are spread over the grid, and some sit exactly on interior
edges, on the sliver edges 0.075/0.325/0.475 and 0.07/0.33/0.47, and on each axis's last edge. The positive controls
each name the checks they must fail and no others:
- a δ moved between the two pT slivers of one fine cell fails `UNION-ROWS` and both `PUBLISHED`, and leaves the 16 cells;
- a changed side cell or product cell fails `CELLS-16 side vs product`;
- a wrong table `fine_index` fails `FINE-INDEX` alone;
- each identity field fails `IDENTITY column` alone;
- a changed weight in a sliver fails `UNION-ROWS`.

The class tests use two (A) members with different products on one table (read once), and one side-only row. They
cover: a missing table, a file whose sha256 is not the manifest's, paths through `..`, absolute or empty components or
a symlink, the manifest digest, the manifest's form, a reordered header, and an existing `--out`.

`mutants_second_reader.py` copies the reader and the tests into a fresh temporary directory per mutant. It never
edits these files. Each pattern must occur exactly once, and the baseline must run exactly 36 tests and pass.
The receipts, run at `2ee94ca3` with the code unchanged since: `tests-at-2ee94ca3.txt` (36 tests, OK) and
`mutation-at-2ee94ca3.txt` (46 of 46 killed).
