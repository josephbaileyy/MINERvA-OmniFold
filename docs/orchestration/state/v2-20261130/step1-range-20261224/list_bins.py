#!/usr/bin/env python3
"""The bins where S' is above the limit: its shift, the largest shift among the ten controls in the same bin, and rounded numbers of selected events.
Asked for by the director, 24 December; no reading hangs on it.   python -I list_bins.py --read NAME.json
Counts: ../t1/hist-1.npz (135 MeV version, sums per muon bin, reconstructed; made earlier, no event file is opened here).
Simulated events: weight sum divided by the mean weight of a selected event."""
import argparse, json, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
PT = [0, .075, .15, .25, .325, .4, .475, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5]
PZ = [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60]


def two(n):
    """Two digits are enough; small numbers only as an upper limit."""
    return "fewer than 10" if n < 10 else f"{int(float(f'{n:.1e}')):,}"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--read", required=True); a = ap.parse_args()
    with open(os.path.join(HERE, a.read)) as f:
        d = json.load(f)
    names, x = d["names"], {k: np.array(v) for k, v in d["x"].items()}
    controls = [k for k in x if k != "Sprime"]
    big = [i for i in range(len(names)) if abs(x["Sprime"][i]) > .1]
    with np.load(os.path.join(HERE, "..", "t1", "hist-1.npz"), allow_pickle=False) as z:
        data, sim = z["minerva_N5"], z["minerva_S"]
    mean = sim.sum() / 20404292  # selected simulated events in all, from the count (RESULT-count.md); good to a few per cent, enough for two digits
    allc = np.max([np.abs(x[k]) for k in controls], 0)
    print("controls:", len(controls))
    print("| bin | pT (GeV) | p∥ (GeV) | S′ | largest control | controls above S′ | data events | simulated events, about |\n|---|---|---|---|---|---|---|---|")
    for i in sorted(big, key=lambda i: -abs(x["Sprime"][i])):
        s, b = names[i].split(" ")
        if s == "M205":
            p, q = map(int, b.split("/")); n, m = data[16 * p + q], sim[16 * p + q]; pt = f"{PT[p]} to {PT[p + 1]}"
        elif s == "P-pz":
            q = int(b); n, m = data.reshape(14, 16)[:, q].sum(), sim.reshape(14, 16)[:, q].sum(); pt = "all"
        else:
            raise SystemExit(f"STOP no counts for {names[i]}")
        above = sum(abs(x[k][i]) > abs(x["Sprime"][i]) for k in controls)
        print(f"| {names[i]} | {pt} | {PZ[q]} to {PZ[q + 1]} | {x['Sprime'][i]:+.3f} | {allc[i]:.3f} | {above} of {len(controls)} | {two(n)} | {two(m / mean)} |")
    print("\nbins above 0.1 per run:", {k: int((np.abs(v) > .1).sum()) for k, v in x.items()})
    print("of S′'s bins, also above 0.1 in at least one control:", int((allc[big] > .1).sum()), "of", len(big))
    lab = np.array([n.startswith("M205") for n in names]); j = [16 * int(n.split(" ")[1].split("/")[0]) + int(n.split("/")[1]) for n in np.array(names)[lab]]
    few = data[j] < np.median(data[j])
    print("muon bins with fewer data events than the median:", {k: f"{int((np.abs(v[lab])[few] > .1).sum())} of {int((np.abs(v[lab]) > .1).sum())} bins above 0.1" for k, v in x.items()})


if __name__ == "__main__":
    main()
