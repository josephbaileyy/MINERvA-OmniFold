#!/usr/bin/env python3
"""The flux files of the energy slices, for GENIE and NuWro (PLAN.md of the larger generator samples).

    slice_flux.py --flux flux_phi_t.json --out NEW_FOLDER

The flux is the committed docs/orchestration/state/v2-5d-20261222/flux-tail-20261223/flux_phi_t.json (content = density x width).
Both generators pick a flux bin by its content and an energy uniformly inside it, so content = flux density x bin width gives the flux exactly
(gen5d_flux_supplement.py make-flux, the 50 to 100 GeV slice). One file per slice, slice_LO_HI.root with the histogram flux_numu, in GeV:
contents outside the slice are 0. slice_0.5_10.root is NuWro's first slice: it can crash below 0.5 GeV
(setup_nuwro.sh), so its events start there, as in today's sample. Also weights.json: each slice's share of the flux. A slice's edges must be bin edges of the flux."""
import argparse
import array
import hashlib
import json
from pathlib import Path

import numpy as np

FLUX_SHA256 = "5d8e469d6edbee0a66f9b43af944bc7b82ea45e98d54b74bbad9802092f5bc78"
SLICES = ((0.0, 10.0), (10.0, 50.0), (50.0, 100.0))
NUWRO_FIRST = (0.5, 10.0)


def contents(edges, flux, lo, hi):
    """The flux per bin in the bins inside [lo, hi], 0 elsewhere."""
    if not (np.any(np.isclose(edges, lo, atol=1e-9)) and np.any(np.isclose(edges, hi, atol=1e-9))):
        raise SystemExit(f"STOP: {lo} or {hi} GeV is not an edge of the flux")
    inside = (edges[:-1] >= lo - 1e-9) & (edges[1:] <= hi + 1e-9)
    return np.where(inside, flux, 0.0)


def shares(edges, flux):
    parts = [contents(edges, flux, lo, hi).sum() for lo, hi in SLICES]
    total = float(flux.sum())
    if abs(sum(parts) / total - 1) > 1e-12:
        raise SystemExit("STOP: the slices don't add up to the whole flux")
    return [p / total for p in parts]


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--flux", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    raw = a.flux.read_bytes()
    got = hashlib.sha256(raw).hexdigest()
    if got != FLUX_SHA256:
        raise SystemExit(f"STOP: the flux is {got}")
    j = json.loads(raw)
    edges, flux = np.asarray(j["edges"], float), np.asarray(j["content"], float)
    share = shares(edges, flux)
    import ROOT
    a.out.mkdir()
    for lo, hi in (*SLICES, NUWRO_FIRST):
        c = contents(edges, flux, lo, hi)
        f = ROOT.TFile.Open(str(a.out / f"slice_{lo:g}_{hi:g}.root"), "CREATE")
        h = ROOT.TH1D("flux_numu", "flux density x width;E_{#nu} (GeV);per bin", c.size, array.array("d", edges))
        for i, v in enumerate(c, 1):
            h.SetBinContent(i, float(v))
        h.SetDirectory(f)
        h.Write()
        f.Close()
    (a.out / "weights.json").write_text(json.dumps({"slices": SLICES, "share_of_flux": share, "share_0.5_10": float(contents(edges, flux, *NUWRO_FIRST).sum() / flux.sum()),
                                                    "flux_sha256": got}, indent=1) + "\n")
    print("share of the flux per slice:", [round(s, 6) for s in share])


if __name__ == "__main__":
    main()
