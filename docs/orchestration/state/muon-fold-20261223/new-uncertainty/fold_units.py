#!/usr/bin/env python3
"""The muon folds (table205) and the hadronic folds (T1h) in units of another reported uncertainty. Only the uncertainty changes.

    python -I fold_units.py --projection FILE --projection-sha SHA --cells FILE --cells-sha SHA --out NAME.json

FILE: version 2's projection.json and cells.csv made with the new covariance. Opens no event file, only the sums of 23 December.
The reviewed programs t1/table205.py and t1h/read_h.py are used unchanged. Both uncertainties are printed side by side, whatever comes out.
Controls, all before any new number is shown:
  A  every fixed input and program has its sha256; the two new files have the ones given
  B  with the old uncertainty, the old results come out again: table205.tsv byte for byte, table205.log's counts, and read-1.json's sets and meaning exactly
  C  the new files have the same bins, the same edges and the same central values (relative difference at most 1e-12), and every new uncertainty is finite and above 0
  E  each of the five views and cells.csv has other uncertainties than before: old files never pass as new ones (--rehearsal turns this off, and the output says REHEARSAL)
  D  what doesn't depend on the uncertainty (misfit, statistical error, chi2, reading) is the same in both
"""
import argparse, csv, hashlib, importlib.util, io, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.dirname(HERE)
PIN = {"t1/table205.py": "04cec12e689804880fee386d2293699451d70f379eb815ffcd9c39c0d60d3c87", "t1h/read_h.py": "4e5a30685b64371f66c8f2b185553fc71af6e832aa9a6810fc3be5ffb25293a7", "t1h/hist_h.py": "553c038a1357fc87dbdf314a1bca86ac7ab5670c30dbdf5b3c1afff004d973a2",
       "t1/hist-1.npz": "c61fd6b81c3edaddecddeb0c954d6cd9ce4e4dc31b64f6b063f5e87410ff1901", "t1h/hist-h-1.npz": "605a10a9dcd45235a0e74f2811749e224e085e6bfe98dd954d60c1082920d1bf",
       "t1/in/projection.json": "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2", "t1h/in/cells.csv": "6a4a4430f4f96014e6fa5163a81943a6481f87a05046666d9db27547d0443017",
       "t1/in/four-results.json": "17b405c0ddd560e9fa2caab525e6d245b0c584b9ecbac1c2a909f702a05ca52d", "t1/table205.tsv": "4387b1954dda81dc13f89803910018d008dcd96e9f63a736d423d26f4efc6d93", "t1/table205.log": "f9ec6dc363591ff9f7c3ccdb340485e9ceb37547e4d025416a86afa9909767b3", "t1h/read-1.json": "9a2891af760fefcb0e906d7afd9bba064364db57b893221fc86dce1f7d43a4e4"}
VIEWS = ("M205", "J-Eav-W", "P-Eav", "P-q3", "P-W")
SIZES = ("size", "above half of the reported uncertainty", "above the whole", "share of the counts above half and above the whole, %", "above half, above the whole, but within 3 e (not counted)")


def stop(text):
    sys.exit("STOP " + text)


def raw(path, want):
    b = open(path, "rb").read()
    if hashlib.sha256(b).hexdigest() != want:
        stop(f"{os.path.basename(path)}: another sha256")
    return b


def module(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def muon(T, h, views, four):
    """table205.main() without its file handling: the table, the counts, and the two results beside it"""
    v = views["M205"]
    c, f, u = np.array(v["cells"]), np.array(v["f_B"]), np.array(v["sigma"])
    m, s, r, counts = T.compare(*(h["minerva_" + k][c] for k in ("N", "B", "VB", "FW", "VFW")), f, u)
    N, scale = h["minerva_N"][c], {}
    if four["cells"] != v["cells"]:
        stop("C the bins of the committed results differ")
    for name, key in (("separate 2D", "separate_2d"), ("our IBU", "ibu_2d")):
        ratio = np.ones(224)
        ratio[c] = f / np.array(four["projection"]) * np.array(four[key]) / np.array(v["prior_tune_v1"])
        fw, vfw = h["minerva_M"] @ ratio, h["minerva_VM"] @ ratio ** 2
        scale[name] = T.compare(*(h["minerva_" + k][c] for k in ("N", "B", "VB")), fw[c], vfw[c], f, u)[3]
    out = io.StringIO()
    out.write("pT_lo\tpT_hi\tppar_lo\tppar_hi\tmeasured_counts\tmisfit_pct\tstat_error_pct\treported_uncertainty_pct\tmisfit_over_stat\tmisfit_over_reported\n")
    for i, k in enumerate(c):
        a, b = divmod(int(k), 16)
        out.write("\t".join([f"{T.PT[a]:g}", f"{T.PT[a + 1]:g}", f"{T.PZ[b]:g}", f"{T.PZ[b + 1]:g}", f"{N[i]:.0f}"] + [f"{100 * x[i]:.2f}" for x in (m, s, r)] + [f"{m[i] / s[i]:.1f}", f"{m[i] / r[i]:.2f}"]) + "\n")
    text = {"counts of 205, and share of the measured counts in %": counts, "the same for the other two results, 2D response": scale,
            "median |misfit|, stat, reported in %": [round(100 * float(np.median(x)), 2) for x in (np.abs(m), s, r)],
            "bins with |misfit| > reported (pT, p|| low edges; misfit, reported in %)": [[T.PT[int(k) // 16], T.PZ[int(k) % 16], round(100 * m[i], 1), round(100 * r[i], 1)] for i, k in enumerate(c) if abs(m[i]) > r[i]]}
    return out.getvalue(), text


def same_centre(old, new, rows_old, rows_new):
    """control C: only the uncertainty may differ"""
    def near(a, b, what):
        a, b = np.array(a, float), np.array(b, float)
        if a.shape != b.shape or not np.all(np.isfinite(b)) or np.any(np.abs(b - a) > 1e-12 * np.abs(a)):
            stop(f"C {what}: not the central values of 23 December")

    def positive(x, what):
        x = np.array(x, float)
        if not (np.all(np.isfinite(x)) and np.all(x > 0)):
            stop(f"C {what}: an uncertainty is not a positive number")
    for k in VIEWS:
        if k not in new or new[k]["cells"] != old[k]["cells"] or len(new[k]["sigma"]) != len(old[k]["cells"]):
            stop(f"C {k}: other bins")
        near(old[k]["f_B"], new[k]["f_B"], k)
        near(old[k]["prior_tune_v1"], new[k]["prior_tune_v1"], k + " simulation")
        positive(new[k]["sigma"], k)
    edges = [n for n in rows_old[0] if n.endswith(("_lo", "_hi"))]
    if [r["cell"] for r in rows_new] != [r["cell"] for r in rows_old] or any(float(a[n]) != float(b[n]) for a, b in zip(rows_old, rows_new) for n in edges):
        stop("C cells.csv: other cells or edges")
    near([r["f_cm2_per_nucleon"] for r in rows_old], [r["f_cm2_per_nucleon"] for r in rows_new], "cells.csv")
    positive([r["sigma_cm2_per_nucleon"] for r in rows_new], "cells.csv")


def really_new(old, new, rows_old, rows_new):
    """control E"""
    sixteen = lambda rows: [float(r["sigma_cm2_per_nucleon"]) for r in rows]
    for what, a, b in [(k, old[k]["sigma"], new[k]["sigma"]) for k in VIEWS] + [("cells.csv", sixteen(rows_old), sixteen(rows_new))]:
        if list(a) == list(b):
            stop(f"E {what}: exactly the old uncertainties, so this isn't the new file")


def without_size(sets):
    """a set's results without everything that depends on the reported uncertainty"""
    out = {}
    for name, v in sets.items():
        w = {k: x for k, x in v.items() if k not in SIZES}
        w["largest misfit"] = {k: x for k, x in v["largest misfit"].items() if k != "reported, %"}
        w["[bin, misfit %, e %, reported %, counts]"] = [r[:3] + r[4:] for r in v["[bin, misfit %, e %, reported %, counts]"]]
        out[name] = w
    return out


def main(argv=None, up=UP, pin=PIN):
    p = argparse.ArgumentParser()
    for k in ("--projection", "--projection-sha", "--cells", "--cells-sha", "--out"):
        p.add_argument(k, required=True)
    p.add_argument("--rehearsal", action="store_true")
    a = p.parse_args(argv)
    if a.out != os.path.basename(a.out) or not a.out.endswith(".json") or os.path.exists(os.path.join(HERE, a.out)):
        stop("--out is a new file name ending in .json")
    b = {k: raw(os.path.join(up, k), want) for k, want in pin.items()}
    T, R = module("table205", os.path.join(up, "t1/table205.py")), module("read_h", os.path.join(up, "t1h/read_h.py"))
    h, hh = (np.load(io.BytesIO(b[k]), allow_pickle=False) for k in ("t1/hist-1.npz", "t1h/hist-h-1.npz"))
    four, before = json.loads(b["t1/in/four-results.json"]), json.loads(b["t1h/read-1.json"])
    rows = lambda x: list(csv.DictReader(io.StringIO(x.decode())))
    old, rows_old = json.loads(b["t1/in/projection.json"])["views"], rows(b["t1h/in/cells.csv"])
    # B: the old uncertainty gives the old results
    table, text = muon(T, h, old, four)
    sixteen = json.loads(json.dumps(R.analyse(hh, h, rows_old, old)))
    if table.encode() != b["t1/table205.tsv"] or json.loads(json.dumps(text)) != json.loads(b["t1/table205.log"]):
        stop("B the old muon table doesn't come out again")
    if any(sixteen.get(k) != before.get(k) for k in ("controls", "sets", "meaning")) or "sets" not in sixteen:
        stop("B the old hadronic results don't come out again")
    # the new uncertainty
    new, rows_new = json.loads(raw(a.projection, a.projection_sha))["views"], rows(raw(a.cells, a.cells_sha))
    same_centre(old, new, rows_old, rows_new)
    if not a.rehearsal:
        really_new(old, new, rows_old, rows_new)
    table2, text2 = muon(T, h, new, four)
    sixteen2 = json.loads(json.dumps(R.analyse(hh, h, rows_new, new)))
    keep = lambda t: [x.split("\t")[:7] + x.split("\t")[8:9] for x in t.splitlines()]
    stat = lambda t: {k: v for k, v in t["counts of 205, and share of the measured counts in %"].items() if "stat" in k}
    if "sets" not in sixteen2 or without_size(sixteen2["sets"]) != without_size(sixteen["sets"]) or keep(table) != keep(table2) or stat(text) != stat(text2):
        stop("D a number that doesn't depend on the uncertainty changed")
    out = {"schema": "science-fold-units/1", "status": "REHEARSAL, no result" if a.rehearsal else "PRELIMINARY", "what changed": "only the reported uncertainty", "program_sha256": hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest(),
           "new files": {"projection.json": a.projection_sha, "cells.csv": a.cells_sha}, "controls": "A to D passed, E skipped" if a.rehearsal else "A to E passed",
           "muon": {"old": text, "new": text2, "table old": table, "table new": table2},
           "hadronic": {k: {"old": sixteen[k], "new": sixteen2[k]} for k in ("sets", "meaning")}}
    with open(os.path.join(HERE, a.out), "x") as f:
        json.dump(out, f, indent=1)
    print("REHEARSAL, controls A to D passed;" if a.rehearsal else "controls A to E passed;", a.out, "written")


if __name__ == "__main__":
    main()
