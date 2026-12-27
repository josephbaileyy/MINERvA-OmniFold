"""Made-up runs only. recalc-ens1.py against estimators' read_runs.py on the same made-up tar, and its refusals."""
import contextlib, hashlib, importlib.util, io, json, sys, tarfile, tempfile
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
def load(n, p):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
C, R = load("c", HERE / "recalc-ens1.py"), load("r", "/home/agent/est-ens1/read_runs.py")
esa, m16, _, _ = R.committed(); H2 = "/home/agent/est-ens1/in/h2_definition.json"
sha = lambda b: hashlib.sha256(b).hexdigest()
def make(d, seed, scale, change=None):
    g = np.random.default_rng(seed); blobs, cells = {}, {}; M, vol = C.F5.cell_map(json.loads(Path(H2).read_text())); n = vol.size
    sf, se = g.uniform(1e-4, 6e-4, 16), g.uniform(1e-5, 6e-5, 16); common = g.normal(0, scale, (96, 16))
    for t in R.TRUTHS:
        y = g.uniform(1, 9, n); base = g.normal(0, .04, 17); xs = []
        for k in range(97):
            e = base + np.append((common[k - 1] if k else g.normal(0, scale, 16)) + g.normal(0, scale / 2, 16), 0); x = y * (1 + e[M]); f = io.BytesIO()
            meta = {"ens1": {"mode": "closure", "truth": t, "k": k, "moved_rows": {"MCgen": 0, "MCreco": 0, "measured": 0, "bkg_reco": 0}}} if k else {}
            np.savez(f, xsec_flat=x, xtrue_flat=y, meta=json.dumps(meta)); blobs[R.single(t, k) if k else R.compared(t)] = f.getvalue(); xs.append((m16 @ x) / (m16 @ y) - 1)
        cells[t] = esa.no_worse(np.mean(xs[1:], axis=0), se, xs[0], sf)
    lst = "".join(f"{sha(b)}  {R.ROOT}{k}\n" for k, b in blobs.items()); old = {"bias": cells, "s_F": sf.tolist(), "s_E_scaled": se.tolist()}
    if change: change(blobs, old)
    with tarfile.open(d / "s.out", "w") as t:
        for k, b in blobs.items(): i = tarfile.TarInfo(k); i.size = len(b); t.addfile(i, io.BytesIO(b))
    (d / "s-rc.txt").write_text("0\n"); (d / "l").write_text(lst); (d / "o").write_text(json.dumps(old)); return lst, old
def mine(d):
    a = [str(d / x) for x in ("s.out", "l", "o")] + [H2, str(d / "res.json")]
    sums = {"list": sha((d / "l").read_bytes()), "november": sha((d / "o").read_bytes()), "cells": C.SUMS["cells"]}
    with contextlib.redirect_stdout(io.StringIO()): C.main(a, sums)
    return json.loads((d / "res.json").read_text())
def close(a, b): assert abs(a - b) <= 1e-9 * max(abs(a), abs(b)), (a, b)
n = 0; cases = set()
with tempfile.TemporaryDirectory() as T:
    for seed, scale in ((1, 3e-4), (2, 3e-3)):
        d = Path(T) / str(seed); d.mkdir(); lst, old = make(d, seed, scale); m = mine(d)
        with contextlib.redirect_stdout(io.StringIO()): b = R.biases(R.read(d / "s.out", lst, m16)); R.november(b, old, esa); r = R.numbers(b, old, esa)
        cases.add((m["case"], m["number_4"])); assert m["case"] == r["wording"]["case"]
        assert m["one_or_more_of_17"]["count"] == r["worse_at_one_or_more_of_17"]["count"]
        for k, v in m["other_16"].items(): assert all(v[x] == r["other_truths"][k][x] for x in v)
        for t, v in m["truths"].items():
            w = r["truths"][t]; pairs = [(v["november_worse_against"], w["november_worse_against"])]
            for key in ("rms", "max"):
                a, c = v[key], w[key]; assert a["F_place"] == c["F_place"] and a["worse_in_this_measure"] == c["november_worse_in_this_measure"]["count"]
                pairs += [(a[x], c[x]) for x in ("better_than_F", "better_than_E")]; q = c["runs"]
                for x, y in ((a["F"], c["F"]), (a["E"], c["E"]), (a["smallest"], q["smallest"]), (a["largest"], q["largest"]), (a["mean"], q["mean"]), (a["sd"], q["sd"]), (a["sd_assumed_for_F"], c["sd_assumed_for_F"]), (a["E_sd_bootstrap"], c["E_sd_bootstrap"]), *zip(a["p5_p50_p95"], (q["p5"], q["p50"], q["p95"]))): close(x, y); n += 1
            for x, y in pairs:
                assert x["count"] == y["count"]; [close(i, j) for i, j in zip(x["interval95"], y["interval95"])]; n += 3
    bad = 0; k0 = R.single("W1", 7)
    def drop(b, o): b.pop(k0)
    def swap(b, o): b[k0] = b[R.single("W1", 8)]
    def nov(b, o): o["bias"]["q3"]["max"] *= 1 + 1e-8
    for i, ch in enumerate((drop, swap, nov)):
        d = Path(T) / f"b{i}"; d.mkdir(); make(d, 3, 1e-3, ch)
        try: mine(d); raise AssertionError(i)
        except SystemExit as e: assert "STOP" in str(e) and not (d / "res.json").exists(); bad += 1
print("PASS:", n, "values equal to 1e-9 on made-up runs,", bad, "refusals; cases", cases)
