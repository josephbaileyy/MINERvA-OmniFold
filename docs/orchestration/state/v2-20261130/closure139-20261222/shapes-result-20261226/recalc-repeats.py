"""review's own recalculation of version 2's two repeats at 139.57 MeV. Written from the rules on main, not from tier3-design's readers.

    recalc-repeats.py shapes <ADDED-LINES.md> <files list> <ratios list> <folder that holds out/shapes> <L-5D-PV_e_closure_nuwro.npz>  <COV: four files>  <new output file>
    recalc-repeats.py truew  <unpacked PW folder> <sha256 of products-first.sha256> <-tilt> <-splits> <event file>                    <COV: four files>  <new output file>
    COV: cpl_block.npz vf_block.npz cmodel_5d_139.json h2_definition.json

shapes: FIVE-SHAPES.md (caa82923...) with DECLARATION.md section 4. truew: TRUE-WEIGHTS-139.md (8a0cdad3...), clarification 1 (3b9d7bf8...), T3's declaration rev 4 sections 4 and 5.
Opens those files only, each against its sum; the sixteen cells only; the event file only for the prior. Prints no value: it writes one JSON file and prints that file's sum.
Every stop comes before a result exists. The map of the cells, the probability and the grade are recalc-five.py's, whose sum is checked.
"""
import hashlib
import importlib.util
import io
import json
import re
import sys
from pathlib import Path

import numpy as np

FIVE = Path(__file__).resolve().parent / "recalc-five.py"
if hashlib.sha256(FIVE.read_bytes()).hexdigest() != "8f8a4dc129c88803b8cf2dd74900316dbe52357735ff7587143232bd74786cab":
    raise SystemExit("STOP before any grade: recalc-five.py has another sum")
_s = importlib.util.spec_from_file_location("five", FIVE)
F = importlib.util.module_from_spec(_s)
_s.loader.exec_module(F)
stop, read = F.stop, F.read

PIN = {"without": F.SUMS["without"], "with": F.SUMS["with"], "shifts": F.SUMS["shifts"], "cells": F.SUMS["cells"],
       "events": "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f", "background": "d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a",
       "closure": "7a687298c847dbef67f0bd99a9f04614a720e8b6dba2d93e0075411e7dc59a26"}
# FIVE-SHAPES.md sections 1 and 2; W1 to W3 from the shapes package's ratios.sha256
SHAPES = {"stage0c_gibuu": ("eavail_shape", 818000, "gibuu", "216ec78db1feecc704982f804af6991dd6e3e41202743f5616b3a3fbe647ce7c"),
          "W1": ("eavail_shape", 818100, "nuwro", "ff55827429afbcd30f84e7c1c3f6c156098a83f166cdd49fdd2d922aca70b7db"),
          "W2": ("ratio_nd", 818200, "genie_mec", "3d210c75c157d19f67c021a3da52a95a80aaa8e8ecd21b6896687e26bd49794e"),
          "W3": ("ratio_nd", 818300, "nuwro", "09ba8e3f131658ec5cbbacbd2f0aafdcdc6292688867aa75ac7159443fe6ebb2"),
          "closure_nuwro": (None, None, "nuwro", "87c87d6919d7687aec1ccc52c24be5368000a0bacfc91347000105919debe6b0")}
CLOSURE = "L-5D-PV_e_closure_nuwro.npz"
SEED_RULE = (0x9E3779B1, 0x5C5C, 2 ** 61 - 1)
# TRUE-WEIGHTS-139.md
RULES = {"8a0cdad327095a4ccf69fa505b03819e15e9d3a5ba71b1f79566b3799a5e166d", "3b9d7bf8052f7a48e5773092d7843e7f940e58132dc4cc169b4ab60e028fe42a"}
SPLITS, GIBUU, TILT = tuple(range(2170400, 2170405)), "A7_gibuu", "q3"
ARMS = ("B0", "MU", "MW", "MO", "SO", "OP")
RUNS = {"first": [("B0", GIBUU, s) for s in SPLITS] + [(a, GIBUU, SPLITS[0]) for a in ("MU", "MW", "MO")],
        "tilt": [(a, TILT, SPLITS[0]) for a in ARMS] + [(a, GIBUU, SPLITS[0]) for a in ("SO", "OP")],
        "splits": [(a, GIBUU, s) for a in ("MU", "MW", "MO", "SO", "OP") for s in SPLITS[1:]]}
T_Q, FLOOR = 8.610301581379899, 0.05


def covariance(paths):
    """The map of the cells with volumes; version 2's two matrices, relative; the three generators' shifts."""
    wo, wi, sh, de = paths
    m, vol = F.cell_map(json.loads(read(de, PIN["cells"])))
    cov, f0 = {}, None
    for name, path in (("without", wo), ("with", wi)):
        with np.load(io.BytesIO(read(path, PIN[name])), allow_pickle=False) as z:
            f, C = np.array(z["f"], float), np.array(z[F.KEY[name]], float)
        stop(f.shape == (16,) and C.shape == (16, 16) and np.isfinite(C).all() and (f > 0).all() and np.allclose(C, C.T, rtol=1e-9, atol=0), f"{name}: shape or values")
        stop(f0 is None or np.array_equal(f, f0), "the two files' central values differ")
        f0, cov[name] = f, C / np.outer(f, f)
    raw = json.loads(read(sh, PIN["shifts"]))
    s = dict(zip([v if isinstance(v, str) else v.get("name") for v in raw["vertices"]], np.array(raw["S"], float)))
    stop(sorted(s) == ["genie_mec", "gibuu", "nuwro"] and all(v.shape == (16,) for v in s.values()), "the shifts")
    for name, C in cov.items():
        stop(all(np.linalg.eigvalsh(C - np.outer(v, v)).min() > 0 for v in s.values()), f"{name} without one generator isn't positive")
        stop(0.01 < np.sqrt(np.diag(C)).min() and np.sqrt(np.diag(C)).max() < 1, f"{name}: the uncertainties aren't relative ones")
    stop(np.linalg.eigvalsh(cov["with"] - cov["without"]).min() > -1e-9, "the added term isn't a covariance")
    return m, vol, cov, s


def product(path, want, size):
    with np.load(io.BytesIO(read(path, want)), allow_pickle=False) as z:
        a = {k: np.array(z[k]) for k in z.files}
    meta = json.loads(str(a.pop("meta")))
    x, y = np.array(a["xsec_flat"], float), np.array(a["xtrue_flat"], float)
    stop(x.shape == y.shape == (size,) and np.isfinite(x).all() and np.isfinite(y).all(), f"{Path(path).name}: shape or values")
    stop(meta["input_npz_sha256"] == PIN["events"] and meta["bkg_dump_sha256"] == PIN["background"], f"{Path(path).name}: another event or background file")
    return a, x, y, meta


def cells(m, vol):
    inside = m >= 0
    return lambda v: np.bincount(m[inside], weights=(np.asarray(v, float) * vol)[inside], minlength=16)


def listing(raw, what):
    rows = [re.fullmatch(r"([0-9a-f]{64}) [ *](\S+)", ln) for ln in raw.decode().splitlines()]
    stop(rows and all(rows) and len({r[2] for r in rows}) == len(rows), f"the {what} list has a bad row, or a name twice")
    return {r[2]: r[1] for r in rows}


def both(b, N, cov, less):
    """The grade with both matrices; the added term can only make it smaller."""
    g = {n: F.grade(b, N, C - less) for n, C in cov.items()}
    slack = 1 + 1e-9
    fault = g["with"]["chi2"] > g["without"]["chi2"] * slack or bool(np.any(np.abs(g["with"]["z"]) > np.abs(g["without"]["z"]) * slack))
    return g, fault


# ------------------------------------------------------------------------------------------------------------ the five truths
def shapes(argv):
    lines, files, ratios, root, closure = map(Path, argv[:5])
    m, vol, cov, s = covariance(argv[5:9])
    form = r"GRADE-SHAPES BOUND \d{4}-\d\d-\d\d without (\w{64}) with (\w{64}) shifts (\w{64}) files (\w{64}) ratios (\w{64})"
    rows = [ln for ln in lines.read_text().splitlines() if ln.lstrip().startswith("GRADE-SHAPES")]
    stop(len(rows) == 1 and re.fullmatch(form, rows[0]), "there isn't exactly one GRADE-SHAPES line in its form")
    line = re.fullmatch(form, rows[0]).groups()
    stop(line[:3] == (PIN["without"], PIN["with"], PIN["shifts"]), "the line names other matrices")
    have, rat = listing(read(files, line[3]), "files"), listing(read(ratios, line[4]), "ratios")
    stop(sorted(rat.values()) == sorted(v[3] for v in SHAPES.values()), "the ratios list isn't the five declared files")
    want = {(t, i): f"{t}/{kind}_a1_s{s0 + i}.npz" for t, (kind, s0, _, _) in SHAPES.items() if kind for i in range(20)}
    want["closure_nuwro", 0] = CLOSURE
    sums = {}
    for k, tail in want.items():
        hit = [h for n, h in have.items() if n == tail or n.endswith("/" + tail)]
        stop(len(hit) == 1, f"the files list has {len(hit)} rows for {tail}")
        sums[k] = hit[0]
    stop(len(have) == len(want) == 81 and len(set(sums.values())) == 81, "the files list isn't the 81 declared files")
    stop(sums["closure_nuwro", 0] == PIN["closure"], "closure_nuwro isn't the declared file")
    to, res, fault, truths = cells(m, vol), {}, [], set()
    for t, (kind, s0, own, ratio) in SHAPES.items():
        n = 20 if kind else 1
        r = np.zeros((n, 16))
        for i in range(n):
            _, x, y, meta = product(root / "out/shapes" / want[t, i] if kind else closure, sums[t, i], vol.size)
            if kind:
                stop((meta["truth"], float(meta["amplitude"]), meta["pseudo_seed"], meta["eavail_ratio_sha256"]) == (kind, 1.0, s0 + i, ratio), f"{want[t, i]}: its record names another truth, seed or ratio file")
            else:
                stop(meta["closure"] is True and meta["ratio_sha256"] == ratio, "closure_nuwro: its record names another ratio file")
            stop(meta["iters"] == 5 and meta["estimator_seed"] == 42, f"{want[t, i]}: other settings")
            X, Y = to(x), to(y)
            stop((Y > 0).all(), f"{want[t, i]}: an empty truth cell")
            truths.add(Y.tobytes())
            r[i] = X / Y - 1
        b = r.mean(axis=0)
        d = r - b
        N = d.T @ d / (n - 1) / n if n > 1 else np.zeros((16, 16))
        se = np.sqrt(np.diag(N))
        g, f1 = both(b, N, cov, np.outer(s[own], s[own]))
        beside, f2 = both(b, N, cov, 0.0)
        fault += [t] * (f1 or f2)
        res[t] = {"pseudo_experiments": n, "b": b.tolist(), "standard_error": se.tolist() if n > 1 else None, "t": (b / se).tolist() if n > 1 else None, "leaves_out": own, "grade": g, "beside_nothing_left_out": beside}
    stop(len(truths) == 81, "two files have the same truth")
    return {"truths": res, "exceed": {n: [t for t in res if res[t]["grade"][n]["exceeds"]] for n in ("without", "with")}, "fault_larger_with_the_added_term": fault}


# ------------------------------------------------------------------------------------------------------------ the true weights
def half_b(n, seed):
    """The half that makes the pseudo-data: the parity of splitmix64(row xor key), in plain 64-bit integers."""
    a, c, mod = SEED_RULE
    key = (seed * a + c) % mod
    mask = np.uint64(0xFFFFFFFFFFFFFFFF)
    z = np.arange(n, dtype=np.uint64) ^ np.uint64(key)
    with np.errstate(over="ignore"):
        z = (z + np.uint64(0x9E3779B97F4A7C15)) & mask
        for shift, mul in ((30, 0xBF58476D1CE4E5B9), (27, 0x94D049BB133111EB)):
            z = ((z ^ (z >> np.uint64(shift))) * np.uint64(mul)) & mask
        z ^= z >> np.uint64(31)
    return z % np.uint64(2) == 1, key


def priors(path, m, vol, splits):
    """The prior's sixteen cells on each split. With no reweighting the efficiency cancels: a fine bin has denominator / (flux * nucleons * exposure * volume) if the split's half fills it, else 0."""
    with np.load(io.BytesIO(read(path, PIN["events"])), allow_pickle=False) as z:
        gen, ok, w, den, flux = (np.array(z[k]) for k in ("MCgen", "pass_truth", "w_truth", "denom_nd", "flux"))
        pot, nuc = float(z["data_pot"]), float(z["n_nucleons"])
        edges = [np.array(z[f"edges_{i}"], float) for i in range(5)]
    stop(all(np.array_equal(e, np.array(f, float)) for e, f in zip(edges, F.FINE)), "the event file has other bins")
    ok = ok.astype(bool).copy()
    index = np.zeros(len(gen), np.int64)
    for a, e in enumerate(edges):
        x = gen[:, a].astype(float)
        i = np.searchsorted(e, x, side="right") - 1
        i[x == e[-1]] = len(e) - 2
        ok &= (i >= 0) & (i < len(e) - 1) & np.isfinite(x)
        index = index * (len(e) - 1) + i
    size = vol.size
    per_flux = np.repeat(np.asarray(flux, float), size // len(flux))
    full = np.asarray(den, float).ravel() * 1e4 / (per_flux * nuc * pot * vol)
    to, out = cells(m, vol), {}
    for s in splits:
        sel = half_b(len(gen), s)[0] & ok
        filled = np.bincount(index[sel], weights=np.asarray(w, float)[sel], minlength=size) > 0
        out[s] = (np.where(filled & (full > 0), full, 0.0), None)
        out[s] = (out[s][0], to(out[s][0]))
        stop((out[s][1] > 0).all(), f"split {s}: an empty prior cell")
    return out


def rho(xhat, x, p):
    d, b = (x - p) / p, (xhat - x) / p
    far = np.abs(d) >= 0.01
    stop(far.sum() >= 2, "a missing fraction is undefined: fewer than two cells change by 1%")
    return float(-(b[far] @ d[far]) / (d[far] @ d[far]))


def truew(argv):
    root = Path(argv[0])
    m, vol, cov, s = covariance(argv[5:9])
    to = cells(m, vol)
    P = priors(argv[4], m, vol, SPLITS)
    X, truth, xh, zero = {}, {}, {}, {}
    for (job, runs), want in zip(RUNS.items(), argv[1:4]):
        have = listing(read(root / f"products-{job}.sha256", want), job)
        names = {f"run/runs/{a}/{t}/t3p_{a}_{t}_s{k}.npz": (a, t, k) for a, t, k in runs}
        stop(set(have) == set(names), f"the list of {job} isn't its declared products")
        for name, (a, t, k) in names.items():
            z, x, y, meta = product(root / name, have[name], vol.size)
            t3 = meta["tier3"]
            K = 2 if a == "OP" else 50
            stop((t3["arm"], t3["truth"], t3["iters"], meta["iters"], meta["pseudo_seed"], meta["split_key"]) == (a, t, K, K, k, half_b(1, k)[1]), f"{name}: its record names another run")
            stop(set(t3["rules_sha256"].values()) == RULES, f"{name}: other rules")
            n0, change = t3["zero_weight_events"], np.array(t3["zero_weight_change"], float)
            stop(change.shape == (16,) and (change <= 1e-5).all() and (n0 == 0 or t == GIBUU), f"{name}: C-ZERO")
            stop(truth.setdefault((t, k), y.tobytes()) == y.tobytes(), f"{name}: the variants' truths differ")
            h = np.array(z["X16_push"], float)
            stop(h.shape == (K, 16) and np.isfinite(h).all(), f"{name}: the steps")
            for at, v in ((K, x), *((n, z[f"xs_k{n}"]) for n in (5, 10, 20, 50) if n <= K)):
                stop(np.allclose(h[at - 1], to(v), rtol=1e-12, atol=0), f"{name}: the step {at} isn't the unfolding after {at} iterations")
            fine, p = P[k]
            stop(not np.any(y[fine == 0]), f"{name}: a truth where my prior has none")
            stop((to(y) > 0).all(), f"{name}: an empty truth cell")
            X[a, t, k], xh[a, t, k], zero[a, t, k] = to(y), h, (n0, float(change.max()))
    q = {}
    for (a, t, k), h in xh.items():
        x, p = X[a, t, k], P[k][1]
        q[a, t, k] = {"rho": [rho(v, x, p) for v in h], "rms": [float(np.sqrt(np.mean(((v - x) / p) ** 2))) for v in h]}
    first = SPLITS[0]
    sd = {a: float(np.std([q[a, GIBUU, k]["rho"][-1] - (q["B0", GIBUU, k]["rho"][-1] if a != "OP" else 0.0) for k in SPLITS], ddof=1)) for a in ARMS[1:]}
    delta = {a: max(FLOOR, T_Q * v) for a, v in sd.items()}
    tr1, tr2, rms, frac = {}, {}, {}, {}
    for t in (GIBUU, TILT):
        base, op = q["B0", t, first], q["OP", t, first]["rho"][-1]
        frac[t] = {"rho_5": base["rho"][4], "below_0.05": abs(base["rho"][4]) < 0.05}
        for a in ("MU", "MW", "MO", "SO"):
            D = q[a, t, first]["rho"][-1] - base["rho"][-1]
            c = "lowers the limit" if D <= -delta[a] else "raises the limit" if D >= delta[a] else "no effect"
            if c == "no effect" and a != "SO" and base["rho"][-1] - op < delta[a]:
                c = "no effect (bounded by step 2)"
            tr1[f"{a} {t}"] = {"Delta": D, "delta": delta[a], "class": c, "rho_50": q[a, t, first]["rho"][-1], "B0_rho_50": base["rho"][-1], "headroom": base["rho"][-1] - op}
        carries = abs(op) < delta["OP"]
        tr2[t] = {"rho": op, "delta": delta["OP"], "class": "carries the truth" if carries else "does not carry the truth", "sign": "above 0" if op > 0 else "below 0"}
        at = 5 + int(np.argmin(base["rms"][5:]))                   # the index of the smallest one, counts 6 to 50
        rms[t] = {"rms_5": base["rms"][4], "smallest": base["rms"][at], "at": at + 1, "share_removed": 1 - base["rms"][at] / base["rms"][4], "rms_50": base["rms"][49]}
    worst = max(rms, key=lambda t: rms[t]["share_removed"])
    grades = {}
    for t, own in ((GIBUU, "gibuu"), (TILT, None)):
        for a in ARMS:
            for at in ((1,) if a == "OP" else (4, 49)):
                g, bad = both(xh[a, t, first][at] / X[a, t, first] - 1, np.zeros((16, 16)), cov, np.outer(s[own], s[own]) if own else 0.0)
                grades[f"{a} {t} {at + 1}"] = {n: {k: v[k] for k in ("chi2", "p", "largest_abs_z", "cells_beyond_2")} for n, v in g.items()} | {"fault_larger_with_the_added_term": bad}
    z = rms[worst]
    return {"section_4": {"missing_fractions": frac, "MO_GiBUU": tr1[f"MO {GIBUU}"], "OP_tilt": tr2[TILT],
                          "rms": rms | {"less_than_a_tenth_for_both": all(v["share_removed"] < 0.1 for v in rms.values()), "largest_share": [worst, z["at"], z["share_removed"]]}},
            "TR1": tr1, "TR2": tr2, "sd_over_the_splits": sd, "grades": grades,
            "rho_5_all": {" ".join(map(str, k)): v["rho"][4] for k, v in q.items() if k[0] != "OP"},
            "C_ZERO": {"events": {str(k[2]): v[0] for k, v in zero.items() if k[0] == "B0" and k[1] == GIBUU}, "largest_change": max(v[1] for v in zero.values())}}


def main(argv):
    stop(len(argv) == 11 and argv[0] in ("shapes", "truew"), "usage: see the top of this file")
    out = Path(argv[-1])
    stop(not out.exists(), f"{out} exists")
    res = {"shapes": shapes, "truew": truew}[argv[0]](argv[1:-1])
    raw = (json.dumps({"program_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "read": argv[0], **res}, indent=1) + "\n").encode()
    with open(out, "xb") as fh:
        fh.write(raw)
    print("written:", out, hashlib.sha256(raw).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
