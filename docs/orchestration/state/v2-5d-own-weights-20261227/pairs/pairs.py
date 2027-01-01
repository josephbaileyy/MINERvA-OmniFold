"""Pairwise comparison of the four muon results in the 205 reported bins (the note's Table tab:muon-pairs): version 2, PRELIMINARY.

    pairs.py > pairs.json.txt

Reads four-results.json (the results divided by Ref. [7]) and projection.npz (our cross section per bin, for the integrals), once with the scaling
in our covariance and once without. MEASURES: median |A/B-1|, the difference of the integrals, and the bins in which |A-B| is larger than once and twice
our uncertainty or Ref. [7]'s. CANNOT AUTHORIZE: agreement of any two results; the correlations between them are not in these numbers."""
import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent.parent
PAIRS = (("ibu", "ref"), ("of", "ref"), ("of", "ibu"), ("ours", "of"), ("ours", "ref"), ("ours", "ibu"))
out = {"schema": "muon-pairs/1", "status": "PRELIMINARY", "names": {"ours": "the five-observable result, summed", "of": "muon-only OmniFold",
                                                                     "ibu": "muon-only IBU, ten iterations", "ref": "Ref. [7]"}, "inputs_sha256": {}}
for name, folder in (("with the scaling", HERE / "projection"), ("without the scaling", HERE / "without-scaling/projection")):
    four, npz = folder / "comparison/four-results.json", folder / "projection/projection.npz"
    d, z = json.loads(four.read_text()), np.load(npz)
    for p in (four, npz):
        out["inputs_sha256"][str(p.relative_to(HERE))] = hashlib.sha256(p.read_bytes()).hexdigest()
    x = {"ours": np.array(d["projection"]), "of": np.array(d["separate_2d"]), "ibu": np.array(d["ibu_2d"]), "ref": np.ones(205)}
    size, ours, ref = z["M205/f"] / x["ours"], np.array(d["projection_sigma"]), np.array(d["minerva_sigma"])      # size: Ref. [7]'s integral of each bin
    assert all(v.shape == (205,) for v in (*x.values(), size, ours, ref))
    out[name] = {}
    for a, b in PAIRS:
        gap = abs(x[a] - x[b])
        out[name][f"{a}-{b}"] = {"median_pct": 100 * float(np.median(abs(x[a] / x[b] - 1))), "integral_pct": 100 * float((x[a] * size).sum() / (x[b] * size).sum() - 1),
                                 "beyond_ours": [int((gap > k * ours).sum()) for k in (1, 2)], "beyond_ref": [int((gap > k * ref).sum()) for k in (1, 2)]}
print(json.dumps(out, indent=1))
