"""Stands in for the guarded run in test_factor167.py: the REAL entry program with the REAL drivers of the producer commit; only the events and the fit are replaced.
Called with the arguments job.sh gives python3. The fit records every E_avail value it gets, and moves its result with the data's mean, so with 1.17 it returns arange(6)."""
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
import s5p_numerics  # noqa: E402

text = "\t".join(args)
pin = {k: re.search(rf"--expect-{k}-sha256\t([0-9a-f]{{64}})", text).group(1) for k in ("npz", "bkg")}
npz, bkg = (Path(re.search(rf"--{k}\t(\S+)", text).group(1)) for k in ("npz", "bkg"))
real_sha, real_load = s5c_unfold.sha256_path, np.load
SIGNAL, DATA, BKG = [5, 80, 0, 99, -9999, 30, 75], [1, 50, 71, 99.5, 120], [2, 70, 90]     # E_avail; 100 GeV / (1.67/1.17) is 70.06


def rows(e):
    x = np.tile(np.array([0.1, 0.2, 0, 0.4, 0.5], np.float32), (len(e), 1))
    x[:, 2] = e
    return x


def sha(p):
    h = real_sha(p)                      # the input files are really opened and read, so a test can look at their access times
    return pin["npz"] if Path(p) == npz else pin["bkg"] if Path(p) == bkg else h


def inputs(p):
    one = np.ones(len(SIGNAL))
    return {"edges": [np.array(e, float) for e in ([0, 1], [0, 1], [0, .4, 3, 100], [0, 1], [0, 1])], "MCgen": rows(SIGNAL), "MCreco": rows(SIGNAL), "measured": rows(DATA),
            "pass_reco": np.array(SIGNAL) > -9000, "pass_truth": one > 0, "w_truth": one, "w_reco": one, "denom_nd": 1, "flux": 1, "data_pot": 1, "n_nucleons": 1}


def fit(exp, dtype, seed, threads, iters):
    seen = {k: exp[k][:, 2].astype(float).tolist() for k in ("MCreco", "obs", "tmpl")}
    seen["dtype"] = [str(exp[k].dtype) for k in ("MCreco", "obs", "tmpl")]
    seen["others"] = sorted({tuple(round(float(v), 5) for v in np.delete(r, 2)) for k in ("MCreco", "obs", "tmpl", "MCgen") for r in exp[k]})
    seen["truth"] = exp["MCgen"][:, 2].astype(np.float32).astype(float).tolist()
    now = [v for v in DATA if v < 100]
    xs = np.arange(6.0).reshape(2, 3) + (np.mean(seen["obs"]) - np.mean(now))
    if change[0] == "nan" and change[1] == name:
        xs[1, 1] = np.nan
    return xs, {"refinement": {"refined_over_signed": 0.123456, "clipped_fraction": 0.654321}, "seen": seen}


s5c_unfold.sha256_path, s5c_unfold.load_inputs, s5p_numerics.unfold_one = sha, inputs, fit
np.load = lambda p, *x, **k: ({"bkg_reco": rows(BKG), "bkg_w": np.ones(len(BKG)), "bkg_nd": np.ones(1), "meta": json.dumps({"npz_sha256": pin["npz"]})}
                              if Path(p) == bkg else real_load(p, *x, **k))
sys.argv = [str(drv), *args]
runpy.run_path(str(drv), run_name="__main__")            # by path, as the guard runs it, with the patched modules in place
