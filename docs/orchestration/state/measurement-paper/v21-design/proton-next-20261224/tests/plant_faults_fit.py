"""Plant one fault at a time in a private copy of pn_fit.py and run its fast tests (Fast, Whole); one nobody catches is SURVIVED.
    python3 -B tests/plant_faults_fit.py [<how many at once> [<numbers by comma>]]"""
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[5]
F = [
    ("if sha(path) != BINS_SHA:", "if False:"),
    ("if hashlib.sha256(self.label", "if False and hashlib.sha256(self.label"),
    ("(corner[a] < hi)", "(corner[a] <= hi)"),
    ("if not inside.any() or (label[inside] >= 0).any():", "if not inside.any():"),
    ("if len(mine) != n or not (self.sigma[s] > 0).all():", "if len(mine) != n:"),
    ("if len(mine) != n or not", "if not"),
    ("if lo not in fine[a] or hi not in fine[a] or not lo < hi:", "if False:"),
    ("if len(rows) != sum(SETS.values()):", "if False:"),
    ("raw = FACTOR ** protons", "raw = 1 + FACTOR * protons"),
    ("before = np.bincount(fine[ok], w_truth[ok], n)", "before = np.bincount(fine[ok], minlength=n).astype(float)"),
    ("(before[filled] <= 0).any() or (after[filled] <= 0).any()", "False"),
    ("- 1) > 1e-9", "- 1) > 1e-3"),
    ("lead = ev[LEAD] > cut\n", "lead = ev[LEAD] >= cut\n"),
    ("(ev[SEC] > cut) & (ev[SEC] > ev[SEC_PION])], minlength", "(ev[SEC] > cut)], minlength"),
    ("(ev[SEC] > cut) & (ev[SEC] > ev[SEC_PION])], minlength", "(ev[SEC] > ev[SEC_PION])], minlength"),
    ("np.minimum(lead + sec, 3)", "np.minimum(lead + sec, 4)"),
    ('for b in ("mc_nthEvtInFile", "mc_subrun", "mc_run")', 'for b in ("mc_nthEvtInFile", "mc_run", "mc_subrun")'),
    ("self.row = order[inside[order]]", "self.row = order"),
    ('ev["w_reco"][ok][self.row]', 'ev["w_truth"][ok][self.row]'),
    ("if not ((self.w_truth >= 0).all() and (self.w_fit >= 0).all()):", "if not (self.w_truth >= 0).all():"),
    ("if not ((self.w_truth >= 0).all() and (self.w_fit >= 0).all()):", "if not (self.w_fit >= 0).all():"),
    ("if not ((self.w_truth >= 0).all() and (self.w_fit >= 0).all()):", "if not ((self.w_truth > 0).all() and (self.w_fit > 0).all()):"),
    ("if not ((self.w_truth >= 0).all() and (self.w_fit >= 0).all()):", "if (self.w_truth < 0).any() or (self.w_fit < 0).any():"),
    ('more_protons(tools, ev["MC_nproton"], w, true)', 'more_protons(tools, ev["stored_protons"], w, true)'),
    ("np.where(self.fine_true >= 0, tools.label[s][self.fine_true], -1)", "tools.label[s][self.fine_true]"),
    ("| (sub[1:] != sub[:-1])", ""),
    ("if self.n_blocks < MIN_BLOCKS:", "if False:"),
    ('"q2": np.flatnonzero(part == 1)', '"q2": np.flatnonzero(part == 2)'),
    ('"h2": np.flatnonzero(part >= 2)', '"h2": np.flatnonzero(part >= 1)'),
    ("est = self.tools.fit(x[self.train], self.target[self.train], self.s.w_fit[self.train])", "est = self.tools.fit(x[self.train], self.target[self.train], self.s.w_truth[self.train])"),
    ("est = self.tools.fit(x[self.train], self.target[self.train], self.s.w_fit[self.train])", "est = self.tools.fit(x[self.measure], self.target[self.measure], self.s.w_fit[self.measure])"),
    ("self.groups = [self.split(pred_train), self.split(self.plain)]", "self.groups = [self.split(pred_train), self.split(self.target[self.measure])]"),
    ('np.argsort(pred, kind="stable"), GROUPS)', 'np.argsort(pred, kind="stable"), 10)'),
    ("rng, out = np.random.default_rng(seed), count.copy()", "rng, out = np.random.default_rng(1), count.copy()"),
    ("groups = np.array_split(order[some[part][order]], GROUPS)", "groups = np.array_split(order, GROUPS)"),
    ("self.w * (pred - self.target[self.measure])", "(pred - self.target[self.measure])"),
    ("/ self.tools.sigma[s]\n", "\n"),
    ("np.sqrt(np.nanmean(d[s] ** 2, axis=1))", "np.nanmean(np.abs(d[s]), axis=1)"),
    ("np.random.default_rng(201), self.blocks.size", "np.random.default_rng(202), self.blocks.size"),
    ("np.exp(np.log(e).mean(axis=-1))", "e.mean(axis=-1)"),
    ("for seed in SHUFFLES]\n", "for seed in SHUFFLES[:-1]]\n"),
    ("np.exp(np.log(self.sets_shuffled).mean(axis=0))", "self.sets_shuffled.mean(axis=0)"),
    ("np.exp(np.log(self.errors_shuffled).mean())", "self.errors_shuffled.min()"),
    ("self.E <= LIMIT_E and self.error < self.errors_shuffled.min()", "self.E <= LIMIT_E"),
    ("self.E <= LIMIT_E and self.error < self.errors_shuffled.min()", "self.E <= LIMIT_E and self.error <= self.errors_shuffled.min()"),
    ("self.E <= LIMIT_E and", "self.E < LIMIT_E and"),
    ("LIMIT_E, LIMIT_BETTER, NOTHING, STAT = 0.90,", "LIMIT_E, LIMIT_BETTER, NOTHING, STAT = 0.95,"),
    ("np.nansum(np.nanvar(d[s], axis=0))", "np.nansum(np.nanstd(d[s], axis=0))"),
    ("(self.stat > STAT).sum() < 2", "(self.stat > STAT).sum() < 3"),
    ("(self.stat > STAT).sum() < 2", "(self.stat > STAT).sum() < 1"),
    ("shuffled = np.stack([np.log(gmean(study.error(p, times))) for p in self.shuffles])", "shuffled = np.log(self.errors_shuffled)[:, None]"),
    ("used = n[np.concatenate([study.train, study.measure])]", "used = n"),
    ("e <= 1.01 * best", "e <= best"),
    ("(min(c for c, e in", "(max(c for c, e in"),
    ("some = count >= 1", "some = count >= 0"),
    ("for seed in SHUFFLES_1])", "for seed in SHUFFLES])"),
    ("ratio <= LIMIT_BETTER and full.error < errors.min()", "ratio <= LIMIT_BETTER"),
    ("ratio <= LIMIT_BETTER and full.error < errors.min()", "full.error < errors.min()"),
    ("(np.asarray(plain_sets) < NOTHING).all()", "(np.asarray(plain_sets) < NOTHING).any()"),
    ("    if truth_E > LIMIT_E:\n", "    if truth_E >= LIMIT_E:\n"),
    ("    if truth_E > LIMIT_E:\n", "    if False:\n"),
    ("if not p and not d]", "if not d]"),
    ("if not full[0] and not one[0] and open_:", "if open_:"),
    ("        if better is None:\n", "        if False:\n"),
    ("if one[0] else \"THE COUNT IS OUT\")", "if one[1] else \"THE COUNT IS OUT\")"),
    ("here[sample.row] = True", "here[:] = True"),
    ("lead & (ev[LEAD_PDG] == 2212)", "lead & (ev[LEAD_PDG] != 2212)"),
    ("w = study.w * times", "w = 1.0 * times"),
    ("(two[ok] * one_seen[ok] / one[ok]).sum() / two[ok].sum()", "one_seen[ok].sum() / one[ok].sum()"),
    ("two[~ok].sum() / two.sum()", "two[ok].sum() / two.sum()"),
    ("above >= 2, above == 1))\n        two_seen", "above >= 2, above >= 1))\n        two_seen"),
    ("(study.w * (pred - 1))[ok]", "(pred - 1)[ok]"),
    ('choice, final = Study(tools, sample, "q1", "q2", "stored"), Study(tools, sample, "h1", "h2", "stored")',
     'choice, final = Study(tools, sample, "h1", "h2", "stored"), Study(tools, sample, "h1", "h2", "stored")'),
    ("cut[v], by_cut = choose_cut(choice, v)", "cut[v], by_cut = choose_cut(final, v)"),
    ('truth = Tried(final, sample.stored.astype(float))', 'truth = Tried(final, sample.above.astype(float))'),
    ('other = Study(tools, sample, "h1", "h2", "MC_nproton")', 'other = Study(tools, sample, "h1", "h2", "stored")'),
    ("if lightgbm.__version__ != LIGHTGBM:", "if False:"),
    ("if ok.sum() != n_signal:", "if False:"),
    ("mean() >= 1e-3:", "mean() >= 1:"),
    ("if not most < 1e-6:", "if False:"),
    ("            control_4(tools, emit)\n", ""),
    ("lambda *f: kept.append(f), say)", "emit, say)"),
    ("if not 0.97 <= none", "if not 0.90 <= none"),
    ("<= 1.03 or none[\"full\"].passed", "<= 1.10 or none[\"full\"].passed"),
    ('if not perfect["full"].passed:', "if False:"),
    ("    if better:\n        wrong", "    if False:\n        wrong"),
    ('if not deaf["full"].E > LIMIT_E:', "if False:"),
    ("            rc = 1\n        except Exception", "            rc = 0\n        except Exception"),
]


def one(k):
    a, b = F[k]
    with tempfile.TemporaryDirectory() as d:
        pkg = Path(d) / PKG.relative_to(REPO)
        shutil.copytree(PKG, pkg, ignore=shutil.ignore_patterns("run-*", "__pycache__"))
        for f in ("nd-unfolding", "docs/orchestration/state/measurement-paper/5d-community-20261024"):
            (Path(d) / f).parent.mkdir(parents=True, exist_ok=True)
            (Path(d) / f).symlink_to(REPO / f)
        p = pkg / "pn_fit.py"
        x = p.read_text()
        assert x.count(a) == 1, (k, x.count(a), a)
        p.write_text(x.replace(a, b))
        try:
            r = subprocess.run([sys.executable, "-B", str(pkg / "tests/test_pn_fit.py"), "Fast", "Whole"], capture_output=True, text=True, timeout=100)
        except subprocess.TimeoutExpired:
            return "NO RESULT %d time limit" % k
    bad = sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", r.stderr, re.M)))
    if r.returncode and not bad and "\npn_fit.Stop: control 6" in r.stderr:
        bad = ["the carried bins themselves are refused"]
    if r.returncode and not bad:
        return "NO RESULT %d %s" % (k, r.stderr[-200:])
    return "%s %d %r -> %r %s" % ("CAUGHT" if r.returncode else "SURVIVED", k, a[:70], b[:40], bad)


if __name__ == "__main__":
    todo = [int(n) for n in sys.argv[2].split(",")] if len(sys.argv) > 2 else range(len(F))
    with ThreadPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 4) as ex:
        for line in ex.map(one, todo):
            print(line, flush=True)
