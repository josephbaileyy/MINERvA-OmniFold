#!/usr/bin/env python3
"""Binned IBU on the simulated data of FEATURES-139-1224: added features and a changed p_T resolution at 139.57 MeV. Rules: docs/orchestration/state/ibu-features139-20261224/RULES.md

    python3 -B ibu_features139/ibu_features139.py run     --npz of_inputs_5d_v2.npz --out NEW_FILE.json
    python3 -B ibu_features139/ibu_features139.py compare --mine FILE.json --products DIR --out NEW_FILE.json

The factors, the simulated data, the true cross section and the measures are those of features139/features_139.py and pvl_lib.py, called and not copied. The IBU is the class
IBU of ibu_limits/ibu_limits.py. Two IBUs: IBU5 in the 65,856 bins of the five observables, IBU2 in the 14 x 16 muon bins.

SIMULATION ONLY. The event file also holds real data (``measured``, ``measured_weights``). Only the arrays in ``ARRAYS`` and the bin edges are read, each by its name.
``compare`` opens OmniFold's products, and of them only the true cross section.

MEASURES: a property of the method. CANNOT AUTHORIZE: a job, opening a file, or a sentence of the note.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND, REPO = HERE.parent, HERE.parents[1]
for _p in (ND / "features139", ND / "ibu_limits", ND / "joint139"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import noatime139  # noqa: E402
import features_139 as F  # noqa: E402
import ibu_limits as I  # noqa: E402

ARRAYS = ("MCgen", "MCreco", "pass_reco", "pass_truth", "w_truth", "w_reco", "denom_nd", "flux", "data_pot", "n_nucleons")
TESTS = (*F.FEATURES, *F.RESOLUTION)
MUON_TESTS = ("pT", "pparallel", *F.RESOLUTION)
OWN = {"pT": "pT", "pparallel": "pparallel", "Eavail": "eavail", "q3": "q3"}   # the four features that the note compares (IBU-WORDS.md), each with its own spectrum
COMPARED = {"IBU5": 5, "IBU2": 10}                                              # iterations beside OmniFold; the other number is recorded
SAME = 1e-9
Stop = I.Stop


def sample(npz: Path) -> dict:
    """The simulated events, the bin edges and the constants of the cross section. The real data stay closed."""
    if (got := F.winj.file_sha(npz)) != F.SHA["npz"]:
        raise Stop(f"{npz}: sha256 {got}, not {F.SHA['npz']}")
    with np.load(npz, allow_pickle=False) as z:
        d = {k: z[k] for k in ARRAYS}
        d["edges"] = [np.asarray(z[f"edges_{i}"], float) for i in range(int(z["nedges"]))]
    F.L.check_edges(F.AXES, d["edges"])
    return d


def seen(d: dict) -> np.ndarray:
    """The events of the simulated data: pvl_lib.closure_inputs' selection."""
    m = np.asarray(d["pass_reco"], bool) & np.asarray(d["pass_truth"], bool) & (np.asarray(d["w_reco"], float) > 0)
    for k, e in enumerate(d["edges"]):
        m &= (d["MCreco"][:, k] >= e[0]) & (d["MCreco"][:, k] < e[-1])
    return m


class Method:
    """One IBU: its bins, and unfolded over simulated events in each."""

    def __init__(self, d: dict, axes: int):
        self.edges = d["edges"][:axes]
        self.n = int(np.prod([len(e) - 1 for e in self.edges]))
        self.w_truth, self.w_reco = np.asarray(d["w_truth"], float), np.asarray(d["w_reco"], float)
        self.t = np.where(np.asarray(d["pass_truth"], bool), I.bins(np.asarray(d["MCgen"])[:, :axes], self.edges), -1)
        self.ibu = I.IBU(self.t, I.bins(np.asarray(d["MCreco"])[:, :axes], self.edges), seen(d), self.w_truth, self.w_reco, self.n)

    def over_prior(self, x) -> np.ndarray:
        return np.divide(x, self.ibu.prior, out=np.zeros(self.n), where=self.ibu.prior > 0)

    def truth(self, f) -> np.ndarray:
        ok = self.t >= 0
        return np.bincount(self.t[ok], weights=(self.w_truth * f)[ok], minlength=self.n)

    def data_apart(self, exp: dict, f) -> float:
        """The largest relative difference between closure_inputs' data in the reconstructed bins and the counts that this IBU unfolds."""
        theirs = np.bincount(I.bins(np.asarray(exp["obs"])[:, :len(self.edges)], self.edges), weights=exp["obs_counts"], minlength=self.n)
        mine = self.ibu.counts(self.w_reco * f)
        return float(np.max(np.abs(mine - theirs)) / np.max(theirs))

    def outside(self, f) -> dict:
        """The simulated data's events without a true bin. The IBU keeps their unchanged weight as a known term, although the factor changes them in the data."""
        m = self.ibu.ok & (self.t < 0)
        every, w = float(self.w_reco[self.ibu.ok].sum()), self.w_reco[m]
        change = float((w * np.abs(np.asarray(f)[m] - 1)).sum())
        return {"share_of_the_data": float(w.sum()) / every, "mean_change": change / float(w.sum()) if len(w) else 0.0, "product": change / every}

    def unfold(self, f) -> dict:
        return {k: self.over_prior(x) for k, x in self.ibu.unfold(self.ibu.counts(self.w_reco * f)).items()}


def muon_numbers(name: str, got, true, nominal) -> dict:
    """IBU2 has the 205 muon bins only: the measures of features_139 that can be formed there."""
    rest = F.off(got, true)
    out = {"median_absolute_residual": float(np.nanmedian(np.abs(rest))), "largest_residual": F.largest(rest)}
    if name in F.FEATURES:
        r = F.winj.score()(got, true, nominal, F.LIMIT)
        out |= {"ratio": r["ratio"], "residual_rms": r["residual"], "feature_rms": r["injected"], "unfolded_over_true": F.plain(rest + 1)}
    return out


def five_numbers(name: str, got: dict, true: dict, nominal: dict) -> dict:
    if name in F.RESOLUTION:
        return F.moved(got, true)
    return {k: v for k, v in F.feature_numbers(name, got, true, nominal).items() if k not in ("W_test_ratio", "ratio_minus_W_test")}   # those two compare OmniFold's own runs


def elsewhere(results: dict) -> dict:
    """One number per iteration count: the largest residual of IBU5 over the four features' tests, in the spectra other than the feature's own."""
    out = {}
    for k in map(str, I.KS):
        found = [{"test": name, "spectrum": s, **v} for name, own in OWN.items() for s, v in results[name]["IBU5"][k]["largest_residual"].items() if s != own]
        out[k] = max(found, key=lambda x: abs(x["value"]))
    return out


def relative(a, b) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    if np.any(a[b == 0] != 0):
        return float("inf")
    return float(np.max(np.abs(a[b != 0] / b[b != 0] - 1), initial=0.0))


def run(npz: Path) -> dict:
    d = sample(npz)
    five, two = Method(d, 5), Method(d, 2)
    out = {"IBU5": {"bins": five.n, "ibu": five.ibu.info, "identity": five.ibu.identity(five.w_reco)},
           "IBU2": {"bins": two.n, "ibu": two.ibu.info, "identity": two.ibu.identity(two.w_reco)}, "tests": {}, "results": {}}
    wrong = [f"{m}: unchanged data come back {out[m]['identity']:.2e} off" for m in ("IBU5", "IBU2") if not out[m]["identity"] <= I.IDENTITY]
    one = np.ones(len(five.t))
    nominal = F.simulated("control2", d, one)[1].ravel()
    base, muons = F.spectra(nominal), F.muon_bins()
    for name in TESTS:
        f, said = F.factor(name, d)
        exp, true = F.simulated(name, d, f)
        true, changed = true.ravel(), f if name in F.FEATURES else one           # a changed resolution leaves the truth as it is
        apart = {"IBU5_data": five.data_apart(exp, f), "true_cross_section": relative(true, nominal * five.over_prior(five.truth(changed)))}
        if name in MUON_TESTS:
            apart["IBU2_data"] = two.data_apart(exp, f)
        wrong += [f"{name}: {k} differ by {v:.2e}" for k, v in apart.items() if not v <= SAME]
        if name == "W":
            shape = [len(e) - 1 for e in five.edges]
            top, bottom = (five.truth(g).reshape(shape).sum((0, 1, 2, 3)) for g in (f, one))
            r = F.winj.score()(top, top, bottom, F.LIMIT)
            apart |= {"feature": r["injected"], "feature_bins": np.flatnonzero(r["feature_mask"]).tolist()}
            if (round(r["injected"], 6), apart["feature_bins"]) != (F.W_SIZE, F.W_BINS):
                wrong.append("the added W feature isn't that of the W test")
        s = F.spectra(true)
        out["tests"][name] = said | apart | {"IBU5_without_a_true_bin": five.outside(f), "data_events": len(exp["obs"]), "true_spectra": {k: np.asarray(v).ravel().tolist() for k, v in s.items()}}
        res = {"IBU5": {str(k): five_numbers(name, F.spectra(nominal * x), s, base) for k, x in five.unfold(f).items()}}
        if name in MUON_TESTS:
            m, truth = base["muon205"], two.over_prior(two.truth(changed))[muons]
            res["IBU2"] = {str(k): muon_numbers(name, m * x[muons], m * truth, m) for k, x in two.unfold(f).items()}
        out["results"][name] = res
    if wrong:
        del out["results"]                                                       # a failed control: no result is written
    else:
        out["IBU5_largest_elsewhere"] = elsewhere(out["results"])
    return out | {"wrong": wrong, "pass": not wrong}


def compare(mine: Path, products: Path) -> dict:
    """Control 6: both programs used the same truth. Only ``xtrue_flat`` of OmniFold's products is opened."""
    rec = json.loads(mine.read_text())
    if rec.get("what") != "run" or rec.get("pass") is not True or rec.get("code_sha256") != code():
        raise Stop(f"{mine} isn't a passed run of this program")
    apart = {}
    for name, t in rec["tests"].items():
        with np.load(products / f"{name}.npz", allow_pickle=False) as z:
            s = F.spectra(z["xtrue_flat"])
        apart[name] = max(relative(np.asarray(s[k]).ravel(), v) for k, v in t["true_spectra"].items())
    wrong = [f"{n}: the true cross sections differ by {v:.2e}" for n, v in apart.items() if not v <= SAME]
    return {"mine_sha256": F.winj.file_sha(mine), "apart": apart, "wrong": wrong, "pass": not wrong}


def code() -> dict:
    """The files that this result rests on. features_139's own list must be as that program declares it."""
    changed = [p for p, s in F.CODE.items() if F.winj.file_sha(REPO / p) != s]
    if changed:
        raise Stop(f"not the declared code: {', '.join(changed)}")
    return F.CODE | {str(p.relative_to(REPO)): F.winj.file_sha(p) for p in (Path(__file__).resolve(), Path(F.__file__).resolve(), Path(I.__file__).resolve())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("what", choices=("run", "compare"))
    ap.add_argument("--npz", type=Path)
    ap.add_argument("--mine", type=Path)
    ap.add_argument("--products", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        if a.out.exists():
            raise Stop(f"{a.out} exists; a run is never repeated over its own output")
        head = {"schema": "ibu-features-139/1", "what": a.what, "compared_iterations": COMPARED, "events_sha256": F.SHA["npz"], "code_sha256": code()}
        res = run(a.npz) if a.what == "run" else compare(a.mine, a.products)
        with open(a.out, "x") as f:
            f.write(json.dumps(head | res, indent=1, allow_nan=False) + "\n")
    except (Stop, F.Stop, F.winj.Stop, OSError, KeyError, ValueError, TypeError) as e:
        print(f"STOP {type(e).__name__}: {e}")
        return 3
    print(f"{a.what}: {'PASS' if res['pass'] else 'STOP ' + '; '.join(res['wrong'])}")   # no result on the screen
    return 0 if res["pass"] else 3


if __name__ == "__main__":
    noatime139.install()                                                         # before any file is read
    raise SystemExit(main())
