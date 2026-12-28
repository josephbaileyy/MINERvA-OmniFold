"""review: recalculates science's window/read-repeats-1.json (RULES-4.md and its addition). Own code, nothing imported from science's programs.

usage: python -I recalc_repeats.py real            opens exactly the files named in inputs-repeats.json (5d1ab109), read-only, each checked by its sum first
       python -I recalc_repeats.py made-up <new folder>   the same path on files that it makes itself, with planted answers
Prints no cross section. Its output is for science, the director and review only."""
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

W = Path("/home/agent/director-tools/hub/science/window")
SUMS = {"inputs-repeats.json": "5d1ab109fabea84528694cc846103de7763a513430b9fe7d3d3760add2f5c582",
        "read-repeats-1.json": "2589c1bef0253f334587a9f70ced265274938a79c423c8ad621f4ca81ebf2a77",
        "bins.tsv": "102fd6ccbeb439557f647e876306aec559957940483d786c4921b8f6100d7fba",
        "in/projection.json": "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2",
        "in/s1_assembly.json": "5f0667c7004e3279865d50c272cfb333c93d9c61764c54787308ada4701a0445"}
EDGES = [[0, .07, .15, .25, .33, .4, .47, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5], [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60],
         [0, .1, .2, .4, .8, 1.5, 3, 100], [0, .2, .4, .6, .8, 1.2, 2, 100], [0, 1.1, 1.4, 1.8, 2.2, 3, 100]]
SHAPE = (14, 16, 7, 7, 6)


def stop(why):
    raise SystemExit("STOP " + why)


def checked(path, want):
    b = Path(path).read_bytes()
    if hashlib.sha256(b).hexdigest() != want:
        stop(f"{path}: another sum")
    return b


def result(pin):
    with np.load(io.BytesIO(checked(pin["path"], pin["sha256"])), allow_pickle=False) as z:
        x = z["xsec_flat"].astype(np.float64)
        seeds = json.loads(str(z["meta"])) if "meta" in z.files else {}
    if x.shape != (65856,) or not np.isfinite(x).all():
        stop(f"{pin['path']}: shape or values")
    return x, (seeds.get("bootstrap_seed", "none"), seeds.get("jitter_seed", "none"))


def weights(views):
    """One row per printed bin: each cell's volume if the cell's middle lies in the bin, else 0. Muon spectra: only cells of the 205 printed muon bins."""
    mid = [(np.array(e[1:]) + np.array(e[:-1])) / 2 for e in EDGES]
    wid = [np.diff(e) for e in EDGES]
    printed = np.zeros(224)
    printed[np.array(views["M205"]["cells"], int)] = 1
    names, total, exact, M = [], [], [], []
    for line in checked(W / "bins.tsv", SUMS["bins.tsv"]).decode().splitlines()[1:]:
        q = line.split("\t")
        parts, same = [], True
        for k in range(5):
            lo, hi = q[2 + 2 * k], q[3 + 2 * k]
            if lo == "":
                parts.append(wid[k])
                continue
            lo, hi = float(lo), float(hi)
            parts.append(wid[k] * ((mid[k] > lo) & (mid[k] < hi)))
            same = same and lo in EDGES[k] and hi in EDGES[k]
        muon = np.outer(parts[0], parts[1]).ravel()
        if q[0] in ("M205", "P-pT", "P-pz", "TOT"):
            muon = muon * printed
        M.append((muon, np.einsum("i,j,k->ijk", *parts[2:]).ravel()))
        names.append(q[0] + " " + q[1]); total.append(float(q[-1])); exact.append(same)
    return names, np.array(total), np.array(exact), np.array([m for m, _ in M]), np.array([h for _, h in M])


def onto(x, mu, ha):
    return np.einsum("bi,ij,bj->b", mu, x.reshape(224, 294), ha, optimize=True)


def main(pins, old, target=None):
    views = json.loads(checked(W / "in/projection.json", SUMS["in/projection.json"]))["views"]
    cells = json.loads(checked(W / "in/s1_assembly.json", SUMS["in/s1_assembly.json"]))
    names, total, exact, mu, ha = weights(views)
    if (len(names), int(exact.sum())) != (350, 248):
        stop("bins")
    printed_s = {}
    for v, q in views.items():
        printed_s.update(zip([n for n in names if n.split(" ")[0] == v], np.array(q["sigma_by_block"]["stat"]) / np.array(q["sigma"])))
    t = dict(zip(names, total))
    printed_s.update({f"cells16 {c}": z / t[f"cells16 {c}"] for c, z in zip(cells["cells"], cells["relative_sigma"]["stat"])})
    ps = np.array([printed_s[n] for n in names]) if target is None else target
    c, _ = result(pins["central"])
    k, seeds = result(pins["control"])
    if seeds != (None, None) or not np.array_equal(c, k):
        stop("the control isn't the central")
    g = onto(c, mu, ha)
    if sorted(pins["repeats"], key=int) != [str(i) for i in range(1, 21)] or len(pins["replicas"]) != 2000 and target is None:
        stop("number of files")
    X = []
    for i in range(1, 21):
        x, seeds = result(pins["repeats"][str(i)])
        if seeds != (None, i):
            stop(f"repeat {i}: seeds {seeds}")
        X.append(onto(x, mu, ha))
    n, mean, sq, seen = 0, np.zeros(350), np.zeros(350), set()
    for q in pins["replicas"]:                                             # Welford, one replica at a time
        x, (b, j) = result(q)
        if j != 100 + b or b in seen:
            stop("a replica's seeds")
        seen.add(b)
        y = onto(x, mu, ha); n += 1
        e = y - mean; mean += e / n; sq += e * (y - mean)
    s_own = np.sqrt(sq / (n - 1)) / g / total
    print("replicas", n, "| their s against the printed one in the 248 exact bins, largest relative difference", f"{np.abs(s_own / ps - 1)[exact].max():.1e}",
          "| in the 102 others", f"{np.abs(s_own / ps - 1)[~exact].max():.1e}")
    X = np.array(X)
    d = np.sqrt(((X - X.sum(0) / 20) ** 2).sum(0) / 19) / g / total
    s = np.where(exact, ps, s_own)
    away = (g - X.mean(0)) / g / total                                      # RULES-CENTRAL.md: the central against the repeats' mean, in total uncertainties
    t = away / (d * np.sqrt(1.05))
    fine = np.abs(t).max() <= 5.46 and np.median(np.abs(t)) < 1.0
    print("CENTRAL:", "version 2's central result lies among its rounding repeats like one more of them" if fine else "NO CONCLUSION, to the director",
          "| largest |t|", round(float(np.abs(t).max()), 3), names[int(np.abs(t).argmax())], "| median |t|", round(float(np.median(np.abs(t))), 3), "| |t| > 2.09 in", int((np.abs(t) > 2.09).sum()), "of 350")
    for i in np.flatnonzero((np.abs(t) > 5.46) | (np.abs(away) > s)):
        print(f"   {names[i]}: t {t[i]:+.2f} | distance {away[i] / s[i]:+.2f} s, {away[i] / d[i]:+.2f} d, {away[i]:+.4f} of the total uncertainty")
    first = [a.split(" ")[0] for a in names]
    print("   sign of t, above/below zero:", ", ".join(f"{v} {sum(t[i] > 0 for i in range(350) if first[i] == v)}/{sum(t[i] < 0 for i in range(350) if first[i] == v)}" for v in dict.fromkeys(first)))
    q = d / s
    print("bins with d > s:", int((q > 1).sum()), "of 350;", int((q[exact] > 1).sum()), "of 248 | largest d/s", round(float(q.max()), 4), names[int(q.argmax())], "| exact bins", round(float(q[exact].max()), 4))
    sp = np.array([a.split(" ")[0] for a in names])
    for v in dict.fromkeys(sp):
        print(f"   {v:9s} {(sp == v).sum():3d} median {np.median(q[sp == v]):.3f} largest {q[sp == v].max():.3f}")
    if old is not None:
        o = {a[0]: a[1:] for a in old["bins"]}
        if list(o) != names:
            stop("another order in science's output")
        od, os_, r, oe = (np.array([o[a][i] for a in names]) for i in range(4))
        print("largest relative difference to science's d", f"{np.abs(d / od - 1).max():.1e}", "| s", f"{np.abs(s / os_ - 1).max():.1e}", "| exact marked the same:", bool(np.array_equal(oe.astype(bool), exact)))
        w = r > os_
        z = (d / r)[w]
        print("bins with r > s", int(w.sum()), "| d/r median", round(float(np.median(z)), 3), "smallest", round(float(z.min()), 3), "largest", round(float(z.max()), 3))
        away = np.abs(X.mean(0) / g - 1) / total / s
        print("remark, no reading: distance of the repeats' mean from the central, in s: median", round(float(np.median(away)), 3), "largest", round(float(away.max()), 3), "bins above 1:", int((away > 1).sum()))
    return d, s, t


def made_up(folder):
    top = Path(folder)
    top.mkdir()
    rng = np.random.default_rng(3)
    c = rng.uniform(1, 2, 65856)

    def pin(n, x, b, j):
        np.savez(top / n, xsec_flat=x, meta=json.dumps({"bootstrap_seed": b, "jitter_seed": j}))
        return {"path": str(top / n), "sha256": hashlib.sha256((top / n).read_bytes()).hexdigest()}
    a = np.arange(1, 21) - 10.5                                             # planted: every bin of every repeat moves by a * 1e-3
    rep = {str(i): pin(f"r{i}.npz", c * (1 + 1e-3 * a[i - 1]), None, i) for i in range(1, 21)}
    u = np.linspace(-1, 1, 30)
    reps = [pin(f"b{b}.npz", c * (1 + 1e-2 * u[b - 1]), b, 100 + b) for b in range(1, 31)]
    total = np.array([float(q.split("\t")[-1]) for q in (W / "bins.tsv").read_text().splitlines()[1:]])
    want_d, want_s = 1e-3 * np.std(a, ddof=1) / total, 1e-2 * np.std(u, ddof=1) / total
    pins = {"central": pin("c.npz", c, None, None), "control": pin("k.npz", c, None, None), "repeats": rep, "replicas": reps}
    d, s, _ = main(pins, None, want_s)
    print("made-up: d and s as planted, largest relative differences", f"{np.abs(d / want_d - 1).max():.1e} {np.abs(s / want_s - 1).max():.1e}")
    moved = c * (1 + 5e-3)
    _, _, t = main({**pins, "central": pin("c5.npz", moved, None, None), "control": pin("k5.npz", moved, None, None)}, None, want_s / 1.005)
    print("made-up: t as planted, largest relative difference", f"{np.abs(t / (5 / np.std(a, ddof=1) / np.sqrt(1.05)) - 1).max():.1e}")
    for word, bad in (("another control", {"control": pin("k2.npz", c * (1 + 1e-15 * 4), None, None)}), ("a repeat with another seed", {"repeats": {**rep, "4": pin("r4b.npz", c * 1.1, None, 5)}}),
                      ("a wrong sum", {"central": {**pins["central"], "sha256": "0" * 64}})):
        try:
            main({**pins, **bad}, None, want_s)
            print(word, "NOT stopped")
        except SystemExit as e:
            print(word, "->", str(e)[:12], "...", str(e).split("/")[-1])


if __name__ == "__main__":
    if sys.argv[1:] == ["real"]:
        main(json.loads(checked(W / "inputs-repeats.json", SUMS["inputs-repeats.json"])), json.loads(checked(W / "read-repeats-1.json", SUMS["read-repeats-1.json"])))
    elif len(sys.argv) == 3 and sys.argv[1] == "made-up":
        made_up(sys.argv[2])
    else:
        stop("usage")
