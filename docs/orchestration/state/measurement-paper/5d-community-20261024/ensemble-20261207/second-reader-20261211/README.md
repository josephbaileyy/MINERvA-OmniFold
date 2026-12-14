# ENSEMBLE second reader, §7 item 2 (limitation-resolver, 2026-12-11)

ENSEMBLE-DECLARATION.md §7 item 2, revision 4.7, says: "a second reader re-derives the 16 cells and the
published-grid projection from the stored columns and the side files, by its own code." It applies this to the (A)
classes. For (B) members it asks for the 16 cells and fine-cell sums, plus the writer's attested C-UNION (b). This PR
drafts that erratum; it binds at the director's merge.

`second_reader.py` does this for one class at a time. It reads the class manifest the class verifier reads (§7 item 6,
`class-verifier-20261209/`). It is local code with tests. Running it on the arrays is a separate step per class, with
its own fence and GO.

    python3 -I -B second_reader.py --manifest M.tsv --expect-manifest-sha256 SHA --root DIR --kind A|B \
        --definition nd-unfolding/pv-ladder/readouts/h2_definition.json [--tables T.npz ...] [--verdicts-only] \
        --out record.json
    python3 -I -B test_second_reader.py                 # 57 tests
    python3 -I -B test_control_manifest.py              # 5 tests
    python3 -I -B mutants_second_reader.py              # 88 mutants; works on temporary copies only

Exit codes:
- **0:** every member passed.
- **1:** a member failed or was refused, or the class was refused. The record says which.
- **2:** the record file exists.

The record is written exclusively. Its summary line counts the members re-derived from rows and the side-only ones.

**The summary line.** It reads `second reader: PASS|FAIL <k> of <n> members (<r> re-derived from rows, <s> side-only)`.
When `<s>` is at least 1, `: 16 cells re-derived, C-UNION(b) attested by writer, not re-derived` follows `side-only`,
because that clause describes the side-only members. Before 2026-12-11 the clause printed even when `<s>` was 0. The
universes run's line (`../verify-arrays-run-20261211/fetch-20261211T141704Z/s.out:13`, reader sha256 `234fff20…`)
therefore reads as if C-UNION (b) were only attested. It was not: all 175 members are `scope: rows`, with the
published projections re-derived. The director's ruling and the evidence are in
`../verify-arrays-run-20261211/second-reader-verdict-20261211.txt`. Two mutants pin the clause both ways.

## What a PASS covers, and what it cannot

**Every member, (A) and (B):**
- **C-LINK, recomputed by this file's code.** The side file's `product_identity_sha256` equals the identity of the
  product's own bytes. Two rows of one class with the same identity fail the second.
- **The fine cells, from the stored pair** (C-UNION (a)'s content). For each fine cell, the side file's union integral
  summed over the cell equals `xsec_flat · vol`. The same holds for `union_xtrue` and `xtrue_flat`.
- **The 16 cells.** U16 on the side file's union equals U16 on the product's `xsec_flat`. The same holds for xtrue.

**(A) members only (`scope: rows`).** The re-derivation runs from the table's rows and the stored column:
- the union histogram against the side file;
- the 16 cells against the product;
- the published 14 × 16 projection, and its 5D form per hadronic cell, against the side file's.

The column's identity fields are checked as well (below).

**(B) members (`scope: side-only`): the projection is not re-derived** (the director's ruling, 2026-12-11).
- A (B) class stores no column. A mass moved between the two pT slivers of one fine cell changes two published bins.
  It leaves the product and every fine-cell sum unchanged.
- No reader of the stored files can see it. The writer's C-UNION (b) checks it at write time, against the captured
  rows.
- So for each (B) member the reader reports `C-UNION(b) attested by writer, not re-derived`. It reads that verdict
  from the member's committed files, following this chain:
  - the manifest's `done` marker, at `done_sha256`, must be an `ensemble-capture/1` marker with verdict PASS;
  - its `run_record` must be at the marker's own digest for it, an `ensemble-run/1` record with verdict PASS;
  - exactly one `side_files` entry must name this member's product sha256 and side sha256, with the
    `product_identity_sha256` recomputed here;
  - in that entry, `controls.result_union_b` must pass, and `truth_union_b` must pass exactly when the side file has
    a `union_xtrue`.
- The record keeps the writer's `max_rel` values, with `attested_by: writer` and `re_derived: false`.

**Invariant by construction: a constant factor on a column.** φ_f = xsec_flat_f · vol_f / Σ_{r∈f} w_r, so a column
scaled by any constant gives the same union. This is the declaration's own note under C-UNION (a). C-F and C-KEY check
a column's scale at write time, against the captured unfolding.

**Class coverage is C-COMPLETE's.** A PASS covers the rows the manifest lists:
- `--kind` binds the class's columns: every row has one for (A), none for (B);
- a member name, or a file (by path or by sha256), named in two rows is refused;
- a product identity named in two rows fails the second;
- the class verifier checks roster coverage against the frozen roster.

Run this reader on a manifest whose sha256 the class verifier has passed.

## Independence

The reader imports only the standard library and numpy. A test parses its imports, and another refuses `importlib`,
`__import__`, `exec(`, `eval(` and `sys.path` in its text. It uses none of these: `ensemble_common`, `s5e_trace`,
`s1_assemble`, `s5p_stage1_inspect`, `evw5d`, `ll5d_b`, `v2_f2d_grade`, `fd_1b_score` or the class verifier.

It takes its conventions from the declaration and from the stored files. A test checks each against the writers' code.
- **The grids.** The union pT edges are §3.3's list. Our pT edges are that list without 0.075/0.325/0.475, and
  MINERvA's are that list without 0.07/0.33/0.47. The four other axes are pinned in the file as `FINE_REST`, equal to
  `s5p_stage1_inspect.FINE`. Both grids must also hash to the side file's recorded digests.
- **The binning.** Each bin is [lo, hi), except the last, which also holds its upper edge. This gives the same counts
  as `np.histogramdd`, and the same index as `s5e_trace.flat_index`.
- **The 16 cells.** Each fine cell goes by its centre into the reporting cell whose `box` in `h2_definition.json`
  (`b6790761…`) contains it. The map must hash to the definition's own `fine_map_sha256_int32le`. It equals
  `s1_assemble.fine_map`, and U16 equals `s1_assemble.functional_matrix`.
- **The union histogram** (§3.3): φ_f as above where xsec_flat_f ≠ 0, and 0 elsewhere. Then
  union_xsec_u = Σ_{r∈u} w_r φ_{f(r)} / vol_u.
- **The estimator's good mask is not needed.** `good_flat` only refuses a non-zero `xsec_flat` outside the mask
  (`ensemble_common.py:170`). So φ is non-zero exactly where `xsec_flat` is. Read 1 confirmed this.
- **The published projection** equals `ensemble_common.project_pt_pz`, and its 5D form integrates to it.
- **The product identity** follows §5 C-LINK: the non-meta arrays in name order, then the meta without the six
  per-run fields. It equals `ensemble_common.product_identity_sha256`.
- **The class manifest** (`ensemble-class-manifest/2`) is read by this file's own parser.

**Each file is read once, hashed, and parsed from those bytes.** That applies to the side file, the product, the
column, the table, the H2 definition, the done marker and the run record. The record carries the digests of the
parsed bytes. A table is found by the column's `table_sha256`, and one whose parsed bytes differ is refused.

**The bound.** A check passes when max |x/ref − 1| ≤ 1e-12 where the reference is non-zero, and x is exactly 0
wherever it is 0 (the writers' `evw5d.max_rel`).
- For the fine cells and the 16 cells, the reference is the product.
- For the union, the reference is the side file.
- For the projections, the reference is the row-derived one, as in the writer's C-UNION (b), which compares the
  projected side against the direct rows.

## The checks

| check | what |
|---|---|
| `C-LINK side` | the side file's `product_identity_sha256` against the product's identity, recomputed |
| `FINE-CELLS side vs product` | the union integral summed per fine cell against `xsec_flat · vol` (and the xtrue pair) |
| `CELLS-16 side vs product` | U16 of the side file's union against U16 of `xsec_flat` (and the xtrue pair) |
| `C-UNION(b) attested by writer, not re-derived` (B) | the chain above: done marker, run record, the one entry, its verdicts |
| `IDENTITY column` (A) | The column holds exactly `w` and `meta`. Against the table: `n_rows`, `entry_sha256`, `definition` (`135` or `139`), `input_npz_sha256` (64 hex), `dtype`, `product_identity_sha256` (recomputed). Against the side file's header: `table_sha256`, `input_npz_sha256`, `definition`. The table's own header against its rows: `n_rows`, `entry_sha256`, and `edges_sha256` (the fine grid). A missing field fails. |
| `FINE-INDEX` (A) | this file's fine index of every table row against the table's `fine_index`, exactly |
| `UNION-ROWS rows vs side` (A) | the union re-derived from the rows and the column, against the side file's |
| `CELLS-16 rows vs product` (A) | U16 of the re-derived union against U16 of `xsec_flat` |
| `PUBLISHED-2D rows vs side`, `PUBLISHED-5D rows vs side` (A) | the projections of the side file's union against those of the re-derived one |

**The record**, per member, keeps:
- the inputs, with their parsed digests;
- every check, with `max_rel`, `rtol` and `n_nonzero`;
- `scope`;
- the 16 cells and the 14 × 16 projections.

`--verdicts-only` drops the values and keeps everything else; a test checks that the record is otherwise identical.
The director ruled this the posture for real-data results: no cross-section value goes into a committed record.

## The positive control on real data (the director's D3 ruling, 2026-12-11)

`make_control_manifest.py` builds `control-manifest-A.tsv`, `control-manifest-B.tsv` and `control-fetch.sha256`. It
uses only the committed pilot-c submit fetch receipt (`../pilot-c-run-20261209/submit-fetch-20261210T093229Z/s.out`),
whose sha256 listing names every file. They cover the 8 main-pass attempts of jobs 62947820 / 62947821, each verified
PASS there:
- (A): `m1-float32`, `m1-float64`, `m2-float32`, `m3-float32`, `m4-float32`;
- (B): `m5`, `m6`, `m7`, each with its done marker and run record;
- 28 files in all, with the one shared table `of_inputs_5d.table.npz`, about 2.1 GB.

`fetch_control.sh <GO sha> <cov2d window token> [--check-only]` runs these gates:
- this file's sha against the GO;
- the pins of the list, the two manifests and the reader;
- the held cov2d window;
- the NERSC cert, with at least the wall time plus 900 s left;
- at least 20 GB free under `~/lr-data`;
- the list's 28 plain relative paths, the table among them.

Then it makes ONE attached connect to saul, with no ssh config file. That connect streams the 28 files by `tar` into
a new `~/lr-data/s72-control-<UTC>/`, outside the repo. Every file is checked against its committed sha256, and no
extra file may arrive. The reader then runs `--kind A` with the table and `--kind B`, both `--verdicts-only`, and the
fetched copy is deleted. `control-run-<UTC>/` in this directory gets the gates, the remote command, the rcs, the
verification, both reader outputs, both records and the cleanup line. It is committed before it is read.

`test_control_manifest.py` checks:
- the committed manifests and list are exactly the generator's output, and the reader parses them;
- the script's pins are the committed files, and its count is the list's;
- a wrong GO sha is refused.

`fetch_control.sh`'s `READER_SHA` follows the committed reader. The control run used reader sha256 `234fff20…` under
GO sha `b5d51a88…` (`control-run-20261211T033212Z/gates.txt`); the summary-line fix re-pinned it. A rerun needs a
new GO.

A `--check-only` run with the real sha stopped at the window gate (exit 3), before any connect. The run itself needs
cov2d's fence on the 28 read paths and the director's GO.

**The run (2026-12-11).**
- **Authorization and setup:**
  - GO DIR-GO-S72CONTROL-20261211, at M `6a031bd6` (#2017);
  - cov2d's fence `cb040979`, window `ACK-COV2D-S72CTRL-20261211T033152Z`.
- **The fetch, `control-run-20261211T033212Z/`, committed unread at `c3c0d071`:**
  - one connect, 03:32:12–03:34:43Z;
  - ssh rc 0, tar rc 0;
  - 28 of 28 files verified, none extra;
  - the fetched copy removed.
- **(B): PASS 3 of 3, side-only.**
  - m5, m6 and m7 pass the 16 cells, the fine cells, C-LINK and the writer's attested C-UNION (b).
  - Their worst max_rel is 3.0e-14.
- **(A): 4 of 5 pass, re-derived from rows.**
  - m1-float32, m2, m3 and m4 pass all 9 checks. Their worst max_rel is 2.3e-14, against 1e-12.
  - m1-float64 is refused: "its product identity e6d9434e… is also member m1-float32's".
- **Why m1-float64 was refused.** The two m1 attempts unfold the same product and differ only in the stored
  column's dtype, so their C-LINK identity is equal. The reader's duplicate-identity rule (read 2) correctly refuses
  the second row of one class. The error is this control manifest's: it put two attempts of one member in one class.
  So the float64 column was not re-derived on real data. The tests' fixture columns are float32 too.

## Tests and mutants

**The fixtures.** They are written with the writers' own code (`ensemble_common.union_histogram` with
`s5e_trace.flat_index` on the real grids; `ensemble_common.product_identity_sha256`). They also carry the writers'
header fields. A (B) member gets a done marker and run record shaped like pilot-c's: `ensemble-capture/1`,
`ensemble-run/1`, `side_files[].controls.result_union_b`/`truth_union_b`.

**The positive controls** each name the checks they must fail, and no others:
- a δ moved between two slivers fails `UNION-ROWS` and both `PUBLISHED`;
- a δ moved between two fine cells of one reporting cell fails `FINE-CELLS` alone, in side-only mode, for xsec and
  for xtrue;
- a changed product cell fails the fine cells, the 16 cells and the rows;
- a float64 column passes every check, its weights being ones a float32 cast changes. It is the only test that kills the
  mutant reading the column at float32. Pilot-c's m1-float64 was refused on real data as a duplicate identity, so this
  fixture is its precision check. Every production class writes float32:
  - `ENSEMBLE-DECLARATION.md:416` ("dtype: float32 (Joseph)");
  - `arrays-a-20261210/make_arrays_a_tables.py:48` (`DTYPE = "float32"`; 175 of 175 `--dtype` rows in
    `tables/arrays-a-universes.json`);
  - the one in `final-members-20261210/tables/period-members.json`;
  - the writer's default (`nd-unfolding/ensemble/ensemble_data.py:1201`).
  Only the pilot tables have a float64 row;
- each identity, side-header and table-header field fails `IDENTITY column` alone;
- each attested field (done verdict, run verdict, identity, result verdict, truth verdict) fails the attestation
  alone.

**The refusals:**
- the attestation chain: a wrong done digest, a wrong run-record digest, zero or two matching entries, a repeated JSON
  key, wrong schemas, a (B) row without a done marker;
- a moved fine edge with matching digests;
- a pin that is not the parsed bytes;
- a table found under a wrong key;
- a duplicate name, file or product identity.

**The mutation harness.** `mutants_second_reader.py` copies the reader and its tests into a fresh temporary directory
per mutant, so the package files are never edited. Each pattern must occur exactly once, and the baseline must run
exactly 57 tests. The receipts are committed beside this file, named by the commit they ran at.

## Reads (codex-school2, gpt-6.2-sol, high)

This is my restatement, not the reviewers' wording.

**Read 1, at `a6d1ea4e`:**
- **BLOCK** (a (B) projection is not re-derivable): confirmed, and ruled by the director. It became the attestation
  and erratum above.
- **MAJORs:**
  - a moved fine edge: fixed, the axes are pinned;
  - class coverage: fixed by `--kind` and duplicate refusal, with the roster left to C-COMPLETE;
  - the hash and the parse could see different bytes: fixed, the hashed bytes are parsed;
  - absent identity fields compared equal: fixed;
  - C-LINK was taken on trust: fixed, it is recomputed here.
- **MINOR** (the tolerance form): fixed.

**Read 2, at `31e91ea1`:**
- **BLOCK, second half:** side-only compared only the 16 cells, though the stored pair can be compared per fine
  cell. Fixed: `FINE-CELLS`, for every member.
- **MAJOR** (C-ROW incomplete): fixed. The column and table are bound to the side file's header, and the table's own
  header is checked against its rows.
- **MAJOR** (a duplicate product identity): fixed; the second row fails.
- **MINOR** (recorded digests from second reads): fixed; every recorded digest is of the parsed bytes.
- **MINOR** (the projection reference): fixed; the rows are the reference.
- **NOTE:** the control manifests match the receipt. At 33M rows the peak is about 6 GB, which fits on the laptop.
