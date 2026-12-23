# v2's central value: the DECLARED row (DEF 139)

Owner: limitation-resolver, 2026-12-22, under DIR-RULING-CENTRAL139-1222 (the director). It uses committed records only:
no NERSC, no new run. `check_central139.py` re-derives every fact below from committed bytes; its output is
`check-20261222.txt`.

**The row.** v2's central value is member **r1** of the reference-free leg's submit
(`../refree-leg-20261210/`, verdict PASS 2026-12-11, `receipts/submit-verdict-20261211.txt`):

| field | value |
|---|---|
| member | `data_b-_j-`, class `central (CV) result`, definition 139 |
| run | main 63016699 on nid008209; repeat 63016700 on nid008596 |
| place | `/pscratch/sd/j/josephrb/ensemble-refree-leg-20261211/main/r1/` |
| product | `product/data_b-_j-.npz` `91a5ae1c6ac21fc493d3b05c6e819797874d82c70584dcbf97763c737c832365` |
| column | `product/ensemble-columns/data_b-_j-.w.npz` `db5882b8e6c20e6b36ee62fde9845341374f8a79b062975aea715944800b1bb5` |
| union side file | `product/ensemble-union/data_b-_j-.union.npz` `72568b595bf1690927a43d725b6acce44bd3456c27e14df75015113bf68fad16` |
| run record | `run.json` `30f564ee0c891ce68fb35cd3c82fd43b054f3154a2a7f86e65201516e1b0f8b9` |

A readout that combines the central with set A 139 cites this row (`../arrays-a-20261210/README.md`, "The central").

## The director's four conditions

1. **Inputs: holds.** r1 read exactly two data files, `of_inputs_5d_v2.npz` (`3fcf34c2…`) and U-A lane 4's
   `bkg_dump.npz` (`d1ea28f5…`). They are the two that the setA139 table generator reads, at the same pins
   (`../inputs-139-20261211/inputs-139.json`). The setA139 table itself is not built yet, so check it against this row
   when it lands.
2. **No `w_truth_comp` key in the npz: holds, by derivation.** No committed record lists the npz's keys directly.
   - The npz's write receipt names its source, `of_inputs_5d.npz` (`07fccc1a…`), and the committed patcher that wrote it.
     That patcher writes the source's keys, replaces `MCgen` and `denom_nd`, and adds two marker keys. None is
     `w_truth_comp`.
   - The source's digest was committed on 2026-09-24. The key name first appears in this repository on 2026-12-11, in
     the KNOWN_ISSUES 113 fix (`3c784efc`). A file with that digest was therefore fixed before the name was coined.
   - The key could not have affected r1 in any case: the name occurs in none of the 11 files r1 ran, and
     `s5c_unfold.load_inputs` there reads a fixed list of keys.
3. **Executed code: holds.** All 11 files in r1's `run.json` equal `abdc88c5`'s, file by file. The repeat ran the same 11.
4. **Products: holds.** The digests above agree in the done marker, `SHA256SUMS` and the fetch's re-hash of the files
   on disk. The column and the union side file are bit-identical on the two nodes. C-BIND passes against U-A's central
   (`5beac1b5…`).

## Declared difference from set A 139

Set A 139 will run at the KNOWN_ISSUES 113 fixed producer `1a087925`, and the central ran at `abdc88c5`. Of the 11
executed files, three differ: `s5c_pseudo.py`, `s5c_unfold.py` and `s5n_pseudo.py`. The fix makes a bootstrap replica keep
the un-resampled truth weights for its completeness. The central is not a replica, and an input without the key takes the
old path (`3c784efc`'s message; its synthetic test finds the central bit-identical). This row was not re-run at `1a087925`.

This record submits nothing and changes no product. It says nothing about the central's agreement with the DEF 135 result.

## Class report (eav139, 2026-12-22)

`class-verify-20261222T111355Z/` holds the class manifest, the witness table and the report of the class
`central (CV) result` at definition 139:

`CENTRAL139 PASS: C-COMPLETE 1/1, C-REPEAT PASS (1 witness compared); main on nid008209, repeat on nid008596`

- **Program:** `../class-verifier-20261209/class_verify_central139.py`, sha256
  `5d5aeaac130df1a49e6a131e588b1c8ed38cca28e63ada7a76d6ee4bef168e1a`, from a clean clone of
  `34a1445f3072e9a8c6961606414e9c39b08e626a` (#2605).
- **Report:** `class-verify.json.txt`, sha256 `ab499e1a11b50350eb2ce667b4e727566f817a6728b2fe5e9d322c4a1bf43ebe`.
  **Manifest:** `class-manifest.tsv`, sha256 `11f4ce03f5481f5a037216bbb361ab753a78202d5f2b7c93c83b2071674a15c3`.
- **Inputs:** the column and side file from the copy `central-20261222T053427Z`, the repeat's product from
  `dnrepeat-20261222T095825Z`, and the main product from the committed `../cmodel139-20261222` fetch. The program takes
  each only at the sha256 its own run recorded.
- **Limit:** the repeat's side file and column were not copied home. The main run's copies stand in for them, because
  both runs recorded the same sha256s. The repeat's product is its own file, and it was compared.
- **File name (CLASS-REPORT-TXT-1222, the director, 2026-12-22):** the report is committed as `.json.txt`, byte for byte as
  the program wrote it. It names members as `.npz` labels, which the pre-commit check `verify_receipt_artifacts.py` takes
  for missing files. That check reads `.json` only, so it no longer covers this report. `SHA256SUMS` lists every file
  here, and a reader must take the report's path and sha256 and refuse a mismatch.
