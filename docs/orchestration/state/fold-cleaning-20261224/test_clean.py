#!/usr/bin/env python3
"""Tests of clean_f.py on made-up events:  ~/venv-lgbm460/bin/python3 -I test_clean.py   (opens no event file)"""
import contextlib, importlib.util, io, json, os, sys, tempfile
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("clean_f", os.path.join(HERE, "clean_f.py"))
C = importlib.util.module_from_spec(s)
s.loader.exec_module(C)
H = C.H
bad = n = 0


def check(name, ok):
    global bad, n
    n += 1
    bad += not ok
    print("ok   " if ok else "FAIL ", name)


def stops(f, text, *a):
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            f(*a)
    except SystemExit as e:
        return text in str(e)
    return False


rng = np.random.default_rng(3)
grid = [np.asarray(e, float) for e in H.EDGES]


def draw(k):
    x = np.column_stack([rng.uniform(0, 4.7, k), rng.uniform(1.2, 62, k), rng.gamma(1, 1.5, k), rng.gamma(1.2, 1.5, k), rng.gamma(2, 1.2, k)])
    x[:5] = [[4.5, 5, 1, 1, 1], [1, 60, 1, 1, 1], [0, 1.5, 0, 0, 0], [1, 5, 100, 1, 1], [.7, 4.5, .1, .2, 1.1]]
    return x


D, B = draw(6000), draw(2500)
W = rng.uniform(.05, .5, len(B))
W[[2, 7, 9]] = 0
inside = lambda v: all(e[0] <= q < e[-1] for q, e in zip(v, grid))

check("window: lower edge in, upper edge out", list(C.window(D[:5], grid)) == [False, False, True, False, True])
check("window: as a loop", list(C.window(D, grid)) == [inside(v) for v in D])
x, w = C.signed(D, B, W, grid)
kd, kb = [v for v in D if inside(v)], [(v, q) for v, q in zip(B, W) if inside(v) and q > 0]
check("signed: measured first at +1, background at -w, no zero weights", np.array_equal(x, np.array(kd + [v for v, _ in kb])) and np.array_equal(w, np.r_[np.ones(len(kd)), [-q for _, q in kb]]))

# the cleaning formula, with the classifier replaced by a known answer
import lightgbm as lgb
real, seen = lgb.train, {}


class Fake:
    def predict(self, x, num_threads=None):
        return np.clip(x[:, 2] / 3, 0, 1)


def fake(params, data, num_boost_round):
    data.construct()
    seen.update(params=dict(params), rounds=num_boost_round, y=data.get_label(), a=data.get_weight())
    return Fake()


lgb.train = fake
r, zero = C.clean(x, w)
g = np.array([min(max(min(max(v / 3, 0), 1), 1e-6), 1 - 1e-6) for v in x[:, 2]])
check("clean: |w| max(2g - 1, 0), event by event", np.allclose(r, [abs(q) * max(2 * u - 1, 0) for q, u in zip(w, g)], rtol=1e-12, atol=0) and zero == sum(g < .5))
check("clean: label 1 for measured, 0 for background; weight |w|", np.array_equal(seen["y"], (w > 0).astype(float)) and np.allclose(seen["a"], np.abs(w), rtol=1e-6))
P = seen["params"]
check("clean: the central run's settings", seen["rounds"] == 400 and (P["num_leaves"], P["learning_rate"], P["random_state"], P["deterministic"], P["force_row_wise"], P["bin_construct_sample_cnt"], P["objective"]) == (31, .1, 45, True, True, 2147483647, "binary"))

o, rows = C.sums(D, B, W, grid)
want = {k: np.zeros(1176 if k == "R_box" else 224) for k in ("R_muon", "R_box", "N", "B")}
for v, q, u in zip(x, w, r):
    i = max(k for k in range(14) if C.H.PT[k] <= v[0]) * 16 + max(k for k in range(16) if C.H.PZ[k] <= v[1])
    j = 0
    for k in range(5):
        j = j * (len(grid[k]) - 1) + max(m for m in range(len(grid[k]) - 1) if grid[k][m] <= v[k])
    want["R_muon"][i] += u
    want["R_box"][j] += u
    want["N" if q > 0 else "B"][i] += abs(q)
check("sums: as a loop, muon bins, boxes, N and B", all(np.allclose(o[k], want[k], rtol=1e-12) for k in want))
check("sums: the record: rows, cleaned weight on background rows and in total, rows set to zero", (rows["measured rows"], rows["background rows"]) == (len(kd), len(kb)) and np.isclose(rows["cleaned weight on background rows"], sum(r[len(kd):]), rtol=1e-12) and np.isclose(rows["cleaned weight, total"], sum(r), rtol=1e-12) and rows["rows set to zero"] == zero)

two = {}
lgb.train = lambda p, d, num_boost_round: (two.setdefault("k", []).append(d.construct().num_feature()), real(p, d, num_boost_round=5))[1]
o, _ = C.sums(D, B, W, grid)
check("sums: one training, with all five variables", two["k"] == [5])
lgb.train = real

# the real classifier: with much background in one corner, the cleaned counts follow measured - background
k = 60000
a, b = rng.uniform(0, 1, (k, 5)), rng.uniform(0, 1, (k, 5))
b[:, 2] = 1 - np.sqrt(1 - b[:, 2])          # falling, 0.6 background per measured event at zero
y, q = np.r_[np.ones(k), -np.full(k, .3)], np.vstack([a, b])
r, _ = C.clean(q, y, 100)
h = np.minimum((q[:, 2] * 5).astype(int), 4)
S, R = np.bincount(h, y), np.bincount(h, r)
check("real classifier: cleaned counts equal measured - background within 1%", np.all(np.abs(R / S - 1) < .01) and np.all(r >= 0))
r2, _ = C.clean(q, y, 100)
check("real classifier: the same twice", np.array_equal(r, r2))

# files
tmp = tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))


def files(ev=None, bk=None):
    e = {"nedges": 5, **{f"edges_{i}": v for i, v in enumerate(grid)}, "measured": D, **(ev or {})}
    for key, d in (("events", e), ("background", {"bkg_reco": B, "bkg_w": W, **(bk or {})})):
        C.FILES[key] = os.path.join(tmp, key + ".npz")
        np.savez(C.FILES[key], **d)
        C.SHA[key] = H.sha(C.FILES[key])


literal = dict(C.FILES), dict(C.SHA)
check("the two literal paths and sums are those of T1h's program", literal == ({k: H.FILES[k] for k in ("events", "background")}, {k: H.SHA[k] for k in ("events", "background")}))
files()
d, b, q, g = C.load()
check("load: returns the arrays", np.array_equal(d, D) and np.array_equal(b, B) and np.array_equal(q, W) and all(map(np.array_equal, g, grid)))
for key in ("events", "background"):
    files()
    C.SHA[key] = "0" * 64
    check(f"load: refuses {key} with another sha256", stops(C.load, f"STOP {key}: another sha256"))
files(bk={"bkg_w": np.r_[-.1, W[1:]]})
check("load: refuses a background weight below zero", stops(C.load, "background weight"))
files(bk={"bkg_w": np.r_[np.nan, W[1:]]})
check("load: refuses a weight that isn't finite", stops(C.load, "background weight"))
files(ev={"measured": D[:, :4]})
check("load: refuses four observables", stops(C.load, "five observables"))

files()
C.HERE = tmp
C.TREES = 5
C.sums.__defaults__ = (5,)
check("main: refuses a path", stops(C.main, "file name", ["--out", "../x.npz"]))
t = io.StringIO()
with contextlib.redirect_stdout(t):
    C.main(["--out", "c.npz"])
z = np.load(os.path.join(tmp, "c.npz"), allow_pickle=False)
check("main: writes four sums and the record, nothing per event", sorted(z.files) == sorted(["R_muon", "R_box", "N", "B", "meta"]) and max(z[k].size for k in z.files) == 1176)
check("main: prints the record only", json.loads(t.getvalue()) == json.loads(str(z["meta"])) and not any(k in t.getvalue() for k in ("R_muon", "R_box")))
check("main: refuses an output that exists", stops(C.main, "exists already", ["--out", "c.npz"]))
v, lgb.__version__ = lgb.__version__, "4.5.0"
check("main: refuses another LightGBM", stops(C.main, "4.6.0", ["--out", "d.npz"]))
lgb.__version__ = v
print(f"{n - bad} of {n} ok")
sys.exit(bool(bad))
