#!/usr/bin/env python3
"""Version 2's two inputs for the V_F block (``fd_vf_addition.py block``): V_F = L C_e L^T and L, for version 2's own C_e.

    v2_vf_inputs.py --product fd_data_product_cpl.json SHA256 --s1 s1_assembly.npz SHA256 --out DIR

The three band factors are not derived again. They are version 1's, measured at 135 MeV, read from blocks5d.json by its pin; L and the
eigenmode ranks come from the C_e given here (director's ruling, state/v2-20261130/vf-carry-20261222/README.md). The formula is
b5d_build.fluctuation_block, called unchanged.

* R, before the given files are opened: version 1's C_e gives version 1's committed V_F and L back, to 1e-12.
* D: the S1 file says that it was made with the 139 definition, and its C_e is PRODUCT's, bit for bit.
* M: C_e is positive definite with all 16 modes kept, so no band loses a mode without anyone noticing.
* W: what is written passes the block's own checks of V_F and L (its V2) and of the symmetry of V_F - C_e (in its V3).

It writes V_F.csv and vf_inputs.json, which a profile names as ``v_f_csv`` and ``blocks5d_json``. Any failed check: exit 1, nothing written.
MEASURES: nothing. CANNOT AUTHORIZE: a reading, a claim or paper text. NOT CITABLE FOR the size of the pion-mass effect on the factors.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parent
sys.path[:0] = [str(ND), str(ND / "b5d")]
import b5d_build as B  # noqa: E402
import fd_vf_addition as V  # noqa: E402
import v2_run_zen as Z  # noqa: E402

A, F, report = V.A, V.F, V.report
DEFINITION = "139"
LABEL = "Band factors derived from pseudo-experiments run on the 135 MeV version of this analysis."
NAMES = ("V_F.csv", "vf_inputs.json")


def close(a: np.ndarray, b: np.ndarray) -> bool:
    return float(np.abs(a - b).max()) <= V.TOL * float(np.abs(b).max())


def version1(repo: Path) -> dict:
    """The carried factors, after control R."""
    raw = {k: A.pinned(repo / V.SOURCES[k], V.PINS[k], k, "R") for k in ("v_f_csv", "blocks5d_json", "c_e_csv")}
    fl = json.loads(raw["blocks5d_json"])["fluctuation"]
    trig = {r: fl["trigger"][f"R{r + 1}"] for r in range(len(B.BANDS))}
    V_F, L = B.fluctuation_block(F.read_matrix_csv(raw["c_e_csv"].decode()), trig)
    report("R", "version 1's C_e gives version 1's V_F and L, to 1e-12",
           close(V_F, F.read_matrix_csv(raw["v_f_csv"].decode())) and close(L, np.array(fl["L"], float)))
    return trig


def read_ce(product: Path, product_sha: str, s1: Path, s1_sha: str) -> np.ndarray:
    dp = json.loads(A.pinned(product, product_sha, "the data product", "D"))
    report("D", "the product is the one with C_PL5D, on the 16 cells",
           dp["schema"] == "fd-data-product-cpl/1" and [c["cell"] for c in dp["cells"]] == V.CELLS)
    with np.load(io.BytesIO(A.pinned(s1, s1_sha, "the S1 file", "D")), allow_pickle=False) as z:
        report("D", "the S1 file holds C_e and meta", {"C_e", "meta"} <= set(z.files), z.files)
        meta, Ce = json.loads(str(z["meta"])), np.array(z["C_e"])
    report("D", f"the S1 file was made with the {DEFINITION} definition", meta.get("definition") == DEFINITION, repr(meta.get("definition")))
    report("D", "the product's C_e is the S1 file's, bit for bit", V.same_bits(np.array(dp["matrices"]["C_e"], float), Ce))
    return Ce


def build(Ce: np.ndarray, trig: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    report("M", "C_e is a finite, symmetric 16 x 16 matrix", Ce.shape == (V.N, V.N) and bool(np.all(np.isfinite(Ce))) and V.symmetric(Ce))
    w, _ = B.eig_sorted(Ce)
    report("M", "all 16 modes of C_e are kept", bool(w[-1] > B.KEEP_REL * w[0]), f"smallest / largest {w[-1] / w[0]:.3e}")
    V_F, L = B.fluctuation_block(Ce, trig)
    report("W", "V_F and L are finite, L is symmetric and commutes with C_e",
           bool(np.all(np.isfinite(V_F)) and np.all(np.isfinite(L))) and V.symmetric(L) and close(L @ Ce, Ce @ L))
    report("W", "V_F is L C_e L^T, and V_F - C_e is symmetric", close(L @ Ce @ L.T, V_F) and V.symmetric(V_F - Ce))
    return V_F, L, w


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0], allow_abbrev=False)
    ap.add_argument("--product", nargs=2, required=True, metavar=("JSON", "SHA256"))
    ap.add_argument("--s1", nargs=2, required=True, metavar=("NPZ", "SHA256"))
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    out = [a.out / n for n in NAMES]
    report("W", "no output exists (no overwrite)", not any(p.exists() or p.is_symlink() for p in out))
    trig = version1(ND.parent)
    V_F, L, w = build(read_ce(Path(a.product[0]), a.product[1], Path(a.s1[0]), a.s1[1]), trig)
    csv = F.matrix_csv(V_F).encode()
    report("W", "the CSV reads back bit for bit", V.same_bits(F.read_matrix_csv(csv.decode()), V_F))
    doc = {"schema": "v2-vf-inputs/1", "status": "PRELIMINARY", "definition": DEFINITION, "label": LABEL,
           "fluctuation": {"bands": [f"ranks {i + 1}-{j}" for i, j in B.BANDS], "trigger": {f"R{r + 1}": t for r, t in trig.items()},
                           "trigger_from": {V.SOURCES["blocks5d_json"]: V.PINS["blocks5d_json"]},
                           "eigenvalue_ratio_at_band_edges": {f"{j}/{j + 1}": float(w[j - 1] / w[j]) for _, j in B.BANDS[:-1]},
                           "V_F": V_F.tolist(), "L": L.tolist()},
           "matrices_sha256": {NAMES[0]: hashlib.sha256(csv).hexdigest()},
           "openblas": {f"{Path(p).parent.name}/{Path(p).name}": dict(zip(("version", "core", "threads"), v)) for p, v in Z.cores().items()},
           "inputs_sha256": {"data_product_cpl": a.product[1], "s1_npz": a.s1[1]},
           "code_sha256": {p.name: A.sha256(p) for p in (Path(__file__).resolve(), Path(B.__file__).resolve(), Path(V.__file__).resolve())}}
    a.out.mkdir(parents=True, exist_ok=True)
    parts, made = [], []
    try:
        for p, data in zip(out, (csv, (json.dumps(doc, indent=1, allow_nan=False) + "\n").encode())):
            with open(p.with_name(p.name + ".part"), "xb") as fh:
                parts.append(Path(fh.name))
                fh.write(data)
        for part, p in zip(parts, out):
            os.link(part, p)                                # unlike a rename, this never replaces a file made meanwhile
            made.append(p)
    except BaseException as e:
        for p in made:                                      # both files or neither
            os.unlink(p)
        if isinstance(e, FileExistsError):
            report("W", "no output exists (no overwrite)", False, f"{e.filename2 or e.filename} was made meanwhile")
        raise
    finally:
        for part in parts:
            os.unlink(part)
    for p in out:
        print(f"wrote {p} {A.sha256(p)}", flush=True)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except (V.Stop, B.Stop) as e:
        print(f"STOP: {e}", file=sys.stderr)
        raise SystemExit(1) from None
