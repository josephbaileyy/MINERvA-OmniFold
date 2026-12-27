#!/usr/bin/env python3
"""What MINERvA's published 2019 flux would change in version 2's generator comparison. Descriptive, PRELIMINARY.

Usage: flux_tail.py REPO OUT.json [FOLDER SHA256 [without-scaling]]      (REPO: a checkout or clone; committed inputs are read from HEAD with git show)
FOLDER: another result folder with version 2's layout, here the one with the covariance of 27 December 2026
(docs/orchestration/state/v2-5d-own-weights-20261227/); SHA256: of its fd/with-vf/deposit-candidate/covariance.csv.
``without-scaling``: the second set of uncertainties, whose sixteen cells and chi2 the same chain wrote before it added the scaling, in fd/with-cpl/
and fd/gencmp/. SHA256 is then that of fd/with-cpl/deposit-candidate/covariance.csv. The predictions and our result are the same in both.
Every other input is pinned by sha256 in PINS. NuWro is on carbon (as deposited) and run directly
on hydrocarbon (NUWRO-CH-1223). No NEUT sample is read.
Stops if the deposited chi2 values are not reproduced.
"""
import csv, hashlib, importlib, io, json, subprocess, sys, tempfile, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np

REPO, OUT = Path(sys.argv[1]), Path(sys.argv[2])
HOME = Path("/home/agent")
GEN = HOME / "ibu-chi-data/gencmp139-refs/refs/rebuilt"
SEEDS = range(202611011, 202611016)
VAL = HOME / "ens-build-data/valencia-flux-20261223/MINERvA_Flux_pdg14_500MeVBins.csv"      # arXiv 1906.00111v3, anc/
NOW = HOME / "ens-build-data/minerva-current-flux-20261223/MINERvA-ME-Neutrino-mode-fluxes.xlsx"   # MINERvA:fluxTableME in the note
PHI = Path(__file__).resolve().parent / "flux_phi_t.json"                                   # our flux, content per bin
TUNE = HOME / "infra247-closed/runs/pred/ch/tune139/mnvtune_v1_xsec5d.npz"
CHN = HOME / "ibu-chi-data/copyhome/gencmpN-20261222T081524Z/unpacked/gencmpN139-20261222T073539Z/out/n139"
CH_SHA = """e641981b3febf1da45fdf5d671450cd53bb5788ea5f9fc3aed722542c4f2cffe e45597f9c4c6abb8abb797a07044fce0ea5a568fd1259f205d8bb52e43526dda
            586e41ba403a56208de728da053f07c12d8ef298d616e19b30148252c507db65 b2898c5732ac828ec584fe9e13bae8b818a9a9cf4160324370ce137e6e479204
            721edfa517e2e9f5a6fd500f83715190861070d9bc6606ccd5edabf07ac22a25"""
PINS = {
    NOW: "861f36823c1cfa9bba50533870a2f3d9f1af9a077c653138fe89998f702eb4c2",
    **{CHN / f"nuwro_CHnative_ana_s{s}.npz": h for s, h in zip(SEEDS, CH_SHA.split())},
    VAL: "2f00972e0d0a5f7b31877267832499a866ec1bbb193c796103e0678129e32cd5",
    TUNE: "31f7fb971312572139aa689ebd1b7067aae39abdeb10b901b0933ec934291121",
    **{GEN / f"{g}_ana_s{s}.npz": h for g, hs in {
        "genie_cv": """150af9161bf79e442941271292fdc3b0d9237f19551c972eff53a49df6a6c267 77047ad48c556412053c567f6e9ce8e9d6b6ccce4bffaa717b5c73ce85c27c86
                       8ed2cf8bfd0a74087158ca5b34b27c34ba2496f9c31cedee376205d61368efee df00297c675440a92ce224e5680d6bbe3b41f25d5bda4f9ace103300d6e6296a
                       2ed27e89d623d004ee7b910a3eb29e20e006dd15ff321ea90eeed0f614adf8d3""",
        "genie_mec": """adccea4cea50384c14aafb0afba20feaba789d684b9cc4569d572995fa044949 bbd3016ce0097f018b1368e442474f7e11ddf9fdd4da70605cc6065c4aad8c61
                        a9fa0792b2e4a694b1bc3fe2bf4ab5077a4a276d4968e76369ca532944c78c4d be1d9414c4385997586b030da6c2b8d4dbac212b12858e2c0658293b00318599
                        1466e3736f232ae0d081414e40af28d29ce9e139d96bcea6493451cbc2b48c51""",
        "nuwro_C12": """5fe72448d0c2fd8b8a6eb243864e3e41d569d4f1b828683b05026ef36ce80e43 6447c25ed0eaf7e188e250cb6236a41a099e92647635286b838317631227ea96
                        173ee2dc96f75f8393abcf2da7aa69d7b1f05c480b10fe8a3cc8b254a718841a 453cdb0355e5dd306d357fbd315fb1dbb65d621666ce2acde5462117c7fb0900
                        67a39ecf81e4a1faa4fef89e70bc7114628c5a124a7223b06e4d3085d08a7bd3"""}.items() for s, h in zip(SEEDS, hs.split())}}
V2, C_SHA = (sys.argv[3].rstrip("/") + "/", sys.argv[4]) if len(sys.argv) > 3 else ("docs/orchestration/state/v2-5d-20261222/", None)
if len(sys.argv) not in (3, 5, 6) or sys.argv[5:] not in ([], ["without-scaling"]):
    sys.exit("STOP: usage")
STAGE, NATIVE = ("fd/with-cpl/", "fd/gencmp/readout/native.json") if sys.argv[5:] else ("fd/with-vf/", "fd/with-vf/p2/gnat.vf.json")
DEP = V2 + STAGE + "deposit-candidate/"
H2 = "nd-unfolding/pv-ladder/readouts/h2_definition.json"
ANC = "2d-unfolding/minerva_paper_anc/"
CODE = ["fd_g_compare.py", "s1_assemble.py", "s5p_stage1_inspect.py"]
E_CUT = [0, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 30, 50, 80, np.inf]                          # wsplit_a1.npz's energy bins
READ = {}


def git(p: str) -> bytes:
    b = subprocess.run(["git", "-C", str(REPO), "show", "HEAD:" + p], check=True, capture_output=True).stdout
    READ[p] = hashlib.sha256(b).hexdigest()
    return b


def stop(ok, why):
    if not ok:
        sys.exit("STOP: " + why)


for p, h in PINS.items():
    stop(hashlib.sha256(p.read_bytes()).hexdigest() == h, f"not the pinned file: {p}")
tmp = Path(tempfile.mkdtemp())
for c in CODE:
    (tmp / c).write_bytes(git("nd-unfolding/" + c))
(tmp / "h2.json").write_bytes(git(H2))
sys.path.insert(0, str(tmp))
fg, sa = importlib.import_module("fd_g_compare"), importlib.import_module("s1_assemble")

# 1. the flux ratio, published 2019 / ours
phi = json.loads(PHI.read_text())
e, c = np.array(phi["edges"]), np.array(phi["content"])
V = np.array([[float(x) for x in r] for r in list(csv.reader(open(VAL)))[1:]])
Cv, Cp, Ve = np.r_[0, np.cumsum(V[:, 2] * (V[:, 1] - V[:, 0]))], np.r_[0, np.cumsum(c)], np.r_[V[:, 0], V[-1, 1]]
half = np.isclose(e * 2, np.round(e * 2))
E, mine = e[half], np.diff(Cp[half])
theirs = np.diff(np.interp(E, Ve, Cv))
r = np.where(mine > 0, theirs / np.where(mine > 0, mine, 1), 1.0)
mid = (E[1:] + E[:-1]) / 2
stop(abs(Cp[-1] / Cv[-1] - 0.9959) < 5e-5, "the flux integrals do not give the recorded ratio 0.9959")
K = Cv[-1] / Cp[-1]     # integral of the 2019 flux / integral of ours: a flux-averaged cross section is divided by its own flux's integral
bands = {}
for a, b in [(0, 5), (5, 10), (10, 15), (15, 20), (20, 25), (25, 30), (30, 35), (35, 40), (40, 45), (45, 50), (40, 50), (50, 60), (60, 100)]:
    m = (mid > a) & (mid < b)
    bands[f"{a}-{b}"] = {"published_over_ours": theirs[m].sum() / mine[m].sum(), "ours_lower_by_percent": 100 * (1 - mine[m].sum() / theirs[m].sum())}

# 1b. MINERvA's current table against ours, bin by bin (sheet 1: bin number, center, flux density, error)
q = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R = np.array([[float(x.find(q + "v").text) for x in row] for row in list(ET.fromstring(zipfile.ZipFile(NOW).read("xl/worksheets/sheet1.xml")).iter(q + "row"))[1:]])
en = [0.0]
for center in R[:, 1]:
    en.append(2 * center - en[-1])
en = np.array(en)
stop(en.size == e.size and np.abs(en - e).max() < 1e-9, "MINERvA's current table has other energy bins than our flux")
now, err, full = R[:, 2] * np.diff(en), R[:, 3] * np.diff(en), c > 0
m0 = (e[1:] + e[:-1]) / 2
off = np.where(full, now / np.where(full, c, 1) - 1, 0)
negligible = c < 1e-15
stop(now[negligible].sum() < 1e-15, "a bin that is empty in our flux is not empty in the current table")
off[negligible] = 0
current = {"integral_current_m2_per_POT": now.sum(), "integral_current_over_ours_minus_1": now.sum() / c.sum() - 1,
           "largest_difference_in_any_bin": np.abs(off).max(), "largest_difference_in_any_bin_above_15_GeV": np.abs(off[m0 > 15]).max(),
           "relative_error_of_the_current_table_40_50_GeV_per_bin": (err / np.maximum(now, 1e-99))[(m0 > 40) & (m0 < 50)], "bins": int(m0.size)}
for a, b in ((15, 20), (20, 25), (25, 30), (30, 35), (35, 40), (40, 45), (45, 50), (50, 60)):
    k = (m0 > a) & (m0 < b)
    bands[f"{a}-{b}"]["current_table_over_ours"] = now[k].sum() / c[k].sum()

# 2. the factor per (pT, p-parallel) bin, from our Tune v1 truth split in neutrino energy
A = np.load(io.BytesIO(git("docs/orchestration/state/ibu-chi2-20261123/wstest/wsplit_a1.npz")))["A"]
rb = [np.average(r[m], weights=(mine * mid)[m]) for m in ((mid >= a) & (mid < b) for a, b in zip(E_CUT[:-1], E_CUT[1:]))]
w, total = np.r_[np.repeat(rb, 10), 1.0], A.sum(1)
rho = np.where(total > 0, (A @ w) / np.where(total > 0, total, 1), 1.0)

# 3. MINERvA's published Tune v1 and result, and three results of ours
def table(name):
    v = np.zeros(224)
    for line in git(ANC + name).decode().splitlines()[1:]:
        f = line.split(",")
        if len(f) >= 3:
            v[(int(f[1]) - 1) * 16 + int(f[0]) - 1] = float(f[2])
    return v


pt = [0, .075, .15, .25, .325, .4, .475, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5]
pz = [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60]
area = np.outer(np.diff(pt), np.diff(pz)).ravel()
data, tune = table("data_result_ptpl_2D_minerva_inclusive_6GeV.txt") * area, table("model_ptpl_minerva_inclusive_6GeV_MINERvA_Tune_v1.txt") * area
P = np.load(io.BytesIO(git(V2 + "projection/projection/projection.npz")))
cell = P["M205/cells"].astype(int)
stop(np.array_equal(cell, np.flatnonzero(data > 0)), "the 205 bins differ")
prior, by = P["M205/prior"], lambda x: np.bincount(cell % 16, weights=x, minlength=16)
four = json.loads(git(V2 + "projection/comparison/four-results.json"))
stop(four["cells"] == cell.tolist(), "four-results.json has other bins")
muon = {"p_parallel_edges": pz, "minerva_tune_v1_over_minerva_result": by(tune[cell]) / by(data[cell]),
        "our_tune_v1_over_minerva_tune_v1": by(prior) / by(tune[cell]), "the_same_with_the_2019_flux": by(prior * rho[cell] / K) / by(tune[cell]),
        **{f"{n}_over_minerva_result": by(np.array(four[n]) * data[cell]) / by(data[cell]) for n in ("projection", "separate_2d", "ibu_2d")}}

# 4. the sixteen regions. "all": predictions, our result and its covariance with the 2019 flux; our result changes only by 1/K (its shape is not
#    redone). "predictions_only": our result stays as published.
fmap, vol = np.asarray(sa.fine_map(tmp / "h2.json")).ravel(), np.asarray(sa.s1.fine_volume()).ravel()
rows = list(csv.reader(io.StringIO(git(DEP + "cells.csv").decode())))
f16 = np.array([float(x[rows[0].index("f_cm2_per_nucleon")]) for x in rows[1:]])
stop(C_SHA in (None, hashlib.sha256(git(DEP + "covariance.csv")).hexdigest()), "not the named covariance")
C16 = np.array([[float(x) for x in row[1:]] for row in list(csv.reader(io.StringIO(git(DEP + "covariance.csv").decode())))[1:]])
sig = np.sqrt(np.diag(C16))
native = json.loads(git(V2 + NATIVE))["analysis_definitions"]["native_chi2"]["reported"]
want = {p["name"]: p for p in json.loads(git(DEP + "predictions-reference.json"))["predictions"]}
want = {**{k: want[k] for k in ("genie_cv", "genie_mec", "nuwro", "mnvtune_v1")},
        "nuwro_hydrocarbon": {"label": "NuWro 21.09; CH, run directly on hydrocarbon; analysis definitions", "stage_g": native}}
fine = rho[np.arange(fmap.size) // (7 * 7 * 6)]
region = lambda a: np.bincount(fmap[fmap >= 0], weights=a[fmap >= 0], minlength=16)


def arrays(name):
    files = [TUNE] if name == "mnvtune_v1" else [CHN / f"nuwro_CHnative_ana_s{s}.npz" for s in SEEDS] if name == "nuwro_hydrocarbon" else [GEN / f"{'nuwro_C12' if name == 'nuwro' else name}_ana_s{s}.npz" for s in SEEDS]
    return [np.mean([np.load(p)[k].ravel() for p in files], axis=0) for k in ("xsec_flat", "sumw2_flat")]


out = {}
for name in want:
    x, s2 = arrays(name)
    g0, g1 = region(x * vol), region(x * vol * fine / K)
    v0, v1 = region(s2 * vol**2), region(s2 * (vol * fine / K) ** 2)
    cases = {"chi2_our_flux": (f16, g0, v0, C16), "chi2_2019_flux_all": (f16 / K, g1, v1, C16 / K**2), "chi2_2019_flux_predictions_only": (f16, g1, v1, C16)}
    chi = {}
    for n, (f, g, v, C) in cases.items():
        z = fg.compare(f, g, v, C, list(range(16)), "version 2's reported covariance" + (", without the scaling" if sys.argv[5:] else ""))
        chi[n] = {q: z[q]["chi2"] for q in ("total", "shape_only")}
    for q, x0 in chi["chi2_our_flux"].items():
        stop(abs(x0 / want[name]["stage_g"][q]["chi2"] - 1) < 1e-9, f"{name} {q}: {x0} is not the deposited {want[name]['stage_g'][q]['chi2']}")
    out[name] = {"label": want[name]["label"], **chi,
                 "change_percent": {"relative_to_our_result": 100 * (g1 * K / g0 - 1), "prediction_alone": 100 * (g1 / g0 - 1)},
                 "change_over_our_sigma": {"relative_to_our_result": (g1 * K - g0) / sig, "prediction_alone": (g1 - g0) / sig}}
order = {f"{q}_{k}_without_{skip}": sorted((n for n in want if n != skip), key=lambda n: out[n][k][q]) for q in ("total", "shape_only") for k in cases for skip in ("nuwro", "nuwro_hydrocarbon")}
others, WAYS = [i for i in range(16) if i != 14], ("relative_to_our_result", "prediction_alone")
res = {"schema": "flux-tail/2", "status": "PRELIMINARY; descriptive, calculated after the comparison was seen",
       "flux_published_2019_over_ours": bands, "integral_published_2019_over_ours": K, "minerva_current_table": current, "integral_ours_over_published_2019": Cp[-1] / Cv[-1], "integral_ours_m2_per_POT": Cp[-1], "integral_published_2019_m2_per_POT": Cv[-1],
       **({"covariance": "without the scaling"} if sys.argv[5:] else {}), "muon": muon, "regions": out,
       "order_by_chi2": order, "R14_change_over_sigma": {w: {n: o["change_over_our_sigma"][w][14] for n, o in out.items()} for w in WAYS},
       "largest_change_over_sigma_elsewhere": {w: {n: max(([abs(o["change_over_our_sigma"][w][i]), f"R{i:02d}"] for i in others)) for n, o in out.items()} for w in WAYS},
       "pins": {str(k): v for k, v in PINS.items()} | {PHI.name: hashlib.sha256(PHI.read_bytes()).hexdigest()}, "read_from_git": READ,
       "commit": subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()}
OUT.write_text(json.dumps(res, indent=1, default=lambda a: a.tolist()) + "\n")
print("OK", hashlib.sha256(OUT.read_bytes()).hexdigest())
