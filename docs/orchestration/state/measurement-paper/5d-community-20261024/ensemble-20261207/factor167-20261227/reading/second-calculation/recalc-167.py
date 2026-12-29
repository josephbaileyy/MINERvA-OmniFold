"""review's own calculation of the 1.67 study's shifts, by PLAN.md 51d31882, section 4. No code of the study's reader.

    recalc-167.py <the list of files> <its sha256> <h2_definition.json> <new output file below /tmp/claude-1000>

Opens the products only by the paths in the list, each at its sum. Prints only the output's sum."""
import csv
import hashlib
import importlib.util
import io
import json
import re
import sys
from pathlib import Path

import numpy as np

_s = importlib.util.spec_from_file_location("five", Path(__file__).resolve().parent / "recalc-five.py")
F = importlib.util.module_from_spec(_s)
_s.loader.exec_module(F)


def stop(ok, why):
    if not ok:
        raise SystemExit("STOP " + why)


def read(path, want):
    raw = Path(path).read_bytes()
    stop(hashlib.sha256(raw).hexdigest() == want, f"{Path(path).name}: another sum")
    return raw


def rows(raw):
    return list(csv.reader(io.StringIO(raw.decode()), delimiter="\t"))


def main(listing, sha, h2, out):
    stop(str(Path(out).resolve()).startswith("/tmp/claude-1000/") and not Path(out).exists(), "the output")
    files = {r[1]: (r[2], r[3]) for r in rows(read(listing, sha))[1:]}
    stop(len(files) == 34, "the list")
    x, meta = {}, {}
    for n, (p, s) in files.items():
        if p.endswith(".npz"):
            z = np.load(io.BytesIO(read(p, s)), allow_pickle=False)
            x[n], meta[n] = z["xsec_flat"].astype(float), json.loads(str(z["meta"]))
            stop(x[n].shape == (65856,) and np.isfinite(x[n]).all(), n)
    stop(len(x) == 30, "the products")
    for n, m in meta.items():                                      # each product is the repeat its name says
        j = re.search(r"(?:_r|repeat)(\d+)$", n)
        stop(m["jitter_seed"] == (int(j[1]) if j else None) and m["iters"] == 5 and m["estimator_seed"] == 42 and m["bootstrap_seed"] is None, f"{n}: its record")
    stop(len({m["bkg_dump_sha256"] for n, m in meta.items() if n in ("central", "control") or n.startswith("repeat")}) == 1, "backgrounds")
    # weights: one row per bin over the fine cells
    m, vol = F.cell_map(json.loads(Path(h2).read_text()))
    fine = [np.array(e, float) for e in F.FINE]
    shape = tuple(len(e) - 1 for e in fine)
    idx = np.array(np.unravel_index(np.arange(vol.size), shape))
    edges = rows(read(*files["bins.tsv"]))
    stop(edges[0][:2] == ["spectrum", "bin"] and len(edges) == 351, "bins.tsv")
    muon, names, sel, off = np.zeros(shape[:2], bool), [], [], 0
    for r in edges[1:]:
        lo_hi = []
        for a in range(5):
            if r[2 + 2 * a] == "":
                lo_hi.append((0, shape[a]))
                continue
            i, k = (int(np.argmin(np.abs(fine[a] - float(r[2 + 2 * a + s])))) for s in (0, 1))
            d = max(abs(fine[a][i] - float(r[2 + 2 * a])), abs(fine[a][k] - float(r[3 + 2 * a])))
            stop(i < k and d <= (0.0051 if a == 0 else 1e-9), f"{r[:2]}: an edge isn't in the grid")
            off += d > 1e-9 and r[0] == "M205"
            lo_hi.append((i, k))
        s = np.all([(idx[a] >= i) & (idx[a] < k) for a, (i, k) in enumerate(lo_hi)], axis=0)
        names.append((r[0], r[1]))
        sel.append(s)
        if r[0] == "M205":
            stop(lo_hi[0][1] - lo_hi[0][0] == 1 and lo_hi[1][1] - lo_hi[1][0] == 1, "a muon bin of more than one cell")
            muon[lo_hi[0][0], lo_hi[1][0]] = True
    stop(muon.sum() == 205, "the muon bins")
    inside = muon[idx[0], idx[1]]
    W = np.array([(s & inside if n[0] in ("M205", "P-pT", "P-pz", "TOT") else s) * vol for n, s in zip(names, sel)])
    # the sixteen cells come from the definition's own map, not from the edges in the table
    box_same = True
    for k, (sp, b) in enumerate(names):
        if sp == "cells16":
            box_same &= bool(np.array_equal(W[k], (m == int(b[1:])) * vol))
            W[k] = (m == int(b[1:])) * vol
    v = {n: W @ y for n, y in x.items()}
    f = v["central"]
    stop((f > 0).all(), "an empty bin")
    rep = np.array([v[f"repeat{j}"] for j in range(1, 21)])
    s = rep.std(axis=0, ddof=1)
    A = v["m167"] - v["c117"]
    B = np.mean([v[f"m167_r{j}"] - v[f"repeat{j}"] for j in range(1, 5)], axis=0)
    data = v["data167"] - v["c117"]
    big = (np.abs(B) > 3.5 * s / np.sqrt(2)) | (np.abs(A) > 3.5 * s * np.sqrt(2))
    res = {"line1_equals_version2_bit_for_bit": bool(np.array_equal(x["c117"], x["central"])), "line1_equals_control": bool(np.array_equal(x["c117"], x["control"])),
           "line7_equals_repeat1": bool(np.array_equal(x["same_r1"], x["repeat1"])), "cells_same_from_edges": box_same, "muon_edges_off_grid": int(off), "sigma": {}}
    cell = np.array([n[0] == "cells16" for n in names])
    for t in ("table-scaled.tsv", "table-unscaled.tsv"):
        key = [n for n, (p, _) in files.items() if p.endswith("/" + t)]
        stop(len(key) == 1, t)
        d = {tuple(r[0].split(" ")): float(r[1]) for r in rows(read(*files[key[0]]))}
        stop(set(d) == set(names) and len(d) == 350, t)
        sig = np.array([d[n] for n in names]) * f
        o = {}
        for w, on in (("sixteen", cell), ("all350", np.ones(350, bool))):
            for q, y in (("A", A), ("B", B), ("data_only", data)):
                u, pc = np.abs(y / sig) * on, np.abs(y / f) * 100 * on
                i, k = int(u.argmax()), int(pc.argmax())
                o[f"{w}_{q}"] = {"largest_in_sigma": u[i], "its_percent": 100 * y[i] / f[i], "bin": " ".join(names[i]), "largest_in_percent": 100 * y[k] / f[k], "bin_percent": " ".join(names[k])}
            o[f"{w}_beyond_rounding"] = [" ".join(names[i]) for i in np.flatnonzero(big & on)]
            both = np.maximum(np.abs(A), np.abs(B)) / sig
            o[f"{w}_at_0.1_sigma"] = [" ".join(names[i]) for i in np.flatnonzero((both >= 0.1) & on)]
        res["sigma"][t] = o
        c = both[cell]
        blind = bool((np.abs(data / sig)[cell] <= 0.1).all())
        res["sigma"][t]["case"] = (1 if not res["line1_equals_version2_bit_for_bit"] else 2 if blind else 3 if not res["line7_equals_repeat1"] else
                                   4 if ((c >= 0.1) & big[cell]).any() else 5 if (c >= 0.1).any() else 6 if big[cell].any() else 7)
    res["rounding_spread_percent_16"] = [float((s / f)[cell].min() * 100), float((s / f)[cell].max() * 100)]
    res["program_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    raw = (json.dumps(res, indent=1) + "\n").encode()
    with open(out, "xb") as fh:
        fh.write(raw)
    print("written", hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    main(*sys.argv[1:])
