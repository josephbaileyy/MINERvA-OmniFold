"""Repeats model-bias-cover with another covariance. Nothing changes but the uncertainty: truths, central values, limits and rules are those of 24 December.
The nine programs stay as they are on main. This one copies them into a new folder, replaces the places and sha256 sums of the two uncertainty files there
(each replacement must be found exactly as often as it says), and starts them in the order of 24 December.
usage: python3 -I -B repeat.py --projection FILE --projection-sha256 SUM --cells FILE --cells-sha256 SUM --out NEW_FOLDER"""
import argparse, csv, hashlib, json, os, shutil, subprocess, sys
from pathlib import Path
H = Path("/home/agent/director-tools/hub"); OLD = H/"model-bias-cover-20261224"; OLD_P = H/"science/t1h/in/projection.json"
PROGRAMS = ("cover.py", "cover_spectra.py", "cover_second.py", "cover_sentences.py", "after_result.py", "after_thin.py", "share_below08.py", "mark_bins.py", "prior_shift.py")
SUMS = json.loads((Path(__file__).resolve().parent/"old-sums.json").read_text())          # the programs, rules and inputs of 24 December
E673, E92A = SUMS["projection.json"], SUMS["in/vf139.csv"]
def need(ok, what):
    if not ok: raise SystemExit("STOP: " + what)
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def same_but_uncertainty(new_p, new_c):
    """Bins, central values and the prior must be those of today, number for number."""
    a, b = (json.loads(Path(p).read_text())["views"] for p in (OLD_P, new_p))
    for v in ("P-Eav", "P-q3", "P-W", "J-Eav-W", "J-Eav-q3"):
        need(v in b, f"view {v} is missing")
        for k in ("cells", "labels", "f_B", "prior_tune_v1"): need(a[v][k] == b[v][k], f"{k} of {v} isn't today's")
        n = len(a[v]["cells"]); s = b[v]["sigma"]; c = b[v]["correlation"]
        need(len(s) == n and all(x > 0 for x in s) and len(c) == n and all(len(r) == n for r in c), f"sigma or correlation of {v}")
        need(all(abs(c[i][i]-1) < 1e-9 for i in range(n)) and all(abs(c[i][j]-c[j][i]) < 1e-9 for i in range(n) for j in range(i)), f"correlation of {v}")
        need("C_model" in b[v]["sigma_by_block"], f"no starting-shape term in {v}")
        need(all(abs(sum(x[i]**2 for x in b[v]["sigma_by_block"].values())/s[i]**2-1) < 1e-9 for i in range(n)), f"the parts of the uncertainty of {v} don't add up")
    x, y = (list(csv.DictReader(open(p))) for p in (OLD/"in/vf139.csv", new_c)); need(len(x) == len(y) == 16, "sixteen cells")
    need(list(x[0]) == list(y[0]), "columns of the cell file"); fixed = [k for k in x[0] if "sigma" not in k.lower()]
    for p, q in zip(x, y):
        for k in SUMS["cell columns that must not change"]: need(k in fixed and p[k] == q[k], f"{k} of {p['cell']} isn't today's")
    parts = {v: sorted(k for k in {*a[v]["sigma_by_block"], *b[v]["sigma_by_block"]} if differs(a[v]["sigma_by_block"].get(k), b[v]["sigma_by_block"].get(k)))
             for v in ("P-Eav", "P-q3", "P-W", "J-Eav-W", "J-Eav-q3")}
    return [k for k in x[0] if any(p[k] != q[k] for p, q in zip(x, y))], parts
def differs(x, y): return x is None or y is None or any(abs(p-q) > 1e-12*max(abs(p), abs(q)) for p, q in zip(x, y))
def swap(text, pairs, name):
    for a, b, n in pairs: need(text.count(a) == n, f"{name}: {a[:60]!r} found {text.count(a)} times, not {n}"); text = text.replace(a, b)
    return text
def main():
    ap = argparse.ArgumentParser(allow_abbrev=False)
    for k in ("projection", "projection-sha256", "cells", "cells-sha256", "out"): ap.add_argument("--" + k, required=True)
    a = ap.parse_args(); P, C, OUT = Path(a.projection), Path(a.cells), Path(a.out)
    need(all(p.is_absolute() for p in (P, C, OUT)), "full paths only"); need(not OUT.exists(), "the output folder exists")
    for f, s in ((P, a.projection_sha256), (C, a.cells_sha256)): need(len(s) == 64 and sha(f) == s, f"sha256 of {f}")
    for n, s in SUMS.items():
        if n != "projection.json" and not n.startswith(("cell columns", "../")): need(sha(OLD/n) == s, f"sha256 of {OLD/n}")
    for n, s in SUMS.items():                                    # read by the programs from the hub: the bin sums and the list of the 222 files
        if n.startswith("../"): need(sha(H/n[3:]) == s, f"sha256 of {H/n[3:]}")
    need(sha(OLD_P) == E673, "sha256 of today's projection.json"); changed, parts = same_but_uncertainty(P, C)
    need((a.projection_sha256 == E673) == (a.cells_sha256 == E92A), "one of the two files is today's and the other is new")
    print("parts of the uncertainty that differ from today's:", json.dumps(parts), "| columns of the cell file:", json.dumps(changed), flush=True)
    OUT.mkdir(mode=0o700); (OUT/"in").mkdir()
    for n in SUMS:
        if n.startswith("in/") or n.endswith(".md"): shutil.copyfile(OLD/n, OUT/n)
    shutil.copyfile(C, OUT/"in/vf139.csv"); shutil.copyfile(P, OUT/"in/projection.json"); need(sha(OUT/"in/vf139.csv") == a.cells_sha256 and sha(OUT/"in/projection.json") == a.projection_sha256, "copies")
    newp = f'Path({str(OUT/"in/projection.json")!r})'; hub = f'Path({str(H)!r})'; PS, CS = a.projection_sha256, a.cells_sha256
    pairs = {"cover.py": [('H/"science/t1h/in/projection.json"', newp, 2), ('"e673fd94"', repr(PS), 1)],
             "cover_spectra.py": [('H/"science/t1h/in/projection.json"', newp, 1), ('"e673fd94"', repr(PS), 1), (E92A, CS, 1), (SUMS["cover-1.json"], "@COVER@", 1)],
             "cover_second.py": [], "cover_sentences.py": [], "after_thin.py": [],
             "after_result.py": [("Path.home()/'director-tools/hub/model-bias-cover-20261224'", f"Path({str(OUT)!r})", 1)],
             "share_below08.py": [('M.parent/"science/t1h/in/projection.json"', newp, 1), ("M.parent/", hub + "/", 2)],
             "mark_bins.py": [('M.parent/"science/t1h/in/projection.json"', newp, 1), ("M.parent/", hub + "/", 2)],
             "prior_shift.py": [('H/"science/t1h/in/projection.json"', newp, 1), (E673, PS, 1)]}
    def write(n, extra=()): (OUT/n).write_text(swap(swap((OLD/n).read_text(), pairs[n], n), extra, n))
    for n in PROGRAMS:
        if n != "cover_spectra.py": write(n)
    env = {"PATH": "/usr/bin:/bin", "HOME": "/home/agent", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
    def run(n, out, *args):
        with open(OUT/out, "w") as o, open(OUT/(out + ".err"), "w") as e: r = subprocess.run([sys.executable, "-I", "-B", str(OUT/n), *map(str, args)], stdout=o, stderr=e, env=env, cwd=OUT)
        need(r.returncode == 0, f"{n} ended with {r.returncode}; see {OUT/(out + '.err')}"); print("done", n, flush=True)
    I = OUT/"in"
    run("cover.py", "cover-1.txt", I, I, OUT/"cover-1.json", CS, SUMS["in/vf135.csv"])
    write("cover_spectra.py", [("@COVER@", sha(OUT/"cover-1.json"), 1)])
    run("cover_spectra.py", "spectra-1.txt", I, OUT/"cover-1.json", OUT/"spectra-1.json")
    run("cover_second.py", "second-1.txt", I, OUT/"cover-1.json", OUT/"second-1.json")
    run("cover_sentences.py", "sentences-2.txt", I, OUT/"cover-1.json", I/"bin-counts.json", OUT/"sentences-2.json")
    run("after_result.py", "after-result-1.txt"); run("after_thin.py", "after-thin-1.txt"); run("share_below08.py", "share-below08-1.txt")
    run("mark_bins.py", "mark-bins-1.txt", OUT/"marks.json"); run("prior_shift.py", "prior-shift-1.txt")
    res = [f"{x}-1.{y}" for x in ("cover", "spectra", "second") for y in ("txt", "json")] + ["sentences-2.txt", "sentences-2.json", "after-result-1.txt", "after-thin-1.txt", "share-below08-1.txt", "mark-bins-1.txt", "marks.json", "prior-shift-1.txt"]
    (OUT/"RUN.json").write_text(json.dumps({"projection": {"file": str(P), "sha256": PS}, "cells": {"file": str(C), "sha256": CS}, "cell columns that differ from today's": changed, "parts of the uncertainty that differ from today's": parts, "outputs": {n: sha(OUT/n) for n in res},
        "same bytes as on 24 December": [n for n in res if (OLD/n).read_bytes() == (OUT/n).read_bytes()]}, indent=1) + "\n"); print("all nine programs ended without an error")
if __name__ == "__main__": main()
