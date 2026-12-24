#!/usr/bin/env python3
"""Are the measured events and the background that the NERSC job counted (139.57 MeV files) the same as in T1 and T1h (135 MeV files)? Compares sums per bin; no reading.

    /home/agent/venv-parity/bin/python -I /home/agent/director-tools/hub/science/t1g/same_counts.py --product A_zero.npz --sha S

Opens one product of the job (after its sha256) and my own two files of sums. Prints only how many bins differ and by how much in all, never a sum or a bin.
"Same" = every one of the bins agrees: counts exactly, summed weights within 1e-9 of the bin.
"""
import argparse, hashlib, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MINE = {"../t1h/hist-h-1.npz": "605a10a9dcd45235a0e74f2811749e224e085e6bfe98dd954d60c1082920d1bf", "../t1/hist-1.npz": "c61fd6b81c3edaddecddeb0c954d6cd9ce4e4dc31b64f6b063f5e87410ff1901"}


def stop(text):
    sys.exit("STOP " + text)


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def compare(a, b, exact):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.shape != b.shape or not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):
        stop("another number of bins, or a value that isn't finite")
    off = a != b if exact else np.abs(a - b) > 1e-9 * np.maximum(np.abs(a), np.abs(b))
    return {"same": not off.any(), "bins": int(a.size), "bins that differ": int(off.sum()), "sum of all differences / total": float(np.abs(a - b).sum() / np.abs(b).sum())}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--product", required=True)
    p.add_argument("--sha", required=True)
    a = p.parse_args(argv)
    if sha(a.product) != a.sha:
        stop("the product has another sha256")
    for k, v in MINE.items():
        if sha(os.path.join(HERE, k)) != v:
            stop(f"{k}: another sha256")
    with np.load(a.product, allow_pickle=False) as z:
        if json.loads(str(z["meta"]))["product"] != "A_zero":
            stop("not the product A_zero")
        P = {k: z[k] for k in ("data_box", "data_muon", "bkg_box", "bkg_muon")}
    h, t = (np.load(os.path.join(HERE, k), allow_pickle=False) for k in MINE)
    print(json.dumps({"measured events, boxes": compare(P["data_box"], h["N"], True), "measured events, muon bins": compare(P["data_muon"], t["minerva_N"], True),
                      "background, boxes": compare(P["bkg_box"], h["B"], False), "background, muon bins": compare(P["bkg_muon"], t["minerva_B"], False),
                      "product_sha256": a.sha, "program_sha256": sha(os.path.abspath(__file__))}, indent=1))


if __name__ == "__main__":
    main()
