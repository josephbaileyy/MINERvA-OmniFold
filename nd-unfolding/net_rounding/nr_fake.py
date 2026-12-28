"""Made-up event files for the tests: a few thousand events on the real grid, without measured events."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
for _p in (ND / "net_rounding", ND):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import nr_design as D  # noqa: E402
import s5c_coverage  # noqa: E402

EDGES = [np.asarray(s5c_coverage.pc.AXIS_EDGES[a], float) for a in s5c_coverage.AXES]


def files(folder: Path, n: int = 6000, seed: int = 5) -> tuple[Path, Path]:
    g = np.random.default_rng(seed)
    lo, hi = np.array([e[0] for e in EDGES]), np.array([min(e[-1], 12.0) for e in EDGES])
    gen = (lo + (hi - lo) * g.beta(1.5, 3.0, (n, 5))).astype(np.float32)
    reco = (gen * g.normal(1.0, 0.1, gen.shape)).astype(np.float32)
    gen[:3, 3:] = -9999.0  # undefined true values
    gen[3:40, 2] = 0.0  # values on an edge are never moved
    seen = g.random(n) < 0.6
    reco[~seen] = -9999.0
    shape = tuple(len(e) - 1 for e in EDGES)
    out = {"MCgen": gen, "MCreco": reco, "pass_reco": seen, "pass_truth": np.ones(n, bool), "w_truth": g.uniform(0.5, 1.5, n),
           "w_reco": g.uniform(0.5, 1.5, n), "denom_nd": np.full(shape, 5.0), "flux": np.ones(shape[0]), "data_pot": 1e20,
           "n_nucleons": 1e30, "nedges": 5, **{f"edges_{i}": e for i, e in enumerate(EDGES)}}
    events, bkg = folder / "events.npz", folder / "bkg.npz"
    np.savez(events, **out)
    b = reco[seen][: n // 8] * np.float32(1.01)
    np.savez(bkg, bkg_reco=b, bkg_w=g.uniform(0.2, 0.6, len(b)), bkg_nd=np.zeros(shape))
    return events, bkg


def plain_refine(feat, signed, seed, threads, refine_fn=None):
    """Stands in for the background fit, which needs ROOT: like it, it depends on the events' last digits."""
    w = np.where(signed > 0, signed, 0.0) * (0.8 + 0.1 * np.mod(np.abs(feat[:, 0]) * 1e6, 1.0))
    return w, {"ran": True}


__all__ = ["D", "EDGES", "files", "plain_refine"]
