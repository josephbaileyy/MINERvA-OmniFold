# C_model,5D at 139: fetch and build

**Status, 2026-12-22: built and tested locally. Nothing fetched or built from real products yet.**

C_model,5D is the generator-shape term of the 16-cell covariance. This package makes it at DEF 139 (E_avail with the
139.57 MeV pion mass) with `nd-unfolding/pv-ladder/build_cmodel5d.py` unchanged. It holds its own pins and its own products
folder, as MS139's README asks (D03).

## Steps

1. **Fetch** (NERSC, read-only, one connect, no job; needs the director's GO for the launcher's sha and a cov2d window):
   `bash connect_cmodel139.sh <sha> <token> fetch --check-only`, then the same without `--check-only`. It prints 13 pinned
   npz files as base64: the six MS139 unfolds, v2's central (r1) and the six 135 unfolds. It also prints the names and sizes
   of the raw generator files that a Table IV rebuild at 139 would read. It opens none of those.
2. **Commit the stripped OUT, unread.** The repository is public and DEF 139 values are not published, so the full OUT stays
   in its local folder. `python3 -I -B strip_fetch.py <OUT>/s.out receipts/<OUT name>/s.out.stripped.txt` writes a copy
   without the base64 bodies and prints only the full file's sha256. Commit that copy and the OUT's other files.
3. **Build** (local, seconds), with a Python that has numpy, from the full `s.out`, into folders outside any git checkout
   (the script refuses others):
   `python3 -B build_cmodel139.py --fetch <OUT>/s.out --work <new dir> --out <new dir>`
4. **Commit only `<out>/public.txt`:** the verdicts, the replay result and the digests. `cmodel_5d_139.npz` and
   `cmodel_5d_139.json` hold unpublished values and stay local.

## Rules fixed before any result (the director, 2026-12-22)

- **Tune v1's 139 unfold must equal the central bit for bit.** If not, the build stops. No tolerance is added.
- **The positive control keeps its 0.67 slope floor.** If it does not pass, the build exits 1, the matrix is labelled "not
  evidence", v2 does not use it, and it goes to the director and tier3.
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
