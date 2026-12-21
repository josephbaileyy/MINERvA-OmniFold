"""Item (2), Fig. 3's after-unfolding bars: RPD R1's t_X and sigma rebuilt with KI-113-fixed replicas
(ibu-chi, 2026-12-12).

R1 (nd-unfolding/fd_rpd.py:1166-1184): D_X = regions(x_X)/T_X; t_X = step(D_X, combo(D, e, A*_X)); per replica k the
same with x_X[REP[X][k]]; sigma_X = sqrt(SD_k(t_X,k)^2 + tn_X), tn_X the first-order truth noise (t_noise), which the
fix does not touch. Each playlist's replicas are fixed on ITS OWN input lat_<X>.npz (each product's meta names it).

Controls, before any fixed number:
  C-INPUT  each lat_<X>.npz equals its pin in the retention manifest SHA256SUMS.rpd_dumps;
  C-REPRO  the UNFIXED products reproduce fd_rpd.json R1 t, sigma, tbar and sigma_tbar (rtol 1e-12). No sha pins
           exist for the unfolds, so this exact reproduction IS their integrity check.
Printed claims checked (check_sec4_receipts.py:1641-1645): "persists at similar magnitude after unfolding" = for PB and
each middle playlist (1G 1L 1M) the unfolded step is within 25% of the reconstructed one; "largest in the middle run
periods" = every middle playlist's step exceeds every early and late playlist's. Central t is unchanged by the fix
(no bootstrap); only sigma moves, so these central-value claims cannot flip; the bars can.

usage: item2_rpd.py <repo> <rpd_dir> <out_json>   (<rpd_dir> holds unf/<X>/*.npz, dumps/lat_<X>.npz, truth/truth_<X>.npz,
       located by name)
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rebuild_lib as L  # noqa: E402

repo, rdir, out = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
sys.path.insert(0, str(repo / "nd-unfolding"))
import fd_rpd as R  # noqa: E402

MP = "docs/orchestration/state/measurement-paper/5d-community-20261024"
RJ = json.loads((repo / f"{MP}/fd/receipts-rpd/run/readout/fd_rpd.json").read_text())
MAN = repo / f"{MP}/fd/retention-20261110/hpss-20261111/manifests/SHA256SUMS.rpd_dumps"
pins = {Path(l.split()[1]).name: l.split()[0] for l in MAN.read_text().splitlines()}
found = L.index_unique(rdir, "*.npz")   # a duplicate basename is refused

grid = R.Grid(repo / "nd-unfolding/pv-ladder/readouts/h2_definition.json")
e = RJ["exposure_share"]
prod, inputs, truth_code = {}, {}, {}
for X in R.PL:
    lat = f"lat_{X}.npz"
    if lat not in found:
        raise L.Refused(f"C-INPUT: {lat} not fetched")
    inputs[X] = L.Input(found[lat], pins[lat])
    xs = {}
    for b in (None, *R.REP[X]):
        n = f"rpd_{X}_b{'-' if b is None else b}_j-.npz"
        if n not in found:
            raise L.Refused(f"{n} not fetched")
        xs[b] = np.asarray(np.load(found[n], allow_pickle=True)["xsec_flat"], float)
    with np.load(found[f"truth_{X}.npz"], allow_pickle=False) as z:
        tm = json.loads(str(z["meta_json"]))
        t, v = np.asarray(z["xsec_flat"], float), np.asarray(z["sumw2_flat"], float)
    if (tm.get("schema"), tm.get("npz_sha256")) != ("s5p-mc-truth-pred/1", pins[lat]):
        raise L.Refused(f"truth_{X}.npz is not the MC truth of lat_{X}.npz")   # as fd_rpd.read_truth:430-431
    truth_code[X] = tm.get("code_sha256")
    prod[X] = {"x": xs, "t": t, "tv": v, "paths": {b: found[f"rpd_{X}_b{'-' if b is None else b}_j-.npz"] for b in xs}}


def reading(P):
    T = {X: grid.regions(P[X]["t"]) for X in R.PL}
    D0 = {X: grid.regions(P[X]["x"][None]) / T[X] for X in R.PL}
    q0 = R.r1_quantities(D0, e)
    reps = [R.r1_quantities({X: grid.regions(P[X]["x"][R.REP[X][k]]) / T[X] for X in R.PL}, e)
            for k in range(R.N_REP)]
    sd = lambda vals: float(np.std(np.asarray(vals), ddof=1))  # noqa: E731
    tn = {X: R.t_noise(grid, P, e, lambda D, X=X: R.r1_quantities(D, e)["t"][X]) for X in R.PL}
    tbn = R.t_noise(grid, P, e, lambda D: R.r1_quantities(D, e)["tbar"])
    sig = {X: math.sqrt(sd([q["t"][X] for q in reps]) ** 2 + tn[X]) for X in R.PL}
    return {"t": q0["t"], "sigma": sig, "tbar": q0["tbar"],
            "sigma_tbar": math.sqrt(sd([q["tbar"] for q in reps]) ** 2 + tbn),
            "boot_sd": {X: sd([q["t"][X] for q in reps]) for X in R.PL}, "tn": tn}


r0 = reading(prod)
want = RJ["R1"]
for X in R.PL:
    if not (np.isclose(r0["t"][X], want["t"][X], rtol=1e-12, atol=0)
            and np.isclose(r0["sigma"][X], want["sigma"][X], rtol=1e-12, atol=0)):
        raise L.Refused(f"C-REPRO: {X} t/sigma {r0['t'][X]}/{r0['sigma'][X]} vs {want['t'][X]}/{want['sigma'][X]}")
if not np.isclose(r0["tbar"], want["tbar"], rtol=1e-12, atol=0):
    raise L.Refused("C-REPRO: tbar")
rec = {"controls": {"C-INPUT": {"playlists": len(inputs)}, "C-REPRO": {"t_sigma_tbar": "match rtol 1e-12"}},
       "truth_code_sha256": truth_code}

fixed = {}
for X in R.PL:
    xs = {None: prod[X]["x"][None]}
    for b in R.REP[X]:
        xs[b] = L.fixed_product(prod[X]["paths"][b], inputs[X])[0]
    fixed[X] = dict(prod[X], x=xs)
r1 = reading(fixed)
rec["readings"] = {
    "playlists": list(R.PL),
    "t": r0["t"],
    "sigma_produced": r0["sigma"], "sigma_fixed": r1["sigma"],
    "boot_sd_produced": r0["boot_sd"], "boot_sd_fixed": r1["boot_sd"], "truth_noise_var": r0["tn"],
    "sigma_ratio": {X: r1["sigma"][X] / r0["sigma"][X] for X in R.PL},
    "tbar": r0["tbar"], "sigma_tbar_produced": r0["sigma_tbar"], "sigma_tbar_fixed": r1["sigma_tbar"],
}
json.dump(rec, open(out, "w"), indent=1)
print(json.dumps({"controls": rec["controls"], "sigma_ratio": rec["readings"]["sigma_ratio"],
                  "sigma_tbar": [r0["sigma_tbar"], r1["sigma_tbar"]]}, indent=1))
