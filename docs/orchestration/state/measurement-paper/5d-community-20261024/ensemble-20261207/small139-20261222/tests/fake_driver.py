"""Stands in for the guarded run in test_small139.py: the REAL driver at the producer commit, with only the inputs and the fit replaced.
Called with the arguments job.sh gives python3. It reads no event: every array is a few made-up numbers."""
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
assert a[a.index("--expect-root") + 1] == str(drv.parents[1])
inv.write_text("{}\n")
name, change = label.split(":")[1], os.environ.get("CHANGE", "").split(":")
if change[0] == "fail" and change[1] == name:
    print("made-up failure", file=sys.stderr)
    sys.exit(7)
sys.path.insert(0, str(drv.parent))
import s5c_unfold  # noqa: E402
import s5n_pseudo  # noqa: E402
import s5p_numerics  # noqa: E402

text = "\t".join(args)
pin = {k: re.search(rf"--expect-{k}-sha256\t([0-9a-f]{{64}})", text).group(1) for k in ("npz", "bkg")}
real_sha, real_load = s5c_unfold.sha256_path, np.load
s5c_unfold.sha256_path = lambda p: pin["npz"] if str(p).endswith("of_inputs_5d_v2.npz") else pin["bkg"] if str(p).endswith("bkg_dump.npz") else real_sha(p)
np.load = lambda p, *x, **k: ({"bkg_reco": np.zeros((2, 5)), "bkg_w": np.ones(2), "bkg_nd": np.ones(2), "meta": json.dumps({"npz_sha256": pin["npz"]})}
                              if str(p).endswith("bkg_dump.npz") else real_load(p, *x, **k))
s5c_unfold.load_inputs = lambda p: {"edges": []}
exp = {"obs": np.zeros((3, 5)), "tmpl": np.zeros((2, 5)), "tmpl_w": np.ones(2)}
s5n_pseudo.build_data = lambda *x: exp
s5n_pseudo.build_pseudo = lambda *x: (exp, np.ones((2, 3)), {})
s5p_numerics.cell_membership = lambda *x: {}
s5p_numerics.jittered = lambda inp, bkg, seed: (inp, bkg)
xs = np.arange(6.0).reshape(2, 3) * (1 + 1e-9 * (change[0] == "control"))
if change[0] == "nan" and change[1] == name:
    xs[1, 1] = np.nan
s5n_pseudo.unfold_negweight = lambda *x: (xs, {"refinement": {"refined_over_signed": 0.123456, "clipped_fraction": 0.654321}})
s5p_numerics.unfold_one = lambda *x: (xs, {"refinement": {}})
# the driver is run by path, as the guard runs it, with the patched modules in place
if drv.name == "s5p_numerics.py":
    sys.exit(s5p_numerics.main(args))
sys.argv = [str(drv), *args]
runpy.run_path(str(drv), run_name="__main__")
