#!/usr/bin/env python3
"""The coverage test's simulated experiments and variations, unfolded in pT and p-parallel alone, by the coverage test's own program.

    pseudo_2d.py --variables pt,pz|pt,pz,eavail,q3,W --own LIST.json --expect-own-sha256 H --map miss_map.npz
                 [--detector-2d FOLDER --detector-2d-list products.tsv --expect-detector-2d-list-sha256 H] [--compare-draws] -- unfold <ll5d_b.py's arguments>

``ll5d_b.py`` makes every item (central, seed, block, stat, toy, clipmean), with its own loading, checks, seeds and products. Nothing in it or in the modules it calls is changed.
For this run, the functions in PLACES are replaced from outside, and only that:

  THE CHOICE of pT and p-parallel (one_program/chosen_variables.select_variables) is made after everything that needs five columns: the variations are put together and clipped,
      the tune's ratio is made, a replica's coordinates are shifted. It is made before the simulated data are drawn.
  THE DRAWS of the simulated data are the five-variable test's: one Poisson number for each reconstructed and each background event of the file, drawn before the outer edges cut.
  THE BACKGROUND TEMPLATE and THE REPLICAS are paired, as one_program/paired_replica.py does it for the real data: an event that the five-variable test uses gets its number there, and
      the events that only this unfolding uses have a stream of their own, seed + OTHERS.
  MISSED EVENTS carry each variation's own weight (own139.py's list and map), in the variations and in what the simulated experiments are drawn from. The draws don't change: a missed event
      has no reconstructed muon. The truth does.
  DETECTOR VARIATIONS use the five-variable test's weight files, in which events without a true q3 or W have the central weight: in the simulated experiments, because their draws would be others
      otherwise, and as variations (role block), because the test compares the two. With the three --detector-2d options, one detector variation is unfolded with version 2's files instead, in
      which those events have the variation's weight. Nothing else differs between the files. Its product is named p2dv2_..., and is only for a comparison.

With all five variables nothing is replaced: the products must then be the coverage test's, bit for bit. A second control: ``--role control --truth data --items central2d`` unfolds the real
data as version 2's 2D central value was; its w_sha256 must be the known one. A third: with ``--compare-draws``, the coverage test's own function makes the same simulated experiment or replica in
all five variables, too, and every number that both use is compared, event by event. A difference is a STOP. The product is the same with and without it.

A product has ll5d_b.py's arrays in our bins (14 pT x 16 p-parallel), and on the side grid that has MINERvA's pT edges, too (17 x 16): side_xsec, and side_xtrue where there is a truth. Its header says
under ``two_variables`` what was drawn. This program prints names, seconds and checks, and no cross section. Exit 0: all is well. 1: STOP, with the reason. Else ll5d_b.py's own code."""
import argparse
import contextlib
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent / "ensemble"), str(HERE.parent / "ensemble/ll5d139"), str(HERE.parent / "one_program")]
import chosen_variables as cv  # noqa: E402
import fv_member as fm  # noqa: E402
import ll5d_b as lb  # noqa: E402
import own139  # noqa: E402
import paired_replica as pr  # noqa: E402
import s5c_unfold as driver  # noqa: E402
import s5p_numerics as num  # noqa: E402

bind139, common, ll5d, mc, onc, sp, toys = own139.e139.bind139, fm.common, lb.ll5d, lb.mc, driver.onc, lb.s5n_pseudo, lb.toys
OTHERS = pr.OTHERS                         # 30,000,000
CENTRAL = "central2d"
SCHEMA = "p2d/1"                          # not ll5d_b.py's, so that no program for the five-variable products takes one of these
TAG, TAG_2 = "p2d", "p2dv2"                 # TAG_2: a detector variation with version 2's weights
DETECTOR = tuple(f"{b}_{i}" for b in ("MinosEfficiency", "GEANT_Neutron", "GEANT_Pion", "GEANT_Proton") for i in (0, 1))


class Stop(RuntimeError):
    pass


def need(ok, why):
    if not ok:
        raise Stop(why)


def digest(a) -> str:
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def is_five(inputs) -> bool:
    return len(inputs["edges"]) == 5


def chosen(inputs, bkg):
    """pT and p-parallel only. What has already been chosen comes back as it is."""
    return cv.select_variables(inputs, bkg, cv.MUON) if is_five(inputs) else (inputs, bkg)


# ------------------------------------------------------------------------------------------------------------------ the draws

@contextlib.contextmanager
def check_of_a_sum(n, central):
    """While this is open, chosen_variables checks the truth denominator of an experiment whose weights are a sum of ``n`` variations, w_1 + (w_2 - w) + ... + (w_n - w).

    In the events' rows, w is the input file's central weight in double precision. In the denominator it's the same weight in single precision, as the variations' files are. So each variation
    after the first adds the same small difference again, and the sum has n - 1 times as much of it, while the cell's own content can be close to zero if the variations cancel there.
    Therefore a cell may differ by n times SAME, and every difference is taken relative to the larger of the cell's own content and its central one. As before: at most CELLS cells may
    differ by more, none by more than LIMIT, and the sums over all cells by no more than SAME."""
    real, why = cv.check_denominator, "the truth-passing rows are not the file's truth denominator: "

    def check(rows, denominator):
        need(rows.shape == denominator.shape == central.shape, why + "another shape")
        scale = np.maximum(denominator, central)
        need(not np.any(rows[scale == 0]), why + "a cell is filled that is empty in both")
        off = np.abs(np.divide(rows - denominator, scale, out=np.zeros_like(rows), where=scale != 0))
        far, total = int(np.count_nonzero(~(off <= n * cv.SAME))), float(rows.sum() / denominator.sum() - 1)
        print(json.dumps({"variations in the sum": n, "cells that miss the truth denominator by more than that many times 1e-6": far, "largest difference": float(off.max())}), flush=True)
        need(abs(total) <= cv.SAME, why + f"the sums over all cells differ by {total:.3g} (limit {cv.SAME})")
        need(far <= cv.CELLS and np.all(off <= cv.LIMIT), why + f"{far} cells differ by more than {n} x {cv.SAME} ({cv.CELLS} may), the largest by {off.max():.3g} (limit {cv.LIMIT})")
        return []
    cv.check_denominator = check
    try:
        yield
    finally:
        cv.check_denominator = real


def inside(coords, edges):
    """Which rows the five-variable test uses, and which this one does."""
    five, small = sp.fid_mask(coords, edges), sp.fid_mask(coords[:, :2], edges[:2])
    need(not np.any(five & ~small), "a row inside the five-variable range is outside the smaller one")
    return five, small


def paired(first, others, five, small, mean=1.0):
    """One Poisson number for each row that is used: from ``first``, in its order, for the five-variable test's rows, else from ``others``. -1 for a row that nobody uses."""
    mean = np.broadcast_to(np.asarray(mean, float), five.shape)
    n = np.full(five.size, -1, np.int64)
    n[five] = first.poisson(mean[five])
    rest = small & ~five
    n[rest] = others.poisson(mean[rest])
    return n


def observed_rows(inputs, bkg, r, seed):
    """The five measured variables and the count of each simulated observed event, before any cut: toys.build_full's own draw, made a second time."""
    rng, reco = np.random.default_rng([seed, toys.PSEUDO_SALT]), np.asarray(inputs["pass_reco"], bool)
    n = rng.poisson(np.asarray(inputs["w_reco"], float)[reco] * r[reco] * np.ones(int(reco.sum())))
    k = rng.poisson(np.asarray(bkg["bkg_w"], float) * np.ones(bkg["bkg_w"].shape[0]))
    return np.concatenate([inputs["MCreco"][reco][n > 0], bkg["bkg_reco"][k > 0]]), np.concatenate([n[n > 0], k[k > 0]]).astype(float)


def simulation_and_template(exp, b, template, others):
    """Replica b's numbers for the simulated events and the background template, as s5n_pseudo.bootstrap_replica gives them to the five-variable test."""
    five, small = template
    need(exp["tmpl_w"].shape[0] == int(small.sum()), "the background template isn't the rows of the smaller range")
    n = paired(np.random.default_rng(b + pr.BACKGROUND), others, five, small)
    m = np.random.default_rng(b + pr.SIMULATION).poisson(1.0, exp["w_truth"].shape[0])
    rep = dict(exp, w_truth=exp["w_truth"] * m.astype(float), w_reco=exp["w_reco"] * m.astype(float), tmpl_w=exp["tmpl_w"] * n[small])
    driver.mark_replica(rep, exp)
    return rep, {"seeds": {"simulation": b + pr.SIMULATION, "background": b + pr.BACKGROUND, "others": b + OTHERS},
                 "background_rows": {"five_variables": int(five.sum()), "only_fewer_variables": int((small & ~five).sum())},
                 "numbers_sha256": {"simulation": digest(m.astype("<i8")), "background": digest(n.astype("<i8"))}}


# ------------------------------------------------------------------------------------------------------------------ the replaced functions

class Run:
    """The replacements for one item, and what they saw. ``real``: the functions as they are in their modules."""

    def __init__(self, own, the_map, detector, compare=False):
        self.compare = compare
        self.own, self.map, self.detector = own, the_map, detector          # detector: {(universe, "wt" or "wr"): (path, sha256)}, or empty: the five-variable test's files
        self.role, self.seen, self.said, self.truth = None, [], {}, None
        self.composed = (None, 0)                                          # an experiment's weights, as nature_inputs gave them, and of how many variations they are the sum
        self.real = {k: getattr(m, k) for m, k in PLACES}

    def verified_weights(self, world, a, tag):
        """ll5d.verified_weights, then the missed events' own weights or, for a detector variation if they were asked for, version 2's files."""
        keep, zero = self.real["verified_weights"](world, a, tag)
        x = self.own["universes"][tag]
        name = str(mc.universe_dir(tag, a.bank, a.detector_dir) / f"{tag}_wt.npy")
        need(world["pins"]["files"][name]["sha256"] == x["wt_sha256"], f"{tag}: the list of the missed events' weights was made for another weight file")
        new = {}
        if x["kind"] != "detector":
            new["wt"] = own139.corrected(keep["wt"], keep["tdw"], self.map)
            need(own139.npy_sha256(new["wt"].astype(own139.dtype_of(Path(name)))) == x["own_wt_sha256"], f"{tag}: the missed events' own weights aren't those of the earlier runs")
        elif self.detector:
            need(self.role == "block", f"{tag}: version 2's detector weights are only for a variation")
            for k in ("wt", "wr"):
                path, want = self.detector[tag, k]
                new[k] = ll5d.read_pinned_npy(Path(path), want)
                need(new[k].shape == keep[k].shape, f"{tag}: the 2D runs' {k} has another number of events")
        for k, v in new.items():
            keep[k], zero[k] = v, np.nan_to_num(v.copy(), nan=0.0, posinf=0.0, neginf=0.0)
        self.seen.append(tag)
        return keep, zero

    def nature_inputs(self, world, load, tags, r):
        """ll5d_b.nature_inputs unchanged; kept beside its result: the number of variations in this one sum, for the check of the truth denominator."""
        before = len(self.seen)
        out = self.real["nature_inputs"](world, load, tags, r)
        need(len(tags) > 0 and self.seen[before:] == list(tags), f"the experiment was to be made of {len(tags)} variations, and {len(self.seen) - before} were loaded, or others")
        self.composed = (out[0], len(tags))
        return out

    def same_draws(self, name, args, rep, observed, template):
        """The third control: the coverage test's own function, five variables, same seeds; then the comparison."""
        if not self.compare:
            return
        with put_back(self):
            five = getattr(mc, name)(*args)
        five = five[0] if name == "toy_experiment" else five
        (o5, o2), (t5, t2) = observed, template
        at, tm = o5[o2], t5[t2]                                  # of the rows that this unfolding uses: those of the five-variable test
        same = {"observed_coordinates": np.array_equal(five["obs"][:, :2], rep["obs"][at]), "observed_counts": np.array_equal(five["obs_counts"], rep["obs_counts"][at]),
                "simulated_truth_weights": np.array_equal(five["w_truth"], rep["w_truth"]), "simulated_reconstructed_weights": np.array_equal(five["w_reco"], rep["w_reco"]),
                "simulated_coordinates": np.array_equal(five["MCreco"][:, :2], rep["MCreco"]), "background_template": np.array_equal(five["tmpl_w"], rep["tmpl_w"][tm])}
        need(all(same.values()), f"{name}: not the five-variable test's numbers: {[k for k, ok in same.items() if not ok]}")
        self.said["compared_with_five_variables"] = {"same": sorted(same), "observed_rows": int(at.sum()), "background_rows": int(tm.sum()), "simulated_events": int(rep["w_truth"].size)}

    def build_full(self, inputs, bkg, r, fs, fb, seed, expectation):
        """toys.build_full, which gets the chosen variables; its truth is kept for the side grid."""
        need(not is_five(inputs), "the simulated data were to be drawn before the choice of the variables")
        exp, x_true, info = self.real["build_full"](inputs, bkg, r, fs, fb, seed, expectation)
        self.truth = (inputs, r, np.asarray(x_true, float))
        return exp, x_true, info

    def mean_experiment(self, inputs, bkg, r):
        return self.real["mean_experiment"](*chosen(inputs, bkg), r)

    def clipmean_experiment(self, inputs, bkg, r, cp, reading):
        return self.real["clipmean_experiment"](*chosen(inputs, bkg), r, cp, reading)

    def with_mc(self, exp, ui, ub):
        return self.real["with_mc"](exp, *chosen(ui, ub))

    def toy_experiment(self, inputs, bkg, ui, ub, r, seed):
        """mc.toy_experiment, with the background template's numbers paired."""
        template = inside(bkg["bkg_reco"], inputs["edges"])
        made, n = self.composed
        need(made is ui, "the experiment's weights aren't the ones whose variations were counted")
        with check_of_a_sum(n, np.asarray(inputs["denom_nd"], float)):
            su, sb = chosen(ui, ub)
        exp, x_true, info = toys.build_full(su, sb, r, np.ones(ui["w_reco"].shape[0]), np.ones(ub["bkg_w"].shape[0]), seed, expectation=False)
        rows, counts = observed_rows(ui, ub, r, seed)
        five, small = inside(rows, inputs["edges"])
        need(np.array_equal(exp["obs"], rows[small][:, :2]) and np.array_equal(exp["obs_counts"], counts[small]), "the observed events aren't those of the draw")
        rep, self.said = simulation_and_template(self.with_mc(exp, inputs, bkg), seed, template, np.random.default_rng(seed + OTHERS))
        rep["obs_counts"] = exp["obs_counts"]                   # the simulated data are already the data's Poisson draw
        self.said |= {"observed_rows": {"five_variables": int(five.sum()), "only_fewer_variables": int((small & ~five).sum())},
                      "observed_five_sha256": digest(rep["obs_counts"][five[small]].astype("<f8"))}
        self.same_draws("toy_experiment", (inputs, bkg, ui, ub, r, seed), rep, (five, small), template)
        return rep, x_true

    def stat_experiment(self, inputs, bkg, r, seed, b):
        """mc.stat_experiment, with the resampled data and the template's numbers paired. The others' stream gives the data first, then the background."""
        need(seed is not None, "a replica of the real data isn't made here: one_program/paired_replica.py is for that")
        ji, jb = num.jittered(inputs, bkg, mc.JITTER_OFFSET + b)
        template = inside(jb["bkg_reco"], ji["edges"])
        exp, _, _ = toys.build_full(*chosen(ji, jb), r, np.ones(ji["w_reco"].shape[0]), np.ones(jb["bkg_w"].shape[0]), seed, expectation=False)
        rows, counts = observed_rows(ji, jb, r, seed)
        five, small = inside(rows, ji["edges"])
        need(np.array_equal(exp["obs"], rows[small][:, :2]) and np.array_equal(exp["obs_counts"], counts[small]), "the observed events aren't those of the draw")
        others = np.random.default_rng(b + OTHERS)
        n = paired(np.random.default_rng(b), others, five, small, counts)
        rep, self.said = simulation_and_template(exp, b, template, others)
        rep["obs_counts"] = n[small].astype(float)
        self.said["seeds"]["data"] = b
        self.said["numbers_sha256"]["data"] = digest(n.astype("<i8"))
        self.said |= {"observed_rows": {"five_variables": int(five.sum()), "only_fewer_variables": int((small & ~five).sum())},
                      "observed_five_sha256": digest(n[five].astype("<f8"))}
        self.same_draws("stat_experiment", (inputs, bkg, r, seed, b), rep, (five, small), template)
        self.truth = None                                       # a replica's product has no truth
        return rep


PLACES = ((ll5d, "verified_weights"), (toys, "build_full"), (mc, "mean_experiment"), (mc, "with_mc"), (mc, "toy_experiment"), (mc, "stat_experiment"), (lb, "clipmean_experiment"),
          (lb, "nature_inputs"))


@contextlib.contextmanager
def replaced(run):
    try:
        for m, k in PLACES:
            setattr(m, k, getattr(run, k))
        yield
    finally:
        for m, k in PLACES:
            setattr(m, k, run.real[k])


@contextlib.contextmanager
def put_back(run):
    """The functions as they are in their modules, for as long as this is open."""
    try:
        for m, k in PLACES:
            setattr(m, k, run.real[k])
        yield
    finally:
        for m, k in PLACES:
            setattr(m, k, getattr(run, k))


@contextlib.contextmanager
def kept():
    """What the one unfolding received and gave: (its inputs, its cross section, the push weights)."""
    loop, unfold, got = onc.omnifold_loop, driver.unfold, {"push": [], "unfold": []}

    def keep_loop(*a, **k):
        value = loop(*a, **k)
        got["push"].append(np.asarray(value[1]))
        return value

    def keep_unfold(*a, **k):
        value = unfold(*a, **k)
        got["unfold"].append((a[0] if a else k["inputs"], np.asarray(value[0])))
        return value
    onc.omnifold_loop, driver.unfold = keep_loop, keep_unfold
    try:
        yield got
    finally:
        onc.omnifold_loop, driver.unfold = loop, unfold


def on_side_grid(gen, weights, xsec, edges, what):
    """The muon cross section with our pT edges and MINERvA's, from the weight of each true event (fv_member.py's, and its check that our bins come out again)."""
    e = [np.asarray(x, float) for x in edges]
    side, _, ok = fm.side_grid(gen, weights, fm.fine_index(gen, e), np.ravel(xsec), e)
    need(ok["pass"], f"the {what} on the side grid doesn't sum to our bins: {ok}")
    return side


def finish(run, got, arrays, meta):
    """The side grid's arrays and the header's lines for one product."""
    need((len(got["push"]), len(got["unfold"])) == (1, 1), "not exactly one unfolding")
    (d, xs), push = got["unfold"][0], got["push"][0]
    need(len(d["edges"]) == 2 and d["MCgen"].shape[1] == 2 and d["measured"].shape[1] == 2, "the unfolding didn't get two variables")
    need(np.array_equal(np.ravel(np.asarray(xs, float)), arrays["xsec_flat"]), "the product isn't the unfolding's cross section")
    m = np.asarray(d["pass_truth"], bool)
    w = (push * d["w_truth"][m]).astype(np.float32)
    arrays = dict(arrays, side_xsec=on_side_grid(d["MCgen"][m], w, xs, d["edges"], "result"))
    if "xtrue_flat" in arrays:
        need(run.truth is not None and np.array_equal(run.truth[2].ravel(), arrays["xtrue_flat"]), "the truth isn't the one that was drawn from")
        t, r, x = run.truth
        k = np.asarray(t["pass_truth"], bool)
        arrays["side_xtrue"] = on_side_grid(t["MCgen"][k], np.asarray(t["w_truth"], float)[k] * r[k], x, t["edges"], "truth")
    return arrays, dict(meta, two_variables={"variables": list(cv.MUON), "w_sha256": digest(w), "universes_loaded": run.seen, "drawn": run.said or None,
                                             "detector_weights": "version 2" if run.detector else "five-variable test",
                                             "pseudo_2d_sha256": common.sha256_file(Path(__file__).resolve())})


def two_variables(own, the_map, detector, compare=False):
    """ll5d_b.run_item in pT and p-parallel."""
    real = lb.run_item

    def run_item(a, world, role, item, unfold_fn=None):
        need(unfold_fn is None, "an unfolding of its own isn't meant here")
        need(not compare or role in ("toy", "stat"), "only a simulated experiment or a replica has draws to compare")
        need(not detector or (role == "block" and item in DETECTOR), "version 2's detector weights are only for a detector variation")
        run = Run(own, the_map, detector, compare)
        run.role = role
        with replaced(run), kept() as got, driver.completeness_forwarding():      # a replica's efficiency: from the weights before the draw
            if role == "control":
                need(item == CENTRAL, f"the only control in two variables is {CENTRAL}")
                xs, meta = mc._unfold_one32(sp.build_data(*chosen(world["inputs"], world["bkg"])), a.threads)
                arrays = {"xsec_flat": np.asarray(xs, float).ravel(order="C")}
            else:
                arrays, meta = real(a, world, role, item)
        arrays, meta = finish(run, got, arrays, meta)
        return lb.check_finite(arrays), meta
    return run_item


def detector_list(raw: bytes, want: str, folder: Path) -> dict:
    """The 2D runs' 16 detector weight files, from inputs2d-20261226/products.tsv."""
    need(hashlib.sha256(raw).hexdigest() == want, "the list of the 2D runs' detector weights isn't at its sha256")
    out = {}
    for line in raw.decode().splitlines()[1:]:
        path, _, digest_ = line.split("\t")[:3]
        name = Path(path).name
        if Path(path).parent.name == "detector" and name.endswith((".npy",)):
            out[name[:-7], name[-6:-4]] = (folder / name, digest_)
    need(set(out) == {(u, k) for u in DETECTOR for k in ("wt", "wr")}, f"the list names {len(out)} detector weight files, not the 16")
    return out


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--" not in argv or argv[argv.index("--") + 1:][:1] != ["unfold"]:
        print("usage: see the first lines of pseudo_2d.py", file=sys.stderr)
        return 2
    k = argv.index("--")
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--variables", choices=(",".join(cv.MUON), ",".join(cv.VARIABLES)), required=True)
    for x in ("own", "map", "detector-2d", "detector-2d-list"):
        ap.add_argument(f"--{x}", type=Path)
    for x in ("own", "detector-2d-list"):
        ap.add_argument(f"--expect-{x}-sha256")
    ap.add_argument("--compare-draws", action="store_true")
    a, rest = ap.parse_args(argv[:k]), argv[k + 1:]
    two, new = [a.own, a.map, a.expect_own_sha256], [a.detector_2d, a.detector_2d_list, a.expect_detector_2d_list_sha256]
    real, tag, schema = lb.run_item, lb.TAG, lb.SCHEMA
    try:
        out = Path(fm.one_option(rest, "--out"))
        need(not out.exists(), f"{out} exists: ll5d_b.py would skip its products silently")
        small = a.variables == ",".join(cv.MUON)
        need(all(x is not None for x in two) if small else all(x is None for x in two), "the list and the map belong to two variables, both of them, and to nothing else")
        need(all(x is None for x in new) or small and all(x is not None for x in new), "version 2's detector weights: all three options, with two variables, or none")
        need(small or not a.compare_draws, "the comparison of the draws is made by the run in two variables")
        if small:
            own = own139.read_list(own139.bytes_of(a.own), a.expect_own_sha256)
            made = detector_list(own139.bytes_of(a.detector_2d_list), a.expect_detector_2d_list_sha256, a.detector_2d) if a.detector_2d else {}
            lb.TAG, lb.SCHEMA = TAG_2 if made else TAG, SCHEMA
            lb.run_item = two_variables(own, own139.read_map(a.map, own["map"]["sha256"]), made, a.compare_draws)
        step = "unfold-control" if fm.one_option(rest, "--role") == "control" else "unfold"
        # with five variables, the coverage test's own route: its pseudo-experiments and replicas ran inside the completeness fix, the others plain
        fix = not small and fm.one_option(rest, "--role") in ("toy", "stat")
        with bind139.bound(step), driver.completeness_forwarding() if fix else contextlib.nullcontext():
            return lb.main(rest)
    except (Stop, fm.Stop, RuntimeError, ValueError, OSError, KeyError) as exc:
        print(json.dumps({"pseudo_2d": "STOP", "why": f"{type(exc).__name__}: {exc}"[:1500]}), flush=True)
        return 1
    finally:
        lb.run_item, lb.TAG, lb.SCHEMA = real, tag, schema


if __name__ == "__main__":
    sys.exit(main())
