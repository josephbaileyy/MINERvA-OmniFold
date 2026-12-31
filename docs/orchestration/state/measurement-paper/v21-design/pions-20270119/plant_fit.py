"""Faults planted one at a time in pp_fit.py; each has to make a test fail. python -B plant_fit.py [first last]      (needs LightGBM)"""
import os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
F = [("raw = FACTOR ** change.astype(float)", "raw = 1 + (FACTOR - 1) * change"), ("np.bincount(fine, w * raw, n)", "np.bincount(fine, w, n)"), ("> 1e-9).any()", "> 1e9).any()"),
     ("if (self.fine < 0).any():", "if False:"), ("self.fine, tools.grid.fine_shape())[2]", "self.fine, tools.grid.fine_shape())[3]"), ('np.stack([ev["mc_run"], ev["mc_subrun"]])', 'np.stack([ev["mc_run"], ev["mc_run"]])'),
     ("if self.n_blocks < MIN_BLOCKS:", "if False:"), ("default_rng(division)", "default_rng(1)"), ("default_rng(division).random(self.n_blocks) < 0.5)[self.block]", "default_rng(division).random(self.block.size) < 0.5)"), ("out, data = np.ones(self.block.size), self.parts(division, small)[1]", "out, data = np.ones(self.block.size), self.parts(division, small)[0]"),
     ("who = self.part[part] if part else self.flag[target]", "who = self.flag[target]"), ('1 if way == "up" else -1', '-1 if way == "up" else 1'), ("self.w_truth[data], self.fine[data]", "self.w_reco[data], self.fine[data]"),
     ("fit, d = s & self.detected, self.detected", "fit, d = self.detected, self.detected"), ("self.flag[target][fit].astype(float), sample", 'self.flag["pion"][fit].astype(float), sample'), ("sample_weight=self.w_reco[fit]", "sample_weight=self.w_truth[fit]"),
     ("for part in (s & d, ~s & d):", "for part in (d,):"), ("i[np.argsort(p[i], kind=\"stable\")]", "i"), ("[self.sign[s] for s in names]", "[self.sign[s] for s in names[:2]]"), ("for t in TARGETS for s in self.sets[t]]\n        elif", "for t in TARGETS[:1] for s in self.sets[t]]\n        elif"),
     ("int(inputs[9:])", "1"), ("out[g] = x[rng.permutation(g)]", "out[g] = rng.permuted(x[g], axis=0)"), ("out[g] = x[rng.permutation(g)]", "out[g] = x[g]"), ("return out\n        return x", "return x\n        return x"),
     ("self.eavail[where] * 2 + self.flag[target][where]", "self.eavail[where] * 2 + ~self.flag[target][where]"), ("gen = np.column_stack([self.true, self.flag[target]])", "gen = self.true"), ("seen = data & d", "seen = data"), ("seen = data & d", "seen = d"),
     ("self.w_reco[seen] * self.data", "self.w_truth[seen] * self.data"), ("* self.data_weight(target, division, change, small)[seen]", ""), ("reco[seen], d[s]", "reco[seen], np.ones(int(s.sum()), bool)"), ('iterations, "lgbm"', 'ITERATIONS, "lgbm"'),
     ("MCgen_weights=self.w_truth[s]", "MCgen_weights=self.w_reco[s]"), ("MCreco_weights=self.w_reco[s]", "MCreco_weights=self.w_truth[s]"), ("measured_weights=w, seed=SEED", "measured_weights=w, seed=1"), ("w = push * self.w_truth[s]", "w = push"),
     ("return self.cells(target, w, s), {k: np.bincount(self.tools.label[k][self.tools.label[k] >= 0], fine[self.tools.label[k] >= 0], n)", "return self.cells(target, w, s), {k: np.bincount(np.abs(self.tools.label[k]), fine, n)"),
     ("df, dt = found[way] - found[\"none\"], true[way] - true[\"none\"]", "df, dt = found[way] - true[\"none\"], true[way] - true[\"none\"]"), ("np.abs(df - dt).sum()", "np.abs((df - dt).sum())"), ("np.divide(df[:, 1], dt[:, 1]", "np.divide(df[:, 0], dt[:, 1]"),
     ("return float(np.mean(r))", "return float(np.max(r))"), ("if not truth >= TRUTH:", "if truth < TRUTH:"), ("TRUTH, LIMIT, ABOVE_CHANCE, SPREADS = 0.90", "TRUTH, LIMIT, ABOVE_CHANCE, SPREADS = 0.88"), ("= 0.90, 0.56,", "= 0.90, 0.55,"), ("0.56, 0.05,", "0.56, 0.06,"), ("0.05, 3.0 ", "0.05, 2.0 "),
     ("r - SPREADS * s >= LIMIT", "r >= LIMIT"), ("r + SPREADS * s < LIMIT", "r < LIMIT"), ("and far + SPREADS * far_s < LIMIT", ""), ("far + SPREADS * far_s < LIMIT", "far < LIMIT"), ("if r + SPREADS * s < LIMIT and", "if"), ("values + GROW * (values - smaller)", "values + GROW * (smaller - values)"), ("all_periods.std(ddof=1)", "values.std(ddof=1)"), ("return s & use, ~s & use", "return s & use, ~s"), ("return s & use, ~s & use", "return s, ~s & use"), ("default_rng([division, 1])", "default_rng([3, 1])"), ("true(division, prefix, small))", "true(division, prefix))"), ("(2 ** .5 - 1)", "(2 - 1)"), ("if r - chance < ABOVE_CHANCE:", "if r < ABOVE_CHANCE:"), ("if len(groups) > 1 else []", ""), ("if all(sample.sets.get(t) for t in TARGETS) else []", ""), ("for n in (3, 10) for c in ways]", "for n in (3,) for c in ways]"),
     ("else c, iterations) + (", "else c, ITERATIONS) + ("), ("return recovered(found, true(division, prefix, small))", "return recovered(found, true(division, \"\", small))"),
     ("return recovered(found, true(division, prefix, small))", "return recovered(found, true(1, prefix, small))"), ("data = sample.parts(division, small)[1]", "data = sample.parts(division, small)[0]"), ("values.std(ddof=1)", "values.std()"),
     ("chance = max([plain] + [x[0] for x in shuffled])", "chance = max(x[0] for x in shuffled)"), ("chance = max([plain] + [x[0] for x in shuffled])", "chance = plain"), ("chance = max([plain] + [x[0] for x in shuffled])", "chance = np.mean([plain] + [x[0] for x in shuffled])"),
     ("verdict(mean, s, chance, truth, far", "verdict(values[0], s, chance, truth, far"), ('if letter == "A" else', 'if letter == "B" else'), ("raise Stop(\"control 4", "print(\"control 4"), ("if change[k] < SMALL_CHANGE", "if change[k] < 0"), ("if share[k] < LIMIT", "if share[k] < 0"),
     ("share = np.mean([x[1] for x in all_d], axis=0)", "share = np.mean([x[1] for x in shuffled], axis=0)"), ("base * sample.tools.sigma[k]", "base"), ("rms[\"signs\"] > DAMAGE and", ""), ("w[flag & d].sum() / w[flag].sum()", "w[flag & d].sum() / w[d].sum()"),
     ("(a[ok] * y[ok] / b[ok]).sum()", "(y[ok]).sum()"), ("if name in SCORES else sample.sign[name][d] > 0", "if name in SCORES else sample.sign[name][d] >= 0"), ("sample.sign[name][d] >= 0 if name", "sample.sign[name][d] >= -1 if name"),
     ("r[\"true answer\"] >= TRUTH and abs", "abs"), ("abs(r[\"shuffled 1\"] - r[\"none\"]) < ABOVE_CHANCE and", ""), ("max(r[\"none\"], r[\"shuffled 1\"]) < r[\"signs\"] <", "r[\"signs\"] <"), ("< r[\"signs\"] < r[\"true answer\"]", "< r[\"signs\"]"),
     ("lightgbm.__version__ != LIGHTGBM", "False"), ("!= BINS_SHA", "== 0"), ('open(out, "x"', 'open(out, "w"'), ("for f in kept:\n                emit(*f)\n        except", "pass\n        except"), ("lambda *f: kept.append(f), letter", "emit, letter"), ("if not sample.sets[t]:", "if False:"),
     ("corner[a] < hi)", "corner[a] <= hi)"), ("lo not in fine[a] or hi not in fine[a] or", ""), ("if (label[inside] >= 0).any():", "if False:"), ("len(mine) != n or", ""), ("or not (self.sigma[s] > 0).all()", "")]
a, b = (int(x) for x in sys.argv[1:3]) if len(sys.argv) > 2 else (0, len(F))
bad = 0
for k, (x, y) in list(enumerate(F))[a:b]:
    with tempfile.TemporaryDirectory() as d:
        s = open(f"{HERE}/pp_fit.py").read()
        if s.count(x) != 1:
            print(k, "NOT PLANTED", s.count(x), x, flush=True); bad += 1; continue
        for f in ("test_pp_fit.py", "pp_lists.py", "local_lgbm.py"):
            shutil.copy(f"{HERE}/{f}", d)
        shutil.copytree(f"{HERE}/carried", f"{d}/carried", ignore=shutil.ignore_patterns("__pycache__"))
        open(f"{d}/pp_fit.py", "w").write(s.replace(x, y))
        if not any(subprocess.run([sys.executable, "-B", "-W", "ignore", "-m", "unittest", "-f", "test_pp_fit." + part], cwd=d, capture_output=True).returncode for part in ("Fast", "Whole")):
            print(k, "SURVIVED", x, "->", y, flush=True); bad += 1
print(min(b, len(F)) - a - bad, "of", min(b, len(F)) - a, "caught")
