"""Stands in for the guarded run in test_parts139.py: the REAL entry program with the REAL drivers of the producer commit; only the events and the fit are replaced.
Called with the arguments job.sh gives python3. The events are made up, so the real code builds the pseudo-experiment, its true cross section and every resampling from them."""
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
import s5p_numerics  # noqa: E402

text = "\t".join(args)
pin = {k: re.search(rf"--expect-{k}-sha256\t([0-9a-f]{{64}})", text).group(1) for k in ("npz", "bkg")}
npz, bkg = (Path(re.search(rf"--{k}\t(\S+)", text).group(1)) for k in ("npz", "bkg"))
real_sha, real_load = s5c_unfold.sha256_path, np.load
SHAPE = (1, 1, 2, 3, 1)


def sha(p):
    h = real_sha(p)                      # the input files are really opened and read, so a test can look at their access times
    return pin["npz"] if Path(p) == npz else pin["bkg"] if Path(p) == bkg else h


def events(rng, n):
    return np.stack([rng.uniform(0, k, n) for k in SHAPE], axis=1).astype("f4")


def inputs(p):
    rng, n = np.random.default_rng(1), 3000
    x = events(rng, n)
    return {"edges": [np.arange(k + 1.0) for k in SHAPE], "MCgen": x, "MCreco": x, "measured": events(np.random.default_rng(3), 50), "pass_reco": rng.random(n) < 0.8, "pass_truth": np.ones(n, bool), "w_truth": np.ones(n),
            "w_reco": np.ones(n), "denom_nd": np.full(SHAPE, 600.0), "flux": np.ones(SHAPE[0]), "data_pot": 1.0, "n_nucleons": 1.0}


s5c_unfold.sha256_path, s5c_unfold.load_inputs = sha, inputs
np.load = lambda p, *x, **k: ({"bkg_reco": events(np.random.default_rng(2), 200), "bkg_w": np.full(200, 0.5), "bkg_nd": np.ones(200), "meta": json.dumps({"npz_sha256": pin["npz"]})}
                              if Path(p) == bkg else real_load(p, *x, **k))


def fit(exp, *x):
    """The counted events of each cell, times its simulated weights, and a trace of the coordinates' last digits: every stream and the rounding change it."""
    hist = lambda c, w: np.histogramdd(np.asarray(c, float), bins=exp["edges"], weights=w)[0]  # noqa: E731
    xs = (hist(exp["obs"], exp["obs_counts"]) - hist(exp["tmpl"], exp["tmpl_w"])) * hist(exp["MCgen"], exp["w_truth"]) * (1 + np.asarray(exp["MCgen"], float).mean() + np.asarray(exp["obs"], float).mean())
    if change[0] == "nan" and change[1] == name:
        xs.flat[1] = np.nan
    if change[0] == "drift" and change[1] == name:
        xs.flat[1] *= 1 + 1e-15
    return xs, {"refinement": {"refined_over_signed": 0.123456, "clipped_fraction": 0.654321}}


s5n_pseudo.unfold_negweight = s5p_numerics.unfold_one = fit
sys.argv = [str(drv), *args]
runpy.run_path(str(drv), run_name="__main__")            # by path, as the guard runs it, with the patched modules in place
