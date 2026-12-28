#!/usr/bin/env python3
"""r (root mean square of the ten controls' shifts) against s (printed statistical / printed total uncertainty), per printed bin. Rules: RULES-3.md.

    python -I compare_stat.py --out NAME.json [--cells FILE.json --cells-sha SHA]

FILE.json: {"R00": s, ...} for the sixteen cells, made from the record ens-build names. Without it the program compares the other 334 bins and says PARTIAL."""
import argparse, csv, hashlib, json, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
SHA = {"RULES-3.md": "4302656834897f35534efeb20be43f7d43173a497e0c494a41990dc5aed27ee1",
       "read-runs-3.json": "ea46a6f947ef62832e792e3d464d3e598e0f4b0d3adc7825d1c9ac40861f0b55",
       "bins.tsv": "102fd6ccbeb439557f647e876306aec559957940483d786c4921b8f6100d7fba",
       "in/projection.json": "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2",
       "../t1/hist-1.npz": None}
YES = "no larger than the statistical uncertainty that we print, which comes from replicas that change the input far more"


def need(ok, why):
    if not ok:
        raise SystemExit("STOP " + why)


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def compare(names, shifts, s):
    """shifts: ten arrays over all bins; s: name -> stat/total. Returns rows (name, r, s) of the bins that have an s."""
    need(len(shifts) == 10, f"{len(shifts)} controls")
    r = np.sqrt(np.mean(np.square(shifts), 0))
    need(r.shape == (len(names),) and np.all(np.isfinite(r)), "r")
    need(all(np.isfinite(v) and 0 < v <= 1 + 1e-12 for v in s.values()), "an s is not between 0 and 1")
    return [(n, float(a), float(s[n])) for n, a in zip(names, r) if n in s]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--cells"); ap.add_argument("--cells-sha"); a = ap.parse_args()
    out = os.path.join(HERE, a.out); need(not os.path.exists(out), "output exists")
    for k, v in SHA.items():
        need(v is None or sha(os.path.join(HERE, k)) == v, f"{k}: another sha256")
    with open(os.path.join(HERE, "read-runs-3.json")) as f:
        d = json.load(f)
    names, x = d["names"], d["x"]
    need(len(names) == len(set(names)) == 350, "bins")
    with open(os.path.join(HERE, "bins.tsv")) as f:
        rows = list(csv.reader(f, delimiter="\t"))[1:]
    total = {f"{q[0]} {q[1]}": float(q[-1]) for q in rows}
    need(list(total) == names, "bins.tsv has another order")
    with open(os.path.join(HERE, "in", "projection.json")) as f:
        views = json.load(f)["views"]
    s = {}
    for v, q in views.items():
        mine = [n for n in names if n.split(" ")[0] == v]
        f_b, sig, stat = (np.array(z) for z in (q["f_B"], q["sigma"], q["sigma_by_block"]["stat"]))
        need(len(mine) == len(f_b) == len(sig) == len(stat), f"{v}: number of bins")
        need(np.allclose(sig / f_b, [total[n] for n in mine], rtol=1e-6, atol=0), f"{v}: the total differs from bins.tsv")
        s.update(zip(mine, stat / sig))
    if a.cells:
        need(sha(os.path.join(HERE, a.cells)) == a.cells_sha, "cells file: another sha256")
        with open(os.path.join(HERE, a.cells)) as f:
            c = json.load(f)
        need(sorted(c) == [f"R{i:02d}" for i in range(16)], "sixteen cells")
        s.update({f"cells16 {k}": v for k, v in c.items()})
    res = compare(names, [np.array(x[f"K{i}"]) for i in range(1, 11)], s)
    need(len(res) == (350 if a.cells else 334), f"{len(res)} bins compared")
    over = sorted((q for q in res if q[1] > q[2]), key=lambda q: -q[1] / q[2])
    with np.load(os.path.join(HERE, "..", "t1", "hist-1.npz"), allow_pickle=False) as z:
        data = z["minerva_N5"].reshape(14, 16)
    part = "" if a.cells else "PARTIAL (the sixteen cells are missing) | "
    print("READING", part + (YES if not over else f"r > s in {len(over)} of {len(res)} bins: list, no conclusion"))
    for v in dict.fromkeys(n.split(" ")[0] for n in names):
        q = [(r, t) for n, r, t in res if n.split(" ")[0] == v]
        if q:
            print(f"{v} {len(q)} bins | largest r/s {max(r / t for r, t in q):.3f} | median r/s {np.median([r / t for r, t in q]):.3f} | r>s in {sum(r > t for r, t in q)}")
    print("| bin | r | s | r/s | data events |\n|---|---|---|---|---|")
    for n, r, t in over:
        v, b = n.split(" ")
        c = data[tuple(map(int, b.split("/")))] if v == "M205" else data[int(b)].sum() if v == "P-pT" else data[:, int(b)].sum() if v == "P-pz" else None
        print(f"| {n} | {r:.3f} | {t:.3f} | {r / t:.2f} | {'not counted' if c is None else 'fewer than 10' if c < 10 else format(int(float(f'{c:.1e}')), ',')} |")
    with open(out, "w") as f:
        json.dump({"complete": bool(a.cells), "bins": res, "over": [q[0] for q in over]}, f)
    print(a.out, sha(out))


if __name__ == "__main__":
    main()
