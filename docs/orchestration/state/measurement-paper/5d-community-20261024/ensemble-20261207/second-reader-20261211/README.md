# ENSEMBLE second reader, §7 item 2 (limitation-resolver, 2026-12-11)

ENSEMBLE-DECLARATION.md §7 item 2 says: "a second reader re-derives the 16 cells and the published-grid projection
from the stored columns and the side files, by its own code."

`second_reader.py` does that for one class at a time. It reads the class manifest the class verifier reads (§7 item 6,
`class-verifier-20261209/`). It is local code with tests. Running it on the arrays is a separate step per class, with
its own fence and GO. Nothing here runs on NERSC.

    python3 -I -B second_reader.py --manifest M.tsv --expect-manifest-sha256 SHA --root DIR --kind A|B \
        --definition nd-unfolding/pv-ladder/readouts/h2_definition.json [--tables T.npz ...] [--verdicts-only] \
        --out record.json
    python3 -I -B test_second_reader.py                 # 49 tests
    python3 -I -B test_control_manifest.py              # 2 tests
    python3 -I -B mutants_second_reader.py              # 59 mutants; works on temporary copies only

Exit codes:
- **0:** every member passed.
- **1:** a member failed or was refused, or the class was refused. The record says which.
- **2:** the record file exists.

The record is written exclusively. Its summary line counts the members re-derived from rows and the side-only ones.

## What a PASS covers, and what it cannot

**Every member, (A) and (B).**
- **C-LINK, recomputed by this file's code.** The side file's `product_identity_sha256` equals the identity of the
  product's own bytes.
- **The 16 cells.** U16 on the side file's `union_xsec` equals U16 on the product's `xsec_flat`. The same holds for
  `union_xtrue` and `xtrue_flat`, where the product saves one.

**(A) members only (`scope: rows`).** The re-derivation runs from the table's rows and the stored column:
- the union histogram against the side file;
- the 16 cells against the product;
- the published 14 × 16 projection, and its 5D form per hadronic cell, against the side file's.

The column's identity fields are checked as well (C-ROW and C-LINK).

**(B) members (`scope: side-only`): the projection is not re-derived.**
- A (B) class stores no column, so a mass moved between the two pT slivers of one fine cell changes two published
  bins. It leaves the fine cell and the 16 cells unchanged.
- From the stored files alone, nothing can see it (read 1's BLOCK, confirmed). The writer's C-UNION (b) checks it at
  write time against the captured rows. The re-derivation needs those rows, which are not stored.
- So for (B), §7 item 2 as written cannot be met by any reader of the stored files. The record says `side-only`, and
  the summary line counts those members separately. This is a finding about the declaration, sent to the director.

**Invariant by construction: a constant factor on a column.** φ_f = xsec_flat_f · vol_f / Σ_{r∈f} w_r, so a column
scaled by any constant gives the same union. This is the declaration's own note under C-UNION (a). A column's scale is
checked by C-F and C-KEY at write time, against the captured unfolding. The stored files cannot check it.

**Class coverage is C-COMPLETE's.** A PASS covers the rows the manifest lists:
- `--kind` binds the class's columns: every row has one for (A), none for (B);
- a member name, or a file (by path or by sha256), named in two rows is refused;
- roster coverage is checked by the class verifier against the frozen roster, along with the member names and the
  done markers.

Run this reader on a manifest whose sha256 the class verifier has passed.

## Independence

The reader imports only the standard library and numpy. A test parses its imports. Another refuses `importlib`,
`__import__`, `exec(`, `eval(` and `sys.path` in its text. It uses none of these: `ensemble_common`, `s5e_trace`,
`s1_assemble`, `s5p_stage1_inspect`, `evw5d`, `ll5d_b`, `v2_f2d_grade`, `fd_1b_score` or the class verifier.

It takes its conventions from the declaration and from the stored files. A test checks each against the writers' code.
- **The grids.** The union pT edges are §3.3's list. Our pT edges are that list without 0.075/0.325/0.475, and
  MINERvA's are that list without 0.07/0.33/0.47. The other four axes are pinned in the file as the fine grid's
  (`FINE_REST`, equal to `s5p_stage1_inspect.FINE`). A side file with any other edge is refused, even if its
  edge digests match (read 1, MAJOR). Both grids must also hash to the side file's `fine_edges_sha256` and
  `union_edges_sha256` (per axis: the length as int64 LE, then the edges as float64 LE).
- **The binning.** Each bin is [lo, hi), except the last, which also holds its upper edge. This gives the same counts
  as `np.histogramdd` on both grids, and the same index as `s5e_trace.flat_index`.
- **The 16 cells.** Each fine cell goes by its centre into the one reporting cell whose `box` in `h2_definition.json`
  contains it. The definition must be `b6790761…`. The map, as int32 LE, must hash to the definition's own
  `fine_map_sha256_int32le`. A test checks that it equals `s1_assemble.fine_map`, and that U16 equals
  `s1_assemble.functional_matrix` applied to `xsec_flat`.
- **The union histogram** (§3.3): φ_f as above where xsec_flat_f ≠ 0, and 0 elsewhere. Then
  union_xsec_u = Σ_{r∈u} w_r φ_{f(r)} / vol_u. A cell with a value but no row weight is refused.
- **The estimator's good mask is not needed.** In `cell_factors`, `good_flat` only refuses a non-zero `xsec_flat`
  outside the mask (`ensemble_common.py:170`; the data writer passes it at `ensemble_data.py:870`). So φ is non-zero
  exactly where `xsec_flat` is, for any mask the writer accepts. Read 1 confirmed this.
- **The published projection:** integrate over the hadronic axes and over the union pT bins inside each published pT
  bin, then divide by ΔpT·Δp∥. A test checks it against `ensemble_common.project_pt_pz`, and another checks that the
  5D form integrates to it.
- **The product identity** (§5 C-LINK):
  - each non-meta array as JSON `[name, dtype, shape, byte length]`, then NUL and its bytes, in name order;
  - then `meta\0` and the meta, without the six §5 per-run fields, as compact sorted JSON.

  A test checks that it equals `ensemble_common.product_identity_sha256`, with nested and absent per-run fields. A
  product whose meta member is not `meta` (the period-truth writer's `meta_json`) would fail C-LINK here. No ENSEMBLE
  class writes one.
- **The class manifest** (`ensemble-class-manifest/2`) is read by this file's own parser. It checks:
  - the first two lines, and 13 tab-separated cells per row;
  - member names unique;
  - the product and side digests are 64 hex;
  - `column` and `column_sha256` are both `-` or both set;
  - each path is relative, with no `.`, `..` or empty component and no symlink at any level.

**Pins are checked on the parsed bytes.** Each file is read into memory once, hashed, and parsed from those bytes. A
file replaced between a hash and a parse is therefore caught (read 1, MAJOR). The same holds for a table: its
`table_sha256` comparison uses the digest of the bytes it was binned from.

**The bound.** A check passes when max |x/ref − 1| ≤ 1e-12 over elements where the reference is non-zero, and x is
exactly 0 wherever the reference is 0. This is the writers' form (`evw5d.max_rel`); read 1, MINOR, found that the
symmetric form passed a case at 1.00009e-12. The reference is always the writer's stored value: the product for the
16 cells, the side file for the union and the projections. 1e-12 is §5's C-UNION bound. φ re-sums to the fine cell for
any row weights, so the stored dtype does not enter the 16-cell comparisons.

## The checks

| check | what |
|---|---|
| `C-LINK side` | the side file's `product_identity_sha256` against the product's identity, recomputed here |
| `CELLS-16 side vs product` | U16(`union_xsec`) against U16(`xsec_flat`) |
| `CELLS-16 xtrue side vs product` | U16(`union_xtrue`) against U16(`xtrue_flat`). One saved without the other is refused (`ens_capture.py`'s rule). |
| `IDENTITY column` (A) | The column holds exactly `w` and `meta`. These must match: `n_rows` (meta, array, table); `entry_sha256` (`entry` as uint32 LE); `table_sha256` (the table's parsed bytes); `definition` (one of `135`, `139`, and the table's); `input_npz_sha256` (64 hex, and the table's); `dtype` (the array's); `product_identity_sha256` (the recomputed identity). A missing field fails. |
| `FINE-INDEX` (A) | this file's fine index of every table row, against the table's `fine_index`, exactly |
| `UNION-ROWS rows vs side` (A) | the union re-derived from the rows and the column, against `union_xsec`, per cell |
| `CELLS-16 rows vs product` (A) | U16 of the re-derived union against U16(`xsec_flat`) |
| `PUBLISHED-2D rows vs side` (A) | the 14 × 16 projection of the re-derived union, against the side file's |
| `PUBLISHED-5D rows vs side` (A) | the same, per hadronic cell |

**The record**, per member, keeps:
- the inputs with the sha256 of their parsed bytes;
- every check, with `max_rel`, `rtol` and `n_nonzero`;
- `scope`;
- the 16 cells (product, side and rows);
- the 14 × 16 projections (side and rows).

`--verdicts-only` drops the two value blocks and keeps everything else. It is for a run on results whose values are
not to be committed. A test checks that the record is otherwise identical.

## The positive control on real data (proposed; needs a GO)

`make_control_manifest.py` builds `control-manifest-A.tsv`, `control-manifest-B.tsv` and `control-fetch.sha256`. It
uses only the committed pilot-c submit fetch receipt (`../pilot-c-run-20261209/submit-fetch-20261210T093229Z/s.out`),
whose sha256 listing names every file. They cover the 8 main-pass attempts of jobs 62947820 / 62947821, each verified
PASS there:
- (A): `m1-float32`, `m1-float64`, `m2-float32`, `m3-float32`, `m4-float32`;
- (B): `m5`, `m6`, `m7`;
- 22 files in all, with the one shared table `of_inputs_5d.table.npz`.

`test_control_manifest.py` checks that the committed files are exactly the generator's output, and that the reader
parses them.

How they would be read (a fetch to the laptop, or a CPU job), and whether real-data values may enter a committed
record, are the director's to decide. The default is `--verdicts-only`.

## Tests and mutants

**The fixtures.** They are written with the writers' own code: `ensemble_common.union_histogram` with
`s5e_trace.flat_index` on the real fine grid (65,856 cells; union 79,968). The product identity comes from
`ensemble_common.product_identity_sha256`. The rows are spread over the grid. Some sit exactly on interior edges, on
the sliver edges and on each axis's last edge.

**The positive controls** each name the checks they must fail, and no others:
- a δ moved between two slivers fails `UNION-ROWS` and both `PUBLISHED`;
- a changed side cell, or a changed product cell, fails the 16 cells;
- a wrong `fine_index` fails `FINE-INDEX` alone;
- each identity field fails `IDENTITY column` alone;
- a changed product meta fails C-LINK, and a changed per-run field does not;
- a moved fine edge with matching digests is refused;
- a pin that is not the parsed bytes is refused.

**The class tests** cover:
- two (A) members with different products on one table (read once), and a (B) class with its scope;
- `--kind` binding the columns, a name or a file named twice, a missing table;
- paths through `..`, absolute, empty or symlinked components;
- the manifest digest, its form and a reordered header;
- an existing `--out`, and `--verdicts-only`.

**The mutation harness.** `mutants_second_reader.py` copies the reader and its tests into a fresh temporary directory
per mutant, so the package files are never edited. Each pattern must occur exactly once, and the baseline must run
exactly 49 tests and pass. The receipts are committed beside this file, named by the commit they ran at.

## Read 1 (codex-school2, gpt-6.2-sol, high; 2026-12-11, at `a6d1ea4e`)

This is my restatement, not the reviewer's wording.
- **BLOCK** (side-only projection): confirmed. It cannot be fixed from stored files. The record now says
  `side-only`, and the finding goes to the director (above).
- **MAJOR** (a moved fine edge passed): fixed by pinning the four other axes.
- **MAJOR** (class coverage): `--kind`, and duplicate names and files, are refused here. Roster coverage stays with
  C-COMPLETE.
- **MAJOR** (hash and parse could see different bytes): fixed by parsing the hashed bytes.
- **MAJOR** (wrong operands agreed):
  - absent identity fields now fail;
  - `definition` must be one of the two declared;
  - C-LINK is recomputed from the product.

  A constant column scale stays invariant by construction (above). A truth coordinate changed together with every
  pin is outside a re-derivation: the chain's anchors are the manifest's sha256 and the class verifier's.
- **MINOR** (the tolerance form): fixed. The bound now uses the writers' reference-relative form.
- **NOTE:** the conventions, the map, the digests and the good-mask argument agree. The 33M-row case is the positive
  control's job.
