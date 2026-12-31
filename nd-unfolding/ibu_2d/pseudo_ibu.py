#!/usr/bin/env python3
"""The coverage test of the muon-only binned IBU: the 2D coverage test's simulated experiments and variations, unfolded by ibu2.py.

    pseudo_ibu.py <the options of few_vars/pseudo_2d.py, with --variables pt,pz> -- unfold <ll5d_b.py's arguments>

The declaration is hub/ibu-2d-coverage-20261231 (tier3-design). Neither pseudo_2d.py, nor ll5d_b.py, nor ibu2.py is changed. ``pseudo_2d.py`` draws every experiment and replica and puts every
variation together, with its own seeds, weights and checks. Where its unfolding would start, ``ibu2.Bins`` and ``ibu2.unfold`` get the events instead. Ten iterations with the background
subtracted decide, as in ibu2.py; its other three results aren't kept. There is no seed check, because IBU has no training.

A product (pibu_...; pibuv2_... for a detector variation with version 2's weights) holds
    side_xsec                 the result on the side grid of both pT binnings (17 x 16), as in the 2D coverage test
    xtrue_flat, side_xtrue    the truth, made by the same functions: in the 2D test's products they have to be the same, bit for bit
and in its header, beside ``two_variables`` (what was drawn), ``ibu``: ibu2.py's checks, the sums of its result, the published bins (of 14 x 16) that were below zero after the subtraction and
were set to zero, and, for a replica, how many events the rounding step could move, or did move, over an edge that only the published bins have. It prints names, seconds and checks, and no
cross section. Exit 0: all is well. 1: STOP, with the reason. Else ll5d_b.py's own code."""
import contextlib
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "few_vars")]
import ibu2  # noqa: E402
import pseudo_2d as p2d  # noqa: E402

lb, need = p2d.lb, p2d.need
OURS = {"TAG": "pibu", "TAG_2": "pibuv2", "SCHEMA": "pibu/1"}
SETTINGS = {"config": "binned IBU, background subtracted", "iters": ibu2.KS[-1], "estimator_seed": None}
ONLY_PUBLISHED = sorted(set(ibu2.PUB) - set(ibu2.OWN))             # 0.075, 0.325, 0.475: the rounding step respects only our own edges


@contextlib.contextmanager
def swapped(module, new):
    """The names in ``new`` hold in ``module`` for as long as this is open."""
    old = {k: getattr(module, k) for k in new}
    try:
        for k, v in new.items():
            setattr(module, k, v)
        yield
    finally:
        for k, v in old.items():
            setattr(module, k, v)


def programs():
    return {f.name: p2d.common.sha256_file(f) for f in (Path(__file__).resolve(), HERE / "ibu2.py", ibu2.DID)}


def over_edges(stored, used):
    """Of these pT values: how many lie so near an edge of ONLY_PUBLISHED that the rounding step can move them over it, and how many it did."""
    stored, used = np.asarray(stored, np.float32), np.asarray(used, float)
    need(stored.shape == used.shape, "the replica has other events than the file")
    half, x = np.spacing(np.abs(stored)).astype(float) / 2, stored.astype(float)
    can = moved = 0
    for e in ONLY_PUBLISHED:
        near = np.flatnonzero(np.abs(x - e) <= half)
        can += near.size
        moved += int(np.count_nonzero((x[near] >= e) != (used[near] >= e)))
    return {"can": can, "moved": moved}


def rounding(world, exp):
    """``over_edges`` for a replica's true, reconstructed and background events. A replica's data are drawn from the last two."""
    i, b = world["inputs"], world["bkg"]["bkg_reco"]
    _, small = p2d.inside(b, i["edges"])
    ok = {"true": np.asarray(i["pass_truth"], bool), "reconstructed": np.asarray(i["pass_reco"], bool)}
    return {"true": over_edges(i["MCgen"][ok["true"], 0], exp["MCgen"][ok["true"], 0]), "reconstructed": over_edges(i["MCreco"][ok["reconstructed"], 0], exp["MCreco"][ok["reconstructed"], 0]),
            "background": over_edges(b[small, 0], exp["tmpl"][:, 0])}


def binned(own, the_map, detector, compare=False):
    """In place of ``pseudo_2d.two_variables``: ll5d_b.run_item in pT and p-parallel, with IBU."""
    real = lb.run_item
    need(not compare, "the draws are compared with the 2D test's products, by pseudo_ibu_batch.py")

    def run_item(a, world, role, item, unfold_fn=None):
        need(unfold_fn is None and role != "seed", "IBU has no training: no seed check, and no other unfolding")
        need(not detector or (role == "block" and item in p2d.DETECTOR), "version 2's detector weights are only for a detector variation")
        run, got = p2d.Run(own, the_map, detector), []
        run.role = role

        def ibu(exp, *_):
            out, checks, facts = ibu2.unfold(exp, ibu2.Bins(exp))
            need(all(c["pass"] for c in checks.values()), f"ibu2.py's checks: {[k for k, c in checks.items() if not c['pass']]}")
            got.append((exp, checks, facts, p2d.digest(out["unfolded"])))
            return out["xsec"][0, -1], {}
        with p2d.replaced(run), p2d.driver.completeness_forwarding():             # a replica's efficiency: from the weights before the draw
            if role == "control":
                need(item == p2d.CENTRAL, f"the only control in two variables is {p2d.CENTRAL}")
                arrays, meta = {"xsec_flat": ibu(p2d.sp.build_data(*p2d.chosen(world["inputs"], world["bkg"])))[0].ravel()}, {}
            else:
                arrays, meta = real(a, world, role, item, ibu)
            need(len(got) == 1, "not exactly one unfolding")
        exp, checks, facts, unfolded = got[0]
        arrays = dict(arrays)
        x = arrays.pop("xsec_flat").reshape(ibu2.SIDE.size - 1, -1)
        need(np.isfinite(x).all(), "a value isn't finite")
        arrays["side_xsec"] = x
        if "xtrue_flat" in arrays:                                # the 2D test's own lines (pseudo_2d.finish)
            need(run.truth is not None and np.array_equal(run.truth[2].ravel(), arrays["xtrue_flat"]), "the truth isn't the one that was drawn from")
            t, r, true = run.truth
            k = np.asarray(t["pass_truth"], bool)
            arrays["side_xtrue"] = p2d.on_side_grid(t["MCgen"][k], np.asarray(t["w_truth"], float)[k] * r[k], true, t["edges"], "truth")
        said = {"variables": list(p2d.cv.MUON), "universes_loaded": run.seen, "drawn": run.said or None, "detector_weights": "version 2" if detector else "five-variable test",
                "pseudo_2d_sha256": p2d.common.sha256_file(Path(p2d.__file__).resolve())}
        ibus = {"checks": checks, "facts": facts, "unfolded_sha256": unfolded, "xsec_sha256": p2d.digest(x), "way": ibu2.WAYS[0], "programs": programs()}
        if role == "stat":
            ibus["rounding"] = rounding(world, exp)
        return arrays, {**meta, **SETTINGS, "two_variables": said, "ibu": ibus}
    return run_item


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    k = argv.index("--") if "--" in argv else len(argv)
    if ["--variables", ",".join(p2d.cv.MUON)] not in [argv[i:i + 2] for i in range(k)]:
        print("usage: see the first lines of pseudo_ibu.py; only in pt,pz", file=sys.stderr)
        return 2
    with swapped(p2d, {**OURS, "two_variables": binned}):
        return p2d.main(argv)


if __name__ == "__main__":
    sys.exit(main())
