#!/usr/bin/env python3
"""One process's sums for the two pion variations of GENIE (job pionfsi).

    pion_sums.py flux  --flux flux_phi_t.json --out NEW.root
    pion_sums.py sums  --gst flat.root --weights FrInel_pi=a.root FrAbs_pi=b.root --events N --process K --out NEW.json

``flux`` writes version 2's flux from 0 to 50 GeV as GENIE wants it (content = density x bin width). ``sums`` reads one sample's events and
grwght1p's weights at -1, 0 and +1 sigma, and writes the sums of the weights over all charged-current events and per E_avail bin inside the phase
space, for the pion mass of version 2 (139.57 MeV) and of version 1 (135 MeV). The weights belong to the events by GENIE's event number.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "larger_samples"))
import slice_flux  # noqa: E402

EDGES = (0.0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100.0)            # GeV, the seven E_avail bins
MASS = {"139.57": 0.13957, "135": 0.135}                      # GeV, what is subtracted per charged pion
MASS_P = 0.93827
DIALS, SIGMA = ("FrInel_pi", "FrAbs_pi"), (-1.0, 0.0, 1.0)
# E_avail without the charged pions' mass, and their number: E_avail = eav0 - npi x mass
EAV0 = f"""double r = 0.0; for (int j = 0; j < nf; ++j) {{ const int p = pdgf[j];
if (p == 22 || p == 111 || std::abs(p) == 211) r += Ef[j]; else if (p == 2212) r += Ef[j] - {MASS_P!r}; }} return r;"""
NPI = "int n = 0; for (int j = 0; j < nf; ++j) if (std::abs(pdgf[j]) == 211) ++n; return n;"


def need(ok, why):
    if not ok:
        raise SystemExit(f"STOP: {why}")


def in_phase_space(pt, pz):
    """Muon angle under 20 degrees, pT up to 4.5 and p_parallel from 1.5 to 60 GeV/c (u2d.in_truth_phase_space)."""
    return (np.degrees(np.arctan2(pt, pz)) < 20) & (pt >= 0) & (pt <= 4.5) & (pz >= 1.5) & (pz <= 60)


def sums(e: dict, weights: dict) -> dict:
    """``e``: one value per event of cc, pt, pz, eav0, npi. ``weights``: dial -> events x 3."""
    need(all(np.isfinite(e[k]).all() for k in ("pt", "pz", "eav0")), "a momentum or an energy that is not a number")
    cc = np.asarray(e["cc"], bool)
    inside = cc & in_phase_space(e["pt"], e["pz"])
    out = {"events": int(cc.size), "cc": int(cc.sum()), "inside": int(inside.sum()), "largest_weight": {}, "all_cc": {}, "bins": {}}
    for d in DIALS:
        w = np.asarray(weights[d], float)
        need(w.shape == (cc.size, 3) and np.isfinite(w).all() and (w >= 0).all(), f"{d}: not three finite, non-negative weights per event")
        need(np.abs(w[:, 1] - 1).max() <= 1e-9, f"{d}: a weight at 0 sigma is not 1")
        out["largest_weight"][d] = float(w[cc].max())
        out["all_cc"][d] = w[cc].sum(0).tolist()
        for m, mass in MASS.items():
            x = np.asarray(e["eav0"], float) - np.asarray(e["npi"]) * mass
            x = np.where((x < 0) & (x > -1e-6), 0.0, x)       # rounding of the stored energies
            out["bins"][f"{d}/{m}"] = [np.histogram(x[inside], EDGES, weights=w[inside, k])[0].tolist() for k in range(3)]
            out.setdefault("outside_the_bins", {})[m] = int(((x[inside] < EDGES[0]) | (x[inside] > EDGES[-1])).sum())
    return out


def align(numbers, rows, n):
    """The weight rows in the order of the event numbers 0..n-1; each number must occur once."""
    i = np.asarray(numbers)
    need(i.size == n and np.array_equal(np.sort(i), np.arange(n)), "the weights' event numbers are not 0 to n-1, once each")
    out = np.empty((n, 3))
    out[i] = rows
    return out


def read_weights(ROOT, path, dial, n):
    f = ROOT.TFile.Open(path)
    t = f.Get(dial) if f and not f.IsZombie() else None
    need(bool(t) and t.GetEntries() == n, f"{dial}: no tree with {n} entries")
    numbers, rows = np.empty(n, int), np.empty((n, 3))
    for i in range(n):
        t.GetEntry(i)
        need(t.weights.GetSize() == t.twkdials.GetSize() == 3 and [t.twkdials.At(k) for k in range(3)] == list(SIGMA), f"{dial}: not at -1, 0, +1 sigma")
        numbers[i], rows[i] = int(t.eventnum), [t.weights.At(k) for k in range(3)]
    f.Close()
    return align(numbers, rows, n)


def read_events(ROOT, path, n):
    d = ROOT.RDataFrame("gst", path).Define("eav0", EAV0).Define("npi", NPI).AsNumpy(["iev", "neu", "cc", "wght", "pxl", "pyl", "pzl", "eav0", "npi"])
    need(np.array_equal(d["iev"], np.arange(n)), f"the events are not numbered 0 to {n - 1}")
    need((d["neu"] == 14).all(), "an event without a muon neutrino")
    need((d["wght"] == 1).all(), "an event with a weight of its own")
    return {"cc": d["cc"].astype(bool), "pt": np.hypot(d["pxl"], d["pyl"]), "pz": d["pzl"], "eav0": d["eav0"], "npi": d["npi"]}


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    sub = ap.add_subparsers(dest="step", required=True)
    f, s = sub.add_parser("flux", allow_abbrev=False), sub.add_parser("sums", allow_abbrev=False)
    f.add_argument("--flux", type=Path, required=True)
    s.add_argument("--gst", required=True)
    s.add_argument("--weights", nargs=2, required=True)
    s.add_argument("--events", type=int, required=True)
    s.add_argument("--process", type=int, required=True)
    for p in (f, s):
        p.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    need(not a.out.exists(), f"{a.out} exists")
    import ROOT
    if a.step == "flux":
        import array
        raw = a.flux.read_bytes()
        need(slice_flux.hashlib.sha256(raw).hexdigest() == slice_flux.FLUX_SHA256, "not version 2's flux")
        j = json.loads(raw)
        edges, flux = np.asarray(j["edges"], float), np.asarray(j["content"], float)
        c = slice_flux.contents(edges, flux, 0.0, 50.0)
        out = ROOT.TFile.Open(str(a.out), "CREATE")
        h = ROOT.TH1D("flux_numu", "flux density x width;E_{#nu} (GeV);per bin", c.size, array.array("d", edges))
        for i, v in enumerate(c, 1):
            h.SetBinContent(i, float(v))
        h.SetDirectory(out)
        h.Write()
        out.Close()
        print(f"flux 0 to 50 GeV: {c.sum() / flux.sum():.6f} of the whole flux")
        return 0
    paths = dict(x.split("=", 1) for x in a.weights)
    need(set(paths) == set(DIALS), f"weights for {DIALS}, please")
    doc = {"process": a.process, **sums(read_events(ROOT, a.gst, a.events), {d: read_weights(ROOT, paths[d], d, a.events) for d in DIALS})}
    a.out.write_text(json.dumps(doc) + "\n")
    print(f"process {a.process}: {doc['events']} events, {doc['cc']} charged-current, {doc['inside']} in the phase space")
    return 0


if __name__ == "__main__":
    sys.exit(main())
