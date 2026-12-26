"""Made-up events in the form of the two input files, for the tests and a trial of the whole chain. Nothing physical.

  madeup.py --out DIR [--n-mc N] [--seed S] [--threads T]
writes events.npz, background.npz and a settings.json that names them, with N simulated events per sample. Then:
  make_sim.py --settings DIR/settings.json --events DIR/events.npz --background DIR/background.npz --out DIR/sim
  programs.py --settings DIR/settings.json --sim DIR/sim --out DIR/runs --only D_small_s42,G_s42
  compare.py --settings DIR/settings.json pair DIR/runs/D_small_s42.json DIR/runs/G_s42.json"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

EDGES = ([0, 0.07, 0.15, 0.25, 0.33, 0.40, 0.47, 0.55, 0.70, 0.85, 1.00, 1.25, 1.50, 2.50, 4.50],
         [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0],
         [0.0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100.0], [0.0, 0.2, 0.4, 0.6, 0.8, 1.2, 2.0, 100.0],
         [0.0, 1.1, 1.4, 1.8, 2.2, 3.0, 100.0])


def kinematics(n, r):
    out = []
    while sum(len(x) for x in out) < n:
        pt, pz = r.gamma(2.2, 0.28, 2 * n), 1.5 + r.gamma(1.8, 2.6, 2 * n)
        ok = (pt < 4.5) & (pz < 60) & (np.arctan2(pt, pz) < np.radians(19.99))
        out.append(np.column_stack([pt[ok], pz[ok]]))
    x = np.concatenate(out)[:n]
    ea = r.exponential(0.5, n)
    q3 = np.hypot(ea, r.exponential(0.6, n))
    return np.column_stack([x, ea, q3, 0.9 + r.gamma(1.5, 0.5, n)]).astype(np.float32)


def events(n, seed=3):
    r = np.random.default_rng(seed)
    gen = kinematics(n, r)
    reco = (gen * np.column_stack([r.normal(1, s, n) for s in (0.06, 0.04, 0.3, 0.2, 0.15)])).astype(np.float32)
    ok = (reco[:, 0] >= 0) & (reco[:, 0] < 4.5) & (reco[:, 1] >= 1.5) & (reco[:, 1] < 60)
    p_r = ok & (r.random(n) < 0.65)
    reco[~p_r] = -9999.0
    gen[r.choice(n, max(3, n // 12000), replace=False), 4] = -9999.0       # no true W
    w = r.uniform(0.15, 0.25, n)
    ev = {"MCgen": gen, "MCreco": reco, "pass_reco": p_r, "pass_truth": np.ones(n, bool), "w_truth": w,
          "w_reco": w * r.uniform(0.9, 1.1, n), "flux": np.full(14, 6.3e-4), "data_pot": 1e21, "n_nucleons": 3.2352943296224835e30,
          **{f"edges_{i}": np.asarray(e, float) for i, e in enumerate(EDGES)}}
    nb = n // 50
    b = kinematics(nb, r)
    return ev, {"bkg_reco": b, "bkg_w": r.uniform(0.15, 0.25, nb)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="made-up input files and their settings")
    ap.add_argument("--out", type=Path, required=True, help="a new folder")
    ap.add_argument("--n-mc", type=int, default=250000)
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--threads", type=int, default=1)
    a = ap.parse_args(argv)
    from make_sim import sha256
    a.out.mkdir(parents=True)
    ev, bk = events(int(2.1 * a.n_mc), a.seed)
    np.savez(a.out / "events.npz", measured=np.full((5, 5), 9.0), measured_weights=np.ones(5), **ev)
    np.savez(a.out / "background.npz", **bk)
    st = json.loads((Path(__file__).resolve().parent / "settings.json").read_text())
    for k in ("events", "background"):
        st["inputs"][k]["sha256"] = sha256(a.out / f"{k}.npz")
    st["what"] = "MADE-UP events (madeup.py). " + st["what"]
    st["sim"]["n_mc"], st["sim"]["seed"], st["unfold"]["threads"] = a.n_mc, a.seed, a.threads
    (a.out / "settings.json").write_text(json.dumps(st, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
