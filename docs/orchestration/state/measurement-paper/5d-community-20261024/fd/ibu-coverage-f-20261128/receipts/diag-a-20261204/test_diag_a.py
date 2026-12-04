"""Synthetic self-test of diag_a_magnitudes (no real product opened)."""
import importlib.util, io, json, sys
import numpy as np
spec = importlib.util.spec_from_file_location("d", sys.argv[1]); d = importlib.util.module_from_spec(spec); spec.loader.exec_module(d)
def npz(ks, xs, meta):
    b = io.BytesIO(); np.savez_compressed(b, ks=np.array(ks), xsec=np.array(xs), meta=json.dumps(meta)); return b.getvalue()
ks = ["a", "b", "c", "d"]
x = np.array([1.0, 2.0, 0.0, -4.0]); y = x.copy(); y[0] *= 1 + 1e-10; y[1] *= 1 + 1e-7; y[3] *= 1 + 1e-13
ca = {"C-FILL": {"max_rel": 1e-9, "pass": True}, "C-ROO": {"max_rel": 2e-9, "pass": True}, "C-DATA": {"sha": "x", "pass": True},
      "C-CELLS": {"finite": {"5": True}, "pass": True}}
cb = json.loads(json.dumps(ca)); cb["C-FILL"]["max_rel"] = 1.1e-9; cb["C-DATA"]["sha"] = "y"; cb["C-CELLS"]["pass"] = False
r = d.diagnose(npz(ks, x, {"controls": ca, "deploy_head": "M1"}), npz(ks, y, {"controls": cb, "deploy_head": "M2"}))
X = r["xsec"]; assert r["ks_equal"] and X["n_unequal"] == 3, X
assert X["n_rel_over"] == {"1e-12": 2, "1e-09": 1, "1e-06": 0}, X["n_rel_over"]
assert abs(X["max_rel_delta"] - 1e-7 / (1 + 1e-7)) < 1e-15 and abs(X["max_abs_delta"] - 2e-7) < 1e-15, X
C = r["controls"]
assert C["C-FILL"]["differs"] and abs(C["C-FILL"]["max_rel_delta"] - 0.1e-9 / 1.1e-9) < 1e-12, C
assert C["C-DATA"] == {"differs": True, "max_rel_delta": 0.0, "differing_leaves": {"/sha": "differs"}}, C
assert not C["C-ROO"]["differs"] and not C["C-CELLS"]["differs"], C   # a flipped pass flag is NOT reported
assert r["deploy_head"] == {"cpu": "M1", "gpu": "M2"}
r2 = d.diagnose(npz(ks, x, {"controls": ca}), npz(["a", "b", "c", "e"], x, {"controls": ca}))
assert r2 == {"ks_equal": False}, r2
assert "True" not in json.dumps(r) and "pass" not in json.dumps(r), json.dumps(r)
print("self-test OK")
