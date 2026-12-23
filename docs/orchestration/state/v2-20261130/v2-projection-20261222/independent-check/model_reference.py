#!/usr/bin/env python3
"""The reference of C_model on the four real files (CMODEL-REF-1222): inputs only, no projected number.

    python3 model_reference.py <cmodel139 fetch s.out.txt> <Tune v1 union npz> <central union npz>

Stops unless Tune v1's fine-grid unfold is the central bit for bit. Prints the largest relative difference between the two union
histograms, as information, and control 1 (each union histogram re-summed to its fine one, limit 1e-12).
"""
import base64
import hashlib
import io
import re
import sys
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[6] / "nd-unfolding"
sys.path.insert(0, str(ND))
import v2_projection_check as V  # noqa: E402
import v2_projection_check_run as R  # noqa: E402

FETCH = "e3f87f60cc607005b260b40341b7277367a72367597cb38ca6725725eb3e72e4"
FINE = {"tune_v1": ("L-5D-PV_e_tune_v1.npz", "548a9201d6c4a0d12f51a5c9a99b5128db2fe7dc418c3aaf0141be0e3876d9bc"),
        "central": ("central139_r1.npz", "91a5ae1c6ac21fc493d3b05c6e819797874d82c70584dcbf97763c737c832365")}
UNION = {"tune_v1": "f1e9b09cc092d4aeb6a72ac717ca7b6fcaed7bf03fc73275382d69e2b83d1419",
         "central": "72568b595bf1690927a43d725b6acce44bd3456c27e14df75015113bf68fad16"}


def arrays(raw, want):
    V.need(hashlib.sha256(raw).hexdigest() == want, f"not the pinned file {want[:8]}")
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        return {k: z[k] for k in z.files if k != "meta"}


def main(argv):
    raw = Path(argv[0]).read_bytes()
    V.need(hashlib.sha256(raw).hexdigest() == FETCH, "not the committed fetch")
    fine, union = {}, {}
    for (k, (name, sha)), path in zip(FINE.items(), argv[1:3], strict=True):
        body = re.search(rf"^== FILE 139 {re.escape(name)} sha256={sha} [^\n]*\n(.*?)^== END 139 {re.escape(name)}$", raw.decode(), re.M | re.S)
        fine[k] = arrays(base64.b64decode(body[1].replace("\n", ""), validate=True), sha)["xsec_flat"]
        z = arrays(Path(path).read_bytes(), UNION[k])
        V.need(all(np.array_equal(z[f"union_edges_{i}"], e) for i, e in enumerate(V.UNION)), f"{k}: not the union grid")
        union[k] = z["union_xsec"]
    worst = V.model_reference(fine["tune_v1"], fine["central"], union["tune_v1"], union["central"])
    a, b = union["tune_v1"].ravel(), union["central"].ravel()
    split = np.isin(V.PARENT_PT, np.flatnonzero(np.bincount(V.PARENT_PT) > 1))[np.unravel_index(np.arange(V.N_UNION), V.SHAPE)[0]]
    print("fine grid: Tune v1 equals the central bit for bit")
    print(f"union grid: largest relative difference {worst:.3e} (information, not a check)")
    print(f"union grid: {int(np.sum(a != b))} cells differ of {int(np.sum((a > 0) | (b > 0)))} filled; same filled cells: {np.array_equal(a > 0, b > 0)}")
    for name, m in (("in the split pT bins", split), ("elsewhere", ~split)):
        t = np.maximum(a, b)[m]
        print(f"  {name}: largest {np.max(np.abs(a - b)[m][t > 0] / t[t > 0]):.3e}")
    for k in FINE:
        print(f"control 1, {k}: {R.control1(union[k], fine[k]):.3e}")


if __name__ == "__main__":
    main(sys.argv[1:])
