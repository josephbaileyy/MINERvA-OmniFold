"""Stub omnifiles for the EAVAIL139 tests: the same final states written once as a 135 MeV loop and once as a
139.57 MeV loop (with the v2 marker), so a patched v1 dump can be compared with a native v2 dump.

Branch names and types follow runEventLoopOmniFold.cpp: doubles; sim_pass and measured_pass UChar_t; MC_npip int.
"""
from __future__ import annotations

import math
from array import array

import numpy as np

UNIVERSES = (("MinosEfficiency", 0), ("GEANT_Pion", 1))


def _tree(name, spec, rows):
    """spec: {branch: 'D'|'I'|'b'}; rows: list of dicts."""
    import ROOT
    t = ROOT.TTree(name, name)
    bufs = {}
    for b, ty in spec.items():
        code = {"D": "d", "I": "i", "b": "B"}[ty]
        bufs[b] = array(code, [0])
        t.Branch(b, bufs[b], f"{b}/{ty}")
    for r in rows:
        for b in spec:
            bufs[b][0] = r[b]
        t.Fill()
    return t


def final_states(n, rng):
    """Per event: charged-pion energies (MeV, all above 139.57), proton E, photon E, pi0 E."""
    out = []
    for _ in range(n):
        npi = int(rng.poisson(1.1))
        out.append({"pi": rng.uniform(139.8, 1500.0, npi).tolist(),
                    "p": rng.uniform(938.5, 1800.0, int(rng.poisson(0.6))).tolist(),
                    "g": rng.uniform(0.0, 300.0, int(rng.poisson(0.3))).tolist()})
    return out


def eavail_gev(fs, mpi):
    r = 0.0                                   # CVUniverse::GetEAvailableTrue's order: per particle, MeV
    for e in fs["g"]:
        r += e
    for e in fs["pi"]:
        r += e - mpi
    for e in fs["p"]:
        r += e - 938.27
    return r / 1000.0


def npip(fs):
    return sum(1 for e in fs["pi"] if e - 139.57 > 0.0)


def make_pair(tmp, seed=7, n_sig=320, nan_q3=(3, 11), npip_branch=True, sentinel_with_pions=None):
    """Write omni_v1.root (135) and omni_v2.root (139.57 + marker) and mc.root (flux). Returns their paths."""
    import ROOT
    import unfold_2d_omnifold_unbinned as u2d
    rng = np.random.default_rng(seed)
    fs = final_states(n_sig, rng)
    pt = rng.uniform(0.02, 2.4, n_sig)
    pz = rng.uniform(1.6, 25.0, n_sig)
    pt[::17] = 4.2          # out of the truth box: kept only if reco passes
    pz[5::23] = 30.0        # some theta > 20 deg
    q3 = rng.uniform(0.05, 3.0, n_sig)
    W = rng.uniform(0.9, 4.0, n_sig)
    for i in nan_q3:
        q3[i] = float("nan")
    passed = rng.random(n_sig) < 0.7
    wt = rng.uniform(0.5, 1.5, n_sig)
    wr = wt * rng.uniform(0.9, 1.1, n_sig)
    # Rows every producer's weight gate drops (finite and 0 <= w < 1e4), so a reader without the gate fails C-NULL
    # (Grok read 1, MINOR 2).
    wt[7] = 2.0e4
    wr[13] = float("nan")
    sim_pt = pt * rng.uniform(0.9, 1.1, n_sig)
    sim_pz = pz * rng.uniform(0.95, 1.05, n_sig)
    sim_ea = rng.uniform(0.0, 2.0, n_sig)
    sim_q3 = rng.uniform(0.05, 3.0, n_sig)
    sim_W = rng.uniform(0.9, 4.0, n_sig)
    uw = {u: rng.uniform(0.8, 1.2, n_sig) for u in UNIVERSES}
    san = u2d._sanitize_band_for_branch
    paths = {}
    for tag, mpi in (("v1", 135.0), ("v2", 139.57)):
        path = tmp / f"omni_{tag}.root"
        f = ROOT.TFile(str(path), "RECREATE")
        sig_spec = {b: "D" for b in ("MC", "MC_pz", "MC_eavail", "MC_q3", "MC_W", "sim", "sim_pz", "sim_eavail",
                                     "sim_q3", "sim_W", "w_truth", "w_reco")}
        sig_spec["sim_pass"] = "b"
        if npip_branch:
            sig_spec["MC_npip"] = "I"
        for (b, i) in UNIVERSES:
            sig_spec[f"w_truth_{san(b)}_{i}"] = "D"
            sig_spec[f"w_reco_{san(b)}_{i}"] = "D"
        rows = []
        for e in range(n_sig):
            ea = eavail_gev(fs[e], mpi)
            n_p = npip(fs[e])
            if sentinel_with_pions is not None and e == sentinel_with_pions:
                ea = float("nan")
            r = {"MC": pt[e], "MC_pz": pz[e], "MC_eavail": ea, "MC_q3": q3[e], "MC_W": W[e],
                 "sim": sim_pt[e], "sim_pz": sim_pz[e], "sim_eavail": sim_ea[e], "sim_q3": sim_q3[e],
                 "sim_W": sim_W[e], "w_truth": wt[e], "w_reco": wr[e], "sim_pass": int(passed[e]), "MC_npip": n_p}
            for (b, i) in UNIVERSES:
                r[f"w_truth_{san(b)}_{i}"] = wt[e] * uw[(b, i)][e]
                r[f"w_reco_{san(b)}_{i}"] = wr[e] * uw[(b, i)][e]
            rows.append(r)
        t1 = _tree("mc_signal_reco", sig_spec, rows)
        td_spec = {b: "D" for b in ("MC", "MC_pz", "MC_eavail", "MC_q3", "MC_W", "w_truth")}
        if npip_branch:
            td_spec["MC_npip"] = "I"
        for (b, i) in UNIVERSES:
            td_spec[f"w_truth_{san(b)}_{i}"] = "D"
        td_rows = [{k: rows[e][k] for k in td_spec} for e in range(n_sig) if e % 9 != 4]
        t2 = _tree("mc_truth_denom", td_spec, td_rows)
        bk_spec = {b: "D" for b in ("sim_background", "sim_background_pz", "sim_background_eavail",
                                    "sim_background_q3", "sim_background_W", "w_bkg")}
        for (b, i) in UNIVERSES:
            bk_spec[f"w_bkg_{san(b)}_{i}"] = "D"
        brng = np.random.default_rng(seed + 1)
        bk_rows = []
        for _ in range(60):
            r = {"sim_background": brng.uniform(0.05, 2.0), "sim_background_pz": brng.uniform(1.6, 20.0),
                 "sim_background_eavail": brng.uniform(0, 2), "sim_background_q3": brng.uniform(0.05, 3),
                 "sim_background_W": brng.uniform(0.9, 4), "w_bkg": brng.uniform(0.5, 1.5)}
            for (b, i) in UNIVERSES:
                r[f"w_bkg_{san(b)}_{i}"] = r["w_bkg"] * brng.uniform(0.8, 1.2)
            bk_rows.append(r)
        t3 = _tree("mc_background", bk_spec, bk_rows)
        d_spec = {b: "D" for b in ("measured", "measured_pz", "measured_eavail", "measured_q3", "measured_W")}
        d_spec["measured_pass"] = "b"
        drng = np.random.default_rng(seed + 2)
        d_rows = [{"measured": drng.uniform(0.05, 2.0), "measured_pz": drng.uniform(1.6, 20.0),
                   "measured_eavail": drng.uniform(0, 2), "measured_q3": drng.uniform(0.05, 3),
                   "measured_W": drng.uniform(0.9, 4), "measured_pass": 1} for _ in range(150)]
        t4 = _tree("data", d_spec, d_rows)
        for t in (t1, t2, t3, t4):
            t.Write()
        ROOT.TParameter("double")("mcPOTUsed", 4.0e20).Write()
        ROOT.TParameter("double")("dataPOTUsed", 1.0e20).Write()
        if tag == "v2":
            ROOT.TNamed("eavail_mass_pion_MeV", "139.57").Write()
        f.Close()
        paths[tag] = path
    mc = tmp / "mc.root"
    f = ROOT.TFile(str(mc), "RECREATE")
    edges = array("d", u2d.PT_EDGES)
    h = ROOT.TH1D("pTmu_reweightedflux_integrated", "", len(u2d.PT_EDGES) - 1, edges)
    for i in range(1, h.GetNbinsX() + 1):
        h.SetBinContent(i, 1.0e-8 * (1.0 + 0.0 * i))
    h.Write()
    f.Close()
    paths["mc"] = mc
    return paths


def legacy_dump(omnifile, out, mcfile):
    """of_inputs_5d.npz's legacy form, built independently of eavail139_patch: run nn_dump_inputs' arrays,
    then re-insert the non-finite-truth rows the current collector drops, as -9999 (the pre-07c18aee0 rule)."""
    import ROOT
    import unfold_2d_omnifold_unbinned as u2d
    f = ROOT.TFile.Open(str(omnifile))
    t = f.Get("mc_signal_reco")
    pot = f.Get("dataPOTUsed").GetVal() / f.Get("mcPOTUsed").GetVal()
    pt_lo, pt_hi, pz_lo, pz_hi = u2d.PT_EDGES[0], u2d.PT_EDGES[-1], u2d.PZ_EDGES[0], u2d.PZ_EDGES[-1]
    gen, reco, pr, ptr, wtl, wrl = [], [], [], [], [], []
    s = lambda v: v if math.isfinite(v) else -9999.0  # noqa: E731
    for e in range(t.GetEntries()):
        t.GetEntry(e)
        a_pt, a_pz, b_pt, b_pz = t.MC, t.MC_pz, t.sim, t.sim_pz
        sp = t.sim_pass                                  # UChar_t may come back as a 1-char str
        passed = (ord(sp) if isinstance(sp, str) else int(sp)) != 0
        tru = u2d.in_truth_phase_space(a_pt, a_pz, pt_lo, pt_hi, pz_lo, pz_hi)
        rec = (math.isfinite(b_pt) and math.isfinite(b_pz) and pt_lo <= b_pt <= pt_hi and pz_lo <= b_pz <= pz_hi)
        if not (tru or (passed and rec)):
            continue
        wt_, wr_ = t.w_truth, t.w_reco                  # the pre-07c18aee0 weight gate
        if not (math.isfinite(wt_) and math.isfinite(wr_) and 0 <= wt_ < 1e4 and 0 <= wr_ < 1e4):
            continue
        ok = passed and rec
        gen.append([s(a_pt), s(a_pz), s(t.MC_eavail), s(t.MC_q3), s(t.MC_W)])
        reco.append([b_pt if ok else -9999.0, b_pz if ok else -9999.0] +
                    [(v if (ok and math.isfinite(v)) else -9999.0) for v in (t.sim_eavail, t.sim_q3, t.sim_W)])
        pr.append(ok); ptr.append(tru); wtl.append(t.w_truth * pot); wrl.append(t.w_reco * pot)
    f.Close()
    z = dict(np.load(out, allow_pickle=True))          # the current nn_dump_inputs dump, for its other arrays
    z.update(MCgen=np.asarray(gen, np.float64).astype(np.float32), MCreco=np.asarray(reco, np.float64).astype(np.float32),
             pass_reco=np.asarray(pr, bool), pass_truth=np.asarray(ptr, bool), w_truth=np.asarray(wtl),
             w_reco=np.asarray(wrl))
    np.savez_compressed(out, **z)


def main(argv=None) -> int:
    """Run ROOT-side stub work in its own process, so an in-process stand-in ROOT module cannot mask it:
    ``make_pair TMP [--no-npip] [--sentinel E]`` or ``legacy_dump OMNIFILE OUT MCFILE``."""
    import argparse
    import sys
    from pathlib import Path
    nd = Path(__file__).resolve().parents[1]
    for p in (str(nd), str(nd.parent / "2d-unfolding")):
        if p not in sys.path:
            sys.path.insert(0, p)
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="mode", required=True)
    m = sub.add_parser("make_pair")
    m.add_argument("tmp", type=Path)
    m.add_argument("--no-npip", action="store_true")
    m.add_argument("--sentinel", type=int, default=None)
    m.add_argument("--seed", type=int, default=7)
    d = sub.add_parser("legacy_dump")
    d.add_argument("omnifile", type=Path)
    d.add_argument("out", type=Path)
    d.add_argument("mcfile", type=Path)
    a = ap.parse_args(argv)
    if a.mode == "make_pair":
        make_pair(a.tmp, seed=a.seed, npip_branch=not a.no_npip, sentinel_with_pions=a.sentinel)
    else:
        legacy_dump(a.omnifile, a.out, a.mcfile)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
