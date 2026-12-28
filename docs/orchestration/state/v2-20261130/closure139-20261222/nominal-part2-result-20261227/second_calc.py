"""Second, independent calculation for CLOSURE-139's second part (method-tests).
Written from SECOND-PART.md (04f4da35...) and OUTCOMES-20261226b.md (b1a8d3a0...) alone.
Prints checks, counts and sums only. All numbers go into one JSON file."""
import hashlib, io, json, math, os, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
EDGES = [
    [0, .07, .15, .25, .33, .40, .47, .55, .70, .85, 1.00, 1.25, 1.50, 2.50, 4.50],
    [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60],
    [0, .1, .2, .4, .8, 1.5, 3, 100],
    [0, .2, .4, .6, .8, 1.2, 2, 100],
    [0, 1.1, 1.4, 1.8, 2.2, 3, 100]]
AX = ["pt", "pz", "eavail", "q3", "W"]
SHAPE = tuple(len(e) - 1 for e in EDGES)
SUMS = {"contract.json": "d54fd7c9641901736e58430e666db1ee782a54d9c95bf4439541872567c39c93",
        "h2_definition.json": "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"}
FINE_MAP = "930326a3a7c0852d4047b5468d8ea3b63d046b896e4a4de1557e29f95102e18c"
NPZ, BKG = ("3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f",
            "d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a")
CAND = "bda8c48ce2365e173bbba083b18233d6f6b7c2dfbab5179156073860c8281ec7"


class Stop(Exception):
    pass


def need(ok, what):
    if not ok:
        raise Stop(what)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def coarse_index(edges_by_axis):
    """Coarse flat index (C order) of every fine cell, found by the fine cell's middle."""
    out = np.zeros(SHAPE, int)
    for k in range(5):
        e, c = EDGES[k], edges_by_axis[k]
        idx = []
        for lo, hi in zip(e[:-1], e[1:]):
            m = (lo + hi) / 2
            inside = [j for j in range(len(c) - 1) if c[j] <= m < c[j + 1]]
            need(len(inside) == 1, f"middle outside the coarse edges, axis {AX[k]}")
            idx.append(inside[0])
        s = [1] * 5
        s[k] = SHAPE[k]
        out = out * (len(c) - 1) + np.array(idx).reshape(s)
    return out


class Quantities:
    def __init__(self, contract, h2):
        w = [np.diff(np.array(e, float)) for e in EDGES]
        self.w = w
        self.vol = np.einsum("a,b,c,d,e->abcde", *w).ravel()
        J = contract["measurement"]["partition_J"]
        ce = [J["edges"][a] for a in AX]
        self.jmap = coarse_index(ce).ravel()
        self.nj = int(np.prod([len(c) - 1 for c in ce]))
        self.sup = [int(c) for c in J["supported_cells"]]
        need(len(set(self.sup)) == len(self.sup) == 109, "supported cells of the partition")
        # sixteen cells, from their boxes; then compared with the recorded map
        r = -np.ones(SHAPE, "<i4")
        mids = np.meshgrid(*[(np.array(e[:-1], float) + np.array(e[1:], float)) / 2 for e in EDGES], indexing="ij")
        for c in h2["reporting_cells"]:
            ins = np.ones(SHAPE, bool)
            for k, a in enumerate(AX):
                lo, hi = c["box"][a]
                ins &= (mids[k] > lo) & (mids[k] < hi)
            need(not np.any(r[ins] >= 0), "boxes overlap")
            r[ins] = c["id"]
        need(sha(r.astype("<i4").ravel().tobytes()) == FINE_MAP, "map of the sixteen cells")
        self.rmap = r.ravel()
        self.names153 = [f"EW{i}" for i in range(42)] + ["EW_all_ones"] + [f"J{c}" for c in self.sup] + ["total_integrated"]
        self.names16 = [f"cell{i}" for i in range(16)]
        need(len(self.names153) == 153, "153 names")

    def of(self, x):
        """All 153 + 16 values for one fine cross section."""
        g = x.reshape(SHAPE)
        ew = np.einsum("abcde,a,b,d->ce", g, self.w[0], self.w[1], self.w[3]).ravel()
        xv = x * self.vol
        j = np.bincount(self.jmap, weights=xv, minlength=self.nj)[self.sup]
        ok = self.rmap >= 0
        r = np.bincount(self.rmap[ok], weights=xv[ok], minlength=16)
        return np.concatenate([ew, [math.fsum(x)], j, [math.fsum(xv)], r])


def mean_sd(a):
    n = len(a)
    m = math.fsum(a) / n
    return m, math.sqrt(math.fsum((v - m) ** 2 for v in a) / (n - 1))


def statistics(U, V, B):
    """U, V: nominal runs x quantities; B: resamplings x quantities."""
    out = []
    n = U.shape[0]
    for q in range(U.shape[1]):
        _, sig = mean_sd(B[:, q].tolist())
        need(sig > 0 and math.isfinite(sig), "a sigma is zero or not finite")
        m, s = mean_sd((U[:, q] / V[:, q] - 1).tolist())
        need(s > 0, "a spread of the 40 is zero")
        p = math.fsum(((U[:, q] - V[:, q]) / sig).tolist()) / n
        out.append((sig, p, m / (s / math.sqrt(n))))
    return out


def judge(names, stats):
    big = [(n, abs(p)) for n, (_, p, t) in zip(names, stats) if abs(t) > 3]
    miss = [(n, r) for n, r in big if r > 0.5]
    if miss:
        close = all(r <= 0.57 for _, r in miss)
    else:
        close = bool(big) and max(r for _, r in big) >= 0.43
    return {"verdict": "missed" if miss else "met", "abs_t_above_3": [n for n, _ in big],
            "misses": [n for n, _ in miss], "sentence_N": close}


def largest(names, stats):
    r = [abs(s[1]) for s in stats]
    i = max(range(len(r)), key=r.__getitem__)
    return {"ratio": r[i], "quantity": names[i]}


def outcome(m153, m16):
    return {(0, 0): "A", (1, 0): "B", (0, 1): "C", (1, 1): "D"}[(m153 == "missed", m16 == "missed")]


def sumlist(text):
    d = {}
    for line in text.splitlines():
        if line.strip():
            h, p = line.split(None, 1)
            p = p.strip().lstrip("*")
            need(p not in d, "a path twice in a list of sums")
            d[p] = h
    return d


def load(path, want):
    b = Path(path).read_bytes()
    need(sha(b) == want, f"checksum of {Path(path).name}")
    z = np.load(io.BytesIO(b), allow_pickle=False)
    need(set(z.files) == {"xsec_flat", "xtrue_flat", "shape", "meta"}, f"arrays of {Path(path).name}")
    x, v = z["xsec_flat"], z["xtrue_flat"]
    need(tuple(z["shape"]) == SHAPE and x.shape == v.shape == (65856,) and x.dtype == v.dtype == np.float64,
         f"shape of {Path(path).name}")
    need(np.isfinite(x).all() and np.isfinite(v).all(), f"a value isn't finite in {Path(path).name}")
    return x, v, json.loads(str(z["meta"]))


def check_meta(m, name, pseudo, boot, code):
    c = m["code_sha256"]
    want = {"schema": "s5n-unfold/1", "bkg_mode": "negweight-refined", "config": "deterministic", "estimator_seed": 42,
            "threads": 32, "iters": 5, "input_npz_sha256": NPZ, "bkg_dump_sha256": BKG, "truth": "nominal",
            "amplitude": 0.0, "no_background": False, "prior_matches_truth": False, "permute_seed": None,
            "eavail_ratio_sha256": None, "pseudo_seed": pseudo}
    for k, v in want.items():
        need(k in m and m[k] == v and type(m[k]) is type(v), f"record '{k}' of {name}")
    need(m.get("bootstrap_seed") == boot, f"resampling seed of {name}")
    need(c.get("candidate") == "R" and c.get("s5e_candidate.py") == CAND
         and c.get("candidate_refine_override") == {"n_estimators": 400, "num_leaves": 31}, f"candidate of {name}")
    need(code is None or c == code, f"program sums of {name}")
    return c


def run(nominal_list, nominal_list_sha, boot_root, boot_list_sha, out):
    cb = (HERE / "contract.json").read_bytes()
    need(sha(cb) == SUMS["contract.json"], "checksum of contract.json")
    contract = json.loads(cb)
    hb = (HERE / "h2_definition.json").read_bytes()
    need(sha(hb) == SUMS["h2_definition.json"], "checksum of h2_definition.json")
    Q = Quantities(contract, json.loads(hb))
    nb = Path(nominal_list).read_bytes()
    need(sha(nb) == nominal_list_sha, "checksum of the nominal list")
    nom = sumlist(nb.decode())
    by = {Path(p).name: p for p in nom}
    need(len(nom) == 40 and set(by) == {f"nominal_a0_s{s}.npz" for s in range(816000, 816040)}, "names of the 40")
    bb = (Path(boot_root) / "products.sha256").read_bytes()
    need(sha(bb) == boot_list_sha, "checksum of the closed list")
    bl = {Path(p).name: h for p, h in sumlist(bb.decode()).items() if Path(p).name.startswith("boot_b")}
    need(set(bl) == {f"boot_b{b}.npz" for b in range(819001, 819101)}, "names of the 100")
    code, U, V, B, seen, truth, split = None, [], [], [], set(), None, None
    for s in range(816000, 816040):
        p = by[f"nominal_a0_s{s}.npz"]
        x, v, m = load(p, nom[p])
        code = check_meta(m, Path(p).name, s, None, code)
        U.append(Q.of(x)); V.append(Q.of(v))
    for b in range(819001, 819101):
        n = f"boot_b{b}.npz"
        x, v, m = load(Path(boot_root) / "out" / "boot" / n, bl[n])
        check_meta(m, n, 819000, b, code)
        need(truth is None or np.array_equal(v, truth), f"true cross section of {n}")
        need(split is None or m["split_key"] == split, f"split of {n}")
        truth, split = v, m["split_key"]
        h = sha(x.tobytes())
        need(h not in seen, f"{n} repeats another resampling")
        seen.add(h)
        B.append(Q.of(x))
    st = statistics(np.array(U), np.array(V), np.array(B))
    s153, s16 = st[:153], st[153:]
    a, c = judge(Q.names153, s153), judge(Q.names16, s16)
    row = lambda names, ss: [{"name": n, "sigma": x[0], "mean_pull": x[1], "t": x[2]} for n, x in zip(names, ss)]
    rec = {"schema": "closure139-second-calculation/1", "program_sha256": sha(Path(__file__).read_bytes()),
           "nominal_list_sha256": nominal_list_sha, "boot_list_sha256": boot_list_sha,
           "n_nominal": len(U), "n_resamplings": len(B),
           "quantities_153": row(Q.names153, s153), "cells_16": row(Q.names16, s16),
           "set_153": a, "set_16": c, "outcome": outcome(a["verdict"], c["verdict"]),
           "largest_ratio": {"153": largest(Q.names153, s153), "16": largest(Q.names16, s16),
                             "EW42": largest(Q.names153[:42], s153[:42])}}
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(rec, f, indent=1, allow_nan=False)
    return rec


if __name__ == "__main__":
    try:
        run(*sys.argv[1:6])
    except Stop as e:
        print("STOPPED:", e)
        sys.exit(1)
    except Exception as e:  # no traceback: it could show a value
        print("STOPPED: fault of type", type(e).__name__)
        sys.exit(2)
    print("DONE: 40 + 100 files checked and read; result", sys.argv[5], sha(Path(sys.argv[5]).read_bytes()))
