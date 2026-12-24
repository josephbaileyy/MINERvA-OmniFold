"""The small proton run, program 2: does the count of proton candidates tell the first fit something that the five measured
quantities don't? (RULE.md of tier3-design; the section numbers below are its sections.)

    python3 -I -B pn_fit.py --events EVENTS.npz --carried DIR --out OUT.txt        (root_6_28: numpy and LightGBM 4.6.0, no uproot)

EVENTS.npz is pn_read.py's. Under --carried: bins.tsv and four modules of nd-unfolding/ that are used unchanged (the regressor, its
settings and what they import, the fine grid). Order: the controls (section 7), the cuts (first half), the errors (second
half), the outcome (section 5). The results are written only if every control passed. Exit code: 0 done, 1 stopped, 2 usage.
"""
import datetime
import hashlib
import os
import sys
import time
import warnings

import numpy as np

warnings.filterwarnings("ignore", message="Degrees of freedom <= 0")                # bins without an event in any drawing
warnings.filterwarnings("ignore", message="X does not have valid feature names")     # the fits get plain arrays

BINS_SHA = "a44b2fcfbdca3ad9f6f0228cb23c63e29d549f5c490d0a1df6945bb36d9e2f45"
MAP_SHA = "930326a3a7c0852d4047b5468d8ea3b63d046b896e4a4de1557e29f95102e18c"        # fine_map_int32le.bin, the committed map
N_SIGNAL = 471121                       # selected signal events of 1B
LIGHTGBM = "4.6.0"
SEED, THREADS = 42, 16
SETS = {"cells16": 16, "eavail_W": 42, "eavail_q3": 34}
AXES = ("pt", "pz", "eavail", "q3", "W")
SIM5 = ("sim", "sim_pz", "sim_eavail", "sim_q3", "sim_W")
TRUE5 = ("MC", "MC_pz", "MC_eavail", "MC_q3", "MC_W")
LEAD, SEC, SEC_PION = "MasterAnaDev_proton_score1", "MasterAnaDev_sec_protons_proton_scores1", "MasterAnaDev_sec_protons_pion_scores1"
LEAD_PDG, SEC_PDG = "proton_prong_PDG", "sec_protons_prong_PDG"
CUTS = tuple(i / 10 for i in range(10))
VERSIONS = ("full", "one_or_none")
FACTOR = 1.3
LIMIT_E, LIMIT_BETTER, NOTHING, STAT = 0.90, 0.95, 0.2, 0.25
GROUPS, DRAWINGS, MIN_BLOCKS = 100, 200, 100
SHUFFLES, SHUFFLES_1 = tuple(range(1, 21)), tuple(range(101, 121))
N_MADE_UP = 60000


class Stop(Exception):
    """a control failed: nothing is read"""


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


# ---- the carried files

class Tools:
    """The regressor, the fine grid and the bins, from the carried files."""

    def __init__(self, folder):
        sys.path.insert(0, folder)
        import omnifold_nn_core
        import s5c_unfold
        import s5p_stage1_inspect
        self.core, self.grid = omnifold_nn_core, s5p_stage1_inspect
        self.settings = s5c_unfold.config_params("deterministic", THREADS)
        path = os.path.join(folder, "bins.tsv")
        if sha(path) != BINS_SHA:
            raise Stop("control 6: bins.tsv has another sha256")
        self.read_bins(path)
        if hashlib.sha256(self.label["cells16"].astype("<i4").tobytes()).hexdigest() != MAP_SHA:
            raise Stop("control 6: the sixteen cells of bins.tsv aren't the committed map")

    def read_bins(self, path):
        """self.label[set]: the bin of each fine cell, -1 for none; self.sigma[set], self.names[set]"""
        fine = [np.asarray(self.grid.FINE[a]) for a in AXES]
        corner = np.meshgrid(*[e[:-1] for e in fine], indexing="ij")
        corner = [c.ravel() for c in corner]                        # the lower edges of each fine cell, C order as fine_index
        with open(path, encoding="utf-8") as fh:
            head, *rows = [line.split("\t") for line in fh.read().splitlines()]
        if head != ["set", "bin"] + [a + e for a in ("pt", "pz", "eavail", "q3", "W") for e in ("_lo", "_hi")] + ["rel_sigma"]:
            raise Stop("control 6: bins.tsv has other columns")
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
                        raise Stop("control 6: %s %s has an edge that isn't one of the fine grid" % (s, r[1]))
                    inside &= (corner[a] >= lo) & (corner[a] < hi)
                if not inside.any() or (label[inside] >= 0).any():
                    raise Stop("control 6: %s %s is empty or overlaps" % (s, r[1]))
                label[inside] = k
            self.label[s], self.names[s] = label, [r[1] for r in mine]
            self.sigma[s] = np.array([float(r[12]) for r in mine])
            if len(mine) != n or not (self.sigma[s] > 0).all():
                raise Stop("control 6: %s has %d bins, or an uncertainty that isn't positive" % (s, len(mine)))
        if len(rows) != sum(SETS.values()):
            raise Stop("control 6: bins.tsv has other rows")

    def fit(self, x, target, weight):
        est = self.core.make_estimators("lgbm", x.shape[1], seed=SEED)[2]
        est.set_params(**self.settings)
        return est.fit(x, target, sample_weight=weight)


# ---- events, weights, counts

def more_protons(tools, protons, w_truth, fine):
    """the weight of "more protons" for each row: FACTOR ** protons, scaled so that every fine cell keeps its total; 1 outside the grid"""
    ok, n = fine >= 0, tools.label["cells16"].size
    raw = FACTOR ** protons.astype(float)
    before = np.bincount(fine[ok], w_truth[ok], n)
    after = np.bincount(fine[ok], (w_truth * raw)[ok], n)
    filled = np.bincount(fine[ok], minlength=n) > 0
    if (before[filled] <= 0).any() or (after[filled] <= 0).any():
        raise Stop("control 3: a fine cell has no positive total")
    out = np.ones(raw.size)
    out[ok] = raw[ok] * (before[fine[ok]] / after[fine[ok]])
    now = np.bincount(fine[ok], (w_truth * out)[ok], n)
    if (np.abs(now[filled] / before[filled] - 1) > 1e-9).any():
        raise Stop("control 3: a fine cell changed its total")
    return out


def counts(ev, cut):
    """{version: count} of the selected signal events (section 2)"""
    lead = ev[LEAD] > cut
    row = np.repeat(np.arange(lead.size), ev["n_secondary"])
    sec = np.bincount(row[(ev[SEC] > cut) & (ev[SEC] > ev[SEC_PION])], minlength=lead.size)
    return {"full": np.minimum(lead + sec, 3).astype(float), "one_or_none": lead.astype(float)}


class Sample:
    """The selected signal events inside the grid, sorted by run, subrun and event, with everything the fits need."""

    def __init__(self, tools, ev):
        ok = ev["sim_pass"].astype(bool)
        true = tools.grid.fine_index(np.stack([ev[b].astype(float) for b in TRUE5], axis=1))
        x = np.stack([ev[b][ok].astype(float) for b in SIM5], axis=1)
        inside = tools.grid.fine_index(x) >= 0
        order = np.lexsort([ev[b][ok] for b in ("mc_nthEvtInFile", "mc_subrun", "mc_run")])
        self.row = order[inside[order]]                              # rows among the selected signal events
        self.n_selected, self.n_outside = int(ok.sum()), int((~inside).sum())
        self.x, self.w_fit, self.w_truth = x[self.row], ev["w_reco"][ok][self.row].astype(float), ev["w_truth"][ok][self.row].astype(float)
        self.fine_true, self.fine_sim = true[ok][self.row], tools.grid.fine_index(self.x)
        if not ((self.w_truth >= 0).all() and (self.w_fit >= 0).all()):
            raise Stop("control 1: a selected event has a negative or undefined weight")
        self.stored, self.above = ev["stored_protons"][ok][self.row], ev["MC_nproton"][ok][self.row]
        w = ev["w_truth"].astype(float)
        self.target = {"stored": more_protons(tools, ev["stored_protons"], w, true)[ok][self.row],
                       "MC_nproton": more_protons(tools, ev["MC_nproton"], w, true)[ok][self.row],
                       "none": np.ones(self.row.size)}
        self.count = {c: {v: k[self.row] for v, k in counts(ev, c).items()} for c in CUTS}
        self.bins = {s: np.where(self.fine_true >= 0, tools.label[s][self.fine_true], -1) for s in SETS}
        run, sub = ev["mc_run"][ok][self.row], ev["mc_subrun"][ok][self.row]
        new = np.r_[True, (run[1:] != run[:-1]) | (sub[1:] != sub[:-1])]
        self.block = np.cumsum(new) - 1
        self.n_blocks = int(self.block[-1]) + 1
        if self.n_blocks < MIN_BLOCKS:
            raise Stop("section 9: %d blocks are too few" % self.n_blocks)
        part = self.block % 4
        self.parts = {"q1": np.flatnonzero(part == 0), "q2": np.flatnonzero(part == 1), "h1": np.flatnonzero(part < 2), "h2": np.flatnonzero(part >= 2)}


# ---- fits, errors, shufflings (section 9)

class Study:
    """One training part, one measuring part, one target."""

    def __init__(self, tools, sample, train, measure, target):
        self.tools, self.s, self.target = tools, sample, sample.target[target]
        self.train, self.measure = sample.parts[train], sample.parts[measure]
        self.w = sample.w_truth[self.measure]
        self.blocks, self.block = np.unique(sample.block[self.measure], return_inverse=True)
        self.label = {s: sample.bins[s][self.measure] for s in SETS}
        self.left_out = {s: [n for k, n in enumerate(tools.names[s]) if not (self.label[s] == k).any()] for s in SETS}
        if any(len(self.left_out[s]) == SETS[s] for s in SETS):
            raise Stop("a set has no filled bin")
        pred_train, self.plain = self.predict(None, both=True)
        self.groups = [self.split(pred_train), self.split(self.plain)]

    @staticmethod
    def split(pred):
        return np.array_split(np.argsort(pred, kind="stable"), GROUPS)

    def predict(self, count, both=False):
        x = self.s.x if count is None else np.column_stack([self.s.x, count])
        est = self.tools.fit(x[self.train], self.target[self.train], self.s.w_fit[self.train])
        out = est.predict(x[self.measure])
        return (est.predict(x[self.train]), out) if both else out

    def shuffled(self, count, seed, some=None):
        """the counts exchanged inside the 100 groups of equal predicted weight; with ``some`` only among those events"""
        rng, out = np.random.default_rng(seed), count.copy()
        for part, groups in zip((self.train, self.measure), self.groups):
            if some is not None:
                order = np.concatenate(groups)
                groups = np.array_split(order[some[part][order]], GROUPS)
            for g in groups:
                out[part[g]] = rng.permutation(count[part[g]])
        return out

    def sums(self, pred):
        """{set: (block x bin sums of w * (predicted - true weight), of w)}"""
        out, diff = {}, self.w * (pred - self.target[self.measure])
        for s, n in SETS.items():
            ok = self.label[s] >= 0
            at = self.block[ok] * n + self.label[s][ok]
            out[s] = tuple(np.bincount(at, v[ok], self.blocks.size * n).reshape(-1, n) for v in (diff, self.w))
        return out

    def d(self, sums, times=None):
        """{set: (drawings x bins) mean of (predicted - true weight), in units of the uncertainty}; a bin without an event is nan"""
        out = {}
        for s, (a, b) in sums.items():
            t = np.ones((1, self.blocks.size)) if times is None else times
            num, den = t @ a, t @ b
            with np.errstate(invalid="ignore", divide="ignore"):
                out[s] = np.where(den > 0, num / np.where(den > 0, den, 1), np.nan) / self.tools.sigma[s]
        return out

    @staticmethod
    def rms(d):
        """(drawings x sets) root mean square over the bins"""
        return np.stack([np.sqrt(np.nanmean(d[s] ** 2, axis=1)) for s in SETS], axis=1)

    def error(self, pred, times=None):
        return self.rms(self.d(self.sums(pred), times))

    def draw(self):
        rng, n = np.random.default_rng(201), self.blocks.size
        return np.stack([np.bincount(rng.integers(0, n, n), minlength=n) for _ in range(DRAWINGS)]).astype(float)


def gmean(e):
    """the geometric mean over the three sets: "the error" of sections 3 and 4"""
    return np.exp(np.log(e).mean(axis=-1))


class Tried:
    """One count: its errors and those of its 20 shufflings."""

    def __init__(self, study, count, draw=False):
        self.pred = study.predict(count)
        self.shuffles = [study.predict(study.shuffled(count, seed)) for seed in SHUFFLES]
        self.sets = study.error(self.pred)[0]
        self.sets_shuffled = np.concatenate([study.error(p) for p in self.shuffles])
        self.error, self.errors_shuffled = gmean(self.sets), gmean(self.sets_shuffled)
        self.E_sets = self.sets / np.exp(np.log(self.sets_shuffled).mean(axis=0))
        self.E = self.error / np.exp(np.log(self.errors_shuffled).mean())
        self.passed = bool(self.E <= LIMIT_E and self.error < self.errors_shuffled.min())
        if draw:
            times = study.draw()
            d = study.d(study.sums(self.pred), times)
            one = study.d(study.sums(self.pred))
            self.sd = {s: np.nanstd(d[s], axis=0) for s in SETS}
            self.stat = np.array([np.nansum(np.nanvar(d[s], axis=0)) / np.nansum(one[s][0] ** 2) for s in SETS])
            self.decidable = bool((self.stat > STAT).sum() < 2)
            shuffled = np.stack([np.log(gmean(study.error(p, times))) for p in self.shuffles])
            self.E_drawn = gmean(study.rms(d)) / np.exp(shuffled.mean(axis=0))


def choose_cut(study, version):
    """(cut or None, {cut: Tried or None}): the lowest cut whose E is at most 1.01 times the smallest (section 9)"""
    tried = {}
    for c in CUTS:
        n = study.s.count[c][version]
        used = n[np.concatenate([study.train, study.measure])]
        tried[c] = None if (used == used[0]).all() else Tried(study, n)
    left = {c: t.E for c, t in tried.items() if t is not None}
    best = min(left.values()) if left else None
    return (min(c for c, e in left.items() if e <= 1.01 * best) if left else None), tried


def two_from_one(study, full, one, count):
    """section 4: (better, ratio, the errors of the 20 shufflings among the events with a candidate)"""
    some = count >= 1
    errors = np.array([gmean(study.error(study.predict(study.shuffled(count, seed, some)))[0]) for seed in SHUFFLES_1])
    ratio = full.error / one.error
    return bool(ratio <= LIMIT_BETTER and full.error < errors.min()), ratio, errors


def outcome(full, one, better, plain_sets, truth_E):
    """section 5. full, one: (passed, decidable); better: None if "a proton or none" has no cut left"""
    if (np.asarray(plain_sets) < NOTHING).all():
        return "NOT JUDGED: hardly anything to repair; the director decides"
    if truth_E > LIMIT_E:
        return "NOT JUDGED: even the stored protons don't help; the director decides"
    open_ = [n for n, (p, d) in zip(VERSIONS, (full, one)) if not p and not d]
    if not full[0] and not one[0] and open_:
        return "NOT DECIDED: " + ", ".join(open_) + "; the director decides"
    note = " (not decided, read as no: %s)" % ", ".join(open_) if open_ else ""
    if full[0]:
        if better is None:
            return "NOT JUDGED: nothing to compare the full count with; the director decides"
        if better:
            return "FULL COUNT" + note
        if one[0]:
            return "A PROTON OR NONE: this input can't tell one proton from two" + note
        return "FULL COUNT, not shown to tell two protons from one" + note
    return ("A PROTON OR NONE: this input can't tell one proton from two" if one[0] else "THE COUNT IS OUT") + note


# ---- made-up events (control 4)

def made_up(seed, reacts, n=N_MADE_UP, candidates="perfect"):
    """Events in the form of EVENTS.npz. ``reacts``: how much each stored proton lowers the measured E_avail and W at the same true values."""
    rng = np.random.default_rng(seed)
    true = np.stack([rng.uniform(0.1, 1.4, n), rng.uniform(2, 15, n), rng.uniform(0.0, 1.45, n), rng.uniform(0.1, 1.9, n), rng.uniform(1.0, 2.9, n)], 1)
    # four protons are possible, each with the probability 0.1 + 0.3 (W - 1), so that the scaling differs from cell to cell. The true W is
    # drawn from 1 to 2.9, so the probability stays between 0.10 and 0.67; it would pass 1 above W = 4, which never comes up
    protons = rng.binomial(4, 0.1 + 0.3 * (true[:, 4] - 1))
    sim = true * (1 + rng.normal(0, 0.1, (n, 5)))
    sim[:, 2] = np.clip(sim[:, 2] - reacts * (protons - 1.5) * 0.25, 0, None)
    sim[:, 4] = np.clip(sim[:, 4] - reacts * (protons - 1.5) * 0.15, 0, None)
    seen = {"perfect": protons, "nothing": rng.permutation(protons), "one_or_none": np.where(protons > 0, 1 + rng.binomial(2, 0.4, n), 0)}[candidates]
    seen = np.minimum(seen, 3)
    ev = dict(zip(TRUE5, true.T))
    ev.update(zip(SIM5, sim.T))
    ev.update(mc_run=np.arange(n) // 6000, mc_subrun=np.arange(n) // 150 % 40, mc_nthEvtInFile=np.arange(n), sim_pass=np.ones(n, bool),
              w_reco=np.ones(n), w_truth=np.ones(n), stored_protons=protons, MC_nproton=protons, no_particle=np.zeros(n, bool),
              n_secondary=np.maximum(seen - 1, 0))
    ev[LEAD] = np.where(seen > 0, 0.95, -9999.0)
    ev[SEC] = np.full(ev["n_secondary"].sum(), 0.95)
    ev[SEC_PION] = np.full(ev["n_secondary"].sum(), 0.05)
    return ev


def control_4(tools, emit):
    """Counts with a known answer. Every cut gives the same count here, so the cut 0 is used without a choice."""
    def tried(reacts, candidates):
        sample = Sample(tools, made_up(7, reacts, candidates=candidates))
        study = Study(tools, sample, "h1", "h2", "stored")
        return study, {v: Tried(study, sample.count[0.0][v]) for v in VERSIONS}
    wrong = []
    _, none = tried(1, "nothing")
    study, perfect = tried(1, "perfect")
    emit("K", "4", "without news", "E=%.4f" % none["full"].E, "perfect", "E=%.4f" % perfect["full"].E)
    if not 0.97 <= none["full"].E <= 1.03 or none["full"].passed:
        wrong.append("a count without news")
    if not perfect["full"].passed:
        wrong.append("a perfect count")
    study, one = tried(1, "one_or_none")
    better, ratio, _ = two_from_one(study, one["full"], one["one_or_none"], study.s.count[0.0]["full"])
    emit("K", "4", "only a proton or none", "ratio=%.4f" % ratio, "better=%s" % better)
    if better:
        wrong.append("a count that only knows a proton or none")
    _, deaf = tried(0, "perfect")
    emit("K", "4", "no reaction", "E=%.4f" % deaf["full"].E)
    if not deaf["full"].E > LIMIT_E:
        wrong.append("a detector that doesn't react")
    if wrong:
        raise Stop("control 4: " + ", ".join(wrong))


# ---- what is printed besides (section 6)

def cross(a, b):
    """events with 0, 1, 2, 3+ of a (rows) against 0, 1, 2, 3+ of b"""
    return np.bincount(np.minimum(a, 3).astype(int) * 4 + np.minimum(b, 3).astype(int), minlength=16).reshape(4, 4)


def true_protons(ev, sample, cut):
    """(counted leading candidates, true protons among them, counted secondary ones, true protons among them)"""
    here = np.zeros(sample.n_selected, bool)
    here[sample.row] = True
    lead = here & (ev[LEAD] > cut)
    sec = np.repeat(here, ev["n_secondary"]) & (ev[SEC] > cut) & (ev[SEC] > ev[SEC_PION])
    return tuple(int(x.sum()) for x in (lead, lead & (ev[LEAD_PDG] == 2212), sec, sec & (ev[SEC_PDG] == 2212)))


def two_or_more(study, count):
    """How often two or more are counted (section 4): ((fraction for 2+ true protons, for exactly 1, share of the 2+ events left out),
    the standard errors of the two fractions). Weights are w_truth. The events with exactly 1 are weighted to the others' measured fine
    cells; cells without both kinds are left out. Errors from the drawings."""
    s, m = study.s, study.measure
    _, cell = np.unique(s.fine_sim[m], return_inverse=True)
    seen, above, n = count[m] >= 2, s.above[m], int(cell.max()) + 1

    def both(times):
        w = study.w * times
        two, one = (np.bincount(cell[k], w[k], n) for k in (above >= 2, above == 1))
        two_seen, one_seen = (np.bincount(cell[k & seen], w[k & seen], n) for k in (above >= 2, above == 1))
        ok = (two > 0) & (one > 0)
        if not ok.any():
            return np.nan, np.nan, np.nan
        return two_seen[ok].sum() / two[ok].sum(), (two[ok] * one_seen[ok] / one[ok]).sum() / two[ok].sum(), two[~ok].sum() / two.sum()

    drawn = np.array([both(t[study.block]) for t in study.draw()])
    return both(np.ones(m.size)), tuple(np.nanstd(drawn, axis=0)[:2])


def bin_table(study, tried):
    """a line per bin: events, uncertainty, then for each fit d, its statistical error and the mean of (predicted weight - 1)"""
    for s, n in SETS.items():
        k, ok = study.label[s], study.label[s] >= 0
        events, w = np.bincount(k[ok], minlength=n), np.bincount(k[ok], study.w[ok], n)
        cols = []
        for pred, sd in tried:
            d = study.d(study.sums(pred))[s][0]
            with np.errstate(invalid="ignore", divide="ignore"):
                cols.append((d, sd[s], np.bincount(k[ok], (study.w * (pred - 1))[ok], n) / w))
        for i, name in enumerate(study.tools.names[s]):
            yield [s, name, "n=%d" % events[i], "rel_sigma=%.4g" % study.tools.sigma[s][i]] + ["%.4g/%.2g/%.4g" % (d[i], e[i], p[i]) for d, e, p in cols]


def three(v):
    return ",".join("%.4f" % x for x in v)


def judge(tools, ev, sample, emit, log):
    """sections 2 to 6: every line goes to emit, which keeps them until the end"""
    choice, final = Study(tools, sample, "q1", "q2", "stored"), Study(tools, sample, "h1", "h2", "stored")
    emit("N", "selected=%d" % sample.n_selected, "outside_the_grid=%d" % sample.n_outside, "blocks=%d" % sample.n_blocks,
         *["%s=%d" % (p, i.size) for p, i in sample.parts.items()], "no_true_cell=%d" % (sample.fine_true < 0).sum(),
         "no_stored_particle=%d" % ev["no_particle"][ev["sim_pass"].astype(bool)].sum())
    for s in SETS:
        emit("N", s, "bins_without_an_event=" + (",".join(final.left_out[s]) or "none"))
    for name, a, b in [("stored protons / MC_nproton", sample.stored, sample.above)] + \
            [("candidates / MC_nproton, cut %.1f" % c, sample.count[c]["full"], sample.above) for c in CUTS]:
        emit("T", name, *[",".join(map(str, row)) for row in cross(a, b)])
    if LEAD_PDG in ev and SEC_PDG in ev:
        for c in CUTS:
            emit("T", "true protons, cut %.1f" % c, "lead=%d true=%d secondary=%d true=%d" % true_protons(ev, sample, c))
    else:
        emit("T", "true protons", "left out: no PDG list")
    cut, tried = {}, {}
    for v in VERSIONS:
        cut[v], by_cut = choose_cut(choice, v)
        for c, t in by_cut.items():
            emit("C", v, "cut=%.1f" % c, "left out: the same count everywhere" if t is None else "E=%.4f sets=%s" % (t.E, three(t.E_sets)))
        emit("C", v, "chosen=%s" % cut[v], "a higher cut wasn't tried" if cut[v] == CUTS[-1] else "")
        log("cut " + v)
    plain = final.error(final.plain)[0]
    emit("E", "no count", "error=%.4f" % gmean(plain), "sets=%s" % three(plain))
    count = {v: None if c is None else sample.count[c][v] for v, c in cut.items()}
    for v, n in count.items():
        tried[v] = None if n is None else Tried(final, n, draw=True)
        if n is None:
            emit("E", v, "no cut left: not passed")
            continue
        t = tried[v]
        emit("E", v, "E=%.4f" % t.E, "sets=%s" % three(t.E_sets), "error=%.4f" % t.error, "errors=%s" % three(t.sets),
             "smallest_shuffled=%.4f" % t.errors_shuffled.min(), "passed=%s" % t.passed, "stat=%s" % three(t.stat), "decidable=%s" % t.decidable)
        emit("E", v, "E_drawn", "mean=%.4f sd=%.4f p16=%.4f p84=%.4f" % (t.E_drawn.mean(), t.E_drawn.std(), *np.percentile(t.E_drawn, (16, 84))))
        log("errors " + v)
    better = None                                                   # nothing to compare with
    if count["full"] is not None:
        if tried["one_or_none"] is not None:
            better, ratio, errors = two_from_one(final, tried["full"], tried["one_or_none"], count["full"])
            emit("B", "full / one_or_none", "ratio=%.4f" % ratio, "error=%.4f" % tried["full"].error, "smallest_shuffled=%.4f" % errors.min(), "better=%s" % better)
        frac, se = two_or_more(final, count["full"])
        emit("B", "two or more counted", "of 2+ true=%.4f+-%.4f" % (frac[0], se[0]), "of 1 true=%.4f+-%.4f" % (frac[1], se[1]), "2+ left out=%.4f" % frac[2])
    log("two from one")
    truth = Tried(final, sample.stored.astype(float))
    emit("E", "stored protons as the count", "E=%.4f" % truth.E, "sets=%s" % three(truth.E_sets), "error=%.4f" % truth.error)
    other = Study(tools, sample, "h1", "h2", "MC_nproton")
    for v, n in count.items():
        if n is not None:
            t = Tried(other, n)
            emit("E", v + ", MC_nproton in the weight", "E=%.4f" % t.E, "sets=%s" % three(t.E_sets), "no rule")
    shown = [t for t in tried.values() if t is not None]
    none = {s: np.full(n, np.nan) for s, n in SETS.items()}
    emit("D", "set", "bin", "events", "rel_sigma", *["%s: d/sd/mean(pred-1)" % n for n in ["no count"] + [v for v in VERSIONS if tried[v] is not None]])
    for line in bin_table(final, [(final.plain, none)] + [(t.pred, t.sd) for t in shown]):
        emit("D", *line)
    emit("O", outcome(*[(t.passed, t.decidable) if t is not None else (False, True) for t in tried.values()], better, plain, truth.E))


def run(events, carried, out, n_signal=N_SIGNAL, log=print):
    t0 = time.monotonic()

    def say(what):
        log("%s, %d s" % (what, time.monotonic() - t0))

    with open(out, "x", encoding="utf-8") as fh:       # never over an existing file
        def emit(*fields):
            fh.write("\t".join(str(f) for f in fields) + "\n")
            fh.flush()

        emit("== PN-FIT v1 %s" % datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
        kept, rc = [], 0
        try:
            import lightgbm
            emit("K", "7", "lightgbm=" + lightgbm.__version__)
            if lightgbm.__version__ != LIGHTGBM:
                raise Stop("control 7: another LightGBM")
            tools = Tools(carried)
            emit("K", "6", "bins.tsv and the sixteen cells")
            with np.load(events) as f:
                ev = {k: f[k] for k in f.files}
            ok = ev["sim_pass"].astype(bool)
            if ok.sum() != n_signal:
                raise Stop("control 1: %d selected signal events, not %d" % (ok.sum(), n_signal))
            if ev["no_particle"][ok].mean() >= 1e-3:
                raise Stop("control 2: too many selected events without a stored particle")
            sample = Sample(tools, ev)
            emit("K", "1, 2, 3", "events, stored particles, every fine cell keeps its total")
            still = Study(tools, sample, "h1", "h2", "none")
            most = max(np.nanmax(np.abs(d)) for d in still.d(still.sums(still.plain)).values())
            emit("K", "5", "largest error without a change=%.3g" % most)
            if not most < 1e-6:
                raise Stop("control 5: an error without a change of the truth")
            say("controls 1, 2, 3, 5, 6, 7")
            control_4(tools, emit)
            say("control 4")
            judge(tools, ev, sample, lambda *f: kept.append(f), say)
            for f in kept:
                emit(*f)
        except Stop as exc:
            emit("# stopped: nothing is read. %s" % exc)
            rc = 1
        except Exception as exc:
            emit("# stopped: nothing is read. %s: %s" % (type(exc).__name__, " ".join(str(exc).split())[:300]))
            rc = 1
        emit("== PN-FIT-END rc=%d" % rc)
    say("rc=%d" % rc)
    return rc


def main(argv):
    names = ["--carried", "--events", "--out"]
    args = dict(zip(argv[0::2], argv[1::2]))
    if len(argv) != 6 or sorted(args) != names:
        print("usage: pn_fit.py " + " ".join(n + " X" for n in names), file=sys.stderr)
        return 2
    return run(args["--events"], args["--carried"], args["--out"])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
