# C_model,5D at 139: fetch and build

**Status, 2026-12-22: fetched and built (`readout/`). PRELIMINARY (not released).**

- Tune v1's 139 unfold equals the central bit for bit, and the 135 replay reproduces the committed 135 readout.
- The positive control passes, but narrowly: 21 cells (at least 20 needed), correlation 0.79 (at least 0.7), slope 0.72 (0.67 to 1.5).
- The size of the term per cell has median 3.17 % and maximum 10.86 %.
- v2 reads `readout/cmodel_5d_139.npz`: `C_model` (fractional) and `C_abs`.

**Any DEF 139 value committed here is preliminary and not released.**

C_model,5D is the generator-shape term of the 16-cell covariance. This package makes it at DEF 139 (E_avail with the
139.57 MeV pion mass) with `nd-unfolding/pv-ladder/build_cmodel5d.py` unchanged. It holds its own pins and its own products
folder, as MS139's README asks (D03).

## Steps

1. **Fetch** (NERSC, read-only, one connect, no job; needs the director's GO for the launcher's sha and a cov2d window):
   `bash connect_cmodel139.sh <sha> <token> fetch --check-only`, then the same without `--check-only`. It prints 13 pinned
   npz files as base64: the six MS139 unfolds, v2's central (r1) and the six 135 unfolds. It also prints the names and sizes
   of the raw generator files that a Table IV rebuild at 139 would read. It opens none of those.
2. **Commit the OUT** under `receipts/` before reading it (`s.out` as `s.out.txt`).
3. **Build** (local, seconds), with a Python that has numpy:
   `python3 -B build_cmodel139.py --fetch receipts/<OUT>/s.out.txt --work <new scratch dir> --out readout`

## Rules fixed before any result (the director, 2026-12-22)

- **Tune v1's 139 unfold must equal the central bit for bit.** If not, the build stops. No tolerance is added.
- **The positive control keeps its rule:** at least 20 of the 27 cells with |bias| > 1%, correlation at least 0.7, and slope from
  0.67 to 1.5.
- **v2 uses the matrix whatever the control says** (the director's amendment CMODEL5D-139-1222, made before the fetch and any
  result). On PASS, FAIL or NOT_POWERED it is v2's declared model spread: leaving a declared uncertainty out would make the total
  too small. On FAIL or NOT_POWERED its label is printed with it, v2 makes no claim that the spread tracks the bias, and the result
  goes to the director and Joseph. The build then exits 1. An earlier version of this rule said v2 would not use it; that is withdrawn.
- **The central is r1** (`../central139-20261222/`). **The 16 reporting cells and the 27 graded cells stay as defined at 135.**

## What the build checks

- The 13 decoded files are exactly the pinned set (`files.tsv`).
- The six code files are the ones that built the committed 135 readout.
- **A replay of 135 on the real 135 products** equals `readouts/cmodel_5d.json` exactly: S, x, both matrix digests, both
  controls, inputs, code and cells. A difference stops the build.
- Each 139 product carries the 139 inputs and ratio in its own metadata, so a 135 product cannot enter the 139 build.

Two labels in the output quote percentages measured at 135 (GiBUU's missing high-energy part and the step-adjacent prior
weight). They say so: nothing here re-measures them at 139.

## Files

`mk_fetch.py` writes `files.tsv`, `raw-names.txt`, `prep-SHA256SUMS-139`, `fetch_remote.sh` and `connect_cmodel139.sh` from
committed records; `--check` compares them. Tests: `python3 -B tests/test_cmodel139.py` (needs numpy; synthetic products).

**Cannot authorize:** a connect, a use of the matrix in a total, or any claim.
