"""review, 27 December 2026: the measuring stick's biases again, from the fitted cells only.  recalc_stick.py <s.out>
bias of a cell = (fitted - true) / the starting simulation's true cell, FD-PRR's definition; rms over the sixteen cells; pooled = root of the mean square over the ten truths (without the starting simulation)."""
import base64, hashlib, io, json, sys
import numpy as np
raw = open(sys.argv[1], "rb").read(); sha = lambda b: hashlib.sha256(b).hexdigest()
assert sha(raw) == "4578fdc4e5041479c0bb5d1e1c4a18840ccf63e36fba73a490810c10ab3c7be3"
def part(name):
    a = raw.index(b"== FILE " + name + b" "); a = raw.index(b"\n", a) + 1; return raw[a:raw.index(b"\n== END " + name, a)]
npz = base64.b64decode(part(b"run/fit/fit.npz")); assert sha(npz) == "8e3886ecaa4909468eb177ae365f8dafa08e68877f3c11fff9c3dc8f3a04c8c4"
read = json.loads(part(b"run/read.json")); z = np.load(io.BytesIO(npz), allow_pickle=False)
F = {tuple(k.split("__")[1:]): z[k] for k in z.files if k.startswith("F__")}; X = {tuple(k.split("__")[1:]): z[k] for k in z.files if k.startswith("X__")}
grids = list(read["grids"]); truths = [t for t in read["our_loop"] if t != "pooled"]; every = ["nominal", *truths]
assert len(truths) == 10 and set(F) == {(g, t, v) for g in grids for t in every for v in ("same", "two")} and set(X) == {(t, v) for t in every for v in ("same", "two")} and all(f.shape == (6, 16) for f in F.values())
rms = lambda x: np.sqrt((x ** 2).mean(-1)); worst = {}
def near(name, a, b): worst[name] = max(worst.get(name, 0), float(np.max(np.abs(np.asarray(a) - np.asarray(b)))))
B = {k: (f - X[k[1:]]) / X["nominal", k[2]] for k, f in F.items()}
for g in grids:
    G = read["grids"][g]
    for t in every:
        near("single, same events", rms(B[g, t, "same"]), G["truths"][t]["same"]); near("single, two halves", rms(B[g, t, "two"]), G["truths"][t]["two"])
        near("what two halves add, rms of the difference", rms(B[g, t, "two"][-1] - B[g, t, "same"][-1]), G["truths"][t]["two_adds"])
    pool = {v: np.sqrt(np.mean([rms(B[g, t, v]) ** 2 for t in truths], 0)) for v in ("same", "two")}
    near("pooled, same events", pool["same"], G["pooled_same"]); near("pooled, two halves", pool["two"], G["pooled_two"])
    near("ratio to our loop", pool["same"][-1] / read["our_loop"]["pooled"], G["ratio_to_our_loop"])
    print(g, "| pooled at 5, 20, 200, 2,000, 50,000, 100,000:", np.round(100 * pool["same"], 2), "| ratio", round(pool["same"][-1] / read["our_loop"]["pooled"], 3), "| passes:", bool(pool["same"][-1] <= .75 * read["our_loop"]["pooled"]), "|", G["first_round"])
    print("   single, last:", {t: round(100 * float(rms(B[g, t, "same"])[-1]), 1) for t in truths}, "| better than our loop at", sum(rms(B[g, t, "same"])[-1] < read["our_loop"][t] for t in truths), "| two halves add at most", round(100 * max(float(rms(B[g, t, "two"][-1] - B[g, t, "same"][-1])) for t in truths), 2), "| two halves at 20:", round(100 * pool["two"][1], 2))
near("our loop pooled from its ten", np.sqrt(np.mean([read["our_loop"][t] ** 2 for t in truths])), read["our_loop"]["pooled"])
near("larger trees pooled from their ten", np.sqrt(np.mean([read["larger_trees"][t] ** 2 for t in truths])), read["larger_trees"]["pooled"])
print("largest differences to read.json:", {k: f"{v:.1e}" for k, v in worst.items()})
