#!/usr/bin/env python3
"""The one reading of the coverage test in pT and p-parallel, from the files. The formulas are pseudo_read.py's.

    pseudo_readout.py limits --inputs INPUTS.json --expect-inputs-sha256 H --out NEW.json [--workers N]
    pseudo_readout.py read   --inputs INPUTS.json --expect-inputs-sha256 H --limits LIMITS.json --expect-limits-sha256 H --out NEW.json [--workers N]

INPUTS.json (``p2d-inputs/1``); a pin is {path, sha256}, paths from the file's own folder:
  status        "REAL" or "TRIAL". REAL needs the bound declaration (DECLARATION), 20,000 simulated sets and a check with the verdict PASS
  declaration   pin of the bound text, or null (TRIAL only)
  sets          number of simulated sets
  check         pin of pseudo_batch.py's check. Every product has to be the one named there
  parts         [{tsv, tar}, ...]: pins of the nodes' tables and archives
  covariance    pin of cov_2d.py's .npz: version 2's 2D result, for the muon shifts, the generators' shifts, the run periods' part and what the scale factors add, all relative
  flux_constraint   pin: version 2's own
  clipping      {g18, ar23}: pins of the clipping draws' results (``p2d-clip/1``): ratio, the variance with clipping over the one without, in the 235 bins; truth_shift, clipped minus unclipped,
                mean over the draws; mean_log_limit for the spectra and for the single bins; truth_clipped, the 300 truths, compared with the products' by ``read``

``limits`` makes the clipping check, before anything else, and then the limits from simulated sets. **It opens no simulated experiment.** Its output is committed before ``read`` runs.
``read`` opens the 600 experiments, once. It takes only the limits file that was made from the same inputs, and makes it again for a part of the sets as a control.
If a test finds too much scatter, it also derives k and checks each tune's k at the other tune.
C_e, the limits and the tests use the detector variations with the weights that the experiments were drawn with. ``read`` also gives, without a verdict, C_e's variance with version 2's detector
weights over that one, in the 235 bins, and names the bins where it differs by more than 5%, in either direction.

It prints names, checks and sha256, and no result. The output stays closed until the director opens it."""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
U2D = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/unfold2d-20261226/covariance"
sys.path[:0] = [str(HERE), str(HERE.parent), str(U2D)]
import cov_2d as c2  # noqa: E402
import pseudo_batch as pb  # noqa: E402
import pseudo_read as pr  # noqa: E402

KEYS = ("schema", "status", "declaration", "sets", "check", "parts", "covariance", "flux_constraint", "clipping")
TUNES = pb.TUNES
DECLARATION = "df0dfb9fbc5c9b89ce3c609f24bae25f6a6b1cb0c38d2fdc999aef0d85a65d5e"        # the bound text, draft 10
DIFFERS = 0.05                                                     # version 2's detector weights: the declaration names the bins where the variance differs by more than this
MADE_AGAIN = 200                                                   # sets of ``limits`` that ``read`` makes again as a control
Refused = pr.Refused
need = pr.need


def code() -> dict:
    return {f.name: c2.sha(f.read_bytes()) for f in (Path(__file__), HERE / "pseudo_read.py", HERE / "pseudo_batch.py", U2D / "cov_2d.py")}


def views() -> np.ndarray:
    v = c2.views()
    return np.vstack([v["P-pT"], v["P-pz"]])


class Files:
    """The checked inputs. ``opened``: every product whose arrays were read."""

    def __init__(self, path: Path, want: str):
        raw = path.read_bytes()
        need(c2.sha(raw) == want, "the inputs file isn't at its sha256")
        self.d, self.base, self.sha, self.opened = c2.strict_json(raw, "the inputs file"), path.parent, want, []
        self.truths = {}
        d = self.d
        c2.exact_keys(d, KEYS, "inputs")
        need(d["schema"] == "p2d-inputs/1" and d["status"] in ("REAL", "TRIAL") and type(d["sets"]) is int and d["sets"] >= 200, "the inputs file is not p2d-inputs/1, REAL or TRIAL, with a number of sets")
        need(d["status"] == "TRIAL" or (d["declaration"] and d["declaration"]["sha256"] == DECLARATION and d["sets"] == pr.SETS), "a REAL reading needs the bound declaration and 20,000 sets")
        if d["declaration"]:
            c2.pinned_bytes(d["declaration"], self.base, "the declaration")
        check = c2.strict_json(c2.pinned_bytes(d["check"], self.base, "the check of the products"), "the check of the products")
        need(check["schema"] == "p2d-check/1" and check["verdict"] == "PASS" and check["products"] == len(check["product_sha256"]) == 1206, "the products' check isn't a PASS of all 1,206")
        need(check["pseudo_2d_sha256"] == c2.sha((HERE / "pseudo_2d.py").read_bytes()), "the products were made by another program")
        self.where, more = {}, set(check["repeats_run_again"])      # these repeats are there more than once. The check compared every one and names the one that counts
        need(all(n.endswith(".again") for n in more), "a run that isn't a repeat was made again")
        for k, part in enumerate(d["parts"]):
            c2.exact_keys(part, ("tsv", "tar"), f"inputs: part {k}")
            lines = [x.split("\t") for x in c2.pinned_bytes(part["tsv"], self.base, f"table {k}").decode().splitlines()]
            need(lines[0] == pb.HEAD, f"table {k} has another form")
            tar = tarfile.open(fileobj=io.BytesIO(c2.pinned_bytes(part["tar"], self.base, f"archive {k}")))
            for row in (dict(zip(pb.HEAD, x)) for x in lines[1:]):
                if row["state"] == "PASS" and not (row["name"] in more and row["product_sha256"] != check["product_sha256"][row["name"]]):
                    need(row["name"] not in self.where or row["name"] in more, f"{row['name']} is there twice")
                    self.where[row["name"]] = tar
        need(set(self.where) == set(check["product_sha256"]), "the archives don't hold exactly the checked products")
        self.product_sha = check["product_sha256"]
        self.weights = c2.va.flux_weights(c2.pinned_bytes(d["flux_constraint"], self.base, "the flux constraint file"))

    def product(self, name: str) -> tuple[dict, dict]:
        raw = self.where[name].extractfile(f"{name}/out/{name}.npz").read()
        need(c2.sha(raw) == self.product_sha[name], f"{name} isn't the checked product")
        a = c2.arrays(raw)
        self.opened.append(name)
        return a, json.loads(str(a["meta"]))

    def bins(self, tune, role, item, tag=pb.p2d.TAG) -> np.ndarray:
        return c2.bins(self.product(f"{tag}_{tune}_{role}_{item}")[0]["side_xsec"])

    def version2_detector(self, t: str, x: pr.Tune) -> np.ndarray:
        """C_e's variance with version 2's detector weights over the one that the tests use."""
        new = {}
        for u in pb.p2d.DETECTOR:
            new.setdefault(u.rpartition("_")[0], []).append(self.bins(t, "block", u, pb.p2d.TAG_2))
        y = dataclasses.replace(x, bands=x.bands | {b: np.array(v) for b, v in new.items()})
        return y.variances(y.stat)[2] / x.variances(x.stat)[2]

    def shifts(self) -> tuple[np.ndarray, np.ndarray]:
        """From version 2's 2D result, relative: half the difference of each muon shift's two ends, and each generator's shift. The covariance doesn't say which end is up. The experiments
        draw each shift's sign by themselves, so either choice is right; the choice here is positive in the bin with the largest shift."""
        z = c2.arrays(c2.pinned_bytes(self.d["covariance"], self.base, "version 2's covariance"))
        f, lateral = z["f"], []
        need(np.array_equal(z["bins"], c2.KEEP) and np.all(f > 0), "version 2's covariance has other bins")
        for b in pb.lb.sa.LATERAL_BANDS:                           # C = v v^T for two ends
            C = z[f"block/C_lat_{b}"]
            k = int(np.argmax(np.diag(C)))
            v = C[:, k] / np.sqrt(C[k, k]) if C[k, k] > 0 else np.zeros_like(f)
            need(np.allclose(np.outer(v, v), C, rtol=0, atol=1e-9 * max(C[k, k], 1e-300)), f"the shift {b} isn't one pair of ends")
            lateral.append(v / f)
        self.beside = {n: z[f"part/{n}"] / np.outer(f, f) for n in ("run periods", "scale factors")}
        need(self.d["status"] == "TRIAL" or all(C.any() for C in self.beside.values()), "a REAL reading needs a covariance with the run periods and the carried-over scale factors")
        return np.array(lateral), z["S_generators"]

    def beside_counts(self, x: pr.Tune, data) -> dict:
        """Only printed, without a verdict: the counts with all of C_A, and with what C_B adds to it."""
        v = {n: np.diag(x.M @ (C * np.outer(x.centre, x.centre)) @ x.M.T) for n, C in self.beside.items()}
        more = {"with C_A": v["run periods"], "with C_B": v["run periods"] + v["scale factors"]}
        return {n: pr.summary(x, *data, x.stat, more=m)[1] for n, m in more.items()}

    def tune(self, t: str) -> pr.Tune:
        centre = self.bins(t, "central", "T")
        expect = pb.lb.sa.EXPECT
        bands = {b: np.array([self.bins(t, "block", f"{b}_{i}") for i in range(n)]) for b, n in expect.items()}
        stat = np.array([self.bins(t, "stat", str(b)) for b in range(1, pr.N_STAT + 1)])
        need(len(np.unique(stat, axis=0)) == pr.N_STAT, f"{t}: two replicas are equal")
        lateral, models = self.shifts()
        need(np.array_equal(centre, self.bins(t, "seed", "T")), f"{t}: the seed check failed: another seed of the unfolding's trees gives another central value")      # the five-observable test's rule
        return pr.Tune(centre, bands, self.weights / self.weights.sum(), stat, lateral, models, views(), pb.lb.sa.FLUX)

    def clipping(self, t: str, x: pr.Tune) -> dict:
        z = c2.arrays(c2.pinned_bytes(self.d["clipping"][t], self.base, f"{t}: the clipping draws"))
        m = json.loads(str(z["meta"]))
        need(m["schema"] == "p2d-clip/1" and m["truth"] == t and m["first_seed"] == pb.TOYS[t] and z["truth_clipped"].shape == (pr.N_TOY, pr.N_BIN) and z["ratio"].shape == z["truth_shift"].shape == (pr.ALL,) and np.all(z["ratio"] > 0), f"{t}: the clipping draws have another form")
        self.truths[t] = z["truth_clipped"]
        _, _, ce, _ = x.variances(x.stat)
        moved = x.M @ (self.bins(t, "clipmean", "all") - x.centre) - z["truth_shift"]
        return pr.clipping(z["ratio"], m["mean_log_limit"], moved, np.sqrt(ce), np.sqrt(ce + x.v_mod))

    def experiments(self, t: str) -> tuple:
        got, true, signs, z = [], [], [], []
        for s in range(pb.TOYS[t], pb.TOYS[t] + pr.N_TOY):
            a, m = self.product(f"p2d_{t}_toy_all_{s}")
            got.append(c2.bins(a["side_xsec"]))
            true.append(c2.bins(a["side_xtrue"]))
            signs.append([m["draw"]["lateral_s"][b] for b in pb.lb.sa.LATERAL_BANDS])
            z.append(m["draw"]["normalization_z"])
        signs, z = np.array(signs, float), np.array(z, float)
        need(np.allclose(true, self.truths[t], rtol=1e-6, atol=0), f"{t}: the experiments' truths aren't the ones of the clipping draws")
        need(np.isin(signs, (-1, 1)).all() and np.isfinite(z).all() and len(np.unique(z)) == pr.N_TOY, f"{t}: the experiments' drawn steps")
        return np.array(got), np.array(true), signs, z


def make_limits(files: Files, workers: int) -> dict:
    out = {"schema": "p2d-limits/1", "status": files.d["status"], "inputs_sha256": files.sha, "code_sha256": code(), "sets": files.d["sets"], "seeds": {t: pr.SEEDS[t] for t in TUNES}, "tunes": {}}
    tunes = {t: files.tune(t) for t in TUNES}
    clip = {t: files.clipping(t, x) for t, x in tunes.items()}
    stop = [f"{t}: {w}" for t, c in clip.items() for w in c["stop"]]
    out |= {"clipping": clip, "verdict": "NOT EVALUATED: clipping" if stop else "LIMITS", "why": stop}
    if not stop:
        chance = pr.ChanceOfCount()
        for t, x in tunes.items():
            sim = pr.simulate(x, pr.SEEDS[t], files.d["sets"], workers=workers)
            out["tunes"][t] = pr.limits(sim, chance, clip[t]["used"]) | {"first_sets_sha256": first_sets(sim)}
    need(not any("_toy_" in n for n in files.opened), "a simulated experiment was opened before the limits exist")
    return out


def first_sets(sim) -> str:
    return hashlib.sha256(b"".join(np.ascontiguousarray(np.round(x[:MADE_AGAIN], 9)).tobytes() for x in sim)).hexdigest()


def reading(files: Files, lim: dict, workers: int) -> dict:
    need(lim["schema"] == "p2d-limits/1" and (lim["inputs_sha256"], lim["code_sha256"], lim["sets"]) == (files.sha, code(), files.d["sets"]), "the limits were made from other inputs or by another program")
    out = {"schema": "p2d-reading/1", "status": files.d["status"], "inputs_sha256": files.sha, "code_sha256": code(), "bins": [f"pT {i}" for i in range(pr.N_PT)] + [f"p-parallel {i}" for i in range(pr.N_PZ)] + [f"pT {i}, p-parallel {k}" for i, k in zip(*np.divmod(c2.KEEP, pr.N_PZ))]}
    if lim["verdict"] != "LIMITS":
        return out | {"verdict": lim["verdict"], "why": lim["why"]}
    chance, tunes, data, res = pr.ChanceOfCount(), {t: files.tune(t) for t in TUNES}, {}, {}
    for t, x in tunes.items():
        need(first_sets(pr.simulate(x, pr.SEEDS[t], MADE_AGAIN, workers=workers)) == lim["tunes"][t]["first_sets_sha256"], f"{t}: the simulated sets don't come out again")
        files.clipping(t, x)                                       # for the draws' truths
    for t, x in tunes.items():
        data[t], used = files.experiments(t), np.array(lim["clipping"][t]["used"], bool)
        got, true, signs, z = data[t]
        one = pr.summary(x, got, true, signs, z, x.stat)
        ce, off = x.variances(x.stat)[2], (got - true).mean(0) @ x.M.T
        newer = files.version2_detector(t, x)
        res[t] = pr.tests(one, lim["tunes"][t], chance, used) | {
            "ratio": one[0], "count": one[1], "share_of_replicas": one[2], "share_of_generators": one[3], "expected_count": lim["tunes"][t]["expected_count"], "used": used,
            "count_beside": files.beside_counts(x, data[t]), "error_of_k": pr.error_of_k(x, got, true, lim["tunes"][t]["mean_r"], used), "mean_offset_over_C_e": off / np.sqrt(ce), "mean_offset_over_all": off / np.sqrt(ce + x.v_mod),
            "C_e_with_version_2_detector_weights_over_C_e": newer, "differs_by_more_than_5_percent": [b for b, v in zip(out["bins"], newer) if abs(v - 1) > DIFFERS]}
    out |= {"verdict": "READ", "outcome": pr.outcome(res), "tunes": res}
    if out["outcome"]["row"] == "B":
        plan = pr.enlargements({t: res[t]["k"] for t in TUNES})
        out["enlargement"] = plan | {"checks": {}}
        if not plan["nothing_enlarged"]:
            for t, x in tunes.items():
                k, used = plan["checked_with"][t], np.array(lim["clipping"][t]["used"], bool)
                larger = pr.limits(pr.simulate(x, pr.SEEDS[t], files.d["sets"], k=k, workers=workers), chance, used)
                got, true, signs, z = data[t]
                out["enlargement"]["checks"][t] = {"with": k} | pr.tests(pr.summary(x, got, true, signs, z, x.stat, k=k, scale=k), larger, chance, used)      # scale=k: the declaration, what was drawn is larger by k, too
            out["enlargement"]["holds_at_both"] = not any(any(c["beyond"].values()) for c in out["enlargement"]["checks"].values())
    return out


def plain(x):
    if isinstance(x, dict):
        return {k: plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [plain(v) for v in x]
    return x.tolist() if isinstance(x, (np.ndarray, np.generic)) else x


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="what", required=True)
    for w in ("limits", "read"):
        s = sub.add_parser(w, allow_abbrev=False)
        s.add_argument("--inputs", type=Path, required=True)
        s.add_argument("--expect-inputs-sha256", required=True)
        s.add_argument("--out", type=Path, required=True)
        s.add_argument("--workers", type=int, default=5)
        if w == "read":
            s.add_argument("--limits", type=Path, required=True)
            s.add_argument("--expect-limits-sha256", required=True)
    a = ap.parse_args(argv)
    try:
        need(not a.out.exists(), f"{a.out} exists")
        files = Files(a.inputs, a.expect_inputs_sha256)
        if a.what == "limits":
            got = make_limits(files, a.workers)
        else:
            raw = a.limits.read_bytes()
            need(c2.sha(raw) == a.expect_limits_sha256, "the limits file isn't at its sha256")
            got = reading(files, json.loads(raw), a.workers)
        text = json.dumps(plain(got), indent=1, sort_keys=True) + "\n"
        with open(a.out, "x") as f:
            f.write(text)
        print(f"{a.what}: written, {len(files.opened)} products opened, sha256 {hashlib.sha256(text.encode()).hexdigest()}")
        return 0
    except (Refused, c2.uc.Refused, OSError, KeyError, ValueError, tarfile.TarError) as exc:
        print(f"STOP {type(exc).__name__}: {exc}"[:400])
        return 2


if __name__ == "__main__":
    sys.exit(main())
