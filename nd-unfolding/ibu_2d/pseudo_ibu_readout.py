#!/usr/bin/env python3
"""The one reading of the muon-only binned IBU's coverage test, from the files. The tests, limits and formulas are few_vars/pseudo_read.py's, the steps are pseudo_readout.py's; both unchanged.

    pseudo_ibu_readout.py limits --inputs INPUTS.json --expect-inputs-sha256 H --out NEW.json [--workers N]
    pseudo_ibu_readout.py read   --inputs INPUTS.json --expect-inputs-sha256 H --limits LIMITS.json --expect-limits-sha256 H --out NEW.json [--workers N]

INPUTS.json (``pibu-inputs/1``) has pseudo_readout.py's fields; a pin is {path, sha256}, paths from the file's own folder. Different are:
  declaration   the bound text of IBU's test (DECLARATION; as long as that is None, only a TRIAL is possible)
  check         pseudo_ibu_batch.py's check of all 1,204, and ``same``: pseudo_ibu_batch.py's comparison with the 2D test's draws. Both with the verdict PASS
  covariance    cov_2d.py's .npz for IBU's own runs (Task K, part 1): the muon shifts, the generators' shifts and the run periods' part. Scale factors in it are a STOP: IBU has none
  clipping      the 2D coverage test's own files: the ratio of the variances and the truth's shift hold for IBU, too. The unfolding's shift is IBU's

``limits`` makes the clipping check, then the limits from simulated sets with IBU's seeds, then what the tests can see (``sees``): N and M of the declaration. **It opens no simulated experiment.**
Its output is committed before ``read`` runs. ``read`` opens the 600 experiments, once. Beside the tests, it gives how often each published bin was below zero after the subtraction, and names the
reported ones where that happened in more than 15 of a tune's 300 experiments; and how many events of the replicas the rounding step could move, or moved, over an edge of the published bins.

It prints names, checks and sha256, and no result. The output stays closed until the director opens it."""
from __future__ import annotations

import concurrent.futures
import io
import json
import sys
import tarfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "few_vars")]
import pseudo_ibu as pi  # noqa: E402
import pseudo_ibu_batch as ib  # noqa: E402
import pseudo_readout as pq  # noqa: E402

pr, pb, c2, need, TUNES = pq.pr, pq.pb, pq.c2, pq.need, pq.TUNES
KEYS = (*pq.KEYS, "same")
DECLARATION = None                                                 # the bound text's sha256: filled in once it's bound
SEEDS = {"g18": 2_027_012_201, "ar23": 2_027_012_202, "error of k": 2_027_012_203, "sees": 2_027_012_204}
SEES, WIDER, SHARE = 2000, 1.12, .5                                # sets for each point; N's scatter; M's share of the sets
STEPS = np.arange(2, 21) / 2                                       # M's offsets: 1 to 10 in steps of 0.5
OFTEN = 15                                                         # of 300: a bin that was below zero more often is named
TAG, TAG_2 = pi.OURS["TAG"], pi.OURS["TAG_2"]
NUMBER = ib.NUMBER + ib.REPEATS


def code() -> dict:
    return pq.code() | {f.name: c2.sha(f.read_bytes()) for f in (Path(__file__).resolve(), HERE / "pseudo_ibu_batch.py")} | pi.programs()


class Files(pq.Files):
    """The checked inputs. ``opened``: every product whose arrays were read."""

    def __init__(self, path: Path, want: str):
        raw = path.read_bytes()
        need(c2.sha(raw) == want, "the inputs file isn't at its sha256")
        self.d, self.base, self.sha, self.opened, self.truths = c2.strict_json(raw, "the inputs file"), path.parent, want, [], {}
        d = self.d
        c2.exact_keys(d, KEYS, "inputs")
        need(d["schema"] == "pibu-inputs/1" and d["status"] in ("REAL", "TRIAL") and type(d["sets"]) is int and d["sets"] >= 200, "the inputs file is not pibu-inputs/1, REAL or TRIAL, with a number of sets")
        need(d["status"] == "TRIAL" or (DECLARATION and d["declaration"] and d["declaration"]["sha256"] == DECLARATION and d["sets"] == pr.SETS), "a REAL reading needs the bound declaration and 20,000 sets")
        if d["declaration"]:
            c2.pinned_bytes(d["declaration"], self.base, "the declaration")
        check, same = (c2.strict_json(c2.pinned_bytes(d[k], self.base, k), k) for k in ("check", "same"))
        need(check["schema"] == ib.SCHEMA and check["verdict"] == "PASS" and check["products"] == len(check["product_sha256"]) == NUMBER, f"the products' check isn't a PASS of all {NUMBER:,}")
        need(check["pseudo_ibu_sha256"] == pi.programs() and check["pseudo_2d_sha256"] == c2.sha(Path(pb.p2d.__file__).read_bytes()), "the products were made by another program")
        need(same["schema"] == "pibu-same/1" and same["verdict"] == "PASS" and not same["differ"], "the comparison with the 2D test's draws isn't a PASS")
        self.same, self.where, self.more = same["compared"], {}, set(check["repeats_run_again"])
        need(all(n.endswith(".again") for n in self.more), "a run that isn't a repeat was made again")
        for k, part in enumerate(d["parts"]):
            c2.exact_keys(part, ("tsv", "tar"), f"inputs: part {k}")
            lines = [x.split("\t") for x in c2.pinned_bytes(part["tsv"], self.base, f"table {k}").decode().splitlines()]
            need(lines[0] == pb.HEAD, f"table {k} has another form")
            tar = tarfile.open(fileobj=io.BytesIO(c2.pinned_bytes(part["tar"], self.base, f"archive {k}")))
            for row in (dict(zip(pb.HEAD, x)) for x in lines[1:]):
                if row["state"] == "PASS" and not (row["name"] in self.more and row["product_sha256"] != check["product_sha256"][row["name"]]):
                    need(row["name"] not in self.where or row["name"] in self.more, f"{row['name']} is there twice")
                    self.where[row["name"]] = tar
        need(set(self.where) == set(check["product_sha256"]), "the archives don't hold exactly the checked products")
        self.product_sha = check["product_sha256"]
        self.weights = c2.va.flux_weights(c2.pinned_bytes(d["flux_constraint"], self.base, "the flux constraint file"))

    def bins(self, tune, role, item, tag=None) -> np.ndarray:
        """Asked for with the 2D test's names, by its own functions; answered with IBU's products."""
        tag = {None: TAG, pb.p2d.TAG: TAG, pb.p2d.TAG_2: TAG_2}[tag]
        return c2.bins(self.product(f"{tag}_{tune}_{role}_{item}")[0]["side_xsec"])

    def shifts(self) -> tuple[np.ndarray, np.ndarray]:
        """pseudo_readout.py's, from IBU's own covariance."""
        z = c2.arrays(c2.pinned_bytes(self.d["covariance"], self.base, "IBU's covariance"))
        need(not z["part/scale factors"].any(), "IBU's covariance holds scale factors")
        need(self.d["status"] == "TRIAL" or z["part/run periods"].any(), "a REAL reading needs a covariance with the run periods")
        status = self.d["status"]
        try:
            self.d["status"] = "TRIAL"                             # pseudo_readout.py asks a REAL reading for scale factors; IBU's two questions were asked just now
            return super().shifts()
        finally:
            self.d["status"] = status

    def beside_counts(self, x: pr.Tune, data) -> dict:
        """Only printed, without a verdict: the counts with the run periods' part, too."""
        v = np.diag(x.M @ (self.beside["run periods"] * np.outer(x.centre, x.centre)) @ x.M.T)
        return {"with the run periods": pr.summary(x, *data, x.stat, more=v)[1]}

    def tune(self, t: str) -> pr.Tune:
        """pseudo_readout.py's, without the seed check."""
        bands = {b: np.array([self.bins(t, "block", f"{b}_{i}") for i in range(n)]) for b, n in pb.lb.sa.EXPECT.items()}
        stat = np.array([self.bins(t, "stat", str(b)) for b in range(1, pr.N_STAT + 1)])
        need(len(np.unique(stat, axis=0)) == pr.N_STAT, f"{t}: two replicas are equal")
        lateral, models = self.shifts()
        return pr.Tune(self.bins(t, "central", "T"), bands, self.weights / self.weights.sum(), stat, lateral, models, pq.views(), pb.lb.sa.FLUX)

    def experiments(self, t: str) -> tuple:
        got, true, signs, z, zero = [], [], [], [], np.zeros(pr.N_PT * pr.N_PZ, int)
        for s in range(pb.TOYS[t], pb.TOYS[t] + pr.N_TOY):
            a, m = self.product(f"{TAG}_{t}_toy_all_{s}")
            got.append(c2.bins(a["side_xsec"]))
            true.append(c2.bins(a["side_xtrue"]))
            signs.append([m["draw"]["lateral_s"][b] for b in pb.lb.sa.LATERAL_BANDS])
            z.append(m["draw"]["normalization_z"])
            zero[m["ibu"]["facts"]["published bins below zero after the subtraction"]] += 1
        signs, z = np.array(signs, float), np.array(z, float)
        need(np.allclose(true, self.truths[t], rtol=1e-6, atol=0), f"{t}: the experiments' truths aren't the ones of the clipping draws")
        need(np.isin(signs, (-1, 1)).all() and np.isfinite(z).all() and len(np.unique(z)) == pr.N_TOY, f"{t}: the experiments' drawn steps")
        return (np.array(got), np.array(true), signs, z), zero

    def rounding(self, t: str) -> dict:
        """Over a tune's 50 replicas: the most events that the rounding step can move over an edge of the published bins alone, and the most that it moved."""
        x = [self.product(f"{TAG}_{t}_stat_{b}")[1]["ibu"]["rounding"] for b in range(1, pr.N_STAT + 1)]
        return {k: {n: max(y[k][n] for y in x) for n in ("can", "moved")} for k in x[0]}


# --------------------------------------------------------------------------------------------------------------------- what the tests can see

def base_set(t: pr.Tune, rng) -> tuple:
    """One made-up set as pseudo_read.one_set makes it, in the same order of draws, but before its offset is chosen: what each count compares with sigma, split into (without an offset, the factor
    that an offset gets in each experiment); sigma; C_model's share; the three normal numbers."""
    normal = rng.normal(size=len(t.mod))
    e = rng.normal(size=(pr.N_TOY, len(t.R))) @ t.R / np.sqrt(len(t.R) - 1)
    for b, x in t.Z.items():
        e += x[rng.choice(len(x), size=pr.N_TOY, p=t.p[b])]
    signs, z = 2.0 * rng.integers(0, 2, size=(pr.N_TOY, len(t.lat))) - 1, rng.normal(size=pr.N_TOY)
    stat = rng.normal(size=(pr.N_STAT, len(t.R))) @ t.R / np.sqrt(len(t.R) - 1)
    _, _, ce, h = t.variances(stat)
    factor = 1 + pr.NORM * z[:, None]
    return ((t.centre + e + signs @ t.lat) * factor - t.centre) @ t.M.T, factor, np.sqrt(ce + t.v_mod), h, normal


def offsets(normal) -> np.ndarray:
    """generators x signs x STEPS x generators: the three normal numbers, one of them fixed to -m or +m."""
    n = len(normal)
    out = np.broadcast_to(normal, (n, 2, len(STEPS), n)).copy()
    for j in range(n):
        out[j, 0, :, j], out[j, 1, :, j] = -STEPS, STEPS
    return out


def count_of(base, shift) -> np.ndarray:
    """pseudo_read.summary's count for one offset, given in all bins."""
    without, factor, sigma = base[:3]
    return (np.abs(without + factor * shift) <= sigma).sum(0)


def low_with_offsets(job) -> np.ndarray:
    """For each set: whether test 4 or 5 goes beyond its limit, for every generator, sign and size of the offset."""
    t, seeds, limits, chance, used = job
    each, single, out = t.mod @ t.M.T, np.flatnonzero(used[pr.SINGLE]) + pr.SINGLE.start, []
    for s in seeds:
        base = base_set(t, np.random.default_rng(s))
        *_, h, normal = base
        a = offsets(normal)
        count = np.array([count_of(base, x) for x in a.reshape(-1, len(each)) @ each])
        low = (count[:, single].mean(1) < limits[pr.NAMES[3]]) | (chance(count, h)[:, used].min(1) < limits[pr.NAMES[4]])
        out.append(low.reshape(a.shape[:3]))
    return np.array(out)


def sees(t: pr.Tune, seed, lim: dict, chance, used, workers=1, *, sets) -> dict:
    """N: the share of sets with WIDER scatter in which test 1, 2 or 3 goes beyond its limit, in percent. M: for each generator and sign, the first of STEPS at which test 4 or 5 does in at least
    half of the sets, or null."""
    r, count, g, h = pr.simulate(t, seed, sets, wrong={"scatter": WIDER}, workers=workers)
    v = pr.values(r, count, pr.chance_of_ratio(r, g), chance(count, h), lim["mean_r"], used)
    N = 100 * float(np.mean(np.any([pr.beyond(v[:, i], lim["limits"][pr.NAMES[i]], pr.LARGE[i]) for i in range(3)], axis=0)))
    seeds = np.random.SeedSequence(seed).spawn(sets)
    jobs = [(t, seeds[i:i + 100], lim["limits"], chance, used) for i in range(0, sets, 100)]
    if workers == 1:
        parts = list(map(low_with_offsets, jobs))
    else:
        with concurrent.futures.ProcessPoolExecutor(workers) as pool:
            parts = list(pool.map(low_with_offsets, jobs))
    share = np.concatenate(parts).mean(0)
    M = [[next((float(m) for m, x in zip(STEPS, y) if x >= SHARE), None) for y in signs] for signs in share]
    return {"N": N, "M": M, "M_order": "generators as in the covariance; minus, plus", "share": share, "steps": STEPS, "sets": sets}


def both_tunes(seen: dict) -> dict:
    """The numbers for row A's sentence, and its rule for two words."""
    M = [m for x in seen.values() for y in x["M"] for m in y]
    N, low, high = min(x["N"] for x in seen.values()), min((m for m in M if m is not None), default=None), None if None in M else max(M)
    return {"N": N, "M smallest": low or "more than 10", "M largest": high or "more than 10", "says 'sees little' and the first 'only'": low is None or low >= 2, "says 'limits too' and the second 'only'": N <= 50}


# --------------------------------------------------------------------------------------------------------------------- the two steps

def make_limits(files: Files, workers: int) -> dict:
    out = {"schema": "pibu-limits/1", "status": files.d["status"], "inputs_sha256": files.sha, "code_sha256": code(), "sets": files.d["sets"], "seeds": SEEDS, "compared_draws": files.same, "tunes": {}}
    tunes = {t: files.tune(t) for t in TUNES}
    clip = {t: files.clipping(t, x) for t, x in tunes.items()}
    stop = [f"{t}: {w}" for t, c in clip.items() for w in c["stop"]]
    out |= {"clipping": clip, "verdict": "NOT EVALUATED: clipping" if stop else "LIMITS", "why": stop}
    if not stop:
        chance = pr.ChanceOfCount()
        for t, x in tunes.items():
            sim = pr.simulate(x, SEEDS[t], files.d["sets"], workers=workers)
            out["tunes"][t] = pr.limits(sim, chance, clip[t]["used"]) | {"first_sets_sha256": pq.first_sets(sim)}
        out["sees"] = {t: sees(x, [SEEDS["sees"], i], out["tunes"][t], chance, clip[t]["used"], workers, sets=SEES) for i, (t, x) in enumerate(tunes.items())}
        out["sees_both"] = both_tunes(out["sees"])
    need(not any("_toy_" in n for n in files.opened), "a simulated experiment was opened before the limits exist")
    return out


def reading(files: Files, lim: dict, workers: int) -> dict:
    need(lim["schema"] == "pibu-limits/1" and (lim["inputs_sha256"], lim["code_sha256"], lim["sets"]) == (files.sha, code(), files.d["sets"]), "the limits were made from other inputs or by another program")
    single = [f"pT {i}, p-parallel {k}" for i, k in zip(*np.divmod(np.arange(pr.N_PT * pr.N_PZ), pr.N_PZ))]
    names = [f"pT {i}" for i in range(pr.N_PT)] + [f"p-parallel {i}" for i in range(pr.N_PZ)] + [single[i] for i in c2.KEEP]
    out = {"schema": "pibu-reading/1", "status": files.d["status"], "inputs_sha256": files.sha, "code_sha256": code(), "bins": names}
    if lim["verdict"] != "LIMITS":
        return out | {"verdict": lim["verdict"], "why": lim["why"]}
    chance, tunes, data, res = pr.ChanceOfCount(), {t: files.tune(t) for t in TUNES}, {}, {}
    for t, x in tunes.items():
        need(pq.first_sets(pr.simulate(x, SEEDS[t], pq.MADE_AGAIN, workers=workers)) == lim["tunes"][t]["first_sets_sha256"], f"{t}: the simulated sets don't come out again")
        files.clipping(t, x)                                       # for the draws' truths
    for t, x in tunes.items():
        (data[t], zero), used = files.experiments(t), np.array(lim["clipping"][t]["used"], bool)
        got, true, signs, z = data[t]
        one = pr.summary(x, got, true, signs, z, x.stat)
        ce, off = x.variances(x.stat)[2], (got - true).mean(0) @ x.M.T
        newer = files.version2_detector(t, x)
        res[t] = pr.tests(one, lim["tunes"][t], chance, used) | {
            "ratio": one[0], "count": one[1], "share_of_replicas": one[2], "share_of_generators": one[3], "expected_count": lim["tunes"][t]["expected_count"], "used": used,
            "count_beside": files.beside_counts(x, data[t]), "error_of_k": pr.error_of_k(x, got, true, lim["tunes"][t]["mean_r"], used, seed=SEEDS["error of k"]),
            "mean_offset_over_C_e": off / np.sqrt(ce), "mean_offset_over_all": off / np.sqrt(ce + x.v_mod),
            "C_e_with_version_2_detector_weights_over_C_e": newer, "differs_by_more_than_5_percent": [b for b, v in zip(names, newer) if abs(v - 1) > pq.DIFFERS],
            "below_zero": {b: int(n) for b, n in zip(single, zero) if n}, "below_zero_often": [single[i] for i in c2.KEEP if zero[i] > OFTEN], "rounding": files.rounding(t)}
    out |= {"verdict": "READ", "outcome": pr.outcome(res), "tunes": res, "sees_both": lim["sees_both"]}
    if out["outcome"]["row"] == "B":
        plan = pr.enlargements({t: res[t]["k"] for t in TUNES})
        out["enlargement"] = {("for_IBU" if k == "for_C_A" else k): v for k, v in plan.items()} | {"checks": {}}
        if not plan["nothing_enlarged"]:
            for t, x in tunes.items():
                k, used = plan["checked_with"][t], np.array(lim["clipping"][t]["used"], bool)
                larger = pr.limits(pr.simulate(x, SEEDS[t], files.d["sets"], k=k, workers=workers), chance, used)
                got, true, signs, z = data[t]
                out["enlargement"]["checks"][t] = {"with": k} | pr.tests(pr.summary(x, got, true, signs, z, x.stat, k=k, scale=k), larger, chance, used)
            out["enlargement"]["holds_at_both"] = not any(any(c["beyond"].values()) for c in out["enlargement"]["checks"].values())
    return out


def main(argv=None) -> int:
    with pi.swapped(pq, {"Files": Files, "make_limits": make_limits, "reading": reading}):
        return pq.main(argv)


if __name__ == "__main__":
    sys.exit(main())
