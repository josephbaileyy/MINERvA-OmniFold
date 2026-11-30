#!/usr/bin/env python3
"""Build package-rc11: package-rc10 plus the refined 3D result's one-dimensional projections that the note plots.

usage (figenv: ROOT and matplotlib 3.10.8):
  python3 -I build_rc11.py RC10_DIR P3_ROOT TREE README_RC11 REPLAY_DIR OUT_DIR
    RC10_DIR     package-rc10 (read only; its SHA256SUMS must check)
    P3_ROOT      RE-1 run 2's xsec_3d_p3.root (sha256 c16b622b..., fetched by RE1F to ~/re1-3d4d-data)
    TREE         a checkout of the analysis repository (the figure pickles and their sha-checked loader)
    README_RC11  the rc11 README (tools/RC11-README.md)
    REPLAY_DIR   tools/build_rc11_replay.py's output: the RC11 replay tarball and RC11-SHA256SUMS.txt
    OUT_DIR      must not exist

The director's scope (2026-11-29): only this work's refined-3D projection arrays that Fig. 6 (fig:modedecomp) and
Fig. 19 (fig:3dmodels) plot, with their edges, bound to c16b622b and to the plotted values. Not the 3D grid, not the
4D result, no generator or mode arrays. Checks, each fatal:
  1. every rc10 file matches rc10's SHA256SUMS, and SHA256SUMS lists every file;
  2. P3_ROOT's sha256 is c16b622b...;
  3. hXSec_pt, hXSec_pz and hXSec_eavail are hXSec3D projected with the other two axes' bin widths (all bins,
     catch bin included), to 1e-12 relative;
  4. every point Fig. 19 and Fig. 6 plot for this work (read from their pinned pickles through
     restyle_family4.load, which checks each pickle's sha256) equals the histogram's value in its bin, bit for bit,
     at that bin's centre; the bins each figure plots are recorded;
  5. the replay: REPLAY_DIR's tarball has the sha256 pinned here and the one RC11-SHA256SUMS.txt names, and it
     replaces rc10's tarball and RC10-SHA256SUMS.txt (build_rc11_replay.py checks it is RC10's with README.md only
     changed);
  6. the output: rc10's files byte for byte except README.md, SHA256SUMS and the replay pair, plus
     result-products-3d-projections/ and the RC11 replay pair; SHA256SUMS lists every file and checks.
"""
import csv
import hashlib
import io
import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np

P3_SHA = "c16b622b4970800121b1d92dad91407878e0f4546375bfe27cdd3257d46d8c63"
NEWDIR = "result-products-3d-projections"
RC11_REPLAY_SHA = "b9b96d3937ff3558fb850226df026fc3c995ae7a11001b44a5ea189bac8cb395"
REPLAY_OLD = ("replay/minerva-omnifold-article-release-rc10.tar.gz", "replay/RC10-SHA256SUMS.txt")
REPLAY_NEW = ("replay/minerva-omnifold-article-release-rc11.tar.gz", "replay/RC11-SHA256SUMS.txt")
AXES = {  # histogram, csv name, unit of the density, the axis label
    "pt": ("hXSec_pt", "dsigma_dpT.csv", "cm2 per GeV/c per nucleon", "p_T (GeV/c)"),
    "pz": ("hXSec_pz", "dsigma_dppar.csv", "cm2 per GeV/c per nucleon", "p_par (GeV/c)"),
    "eavail": ("hXSec_eavail", "dsigma_dEavail.csv", "cm2 per GeV per nucleon", "E_avail (GeV)"),
}
sha = lambda b: hashlib.sha256(b).hexdigest()


def stop(msg):
    raise SystemExit(f"build_rc11: {msg}")


def read_sums(d):
    rows = {}
    for ln in (d / "SHA256SUMS").read_text().splitlines():
        h, _, name = ln.partition("  ")
        rows[name] = h
    return rows


def main(argv):
    if len(argv) != 7:
        print(__doc__)
        return 2
    rc10, p3, tree, readme, replay, out = (Path(a) for a in argv[1:])
    if out.exists():
        stop(f"{out} exists")
    # 1. rc10
    sums = read_sums(rc10)
    files = sorted(str(p.relative_to(rc10)) for p in rc10.rglob("*") if p.is_file())
    if sorted(set(sums) | {"SHA256SUMS"}) != files:
        stop(f"rc10's SHA256SUMS does not list exactly its files: {sorted(set(files) ^ (set(sums) | {'SHA256SUMS'}))}")
    for n, h in sums.items():
        if sha((rc10 / n).read_bytes()) != h:
            stop(f"rc10 {n} does not match its SHA256SUMS")
    print(f"[1] rc10: {len(sums)} files match its SHA256SUMS")
    # 2. the product
    if sha(p3.read_bytes()) != P3_SHA:
        stop(f"{p3} is not {P3_SHA}")
    import ROOT
    f = ROOT.TFile.Open(str(p3))
    H = {}
    for ax, (hn, *_r) in AXES.items():
        h = f.Get(hn)
        nb = h.GetNbinsX()
        H[ax] = (np.array([h.GetBinContent(i) for i in range(1, nb + 1)], float),
                 np.array([h.GetBinLowEdge(i) for i in range(1, nb + 2)], float))
    h3 = f.Get("hXSec3D")
    nx, ny, nz = h3.GetNbinsX(), h3.GetNbinsY(), h3.GetNbinsZ()
    X = np.array([[[h3.GetBinContent(i, j, k) for k in range(1, nz + 1)] for j in range(1, ny + 1)]
                  for i in range(1, nx + 1)], float)
    e3 = [np.array([a.GetBinLowEdge(i) for i in range(1, a.GetNbins() + 2)], float)
          for a in (h3.GetXaxis(), h3.GetYaxis(), h3.GetZaxis())]
    f.Close()
    print(f"[2] {p3.name}: sha256 {P3_SHA[:16]}...; 3D grid {nx} x {ny} x {nz}")
    # 3. projections of the 3D grid
    w = [np.diff(e) for e in e3]
    proj = {"pt": np.einsum("ijk,j,k->i", X, w[1], w[2]), "pz": np.einsum("ijk,i,k->j", X, w[0], w[2]),
            "eavail": np.einsum("ijk,i,j->k", X, w[0], w[1])}
    for ax, k in (("pt", 0), ("pz", 1), ("eavail", 2)):
        v, e = H[ax]
        if not np.array_equal(e, e3[k]):
            stop(f"{AXES[ax][0]}'s edges are not hXSec3D's axis {k}")
        r = np.max(np.abs(proj[ax] / v - 1))
        if not r < 1e-12:
            stop(f"{AXES[ax][0]} is not hXSec3D projected ({r:.2e})")
        print(f"[3] {AXES[ax][0]} = hXSec3D projected over the other two axes (all bins): max rel {r:.1e}")
    # 4. the plotted values
    meth = tree / "docs/orchestration/state/2d-closeout/stageF/methods"
    sys.path[:0] = [str(meth / "note-figstyle-20261113/tools"), str(tree)]
    import matplotlib
    matplotlib.use("Agg")
    import restyle_family4 as rf4
    pdir = meth / "note-figstyle-20261113/runs/family4/pickles"
    plotted = {}

    def bind(fig_name, ax_key, line):
        x, y = (np.asarray(a, float) for a in (line.get_xdata(), line.get_ydata()))
        v, e = H[ax_key]
        cen = 0.5 * (e[:-1] + e[1:])
        idx = []
        for xi, yi in zip(x, y):
            hit = np.where(np.abs(cen - xi) <= 1e-12 * max(1.0, abs(xi)))[0]
            if len(hit) != 1:
                stop(f"{fig_name} {ax_key}: a point at x={xi} is at no bin centre")
            if yi != v[hit[0]]:
                stop(f"{fig_name} {ax_key}: the point at x={xi} is {yi!r}, the histogram {v[hit[0]]!r}")
            idx.append(int(hit[0]))
        plotted.setdefault(fig_name, {})[ax_key] = idx
        print(f"[4] {fig_name} {ax_key}: {len(idx)} points equal the histogram bit for bit (bins {idx[0]}-{idx[-1]})")

    fig = rf4.load(pdir / "generators_vs_unfolded_band_central.pdf.figpickle")
    if len(fig.axes) != 3:
        stop("Fig. 19's pickle does not have 3 axes")
    for ax, key in zip(fig.axes, ("pt", "pz", "eavail")):
        c = [c for c in ax.containers if c.get_label() == "unfolded (this work)"]
        if len(c) != 1:
            stop(f"Fig. 19 {key}: {len(c)} data containers")
        bind("Fig. 19 (fig:3dmodels, generators_vs_unfolded_band_central)", key, c[0].lines[0])
    fig = rf4.load(pdir / "mode_decomp_eavail_central.pdf.figpickle")
    c = [c for c in fig.axes[0].containers if c.get_label() == "unfolded data"]
    if len(fig.axes) != 1 or len(c) != 1:
        stop("Fig. 6's pickle: not one axes with one 'unfolded data' container")
    bind("Fig. 6 (fig:modedecomp, mode_decomp_mec_eavail_central; data from mode_decomp_eavail_central)", "eavail",
         c[0].lines[0])
    # 5. the replay
    tb, tbs = replay / Path(REPLAY_NEW[0]).name, replay / Path(REPLAY_NEW[1]).name
    if sha(tb.read_bytes()) != RC11_REPLAY_SHA:
        stop(f"{tb} is not {RC11_REPLAY_SHA}")
    if f"{RC11_REPLAY_SHA}  {tb.name}" not in tbs.read_text().splitlines():
        stop(f"{tbs} does not name the tarball's sha256")
    if not all(n in sums for n in REPLAY_OLD):
        stop("rc10 has no replay pair to replace")
    print(f"[5] replay: {tb.name} {RC11_REPLAY_SHA[:16]}..., named by {tbs.name}; replaces {', '.join(REPLAY_OLD)}")
    # 6. the package
    out.mkdir(parents=True)
    for n in sums:
        if n == "README.md" or n in REPLAY_OLD:
            continue
        (out / n).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(rc10 / n, out / n)
    shutil.copyfile(readme, out / "README.md")
    for src, n in ((tb, REPLAY_NEW[0]), (tbs, REPLAY_NEW[1])):
        (out / n).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, out / n)
    nd = out / NEWDIR
    nd.mkdir()
    arrs = {}
    for ax, (hn, cname, unit, lab) in AXES.items():
        v, e = H[ax]
        arrs[ax] = v
        arrs[f"{ax}_edges"] = e
        buf = io.StringIO()
        wr = csv.writer(buf, lineterminator="\n")
        wr.writerow([f"{lab} low", f"{lab} high", f"refined 3D central value ({unit})"])
        for i in range(len(v)):
            wr.writerow([repr(float(e[i])), repr(float(e[i + 1])), repr(float(v[i]))])
        (nd / cname).write_text(buf.getvalue())
    np.savez(nd / "projections_3d.npz", **arrs)
    z = np.load(nd / "projections_3d.npz")
    for k in arrs:
        if not np.array_equal(z[k], arrs[k]):
            stop(f"projections_3d.npz {k} does not read back")
    names = ["README.md"] + sorted(str(p.relative_to(out)) for p in out.rglob("*")
                                   if p.is_file() and p.name != "SHA256SUMS" and str(p.relative_to(out)) != "README.md")
    (out / "SHA256SUMS").write_text("".join(f"{sha((out / n).read_bytes())}  {n}\n" for n in names))
    got = read_sums(out)
    same = [n for n in sums if n != "README.md" and got.get(n) == sums[n]]
    added, removed = sorted(set(got) - set(sums)), sorted(set(sums) - set(got))
    want = sorted([f"{NEWDIR}/{x}" for x in ("projections_3d.npz",) + tuple(a[1] for a in AXES.values())]
                  + list(REPLAY_NEW))
    if len(same) != len(sums) - 1 - len(REPLAY_OLD) or added != want or removed != sorted(REPLAY_OLD):
        stop(f"the package is not rc10 plus {NEWDIR} with the replay replaced: same {len(same)}, added {added}, "
             f"removed {removed}")
    print(f"[6] {out}: {len(same)} rc10 files byte for byte, README.md replaced, removed {removed}, added {added}")
    rec = {"p3_root_sha256": P3_SHA, "plotted_bins": plotted,
           "files": {n: got[n] for n in added + ["README.md"]}, "removed": removed,
           "rc10_files_unchanged": len(same)}
    print(json.dumps(rec, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
