"""Integrated ME FHC flux under candidate choices, from dumped MAT flux files.

Inputs: text dumps written by dump.C (edges, cv, each vertical band's universes),
one per flux group 1D/1M/1N (pdg 14, _rearrangedUniverses; optionally pdg -14),
a constraint weights file per variant ("Flux <id> <w>" lines), and the committed
fluxcheck.json for the data POT per playlist.

The constraint follows MAT 35097b65 MnvHistoConstrainer::CorrectCV
(MnvFluxConstraint.h:282-347): per bin, the constrained CV is
CV x (weighted universe mean / unweighted universe mean), over the first
n_univ Flux universes that carry a weight.
"""

import argparse
import json

import numpy as np

GROUP = {  # MAT's flux group for each ME FHC playlist (FluxReweighter playlist mapping)
    "1A": "1D", "1B": "1D", "1C": "1D", "1D": "1D", "1E": "1D", "1F": "1D",
    "1G": "1M", "1L": "1M", "1M": "1M",
    "1N": "1N", "1O": "1N", "1P": "1N",
}
M2_TO_CM2 = 1e-4
REF7 = 6.32e-8
OURS = 6.2433433768512e-8


def read_dump(path):
    edges = cv = None
    bands, cur = {}, None
    for line in open(path):
        tok = line.split()
        if not tok:
            continue
        if tok[0] == "edges":
            edges = np.array(tok[1:], float)
        elif tok[0] == "cv":
            cv = np.array(tok[1:], float)
        elif tok[0] == "band":
            cur = tok[1]
            bands[cur] = []
        elif tok[0] == "u":
            bands[cur].append(np.array(tok[2:], float))
    return edges, cv, {k: np.array(v) for k, v in bands.items()}


def read_weights(path):
    w = {}
    for line in open(path):
        tok = line.split()
        if not tok or tok[0].startswith("#"):
            continue
        if tok[0] == "Flux":
            w[int(tok[1])] = float(tok[2])
    return w


def constrained_cv(cv, univ, weights, n_univ):
    ids = [u for u in range(min(n_univ, len(univ))) if weights is None or u in weights]
    F = univ[ids]
    unweighted = F.mean(axis=0)
    if weights is None:
        return cv.copy(), unweighted
    w = np.array([weights[u] for u in ids])
    weighted = (w[:, None] * F).sum(axis=0) / w.sum()
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(unweighted > 0, weighted / unweighted, 1.0)
    return cv * ratio, weighted


def integral(edges, y, emax, density):
    lo, hi = edges[:-1], edges[1:]
    keep = hi <= emax + 1e-12
    vals = y[keep] * (hi - lo)[keep] if density else y[keep]
    return vals.sum()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dumps", nargs=3, required=True, help="pdg14 1D 1M 1N dumps")
    ap.add_argument("--wrongsign", nargs=3, help="pdg-14 1D 1M 1N dumps")
    ap.add_argument("--weights", action="append", default=[], help="name=path")
    ap.add_argument("--fluxcheck", required=True)
    ap.add_argument("--emax", type=float, default=100.0)
    a = ap.parse_args()

    fc = json.load(open(a.fluxcheck))
    pot = {p: fc[p]["data_POTUsed"] for p in GROUP}
    phi_pl = {p: fc[p]["flux_sum_m2_per_pot"] / 14 * M2_TO_CM2 for p in GROUP}

    groups = dict(zip(["1D", "1M", "1N"], [read_dump(p) for p in a.dumps]))
    ws = dict(zip(["1D", "1M", "1N"], [read_dump(p) for p in a.wrongsign])) if a.wrongsign else None
    weights = {"none": None}
    weights.update({kv.split("=", 1)[0]: read_weights(kv.split("=", 1)[1]) for kv in a.weights})

    rows = []
    for density in (False, True):
        for wname, wt in weights.items():
            for n_univ in (100, 1000):
                for add_ws in ((False, True) if ws else (False,)):
                    per_group = {}
                    for g, (edges, cv, bands) in groups.items():
                        cvc, _ = constrained_cv(cv, bands["Flux"], wt, n_univ)
                        val = integral(edges, cvc, a.emax, density)
                        if add_ws:
                            e2, cv2, b2 = ws[g]
                            cv2c, _ = constrained_cv(cv2, b2["Flux"], wt, n_univ)
                            val += integral(e2, cv2c, a.emax, density)
                        per_group[g] = val
                    combined = sum(per_group[GROUP[p]] * pot[p] for p in GROUP) / sum(pot.values())
                    rows.append({"density": density, "constraint": wname, "n_univ": n_univ,
                                 "wrong_sign": add_ws, "per_group": per_group, "combined": combined})
    out = {"ref7": REF7, "ours": OURS, "phi_per_playlist_recorded": phi_pl, "rows": rows}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
