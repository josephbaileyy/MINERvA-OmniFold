"""Stands in for the guarded run in test_shapes139.py: the REAL entry program with the REAL drivers of the producer commit; only the events and the fit are replaced.
Called with the arguments job.sh gives python3. The event arrays are made up; the ratio file is the one the task names, applied by the real code."""
import json
import os
import re
import runpy
import sys
from pathlib import Path

import numpy as np

a = sys.argv[1:]
i = a.index("--")
drv, args = Path(a[i + 1]), a[i + 2:]
label, inv = a[a.index("--label") + 1], Path(a[a.index("--inventory") + 1])
root = Path(a[a.index("--expect-root") + 1])
assert root in drv.parents and Path(a[a.index("--expect-root") - 1]) == root / "nd-unfolding/mnv_guarded_run.py"
inv.write_text("{}\n")
name, change = label.split(":")[1], os.environ.get("CHANGE", "").split(":")
if change[0] == "fail" and change[1] == name:
    print("made-up failure", file=sys.stderr)
    sys.exit(7)
sys.path.insert(0, str(root / "nd-unfolding"))
import s5c_unfold  # noqa: E402
import s5n_pseudo  # noqa: E402

text = "\t".join(args)
pin = {k: re.search(rf"--expect-{k}-sha256\t([0-9a-f]{{64}})", text).group(1) for k in ("npz", "bkg")}
npz, bkg = (Path(re.search(rf"--{k}\t(\S+)", text).group(1)) for k in ("npz", "bkg"))
real_sha, real_load = s5c_unfold.sha256_path, np.load
seen = {}


def sha(p):
    h = real_sha(p)                      # the input files are really opened and read, so a test can look at their access times
    return pin["npz"] if Path(p) == npz else pin["bkg"] if Path(p) == bkg else h


def build(inputs, bkg, truth, amplitude, split_key, seed, ratio, *rest):
    r = s5n_pseudo.truth_weight(truth, inputs, amplitude, ratio)         # the real one, behind the real guard
    seen["r"] = r
    return {}, np.ones((2, 3)), {"weights": [float(r.min()), float(r.max())]}


def inputs(p):
    ratio = json.loads(Path(re.search(r"--eavail-ratio\t(\S+)", text).group(1)).read_text())
    given = {2: ratio["eavail_edges"]} if "eavail_edges" in ratio else dict(zip(ratio["axes"], ratio["edges"]))
    edges = [np.array(given.get(k, [0.0, 1.0]), float) for k in range(5)]
    rng = np.random.default_rng(1)
    return {"edges": edges, "MCgen": np.stack([rng.uniform(e[0], e[-1], 4000) for e in edges], axis=1), "w_truth": np.ones(4000)}


s5c_unfold.sha256_path, s5c_unfold.load_inputs = sha, inputs
np.load = lambda p, *x, **k: ({"bkg_reco": np.zeros((2, 5)), "bkg_w": np.ones(2), "bkg_nd": np.ones(2), "meta": json.dumps({"npz_sha256": pin["npz"]})}
                              if Path(p) == bkg else real_load(p, *x, **k))
s5n_pseudo.build_pseudo = build


def fit(*x):
    xs = np.arange(6.0).reshape(2, 3) + seen["r"].std()
    if change[0] == "nan" and change[1] == name:
        xs[1, 1] = np.nan
    return xs, {"refinement": {"refined_over_signed": 0.123456, "clipped_fraction": 0.654321}}


s5n_pseudo.unfold_negweight = fit
sys.argv = [str(drv), *args]
runpy.run_path(str(drv), run_name="__main__")            # by path, as the guard runs it, with the patched modules in place
