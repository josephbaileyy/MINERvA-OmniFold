"""REF-G1 R1 under KI-113: the paired-frame term's size, measured from the central fine-cell IBU - OF difference
(ibu-chi, 2026-12-12; the director's ask (1)). An ESTIMATE, labelled UNVERIFIED per E08: the item (5) rerun decides.

R1's C_stat is the ddof-1 covariance of 50 PAIRED deltas, IBU_b - OF_b (ref_g1_read.py:219-222). Both sides of
replica b divide by the same c_b per fine cell (IBU: ibu1.extract, comp = u_fine(resampled)/denom_nd; OF: set A).
The fix multiplies both by r_b = c_b / c, so the paired delta moves by t_b = U ((r_b - 1) * (IBU_b - OF_b)), estimated
here with the CENTRAL fine difference in place of replica b's (first order). Reported per 16-cell: SD_b(t_b) against
sigma_total (R1's own diag C, from its pulls: sigma = Delta / pull) and against S1's sigma_stat; and a diagonal
heuristic for T: per cell, the variance cannot grow by more than (1 + kappa)^2 with kappa = SD(t) / sigma_total even if
t is fully coherent with the existing fluctuation. A flip needs C to grow >= 4.98x along Delta (T 194.37, bar 39.04).

Run on a git archive of origin/main (ref_g1's producer pins match there; the central unit uses no bootstrap).
Controls: C-UNIT (the captured fold K5 fine xs gives the unit's own F_fold[K5] exactly), C-REPRO (Delta/e equals the
committed readout's delta_over_e, rtol 1e-10), C-COMP (IBU's central completeness equals rebuild_lib's c, rtol 1e-12).

usage: kappa_refg1.py <main_archive_root> <repo_for_records> <of_inputs_5d.npz> <bkg_dump.npz> <S1 central npz> <out_json>
"""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rebuild_lib as RL  # noqa: E402

root, repo, npz, bkgp, s1c, out = (Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]),
                                   Path(sys.argv[5]), sys.argv[6])
ND = root / "nd-unfolding"
for p in (ND, ND / "ref_g1", ND / "ibu1", ND / "pv-ladder"):
    sys.path.insert(0, str(p))
import ibu1  # noqa: E402
import ref_g1 as G  # noqa: E402

FD = repo / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ref-g1/a1-read/readout.json"
NPZ_SHA, BKG_SHA, S1C_SHA = ("07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f",
                             "2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955",
                             "fb5cc6798b97b5902ad8f0fecbc49990271f7772f98d3063c1dc8596340e680c")
for p, s in ((npz, NPZ_SHA), (bkgp, BKG_SHA), (s1c, S1C_SHA)):
    if RL.sha256(p) != s:
        raise RL.Refused(f"{p}: not {s}")

cfg = json.loads((ND / "ref_g1/config.json").read_text())
lib = G.Lib(cfg)
icfg = lib.ibu1_cfg
contract = json.loads((root / icfg["contract"]["path"]).read_text())
inputs, bkg = ibu1.load_inputs(lib.prod, icfg, npz, bkgp)
run = G.Run(lib, cfg, inputs, bkg, contract, staged=G.Staged(Path(tempfile.mkdtemp(prefix="kappa-")) / "in"))

captured = []
orig_extract = ibu1.extract


def extract(world, unf_fine, u_fine):
    dn = world.inputs["denom_nd"]
    comp = np.zeros(world.shape)
    nz = dn > 0
    comp[nz] = u_fine.reshape(world.shape)[nz] / dn[nz]
    xs, _ = world.prod.xsec_nd.extract_cross_section_nd(
        np.asarray(unf_fine).reshape(world.shape), comp, world.inputs["flux"], float(world.inputs["data_pot"]),
        float(world.inputs["n_nucleons"]), world.edges)
    captured.append((np.asarray(xs, float).ravel(order="C"), comp.ravel(order="C")))
    return orig_extract(world, unf_fine, u_fine)


ibu1.extract = extract
arrays, _ = run.central()
ibu1.extract = orig_extract
ks = list(arrays["ks"])
k5 = ks.index(5)
want = np.asarray(arrays["F_fold"][k5], float)
hits = [i for i, (x, _) in enumerate(captured) if np.array_equal(np.asarray(run.gw.functionals(x.reshape(run.gw.shape)), float), want)]
if len(hits) < 1:
    raise RL.Refused("C-UNIT: no captured extraction reproduces F_fold[K5]")
xs_ibu, comp_ibu = captured[hits[0]]

U = run.gw.U
with np.load(s1c, allow_pickle=True) as z:
    xs_of = np.asarray(z["xsec_flat"], float)
e = U @ xs_of
d16 = U @ xs_ibu - e
rd = json.loads(FD.read_text())
pb = rd["printed_beside_R1"]
doe = np.asarray(pb["delta_over_e"], float)
if not np.allclose(d16 / e, doe, rtol=1e-10, atol=0):
    raise RL.Refused(f"C-REPRO: Delta/e differs from the readout by {float(np.max(np.abs(d16 / e / doe - 1)))!r}")
pulls = np.asarray(pb["pulls"], float)
sig_total = d16 / pulls

inp = RL.Input(npz, NPZ_SHA)
if not np.allclose(comp_ibu[inp.valid], inp.c[inp.valid], rtol=1e-12, atol=0):
    raise RL.Refused("C-COMP: IBU's central completeness differs from rebuild_lib's c")
dfine = xs_ibu - xs_of
T = np.array([U @ ((inp.ratio(b) - 1.0) * dfine) for b in range(1, 51)])
sdt = T.std(axis=0, ddof=1)
kappa = sdt / np.abs(sig_total)
s1 = json.loads((repo / "docs/orchestration/state/measurement-paper/5d-community-20261024/s1/readout/s1_assembly.json").read_text())
sig_stat_of = np.asarray(s1["relative_sigma"]["stat"], float) * e
rec = {
    "label": "UNVERIFIED estimate (E08): central fine difference in place of each replica's; the item (5) rerun decides",
    "controls": {"C-UNIT": {"capture_index": hits[0], "n_captured": len(captured)},
                 "C-REPRO": {"max_rel": float(np.max(np.abs(d16 / e / doe - 1)))}, "C-COMP": "pass"},
    "cells": [f"R{i:02d}" for i in range(16)],
    "sd_t": sdt.tolist(), "sigma_total_R1": np.abs(sig_total).tolist(), "sigma_stat_OF_S1": sig_stat_of.tolist(),
    "kappa_vs_sigma_total": kappa.tolist(), "sd_t_over_sigma_stat_OF": (sdt / sig_stat_of).tolist(),
    "max_kappa": float(kappa.max()), "argmax": f"R{int(np.argmax(kappa)):02d}",
    "diag_variance_growth_worst_coherent_max": float(((1 + kappa) ** 2).max()),
    "diag_variance_growth_independent_max": float((1 + kappa ** 2).max()),
    "flip_threshold_s": 194.3721249733635 / 39.04213817820935,
}
json.dump(rec, open(out, "w"), indent=1)
print(json.dumps({k: rec[k] for k in ("controls", "max_kappa", "argmax", "diag_variance_growth_worst_coherent_max",
                                      "diag_variance_growth_independent_max", "flip_threshold_s")}, indent=1))
