#!/usr/bin/env python3
"""T1f, step 2: compare the folds of T1 and T1h with the cleaned counts (T1f-RULES.md beside this file). Opens no event file.

    ~/venv-parity/bin/python -I read_f.py --clean NAME.npz --out NAME.json
"""
import argparse, csv, hashlib, importlib.util, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
IN = {"../t1h/read_h.py": "4e5a30685b64371f66c8f2b185553fc71af6e832aa9a6810fc3be5ffb25293a7", "../t1h/hist_h.py": "553c038a1357fc87dbdf314a1bca86ac7ab5670c30dbdf5b3c1afff004d973a2",
      "../t1h/hist-h-1.npz": "605a10a9dcd45235a0e74f2811749e224e085e6bfe98dd954d60c1082920d1bf", "../t1/hist-1.npz": "c61fd6b81c3edaddecddeb0c954d6cd9ce4e4dc31b64f6b063f5e87410ff1901",
      "../t1h/in/cells.csv": "6a4a4430f4f96014e6fa5163a81943a6481f87a05046666d9db27547d0443017", "../t1h/in/projection.json": "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2"}
KNOWN = {"muon bins": (8.979 * 205, .0005 * 205), "sixteen": (2774.2, .051), "E_avail x W": (10789.7, .051), "E_avail": (1224.1, .051), "q3": (462.0, .051), "W": (1018.8, .051)}
FIVE = ("R02", "R03", "R07", "R10", "R11")
MUON_FITS, TOTAL = 1 + 3 * np.sqrt(2 / 205), .001
ROWS, ON_BACKGROUND, WITHIN = (4091579, 621445), 98968.17316556805, .005         # nd-unfolding/tests/fixtures/e2a1_real/committed_metas.json, "refinement"


def reading(share, xr, fits):
    return "explains it" if xr <= fits else "explains at least half" if share >= .5 else "explains a part" if share >= .1 else "isn't the cause"


def one(y, R, f, e2, names, fits):
    x = lambda a, b: float(np.sum((a - b) ** 2 / e2))
    s = float(np.sum((y - R) * (y - f) / e2)) / x(y, f)
    i = int(np.argmax(np.abs(R / y - 1)))
    return {"reading": reading(s, x(R, f), fits), "share explained, %": round(100 * s, 1), "1 - X_R/X_y, %": round(100 * (1 - x(R, f) / x(y, f)), 1), "X_y": round(x(y, f), 1), "X_R": round(x(R, f), 1), "n": len(y), "fits up to": round(fits, 1), "cleaned against measured - background: sum (R - y)^2 / e^2": round(x(R, y), 2),
            "largest R/y - 1": [names[i], round(100 * float(R[i] / y[i] - 1), 2)], "total R/y - 1, %": round(100 * float(R.sum() / y.sum() - 1), 4)}


def analyse(c, meta, h, t, grids, limit, few):
    """c: cleaned sums and meta: their record, h: T1h's boxes, t: T1's sums, grids: {set: (bin of every box, names)}"""
    ctl, res, cells = {}, {}, {}
    use = t["minerva_N"] > 0
    y, f, e2 = (t["minerva_N"] - t["minerva_B"])[use], t["minerva_FW"][use], (t["minerva_N"] + t["minerva_VB"] + t["minerva_VFW"])[use]
    res["muon bins"] = one(y, c["R_muon"][use], f, e2, [f"pT bin {i // 16}, p|| bin {i % 16}" for i in np.flatnonzero(use)], MUON_FITS * use.sum())
    x = meta["cleaned weight on background rows"] / ON_BACKGROUND - 1
    ctl["3 the recorded cleaning: rows, weight on background rows"] = [(meta["measured rows"], meta["background rows"]) == ROWS and abs(x) <= WITHIN, {"off by, %": round(100 * x, 4), "rows set to zero (recorded: 2147)": meta["rows set to zero"]}]
    for name, (b, names) in grids.items():
        tot = lambda v: np.bincount(b[b >= 0], v[b >= 0], len(names))
        N, B, VB, F, VF, R = (tot(v) for v in (h["N"], h["B"], h["VB"], h["F"], h["VF"], c["R_box"]))
        k = N >= few
        res[name] = one((N - B)[k], R[k], F[k], (N + VB + VF)[k], [n for n, u in zip(names, k) if u], limit(int(k.sum())))
        if name == "sixteen":
            cells = {n: {"R/y - 1, %": round(100 * float(R[i] / (N - B)[i] - 1), 2), "y/f - 1, %": round(100 * float((N - B)[i] / F[i] - 1), 2), "R/f - 1, %": round(100 * float(R[i] / F[i] - 1), 2)} for i, n in enumerate(names) if n in FIVE}
    off = {k: abs(res[k]["X_y"] - v) for k, (v, d) in KNOWN.items()}
    ctl["2 the known misfits"] = [all(off[k] <= KNOWN[k][1] + .05 for k in KNOWN), {k: res[k]["X_y"] for k in KNOWN}]
    x = float(c["R_muon"].sum() / (t["minerva_N"] - t["minerva_B"]).sum() - 1)
    ctl["4 the total"] = [abs(x) <= TOTAL, round(x, 7)]
    ctl = {k: [bool(a), b] for k, (a, b) in ctl.items()}
    if not all(a for a, _ in ctl.values()):
        return {"controls": ctl, "meaning": "STOP: a control failed, no reading"}
    rs = {v["reading"] for v in res.values()}
    say = "the background removal (A4) is out for these sums, if the repeat matches the central run's cleaning: learner, missed events or hadron response" if rs == {"isn't the cause"} else "every set: " + rs.pop() if len(rs) == 1 else "the sets read differently, each on its own"
    return {"controls": ctl, "sets": res, "five cells": cells, "meaning": say}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--clean", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args(argv)
    if a.clean != os.path.basename(a.clean) or a.out != os.path.basename(a.out) or not a.out.endswith(".json"):
        sys.exit("STOP file names, not paths")
    sha = lambda q: hashlib.sha256(open(os.path.join(HERE, q), "rb").read()).hexdigest()
    for k, want in IN.items():
        if sha(k) != want:
            sys.exit(f"STOP {k}: another sha256")
    s = importlib.util.spec_from_file_location("read_h", os.path.join(HERE, "../t1h/read_h.py"))
    R = importlib.util.module_from_spec(s)
    s.loader.exec_module(R)
    c = np.load(os.path.join(HERE, a.clean), allow_pickle=False)
    meta = json.loads(str(c["meta"]))
    if meta["program_sha256"] != sha("clean_f.py") or meta["trees"] != 400:
        sys.exit("STOP the cleaned sums come from another program")
    sets, _, ix = R.grids(list(csv.DictReader(open(os.path.join(HERE, "../t1h/in/cells.csv")))))
    sets.update(R.spectra(ix, json.load(open(os.path.join(HERE, "../t1h/in/projection.json")))["views"]))
    out = {"schema": "science-t1f/1", "status": "PRELIMINARY", "rules_sha256": sha("T1f-RULES.md"), "program_sha256": sha("read_f.py"), "clean": [sha(a.clean), meta],
           **analyse(c, meta, np.load(os.path.join(HERE, "../t1h/hist-h-1.npz"), allow_pickle=False), np.load(os.path.join(HERE, "../t1/hist-1.npz"), allow_pickle=False), {k: v[:2] for k, v in sets.items()}, R.limit, R.FEW)}
    with open(os.path.join(HERE, a.out), "x") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
