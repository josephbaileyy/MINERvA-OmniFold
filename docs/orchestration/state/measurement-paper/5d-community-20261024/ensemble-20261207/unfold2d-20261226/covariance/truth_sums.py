#!/usr/bin/env python3
"""How many simulated true events lie in each bin of pT and p-parallel, and what they weigh: once for all of them, once for those without a true q3 or W.

    python3 -I -B truth_sums.py EVENTS.npz SHA256 OUT.npz

EVENTS is version 2's event file (of_inputs_5d_v2.npz). It also holds the measured events, so this program opens three of its arrays only: MCgen (true coordinates),
pass_truth and w_truth. It never opens ``measured`` or anything made from the data. The checksum is made over the file's bytes, before anything is opened.
The bins are those of the side files: our pT edges and MINERvA's together (17), and 16 in p-parallel. OUT holds ``events``, ``weights``, ``events_lacking``, ``weights_lacking``, ``squares_lacking`` (sum of squared weights), number and weight of the
true events outside, the bin edges and the event file's checksum.
It prints checks and OUT's checksum, no weight. OUT is simulated truth and stays on our machine.
Exit 0: written. Otherwise nothing is written.
"""
import hashlib
import io
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[7] / "nd-unfolding"))
import v2_union_cells as uc  # noqa: E402
from s5e_trace import flat_index  # noqa: E402   version 2's own way to find an event's bin

EDGES = (np.asarray(uc.common.UNION_PT, np.float64), np.asarray(uc.FINE_EDGES[1], np.float64))
OPENS = ("MCgen", "pass_truth", "w_truth")
LACKING = 2801                      # true events without a true q3 or W (their value is -9999)
NONE = -9000.0


def stop(why: str):
    raise SystemExit(f"STOP: {why}")


def sums(gen: np.ndarray, passes: np.ndarray, w: np.ndarray, lacking: int = LACKING) -> dict:
    """The five tables, and what lies outside. ``gen``: pT, p-parallel, E_avail, q3, W of each event."""
    if gen.ndim != 2 or gen.shape[1] != 5 or passes.dtype != bool or not passes.shape == w.shape == gen.shape[:1]:
        stop(f"arrays of shape {gen.shape}, {passes.shape}, {w.shape}, flag {passes.dtype}")
    none = (gen[:, 2:] < NONE).any(1)
    if int(none.sum()) != lacking or not passes[none].all():
        stop(f"{int(none.sum())} events without a true value, {int(passes[none].sum())} of them true signal; expected {lacking}")
    x = gen[:, :2].astype(np.float64)
    if not np.isfinite(x).all() or not np.isfinite(w).all() or (w[passes] < 0).any():
        stop("a coordinate or weight is not finite, or a true event's weight is below zero")
    shape = tuple(e.size - 1 for e in EDGES)
    i, size = flat_index(x, list(EDGES)), shape[0] * shape[1]
    inside = passes & (i >= 0)
    out = {}
    for name, use in (("", inside), ("_lacking", inside & none)):
        out["events" + name] = np.bincount(i[use], minlength=size).reshape(shape)
        out["weights" + name] = np.bincount(i[use], weights=w[use].astype(np.float64), minlength=size).reshape(shape)
    use = inside & none
    out["squares_lacking"] = np.bincount(i[use], weights=w[use].astype(np.float64) ** 2, minlength=size).reshape(shape)
    out["outside"] = np.array([float((passes & ~inside).sum()), w[passes & ~inside].astype(np.float64).sum()])
    return out


def main(argv) -> int:
    if len(argv) != 3:
        stop("usage: truth_sums.py EVENTS.npz SHA256 OUT.npz")
    src, want, dst = Path(argv[0]), argv[1], Path(argv[2])
    if dst.exists():
        stop(f"{dst} exists")
    h = hashlib.sha256()
    with open(src, "rb") as f:
        for block in iter(lambda: f.read(1 << 24), b""):
            h.update(block)
        if h.hexdigest() != want:
            stop(f"the event file is {h.hexdigest()}, not {want}")
        f.seek(0)
        with np.load(f, allow_pickle=False) as z:           # an array is read only when it is named
            gen, passes, w = (z[k] for k in OPENS)
    out = sums(gen, passes, w)
    buf = io.BytesIO()
    np.savez(buf, **out, edges_0=EDGES[0], edges_1=EDGES[1], event_file_sha256=np.array(want))
    with open(dst, "xb") as f:
        f.write(buf.getvalue())
    print(f"true events in the bins {int(out['events'].sum())}, outside {int(out['outside'][0])}; without a true q3 or W {int(out['events_lacking'].sum())} of {LACKING}")
    print(hashlib.sha256(buf.getvalue()).hexdigest(), dst)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
