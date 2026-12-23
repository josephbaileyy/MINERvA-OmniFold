"""Version 1's 5A readout remade on the fleet, against the committed one; and three facts about the 139 inputs. Prints no result."""
import json, sys
import numpy as np
new, old, F, truth135 = sys.argv[1:]
a, b = json.load(open(old)), json.load(open(new))
worst, strings, n = [0.0, ""], [], 0
def walk(x, y, at):
    global n
    if isinstance(x, dict):
        if set(x) != set(y): strings.append(at + " keys")
        for k in x:
            if at == "" and k in ("argv", "code_sha256"): continue
            walk(x[k], y[k], f"{at}/{k}")
    elif isinstance(x, list):
        if len(x) != len(y): strings.append(at + " length")
        for i, (p, q) in enumerate(zip(x, y)): walk(p, q, f"{at}/{i}")
    elif isinstance(x, float) or isinstance(y, float):
        n += 1; d = abs(x - y) / max(abs(x), abs(y), 1e-12)
        if d > worst[0]: worst[:] = [d, at]
    elif x != y: strings.append(at)
walk(a, b, "")
print(f"committed against remade: {n} numbers, largest relative difference {worst[0]:.3g} at {worst[1] or '-'}; other fields that differ: {strings}")
p, q = np.load(F + "/s5p-20260926/gen5d/mnvtune_v1_xsec5d.npz"), np.load(truth135)
print("the 135 prior rebuilt here is v1's file, array by array:", {k: bool(np.array_equal(p[k], q[k])) for k in p.files if k != "meta_json"})
m = json.loads(str(np.load(F + "/ensemble-refree-leg-20261211/main/r1/product/data_b-_j-.npz")["meta"]))
print("the 139 central:", {k: m.get(k) for k in ("schema", "construction", "truth", "bootstrap_seed", "jitter_seed", "input_npz_sha256", "bkg_dump_sha256")})
