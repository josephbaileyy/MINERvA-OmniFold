#!/usr/bin/env python3
"""Binned IBU in OmniFold's place in the coverage test at 139.57 MeV (S296): the unfoldings, and the comparisons that decide whether they may be read.

    ibu_cover139.py unfold  --pins F --expect-pins-sha256 H [--own F --expect-own-sha256 H --map F] -- unfold <ll5d_b.py's arguments>
    ibu_cover139.py shifted --npz F:SHA --bkg F:SHA --name BAND_INDEX --out FOLDER
    ibu_cover139.py compare pseudo|units|detector|again --ours FOLDER --theirs FOLDER --out NEW.json

unfold    ``ll5d_b.py``, the writer of OmniFold's test, builds every experiment: the noise-free one, the 175 variations, the statistical replicas, the pseudo-experiments,
          the clipping one and the procedure controls, with the 139.57 MeV constants of ``ll5d139/bind139.py``. Only its call of the unfolding goes to REF-G1-139's binned IBU
          (``ref_g1_139.unfold_experiment``): five iterations, that test's truth grid, the background folded in. ``--own``: the missed events carry the variation's own weight
          (``ll5d139/own139.py``'s step and list). More than OmniFold's writer: the control ``central`` (the data), and in each tune's central run the check that a
          pseudo-experiment without any draw has the noise-free inputs bit for bit.
shifted   the data unfolded with one of version 2's ten shifted-muon files. The file also holds the flux: version 2's factor for the two MINOS ones comes at the reading.
compare   pseudo: truth, drawn variations, the three sets of clipped weights and the numbers of rows of every pseudo-experiment, against OmniFold's files. It reads these by name
          and no other. units: the five controls on data against REF-G1-139's units. detector: the 16 detector
          variations of the own-weights road (theirs) against the stand-in ones. again: repeats (theirs) against their first runs. Equal means bit for bit.

Every file holds ``xsec_flat`` (five iterations, fine bins; the graded one), and ``F_fold``, ``F_sub`` and ``ks``: the sixteen cells at the other iterations and with the background
subtracted, which nobody grades. It prints names, times and equal or not equal, never a value. CANNOT AUTHORIZE: a run, a grade, a coverage statement."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import resource
import sys
import time
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
ND, REPO = HERE.parent, HERE.parents[1]
for _p in (ND / "ensemble/ll5d139", ND / "ensemble/fixval", ND / "ensemble", ND / "ref_g1_139", ND / "joint139", ND):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import bind139  # noqa: E402
import noatime139  # noqa: E402
import own139  # noqa: E402
import ref_g1_139 as R  # noqa: E402

DECLARATION = "d16d7c88460f1becbd7333ad66af28ad6e5fb5b24d410d5c86c20d13f451666a"
CONFIG = ND / "ref_g1_139/config.json"
SCHEMA, K, RC_STOP = "ibu-cover139/1", 5, 6
CONTROLS = {"central": "central", "setA_b1": "replica_b1", "MaRES_0": "universe_MaRES_0", "Flux_0": "universe_Flux_0", "GEANT_Pion_0": "universe_GEANT_Pion_0"}
CLIPPED = ("clip_reco_fine", "clip_truth_wt_fine", "clip_tdw_fine")
SHIFTED = tuple(f"{b}_{i}" for b in ("BeamAngleX", "BeamAngleY", "MuonResolution", "Muon_Energy_MINERvA", "Muon_Energy_MINOS") for i in (0, 1))
OWN_CODE = ("ibu_cover139/ibu_cover139.py", "ref_g1_139/ref_g1_139.py", "ref_g1_139/config.json", "ibu1/ibu1.py", "ensemble/ll5d139/own139.py", "ensemble/ll5d139/bind139.py")


class Stop(RuntimeError):
    """An input or a control isn't what the declaration fixes: nothing is written."""


def need(ok, why: str) -> None:
    if not ok:
        raise Stop(why)


def file_sha(path: Path) -> str:
    h = hashlib.sha256()
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOATIME), "rb") as fh:
        while block := fh.read(1 << 24):
            h.update(block)
    return h.hexdigest()


def code() -> dict:
    return {rel: hashlib.sha256((ND / rel).read_bytes()).hexdigest() for rel in OWN_CODE}


def same(x, y) -> bool:
    x, y = np.asarray(x), np.asarray(y)
    return x.dtype == y.dtype and x.shape == y.shape and x.tobytes() == y.tobytes()


# ------------------------------------------------------------------------------------------------- binned IBU

class Ibu:
    """REF-G1-139's binned IBU for experiments that share the rows of ``inputs``."""

    def __init__(self, inputs: dict, cfg: dict | None = None):
        cfg = cfg or R.load_config(CONFIG)
        self.lib, self.inputs, self.arrays = R.Lib(cfg), inputs, None
        c = self.lib.ibu1_cfg["contract"]
        need(R.sha256(REPO / c["path"]) == c["expect_sha256"], "the contract isn't the one of REF-G1-139")
        self.contract = json.loads((REPO / c["path"]).read_text())
        self.world = R.worlds(self.lib, cfg, inputs, self.contract)[1]
        self.ks = list(cfg["iterations"]["reported"])
        need(K in self.ks, "five iterations aren't among the reported ones")

    def in_place(self, exp: dict) -> None:
        """A replica's coordinates are shifted by a rounding step. No event may change its bin by it."""
        if exp["MCgen"] is self.inputs["MCgen"] and exp["MCreco"] is self.inputs["MCreco"]:
            return
        w = R.ibu1.World(self.lib.prod, exp, self.contract)
        need(np.array_equal(w.tflat, self.world.tflat) and np.array_equal(w.rflat, self.world.rflat), "a simulated event has another bin than in the event file")

    def __call__(self, exp: dict, threads: int = 1, *_seed) -> tuple[np.ndarray, dict]:
        """In the place of fd_1b_mc's _unfold functions: (the cross section in the fine bins at five iterations, what the file's header says)."""
        self.in_place(exp)
        w, fine, at = R.with_inputs(self.world, exp), [], self.ks.index(K)
        w.functionals = lambda xs: fine.append(np.array(xs) if len(fine) == at else None) or self.world.functionals(xs)
        half = R.full_half(len(exp["w_truth"]), exp["w_truth"], exp["w_reco"])
        self.arrays, diag = R.unfold_experiment(w, half, exp, self.ks)
        need(len(fine) == 2 * len(self.ks) and list(diag) == ["fold", "sub"] and np.array_equal(self.world.functionals(fine[at]), self.arrays["F_fold"][at]),
             "the cross section in the fine bins isn't the one of five iterations with the background folded in")
        _, _, n_obs, n_tmpl = self.lib.s5n.signed_sample(exp)
        return fine[at], {"estimator": "binned IBU", "iterations_graded": K, "background": "folded in", "variants": diag, "n_observed_rows": n_obs, "n_template_rows": n_tmpl,
                          "declaration_sha256": DECLARATION, "ibu_code_sha256": code()}


# ------------------------------------------------------------------------------------------------- OmniFold's writer around it

def no_draws(m: dict, world: dict, r: np.ndarray) -> dict:
    """Control 4: a pseudo-experiment's own steps with the central weights as its only variation and every Poisson number at its mean."""
    b, mc, toys, inputs, bkg = m["ll5d_b"], m["mc"], m["toys"], world["inputs"], world["bkg"]
    centre = {"wt": inputs["w_truth"], "wr": inputs["w_reco"], "bkgw": bkg["bkg_w"], "tdw": world["tdw_ref"]}
    ui, ub, _, _ = b.nature_inputs(world, lambda tag: (centre, centre), ["none_0"], r)
    exp, x_true, _ = toys.build_full(ui, ub, r, np.ones(len(ui["w_reco"])), np.ones(len(ub["bkg_w"])), None, expectation=True)
    exp, (want, x_want) = mc.with_mc(exp, inputs, bkg), mc.mean_experiment(inputs, bkg, r)
    arrays = [k for k, v in want.items() if isinstance(v, np.ndarray)]
    differ = sorted(set(want) ^ set(exp)) + [k for k in arrays if not same(want[k], exp[k])]
    differ += [f"the draw's {k}" for u, centre_of, keys in ((ui, inputs, ("w_truth", "w_reco", "flux")), (ub, bkg, ("bkg_w",))) for k in keys
               if not same(np.asarray(u[k], float), np.asarray(centre_of[k], float))]            # a truth weight falls out of the truth where the tune's ratio is one number per bin
    need(not differ and {"obs", "obs_counts", "tmpl", "tmpl_w", "w_truth", "w_reco"} <= set(arrays), f"control 4: without any draw these inputs differ from the noise-free ones: {differ}")
    off = float(np.max(np.abs(np.asarray(x_true) - x_want)) / np.max(np.abs(x_want)))
    need(off <= 1e-12, "control 4: the truth without any draw isn't the noise-free one")
    return {"inputs": "equal bit by bit", "arrays": sorted(arrays), "truth_max_abs_over_max": off}


def around(m: dict, own: dict | None):
    """ll5d_b.run_item with binned IBU, the own weights, control 4 and the extra control."""
    b, ll5d, real, ibu = m["ll5d_b"], m["ll5d"], m["ll5d_b"].run_item, []

    def run_item(a, world, role, item, _unfold_fn=None):
        if not ibu:
            ibu.append(Ibu(world["inputs"]))
        extra, seen = {"missed_events": "central weights"}, []
        with mock.patch.object(ll5d, "verified_weights", ll5d.verified_weights) as _:
            if own is not None:
                need(role in ("block", "control") and item in own["list"]["universes"], f"{role} {item} has no variation whose weights could be put in")
                ll5d.verified_weights = own139.swapped_loader(ll5d.verified_weights, own["list"]["universes"], own["map"], item, seen, lambda a, tag: m["mc"].universe_dir(tag, a.bank, a.detector_dir))
            if (role, item) == ("control", "central"):
                xs, ev = ibu[0](b.s5n_pseudo.build_data(world["inputs"], world["bkg"]))
                arrays, meta = b.check_finite({"xsec_flat": np.asarray(xs, float).ravel(order="C")}), ev
            else:
                arrays, meta = real(a, world, role, item, ibu[0])
        if own is not None:
            need(len(seen) == 1, f"the run loaded {len(seen)} variations' weights, not one")
            extra = {"missed_events": "own weights", "own_weights": {**seen[0], "list_sha256": own["sha256"], "map_sha256": own["list"]["map"]["sha256"]}}
        if role == "central":
            extra["no_draws"] = no_draws(m, world, ll5d.truths_r(world, a.prep, [a.truth])[0][a.truth])
        clash = set(arrays) & set(ibu[0].arrays)
        need(not clash and not set(extra) & set(meta), f"two things have one name: {sorted(clash)}")
        return {**arrays, **ibu[0].arrays}, {**meta, **extra}
    return run_item


def unfold(a, rest: list[str]) -> int:
    given = [x is not None for x in (a.own, a.expect_own_sha256, a.map)]
    need(all(given) or not any(given), "--own, --expect-own-sha256 and --map go together")
    need(rest[:1] == ["unfold"], "after -- come ll5d_b.py's arguments, beginning with unfold")
    pins, m = bind139.read_pins(a.pins), bind139.modules()
    need(pins["sha256"] == a.expect_pins_sha256, "the pins file isn't the one given")
    own = None
    if a.own:
        listed = own139.read_list(own139.bytes_of(a.own), a.expect_own_sha256)
        own = {"list": listed, "sha256": a.expect_own_sha256, "map": own139.read_map(a.map, listed["map"]["sha256"])}
    role = rest[rest.index("--role") + 1] if "--role" in rest else None
    with bind139.bound("unfold-control" if role == "control" else "unfold", pins), mock.patch.object(m["ll5d_b"], "run_item", around(m, own)):
        return m["ll5d_b"].main(rest)


def shifted(a) -> int:
    """One shifted-muon file: the data with that file's simulation. ``ibu1.load_inputs`` checks that the background belongs to the events."""
    need(a.name in SHIFTED, f"{a.name} is none of the ten shifted versions")
    target = a.out / f"ibu_shifted_{a.name}.npz"
    need(not target.exists(), f"{target} exists")
    (npz, npz_sha), (bkg_path, bkg_sha) = a.npz, a.bkg
    t0, cfg = time.time(), R.load_config(CONFIG)
    for path, sha in (a.npz, a.bkg):
        need(file_sha(path) == sha, f"{path} isn't at its sha256")
    prod = R.ibu1.Producers(R.ibu1_config(cfg))
    inputs, bkg = R.ibu1.load_inputs(prod, {"inputs": {"of_inputs_5d_sha256": npz_sha, "bkg_dump_sha256": bkg_sha}}, npz, bkg_path)
    ibu = Ibu(inputs, cfg)
    xs, ev = ibu(ibu.lib.s5n.build_data(inputs, bkg))
    xs = np.asarray(xs, float).ravel(order="C")
    need(np.all(np.isfinite(xs)), "a value isn't finite")
    a.out.mkdir(parents=True, exist_ok=True)
    rc = ibu.lib.s5n.write_product(target, {"xsec_flat": xs, "flux": np.asarray(inputs["flux"], float), **ibu.arrays}, {"schema": SCHEMA, "truth": "data", "role": "shifted", "item": a.name, **ev, "input_npz_sha256": npz_sha,
                                   "bkg_dump_sha256": bkg_sha, "seconds_unfold": round(time.time() - t0, 3), "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})
    print(json.dumps({"out": target.name, "seconds_unfold": round(time.time() - t0, 1)}), flush=True)
    return rc


# ------------------------------------------------------------------------------------------------- the comparisons

def fields(path: Path, names) -> tuple[dict, dict]:
    """The named arrays of a file and its header; nothing else is read."""
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOATIME), "rb") as fh, np.load(fh, allow_pickle=False) as z:
        return {k: z[k] for k in names}, json.loads(str(z["meta"]))


def rows_of(meta: dict) -> tuple:
    r = meta if "n_observed_rows" in meta else meta["refinement"]
    return r["n_observed_rows"], r["n_template_rows"]


def pseudo(ours: Path, theirs: Path) -> dict:
    out = {}
    for t, seeds in bind139.TOY_SEEDS.items():
        for s in seeds:
            name = f"ll5d_{t}_toy_all_{s}.npz"
            if not (ours / name).exists():
                out[name] = ["missing"]
                continue
            (x, mx), (y, my) = fields(ours / name, ("xtrue_flat", *CLIPPED)), fields(theirs / name, ("xtrue_flat", *CLIPPED))
            bad = [k for k in x if not same(x[k], y[k])] + [k for k in ("truth", "role", "item", "reading", "draw", "universes") if mx[k] != my[k]]
            out[name] = bad + (["numbers of rows"] if rows_of(mx) != rows_of(my) else [])
            need(mx["estimator"] == "binned IBU" and "estimator" not in my, f"{name}: the two files aren't one of each method")
        name = f"ll5d_{t}_central_T.npz"                                                      # control 2: the tune itself
        (x, _), (y, _) = fields(ours / name, ("xtrue_flat",)), fields(theirs / name, ("xtrue_flat",))
        out[name] = [k for k in x if not same(x[k], y[k])]
    return out


def units(ours: Path, theirs: Path) -> dict:
    out = {}
    for item, unit in CONTROLS.items():
        (x, mx), (y, _) = fields(ours / f"ll5d_data_control_{item}.npz", ("ks", "F_fold", "F_sub")), fields(theirs / f"{unit}.npz", ("ks", "F_fold", "F_sub"))
        own = mx["missed_events"] == "own weights"
        out[item] = [k for k in x if not same(x[k], y[k])] + (["the missed events' weights"] if own != (item in ("MaRES_0", "Flux_0")) else [])
    return out


def whole(p: Path, q: Path, keys) -> list[str]:
    """Two of our own files: every array, and these entries of the headers."""
    names = []
    for f in (p, q):
        with os.fdopen(os.open(f, os.O_RDONLY | os.O_NOATIME), "rb") as fh, np.load(fh, allow_pickle=False) as z:
            names.append(sorted(set(z.files) - {"meta"}))
    if names[0] != names[1]:
        return ["other arrays"]
    (x, mx), (y, my) = fields(p, names[0]), fields(q, names[0])
    return [k for k in x if not same(x[k], y[k])] + [k for k in keys if mx[k] != my[k]]


def detector(ours: Path, theirs: Path) -> dict:
    """Control 5. ``theirs``: the files of the own-weights road."""
    out = {}
    for t in bind139.TOY_SEEDS:
        for u in (f"{b}_{i}" for b in bind139.modules()["sa"].DETECTOR_BANDS for i in (0, 1)):
            name = f"ll5d_{t}_block_{u}.npz"
            (_, mx), (_, my) = fields(ours / name, ()), fields(theirs / name, ())
            roads = (mx["missed_events"], my["missed_events"]) == ("central weights", "own weights")
            out[name] = whole(ours / name, theirs / name, ("truth", "role", "item", "ibu_code_sha256")) + ([] if roads else ["the missed events' weights"])
    return out


def again(ours: Path, theirs: Path) -> dict:
    """Control 6. ``theirs``: the repeats; each has its first run in ``ours``."""
    out = {p.name: whole(ours / p.name, p, ("truth", "role", "item", "missed_events", "ibu_code_sha256")) for p in sorted(theirs.glob("*.npz"))}
    need(out, f"{theirs} holds no repeat")
    return out


def compare(a) -> int:
    need(not a.out.exists(), f"{a.out} exists")
    got = {"pseudo": pseudo, "units": units, "detector": detector, "again": again}[a.what](a.ours, a.theirs)
    bad = {k: v for k, v in got.items() if v}
    pairs = {k: (f"ll5d_data_control_{k}.npz", f"{CONTROLS[k]}.npz") if a.what == "units" else (k, k) for k in got}
    sums = {w: {q[i]: file_sha(d / q[i]) for q in pairs.values() if (d / q[i]).exists()} for i, (w, d) in enumerate((("ours", a.ours), ("theirs", a.theirs)))}
    rec = {"schema": SCHEMA, "compare": a.what, "declaration_sha256": DECLARATION, "files": len(got), "not_equal": bad, "sha256": sums, "verdict": "FAIL" if bad else "PASS", "code_sha256": code()}
    with open(a.out, "x") as fh:
        fh.write(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    print(f"{a.what}: {rec['verdict']}, {len(got) - len(bad)} of {len(got)} equal")
    return RC_STOP if bad else 0


def named(spec: str) -> tuple[Path, str]:
    path, _, sha = spec.rpartition(":")
    return Path(path), sha


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    head, rest = (argv[:argv.index("--")], argv[argv.index("--") + 1:]) if "--" in argv else (argv, [])
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("unfold", allow_abbrev=False)
    p.add_argument("--pins", type=Path, required=True)
    p.add_argument("--expect-pins-sha256", required=True)
    p.add_argument("--own", type=Path)
    p.add_argument("--expect-own-sha256")
    p.add_argument("--map", type=Path)
    p = sub.add_parser("shifted", allow_abbrev=False)
    p.add_argument("--npz", type=named, required=True)
    p.add_argument("--bkg", type=named, required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("compare", allow_abbrev=False)
    p.add_argument("what", choices=("pseudo", "units", "detector", "again"))
    for k in ("ours", "theirs", "out"):
        p.add_argument(f"--{k}", type=Path, required=True)
    a = ap.parse_args(head)
    if rest and a.cmd != "unfold":
        ap.error("only unfold takes arguments after --")
    m = bind139.modules()
    try:
        return unfold(a, rest) if a.cmd == "unfold" else shifted(a) if a.cmd == "shifted" else compare(a)
    except (Stop, bind139.Refusal, R.GateFailure, m["ll5d_b"].Refusal, m["ll5d"].Refusal, m["mc"].Refusal, OSError, KeyError, ValueError) as e:
        print(f"STOP {type(e).__name__}: {e}"[:1500], flush=True)
        return RC_STOP


if __name__ == "__main__":
    if sys.argv[1:2] == ["shifted"]:
        noatime139.install()                                       # before any file is read; ll5d_b.py and compare read without access times by themselves
    sys.exit(main())
