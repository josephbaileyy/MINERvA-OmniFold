"""Stands in for the guarded run in test_purity139.py: the REAL driver at the producer commit, with only the inputs and the fit replaced.
Called with the arguments job.sh gives python3. It reads no event: every array is a few made-up numbers on the analysis grid."""
import json
import os
import re
import runpy
import sys
import types
from pathlib import Path

import numpy as np

a = sys.argv[1:]
i = a.index("--")
drv, args = Path(a[i + 1]), a[i + 2:]
label, inv = a[a.index("--label") + 1], Path(a[a.index("--inventory") + 1])
assert a[a.index("--expect-root") + 1] == str(drv.parents[1])
inv.write_text("{}\n")
name, change = label.split(":")[1], os.environ.get("CHANGE", "").split(":")
if change[0] == "fail" and change[1] == name:
    print("made-up failure", file=sys.stderr)
    sys.exit(7)
if change[0] == "code" and change[1] == name:          # somebody changes the code copy while the fits run
    with (drv.parent / "xsec_nd.py").open("a") as f:
        f.write("#\n")
sys.path.insert(0, str(drv.parent))
import s5c_unfold  # noqa: E402

N = (14, 16, 7, 7, 6)
pin = re.search(r"--expect-npz-sha256\t([0-9a-f]{64})", "\t".join(args)).group(1)
real_sha, real_load = s5c_unfold.sha256_path, np.load
s5c_unfold.sha256_path = lambda p: pin if str(p).endswith("of_inputs_5d_v2.npz") else os.environ["BKG_SHA"] if str(p).endswith("bkg_dump.npz") else real_sha(p)
np.load = lambda p, *x, **k: ({"bkg_reco": np.full((2, 5), 0.5), "bkg_w": np.array([3.0, 4.0]), "bkg_nd": np.full(N, 1e-3),
                               "meta": json.dumps({"npz_sha256": "0" * 64 if change[0] == "otherbkg" else pin})}
                              if str(p).endswith("bkg_dump.npz") else real_load(p, *x, **k))
rng = np.random.default_rng(1)
n, edges = 4000, [np.linspace(0.0, 1.0, k + 1) for k in N]
events = {**{k: rng.random((n, 5)) for k in ("MCgen", "MCreco", "measured")}, **{k: np.ones(n, bool) for k in ("pass_reco", "pass_truth")},
          **{k: np.ones(n) for k in ("measured_weights", "w_truth", "w_reco")}, "denom_nd": np.ones(N), "flux": np.ones(N[0]), "data_pot": 1.0, "n_nucleons": 1.0, "edges": edges}
s5c_unfold.load_inputs = lambda p: events
xs = np.full(N, 0.123456)
if change[0] == "nan" and change[1] == name:
    xs[1, 1, 1, 1, 1] = np.nan
if change[0] == "zero" and change[1] == name:
    xs[:] = 0
if change[0] == "events" and change[1] == name:        # another event sample, so another number of signal events
    events["w_reco"] = events["w_reco"] * 2
s5c_unfold.unfold = lambda *x: (xs, [{}])
sys.modules.setdefault("lightgbm", types.SimpleNamespace(__version__="fake"))
# the driver is run with the patched module in place: s5c_pseudo.py by path, as the guard runs it, and s5c_unfold.py through its own main()
if drv.name == "s5c_unfold.py":
    sys.exit(s5c_unfold.main(args))
sys.argv = [str(drv), *args]
runpy.run_path(str(drv), run_name="__main__")
