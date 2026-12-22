#!/usr/bin/env python3
"""How far the Tune v1 unfold's union histogram is from the central's: relative differences only, no projected value.

    python3 tune_v1_vs_central.py TUNE_V1.union.npz CENTRAL.union.npz

Information for ruling CMODEL-REF-1222: C_model divides by Tune v1's own union histogram; the two need to be equal bit for bit
on the fine grid's products only.
"""
import hashlib
import sys
from pathlib import Path

import numpy as np

ND = next(p for p in Path(__file__).resolve().parents if (p / "nd-unfolding").is_dir()) / "nd-unfolding"
sys.path.insert(0, str(ND))
import v2_projection as pj  # noqa: E402
import v2_union_cells as uc  # noqa: E402

want = (pj.MODELS["tune_v1"][1], pj.PINS["central_union"])
for p, sha in zip(sys.argv[1:], want, strict=True):
    if hashlib.sha256(Path(p).read_bytes()).hexdigest() != sha:
        raise SystemExit(f"{p} is not the pinned file {sha}")
    print(f"{sha}  {Path(p).name}")
a, b = (np.load(p)["union_xsec"] for p in sys.argv[1:])
if not np.array_equal(a == 0, b == 0):
    raise SystemExit("the empty cells differ")
k = b != 0
print(f"union grid: {int((a != b).sum())} of {int(k.sum())} filled cells differ, by at most {np.abs(a[k] / b[k] - 1).max():.3e} relative")
fine = [np.bincount(uc.parent_fine(), weights=(x * uc.union_volume().reshape(x.shape)).ravel(), minlength=int(np.prod(uc.FINE_SHAPE))) for x in (a, b)]
k = fine[1] != 0
print(f"re-summed to the fine grid: at most {np.abs(fine[0][k] / fine[1][k] - 1).max():.3e} relative")
