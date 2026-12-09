"""#1907 cross-check: ensemble_common.product_identity_sha256 (wt-ens-idmeta) vs v2_f2d_side.product_identity
(tier3's lane/v2-f2d-driver-20261209 at e8c70e10) on the same products."""
import json, sys
import numpy as np
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[2]); sys.path.append(sys.argv[3])
import ensemble_common as ec
import v2_f2d_side as vs
meta = {"npz": "/stage/of_inputs_5d.npz", "slurm_job": "1", "seconds_unfold": 1.0, "seed": 7, "nested": {"a": [1, 2.5]}}
cases = {
    "meta_json": ({"pred": np.arange(5.0), "truth": np.ones(3, np.float32), "meta_json": np.array(json.dumps(meta))}, "meta_json"),
    "meta": ({"xsec_flat": np.arange(6.0), "shape": np.array([2, 3]), "meta": np.array(json.dumps(meta))}, "meta"),
    "0-d": ({"x": np.array(1.0), "meta": np.array(json.dumps(meta))}, "meta"),
    "rerun meta_json": ({"pred": np.arange(5.0), "truth": np.ones(3, np.float32),
                         "meta_json": np.array(json.dumps({**meta, "slurm_job": "9", "seconds_unfold": 4.0}))}, "meta_json"),
}
ok = True
for name, (arrays, field) in cases.items():
    a, b = ec.product_identity_sha256(arrays, field), vs.product_identity(arrays, field)
    ok &= a == b
    print(f"{name}: ensemble_common={a} v2_f2d_side={b} {'EQUAL' if a == b else 'DIFFER'}")
print("PER_RUN equal:", tuple(ec.PER_RUN) == tuple(getattr(vs, "PER_RUN", ())))
print("ALL EQUAL" if ok else "MISMATCH")
