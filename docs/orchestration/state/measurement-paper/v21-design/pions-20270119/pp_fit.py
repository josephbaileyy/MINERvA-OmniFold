"""Pions and protons, step 1, program 3 of 3: how much of a changed share of events with a pion, or with a proton, does the unfolding find?
(RULE-STEP1 of tier3-design, sections 3 to 6; the section numbers below are its sections.)

    python3 -I -B pp_fit.py --events EVENTS.npz --carried DIR --out OUT.txt [--workers 10] [--threads 6]        (root_6_28: numpy, LightGBM 4.6.0)

EVENTS.npz is pp_read.py's. Under --carried: bins.tsv and four modules of nd-unfolding/, unchanged. The loop is the project's own omnifold_loop with
its usual settings. The results are written only if every control passed. Exit code: 0 done, 1 stopped, 2 usage.
"""
import hashlib
import os
import sys
import time
import warnings
from concurrent.futures import ThreadPoolExecutor

import numpy as np

warnings.filterwarnings("ignore", message="X does not have valid feature names")

BINS_SHA = "cfc90b5af833e4d7258b2259623bae630f5ee988c9c81b09c09a1b9481858925"
LIGHTGBM = "4.6.0"
SEED, ITERATIONS, FACTOR = 42, 5, 1.3
DIVISIONS, SHUFFLES, GROUPS, MIN_BLOCKS = tuple(range(1, 9)), tuple(range(1, 11)), 100, 100
TRUTH, LIMIT, ABOVE_CHANCE, SPREADS = 0.90, 0.56, 0.05, 3.0           # section 4
SMALL_CHANGE, DAMAGE = 0.01, 0.25                                     # section 5
# R grows with the number of events n as (a constant) - (another one) / sqrt(n). From R with all events and with half of them follows R for the twelve periods.
GROW = (1 - (721082 / 32849103) ** .5) / (2 ** .5 - 1)
SETS = {"cells16": 16, "eavail_W": 42, "eavail_q3": 34}
AXES = ("pt", "pz", "eavail", "q3", "W")
TARGETS = ("pion", "proton")
SIGN_GROUPS = {"pion": {"late electrons": ("improved_nmichel", "n_matched_michel", "n_fitted_michel"), "track": ("pion_score", "largest_pion_fit_score"),
                        "separate deposits": ("n_blobs", "blob_energy")},
               "proton": {"first candidate": ("proton_score",), "second candidates": ("largest_second_proton_score",)}}
SCORES = ("pion_score", "largest_pion_fit_score", "proton_score", "largest_second_proton_score")        # a candidate exists if the score isn't -1
PARTS = ("neutral_only", "positive", "negative_only")
N_MADE_UP = 720000                     # as many as in tryout/, about as many as 1B has: with 300,000 even the true answer finds only 0.895


class Stop(Exception):
    """a control failed: nothing is read"""


class Tools:
    """the project's loop, its settings, the fine grid and the bins"""

    def __init__(self, folder, threads):
        sys.path.insert(0, folder)
        import omnifold_nn_core
        import s5c_unfold
        import s5p_stage1_inspect
        self.core, self.s5c, self.grid, self.threads = omnifold_nn_core, s5c_unfold, s5p_stage1_inspect, threads
        with open(os.path.join(folder, "bins.tsv"), "rb") as fh:
            raw = fh.read()
        if hashlib.sha256(raw).hexdigest() != BINS_SHA:
            raise Stop("bins.tsv has another sha256")
        self.read_bins(raw.decode())
        self.used = []

    def read_bins(self, text):
        """self.label[set]: the bin of each fine cell, -1 for none; self.sigma[set], self.names[set]"""
        fine = [np.asarray(self.grid.FINE[a]) for a in AXES]
        corner = [c.ravel() for c in np.meshgrid(*[e[:-1] for e in fine], indexing="ij")]      # lower edges, C order as fine_index
        rows = [line.split("\t") for line in text.splitlines()[1:]]
        self.label, self.sigma, self.names = {}, {}, {}
        for s, n in SETS.items():
            mine = [r for r in rows if r[0] == s]
            label = np.full(corner[0].size, -1, np.int32)
            for k, r in enumerate(mine):
                edges = [float(x) for x in r[2:12]]
                inside = np.ones(label.size, bool)
                for a in range(5):
                    lo, hi = edges[2 * a:2 * a + 2]
                    if lo not in fine[a] or hi not in fine[a] or not lo < hi:
                        raise Stop("%s %s has an edge that isn't one of the fine grid" % (s, r[1]))
                    inside &= (corner[a] >= lo) & (corner[a] < hi)
                if (label[inside] >= 0).any():
                    raise Stop("%s %s overlaps" % (s, r[1]))
                label[inside] = k
            self.label[s], self.names[s], self.sigma[s] = label, [r[1] for r in mine], np.array([float(r[12]) for r in mine])
            if len(mine) != n or not (self.sigma[s] > 0).all():
                raise Stop("%s has %d bins, or an uncertainty that isn't positive" % (s, len(mine)))

    def settings(self):
        """the project's own way to set "deterministic" and the threads, around every fit"""
        return self.s5c.estimator_config(self.s5c.config_params("deterministic", self.threads), self.used)


def factors(change, w, fine, n):
    """the weight of each "data" event: FACTOR or 1 / FACTOR where change is not 0, then each fine cell back to its old total (step 2)"""
    raw = FACTOR ** change.astype(float)
    before, after = np.bincount(fine, w, n), np.bincount(fine, w * raw, n)
    out = raw * np.divide(before, after, out=np.ones(n), where=after > 0)[fine]
    now, ok = np.bincount(fine, w * out, n), before > 0
    if (np.abs(now[ok] / before[ok] - 1) > 1e-9).any():
        raise Stop("control 3: a fine cell changed its total")
    return out


class Sample:
    def __init__(self, tools, ev):
        self.tools, self.true, self.measured, self.detected = tools, ev["true"], ev["measured"], ev["detected"].astype(bool)
        self.w_truth, self.w_reco = ev["w_truth"].astype(float), ev["w_reco"].astype(float)
        self.fine = tools.grid.fine_index(self.true.astype(float))
        if (self.fine < 0).any():
            raise Stop("an event outside the fine grid")
        self.n_fine = tools.label["cells16"].size
        self.eavail = np.unravel_index(self.fine, tools.grid.fine_shape())[2]
        self.flag = {t: ev[t].astype(bool) for t in TARGETS if t in ev}
        self.part = {p: ev[p].astype(bool) for p in PARTS if p in ev}
        self.sets = {t: [str(s) for s in ev["signs_" + t]] for t in self.flag}
        self.sign = {s: ev[s].astype(float) for t in self.flag for s in self.sets[t]}
        _, block = np.unique(np.stack([ev["mc_run"], ev["mc_subrun"]]).astype(np.int64), axis=1, return_inverse=True)
        self.block, self.n_blocks = block.ravel(), int(block.max()) + 1
        if self.n_blocks < MIN_BLOCKS:
            raise Stop("%d run blocks are too few" % self.n_blocks)
        self.shuffled, self.groups = {}, {}

    def half(self, division):
        """True for the simulation, False for the "data" (step 1); whole run blocks"""
        return (np.random.default_rng(division).random(self.n_blocks) < 0.5)[self.block]

    def parts(self, division, small=False):
        """(simulation, "data") of a division; small: only half of the run blocks of each, chosen at random"""
        s = self.half(division)
        use = (np.random.default_rng([division, 1]).random(self.n_blocks) < 0.5)[self.block] if small else np.ones(s.size, bool)
        return s & use, ~s & use

    def data_weight(self, target, division, change, small=False):
        """1 in the simulation. change: "none", or "up" / "down", or "<part>:up" / "<part>:down" for only one kind of pion"""
        out, data = np.ones(self.block.size), self.parts(division, small)[1]
        if change != "none":
            part, _, way = change.rpartition(":")
            who = self.part[part] if part else self.flag[target]
            out[data] = factors(np.where(who, 1 if way == "up" else -1, 0)[data], self.w_truth[data], self.fine[data], self.n_fine)
        return out

    def make_groups(self, target):
        """the events that look alike: equal groups of the predicted probability of the target, in each half by itself"""
        s = self.half(DIVISIONS[0])                       # the shuffling is done in the first division only
        fit, d = s & self.detected, self.detected
        clf = self.tools.core.make_estimators("lgbm", 5, seed=SEED)[0]
        clf.fit(self.measured[fit], self.flag[target][fit].astype(float), sample_weight=self.w_reco[fit])
        p = np.zeros(s.size)
        p[d] = clf.predict_proba(self.measured[d])[:, 1]
        self.groups[target] = []
        for part in (s & d, ~s & d):
            i = np.flatnonzero(part)
            self.groups[target] += np.array_split(i[np.argsort(p[i], kind="stable")], GROUPS)

    def signs(self, target, inputs):
        """the columns beside the five measured ones"""
        own = self.sets[target]
        if inputs == "none":
            names = []
        elif inputs == "true answer":
            return self.flag[target].astype(float)[:, None]
        elif inputs == "both sets":
            names = [s for t in TARGETS for s in self.sets[t]]
        elif inputs.startswith("only "):
            names = [s for s in SIGN_GROUPS[target][inputs[5:]] if s in own]
        else:
            names = own
        x = np.stack([self.sign[s] for s in names], axis=1) if names else np.zeros((self.block.size, 0))
        if inputs.startswith("shuffled "):
            rng, out = np.random.default_rng([TARGETS.index(target), int(inputs[9:])]), x.copy()
            for g in self.groups[target]:
                out[g] = x[rng.permutation(g)]           # all signs of an event stay together
            return out
        return x

    def cells(self, target, weight, where):
        """the fourteen cells: (without, with) for each E_avail bin"""
        return np.bincount(self.eavail[where] * 2 + self.flag[target][where], weight, 14).reshape(7, 2)

    def unfold(self, task):
        """one unfolding: (the fourteen cells, {set: today's bins})"""
        target, division, inputs, change, iterations = task[:5]
        small = task[5:] == ("half",)
        (s, data), d = self.parts(division, small), self.detected
        gen = np.column_stack([self.true, self.flag[target]])
        reco = np.column_stack([self.measured, self.signs(target, inputs)])
        seen = data & d
        w = self.w_reco[seen] * self.data_weight(target, division, change, small)[seen]
        _, push = self.tools.core.omnifold_loop(gen[s], reco[s], reco[seen], d[s], np.ones(int(s.sum()), bool), np.ones(int(seen.sum()), bool), iterations, "lgbm",
                                                MCgen_weights=self.w_truth[s], MCreco_weights=self.w_reco[s], measured_weights=w, seed=SEED, verbose=False)
        w = push * self.w_truth[s]
        fine = np.bincount(self.fine[s], w, self.n_fine)
        return self.cells(target, w, s), {k: np.bincount(self.tools.label[k][self.tools.label[k] >= 0], fine[self.tools.label[k] >= 0], n) for k, n in SETS.items()}


# ---- R (step 5) and the verdict (section 4)

def recovered(found, true):
    """(R, {way: share of the true change found in each E_avail bin}); found, true: {"none", "up", "down"} -> cells"""
    r, share = [], []
    for way in ("up", "down"):
        df, dt = found[way] - found["none"], true[way] - true["none"]
        r.append(1 - np.abs(df - dt).sum() / np.abs(dt).sum())
        share.append(np.divide(df[:, 1], dt[:, 1], out=np.full(7, np.nan), where=dt[:, 1] != 0))
    return float(np.mean(r)), np.mean(share, axis=0)


def verdict(r, s, chance, truth, far, far_s):
    if not truth >= TRUTH:
        return "NO VERDICT: the test can't judge; the director decides"
    if r - chance < ABOVE_CHANCE:                                     # the third row is read before the others
        return "NOTHING BEYOND THE FIVE QUANTITIES"
    if r - SPREADS * s >= LIMIT:
        return "GOOD ENOUGH TO GO ON"
    if r + SPREADS * s < LIMIT and far + SPREADS * far_s < LIMIT:     # also with the events of all twelve periods
        return "THE DETECTOR SAYS SOMETHING, BUT NOT ENOUGH"
    return "TOO CLOSE TO THE LIMIT TO CALL: the director decides"


def tasks(sample, target):
    """every unfolding of one target: (target, division, inputs, change, iterations[, "again" or "half"])"""
    ways, first = ("none", "up", "down"), DIVISIONS[0]
    inputs = ["signs", "true answer", "none"] + ["shuffled %d" % k for k in SHUFFLES]
    groups = ["only " + g for g, names in SIGN_GROUPS[target].items() if set(names) & set(sample.sets[target])]
    inputs += groups if len(groups) > 1 else []
    inputs += ["both sets"] if all(sample.sets.get(t) for t in TARGETS) else []
    out = [(target, first, i, c, ITERATIONS) for i in inputs for c in ways]
    out += [(target, first, "signs", c, n) for n in (3, 10) for c in ways]
    out += [(target, d, "signs", c, ITERATIONS) for d in DIVISIONS[1:] for c in ways]
    out += [(target, d, "signs", c, ITERATIONS, "half") for d in DIVISIONS for c in ways]
    if target == "pion":
        out += [(target, first, "signs", "%s:%s" % (p, w), ITERATIONS) for p in PARTS for w in ways[1:]]
    return out + [(target, first, "signs", "none", ITERATIONS, "again")]        # control 4


def unfold_all(sample, todo, workers):
    with ThreadPoolExecutor(workers) as ex:
        return dict(zip(todo, ex.map(sample.unfold, todo)))


def judge(sample, target, got, emit, letter):
    first = DIVISIONS[0]
    if any((a != b).any() for a, b in zip((got[target, first, "signs", "none", ITERATIONS][0], *got[target, first, "signs", "none", ITERATIONS][1].values()),
                                          (got[target, first, "signs", "none", ITERATIONS, "again"][0], *got[target, first, "signs", "none", ITERATIONS, "again"][1].values()))):
        raise Stop("control 4: the same unfolding gives two results")

    def true(division, prefix="", small=False):
        data = sample.parts(division, small)[1]
        return {c: sample.cells(target, (sample.w_truth * sample.data_weight(target, division, prefix + c if c != "none" else c, small))[data], data) for c in ("none", "up", "down")}

    def r(division, inputs, iterations=ITERATIONS, prefix="", small=False):
        found = {c: got[(target, division, inputs, prefix + c if c != "none" else c, iterations) + (("half",) if small else ())][0] for c in ("none", "up", "down")}
        return recovered(found, true(division, prefix, small))

    line = lambda *f: emit("R", target, *f)
    per = lambda v: ",".join("%.3f" % x for x in v)
    all_d = [r(d, "signs") for d in DIVISIONS]
    values = np.array([x[0] for x in all_d])
    mean, s = float(values.mean()), float(values.std(ddof=1))
    smaller = np.array([r(d, "signs", small=True)[0] for d in DIVISIONS])
    all_periods = values + GROW * (values - smaller)
    far, far_s = float(all_periods.mean()), float(all_periods.std(ddof=1))
    truth, truth_bins = r(first, "true answer")
    plain, plain_bins = r(first, "none")
    shuffled = [r(first, "shuffled %d" % k) for k in SHUFFLES]
    chance = max([plain] + [x[0] for x in shuffled])
    meaning = {"pion": "a pion" if letter == "A" else "a meson, a strange or charmed baryon, or a photon above 10 MeV", "proton": "a proton above 110 MeV"}[target]
    emit("O", target, verdict(mean, s, chance, truth, far, far_s), "asked: " + meaning)
    line("signs", "R=%.4f" % mean, "s=%.4f" % s, "R-3s=%.4f" % (mean - SPREADS * s), "R+3s=%.4f" % (mean + SPREADS * s), "divisions=" + per(values))
    line("signs, half of the events", "R=%.4f" % smaller.mean(), "divisions=" + per(smaller))
    line("signs, estimate for all twelve periods", "R=%.4f" % far, "s=%.4f" % far_s, "R+3s=%.4f" % (far + SPREADS * far_s))
    line("chance=%.4f" % chance, "none=%.4f" % plain, "best_shuffled=%.4f" % max(x[0] for x in shuffled), "shuffled=" + per(x[0] for x in shuffled))
    line("true answer", "R=%.4f" % truth)
    # section 5
    share = np.mean([x[1] for x in all_d], axis=0)
    t = true(first)
    change = np.abs(t["up"] - t["none"])[:, 1] / t["none"].sum(axis=1)
    edges = sample.tools.grid.FINE["eavail"]
    for k in range(7):
        emit("B", target, "E_avail %g-%g" % (edges[k], edges[k + 1]), "with=%.4f" % (t["none"][k, 1] / t["none"][k].sum()), "true_change=%.4f" % change[k], "found: signs=%.3f" % share[k],
             "none=%.3f" % plain_bins[k], "shuffled=%.3f" % np.mean([x[1][k] for x in shuffled]), "true answer=%.3f" % truth_bins[k],
             "hardly any change to find" if change[k] < SMALL_CHANGE else "below %.2f" % LIMIT if share[k] < LIMIT else "")
    for inputs in sorted({k[2] for k in got if k[0] == target and (k[2].startswith("only ") or k[2] == "both sets")}):
        line(inputs, "R=%.4f" % r(first, inputs)[0], "explains only")
    for n in (3, 10):
        line("signs, %d iterations" % n, "R=%.4f" % r(first, "signs", n)[0], "explains only")
    line("signs, first division", "R=%.4f" % values[0])
    if target == "pion":
        for p in PARTS:
            line("only events changed: " + p, "R=%.4f" % r(first, "signs", prefix=p + ":")[0])
    flag, d, w = sample.flag[target], sample.detected, sample.w_truth
    line("detected", "with=%.4f" % (w[flag & d].sum() / w[flag].sum()), "without=%.4f" % (w[~flag & d].sum() / w[~flag].sum()))
    for name, a, b, left in appears(sample, target):
        emit("A", target, name, "with=%.4f" % a, "without=%.4f" % b, "left_out=%.4f" % left)
    for k in SETS:
        rms = {}
        for inputs in ("signs", "none"):
            base = got[target, first, inputs, "none", ITERATIONS][1][k]
            pulls = np.stack([np.divide(got[target, first, inputs, c, ITERATIONS][1][k] - base, base * sample.tools.sigma[k], out=np.zeros(base.size), where=base > 0) for c in ("up", "down")])
            rms[inputs] = np.sqrt((pulls ** 2).mean())
            i = np.unravel_index(np.abs(pulls).argmax(), pulls.shape)[1]
            emit("D", target, k, inputs, "rms=%.4f" % rms[inputs], "largest=%.3f" % np.abs(pulls).max(), "in=" + sample.tools.names[k][i])
        if rms["signs"] > DAMAGE and rms["signs"] > rms["none"]:
            emit("D", target, k, "NAMED: step 3 must judge it")


def appears(sample, target):
    """(sign, how often it appears with the target, without it, share left out) for detected events; those without are weighted to the others' measured
    fine cells, and cells that lack one of the two kinds are left out"""
    d = np.flatnonzero(sample.detected)
    fine = sample.tools.grid.fine_index(sample.measured[d].astype(float))
    d, fine = d[fine >= 0], fine[fine >= 0]
    w, flag, n = sample.w_reco[d], sample.flag[target][d], sample.n_fine
    a, b = np.bincount(fine[flag], w[flag], n), np.bincount(fine[~flag], w[~flag], n)
    ok = (a > 0) & (b > 0)
    for name in sample.sets[target]:
        there = sample.sign[name][d] >= 0 if name in SCORES else sample.sign[name][d] > 0
        x, y = np.bincount(fine[flag & there], w[flag & there], n), np.bincount(fine[~flag & there], w[~flag & there], n)
        yield name, x[ok].sum() / a[ok].sum(), (a[ok] * y[ok] / b[ok]).sum() / a[ok].sum(), 1 - a[ok].sum() / a.sum()


# ---- made-up events (control 5); the same generator as in tryout/toy.py

def made_up(n=N_MADE_UP, with_=.45, without=.05, seed=7):
    rng = np.random.default_rng(seed)
    pt, pz = np.clip(rng.gamma(2.2, .22, n), .001, 4.4), np.clip(1.5 + rng.gamma(1.6, 2.6, n), 1.5, 59)
    q3 = np.clip(rng.gamma(1.7, .75, n) + .05, .05, 60)
    W = np.clip(.94 + rng.gamma(1.3, .55, n) * np.minimum(1, q3 / 1.2), .8, 20)
    ea = np.clip(q3 * rng.beta(1.6, 2.6, n) * np.where(W > 1.2, 1.2, .5), .0005, 90)
    flag = rng.random(n) < np.clip(1 / (1 + np.exp(-(W - 1.25) / .12)), .03, .985)
    t = np.stack([pt, pz, ea, q3, W], 1)
    m = t * (1 + rng.normal(size=(n, 5)) * [.05, .06, .25, .18, 0]) + rng.normal(size=(n, 5)) * [0, 0, .03, 0, .15]
    m[:, 2:4], m[:, 4] = np.abs(m[:, 2:4]), np.clip(m[:, 4], .5, None)
    detected = rng.random(n) < np.clip(.75 - .12 * flag - .02 * q3, .2, .9)
    w = np.exp(.35 * rng.normal(size=n) - .06) * (1 + np.exp(-((q3 - .35) / .25) ** 2)) * np.where(flag, .85, 1)
    sign = np.where(rng.random(n) < np.where(flag, with_, without), 1., 0.)
    return {"true": t.astype(np.float32), "measured": np.where(detected[:, None], m, -9999.).astype(np.float32), "detected": detected, "w_truth": w,
            "w_reco": np.where(detected, w * np.clip(1 + .05 * rng.normal(size=n), .7, 1.3), 0), "pion": flag, "signs_pion": np.array(["made_up"]),
            "made_up": np.where(detected, sign, -1.), "mc_run": np.arange(n) // 6000, "mc_subrun": np.arange(n) // 150 % 40}


def control_5(tools, workers, emit, n=N_MADE_UP):
    sample = Sample(tools, made_up(n))
    sample.make_groups("pion")
    first, inputs = DIVISIONS[0], ("true answer", "signs", "none", "shuffled 1")
    got = unfold_all(sample, [("pion", first, i, c, ITERATIONS) for i in inputs for c in ("none", "up", "down")], workers)
    data = sample.parts(first)[1]
    true = {c: sample.cells("pion", (sample.w_truth * sample.data_weight("pion", first, c))[data], data) for c in ("none", "up", "down")}
    r = {i: recovered({c: got["pion", first, i, c, ITERATIONS][0] for c in true}, true)[0] for i in inputs}
    emit("K", "5", *["%s=%.4f" % x for x in r.items()])
    if not (r["true answer"] >= TRUTH and abs(r["shuffled 1"] - r["none"]) < ABOVE_CHANCE and max(r["none"], r["shuffled 1"]) < r["signs"] < r["true answer"]):
        raise Stop("control 5: the made-up events don't give what they should")


def run(events, carried, out, workers=10, threads=6, n_made_up=N_MADE_UP, log=print):
    t0 = time.monotonic()
    say = lambda what: log("%s, %d s" % (what, time.monotonic() - t0))
    with open(out, "x", encoding="utf-8") as fh:
        def emit(*fields):
            fh.write("\t".join(str(f) for f in fields) + "\n")
            fh.flush()

        emit("== PP-FIT v1")
        kept, rc = [], 0
        try:
            import lightgbm
            if lightgbm.__version__ != LIGHTGBM:
                raise Stop("LightGBM %s, not %s" % (lightgbm.__version__, LIGHTGBM))
            tools = Tools(carried, threads)
            with np.load(events) as f:
                ev = {k: f[k] for k in f.files}
            letter = str(ev["definition"])
            sample = Sample(tools, ev)
            half = sample.half(DIVISIONS[0])
            emit("N", "events=%d" % half.size, "detected=%d" % sample.detected.sum(), "blocks=%d" % sample.n_blocks, "simulation=%d" % half.sum(), "data=%d" % (~half).sum(), "definition=" + letter)
            with tools.settings():
                control_5(tools, workers, emit, n_made_up)
                say("control 5")
                for t in TARGETS:
                    if not sample.sets[t]:
                        kept.append(("O", t, "NO VERDICT: none of its branches is filled"))
                        continue
                    sample.make_groups(t)
                    todo = tasks(sample, t)
                    got = unfold_all(sample, todo, workers)
                    say("%s: %d unfoldings" % (t, len(todo)))
                    judge(sample, t, got, lambda *f: kept.append(f), letter)
            different = {repr(sorted((k, v) for k, v in p.items())) for three in tools.used for p in three}
            emit("K", "1, 3, 4, 5", "passed", "loops=%d" % len(tools.used), "settings=%d" % len(different))
            for f in kept:
                emit(*f)
        except Exception as exc:
            emit("# stopped: nothing is read. %s: %s" % (type(exc).__name__, " ".join(str(exc).split())[:300]))
            rc = 1
        emit("== PP-FIT-END rc=%d" % rc)
    say("rc=%d" % rc)
    return rc


def main(argv):
    need = {"--carried", "--events", "--out"}
    args = dict(zip(argv[0::2], argv[1::2]))
    if len(argv) % 2 or not need <= set(args) <= need | {"--workers", "--threads"}:
        print("usage: pp_fit.py --events X --carried X --out X [--workers N] [--threads N]", file=sys.stderr)
        return 2
    return run(args["--events"], args["--carried"], args["--out"], int(args.get("--workers", 10)), int(args.get("--threads", 6)))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
