"""Planted faults: each changes one place in cover_generators.py; at least one test must fail. usage: plant.py M ROOT FIRST LAST"""
import importlib.util, io, sys, time, unittest
from pathlib import Path
M, ROOT, a, b = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
sys.argv = ["t", ROOT]
sp = importlib.util.spec_from_file_location("tests", M/"test_cover_generators.py"); T = importlib.util.module_from_spec(sp); sys.modules["tests"] = T; sp.loader.exec_module(T)
src = (M/"cover_generators.py").read_text()
F = [
 ("mid > cut", "box = 2*box + (m > cut)", "box = 2*box + (m >= cut + .3)"),
 ("below 10 off by one", "/2 > 10] = 0", "/2 > 15] = 0"),
 ("below 10 not applied to truth", "cut.append((sums(below_10(u), GRID_139), sums(below_10(t), GRID_139)))", "cut.append((sums(below_10(u), GRID_139), sums(t, GRID_139)))"),
 ("PT_139 edge", "PT_139 = [0, .07, .15, .25, .33,", "PT_139 = [0, .075, .15, .25, .33,"),
 ("PZ edge", "9, 10, 15, 20, 40, 60]", "9, 10, 15, 20, 45, 60]"),
 ("W edge", "W_EDGES = [0, .1, .2, .4, .8, 1.5, 3, 100], [0, .2, .4, .6, .8, 1.2, 2, 100], [0, 1.1, 1.4, 1.8, 2.2, 3, 100]", "W_EDGES = [0, .1, .2, .4, .8, 1.5, 3, 100], [0, .2, .4, .6, .8, 1.2, 2, 100], [0, 1.1, 1.4, 1.8, 2.3, 3, 100]"),
 ("zero < instead of <=", "zero = ((u <= 0) | (t <= 0)).any(0)", "zero = ((u < 0) | (t < 0)).any(0)"),
 ("zero only truth", "zero = ((u <= 0) | (t <= 0)).any(0)", "zero = (t <= 0).any(0)"),
 ("zero only unfolded", "zero = ((u <= 0) | (t <= 0)).any(0)", "zero = (u <= 0).any(0)"),
 ("no_result ignored", "e = np.where(no_result, -np.inf, e)", "e = np.where(no_result, 0., e)"),
 ("left out counted", 'np.where(no_truth, 0., e), "se"', 'np.where(no_truth, 1e9, e), "se"'),
 ("se ddof", "each.std(0, ddof=1)", "each.std(0)"),
 ("se not over n", "/np.sqrt(n) if n > 1", "/1. if n > 1"),
 ("second swapped", "1 - t/u, 1 - tm/um", "u/t - 1, um/tm - 1"),
 ("second means", "1 - t/u, 1 - tm/um", "1 - t/u, um/tm - 1"),
 ("above >=2.2", "(np.abs(e) > 2*sigma)", "(np.abs(e) > 2.2*sigma)"),
 ("above signed", "int((np.abs(e) > sigma).sum())", "int((e > sigma).sum())"),
 ("within or", "count[0] <= limits[0] and count[1] <= limits[1]", "count[0] <= limits[0] or count[1] <= limits[1]"),
 ("first limit 42", "42: (13, 2)", "42: (12, 2)"), ("first limit 34", "34: (10, 1)", "34: (11, 1)"), ("first limit 7", "7: (2, 0), 6", "7: (3, 0), 6"), ("first limit 6", "6: (1, 0)}", "6: (0, 0)}"),
 ("second limit 42", "42: (18, 4)", "42: (19, 4)"), ("second limit 34", "34: (15, 4)", "34: (15, 5)"), ("second limit 7", "7: (4, 1), 6", "7: (4, 2), 6"), ("second limit 6", "6: (4, 1)}", "6: (5, 1)}"),
 ("model wrong block", 'np.array(view["sigma_by_block"]["C_model"])/f', 'np.array(view["sigma_by_block"]["flux"])/f'),
 ("without model sign", "sigma**2 - model**2", "sigma**2 + model**2"),
 ("lowered raised", "np.abs(e) - se, 0", "np.abs(e) + se, 0"),
 ("share of unfolded", 'share = r["t"]/r["t"].sum()', 'share = r["u"]/r["u"].sum()'),
 ("region bins", "REGION = [5, 11, 17]", "REGION = [5, 11, 23]"),
 ("region inverse", "ratio(a, b) for a, b in zip(u, t)", "ratio(b, a) for a, b in zip(u, t)"),
 ("S1 bins", '"S1": ("P-Eav", range(0, 4), None)', '"S1": ("P-Eav", range(0, 5), None)'),
 ("S2 bins", "(5, 6), (3, 4, 5))", "(5, 6), (4, 5))"), ("S3 bins", "(0, 1, 2), (2,))", "(0, 1, 2), (1,))"), ("S4 bins", "(0, 1, 2), (3, 4))", "(0, 1, 2), (3, 4, 5))"),
 ("share total fixed", "slope = m/f.sum() - f[m].sum()/f.sum()**2", "slope = m/f.sum()"),
 ("share no correlation", '(np.array(v["correlation"])*np.outer(s, s))', "np.diag(s*s)"),
 ("shift sign", '"shift_over_uncertainty": float((a - b)/unc)', '"shift_over_uncertainty": float((b - a)/unc)'),
 ("thin", '"eavail4/q33"}', '"eavail4/q34"}'),
 ("start from unfolded", 'np.mean([t[S] for _, t in runs["mnvtune_v1"]], 0)', 'np.mean([u[S] for u, _ in runs["mnvtune_v1"]], 0)'),
 ("start other truth", 'for _, t in runs["mnvtune_v1"]]', 'for _, t in runs["genie_cv"]]'),
 ("distance", "float(np.median(np.abs(r[\"t\"]/start - 1)))", "float(np.mean(np.abs(r[\"t\"]/start - 1)))"),
 ("named only first", 'two = lambda r: r["first"]["above"][1] + r["second"]["above"][1] > 0', 'two = lambda r: r["first"]["above"][1] > 0'),
 ("named above sigma", 'two = lambda r: r["first"]["above"][1] + r["second"]["above"][1] > 0', 'two = lambda r: r["first"]["above"][0] + r["second"]["above"][0] > 0'),
 ("moved signed", 'moved = lambda x: abs(x["shift_over_uncertainty"]) > 1', 'moved = lambda x: x["shift_over_uncertainty"] > 1'),
 ("region of all named", "if any(b[\"bin\"] in labels for", "if True or any(b[\"bin\"] in labels for"),
 ("largest share min", 'max(s[S][c]["share_above_2"]', 'min(s[S][c]["share_above_2"]'),
 ("single min", "list(max(x for x in singles", "list(min(x for x in singles"),
 ("list sha", 'need(digest(listed) == bound["files"]', 'need(True or digest(listed) == bound["files"]'),
 ("graded files", 'graded["inputs_sha256"]["products"] == files, "the graded', 'True, "the graded'),
 ("record sha", "need(digest(record) == records[name]", "need(True or digest(record) == records[name]"),
 ("record list", "need(all(used.get(Path(p).name) == files[p] for p in w)", "need(True or all(used.get(Path(p).name) == files[p] for p in w)"),
 ("arrays unchecked", "            rg.rn.check_arrays((xsec, xtrue), shape, path)\n", ""),
 ("meta unchecked", 'same = rg.check_pair_meta(meta, record, rg.GENERATORS[g][1], path)', 'same = meta["estimator_params"]'),
 ("meta same", 'need(same == first, f"meta', 'need(True, f"meta'),
 ("sixteen tolerance", "atol=1e-9), f\"the sixteen", "atol=1e-3), f\"the sixteen"),
 ("check skipped", "done = check_135(a.closure_root, data)", "done = 2361"),
 ("out exists", 'need(not a.out.exists(), "--out exists")', "pass"),
 ("pins", "need(digest(out[path]) == sha, f\"not at", "need(True, f\"not at"),
 ("traceback text", "print(f\"STOP: {e if told", "print(f\"{e!r} {sys.argv} done: STOP: {e if told"),
 ("same tolerance", "atol=1e-10 if digits is None", "atol=1e-2 if digits is None"),
 ("xsec for truth", "u, t = (x.astype(float).reshape(rg.rn.SHAPE) for x in (xsec, xtrue))", "u, t = (x.astype(float).reshape(rg.rn.SHAPE) for x in (xtrue, xsec))"),
 ("EW and Eq3 sums", 'h.sum(2).ravel(), "J-Eav-W": h.sum(1).ravel()', 'h.sum(2).ravel(), "J-Eav-W": h.sum(1).T.ravel()'),
 ("today counted for scaled", '("result-scaled", scaled, a.scaled_sha256)', '("result-scaled", today, a.scaled_sha256)'),
 ("unscaled counted twice", '("result-scaled", scaled, a.scaled_sha256)', '("result-scaled", unscaled, a.scaled_sha256)'),
 ("scaled counted twice", '("result-unscaled", unscaled, a.unscaled_sha256)', '("result-unscaled", scaled, a.unscaled_sha256)'),
 ("new counted for today", '("result", today, PINS[PROJECTION])', '("result", scaled, PINS[PROJECTION])'),
 ("sums swapped", '("result-scaled", scaled, a.scaled_sha256), ("result-unscaled", unscaled, a.unscaled_sha256)', '("result-scaled", scaled, a.unscaled_sha256), ("result-unscaled", unscaled, a.scaled_sha256)'),
 ("new file's sum", 'need(digest(raw) == sha, f"sha256 of {what', 'need(True, f"sha256 of {what'),
 ("today's file as new", 'need(sha != PINS[PROJECTION],', 'need(True,'),
 ("record unchecked", 'need(rows == [sha],', 'need(True,'),
 ("record: any line", 'need(rows == [sha],', 'need(sha in rows,'),
 ("record: either name", 'rf"^SPECTRA-FILE {name} (', 'rf"^SPECTRA-FILE (?:un)?scaled ('),
 ("record: quoted line", 'rf"^SPECTRA-FILE {name}', 'rf"SPECTRA-FILE {name}'),
 ("new values unchecked", '("cells", "labels", "f_B", "prior_tune_v1")', '("cells", "labels", "prior_tune_v1")'),
 ("new bins unchecked", '("cells", "labels", "f_B", "prior_tune_v1")', '("labels", "f_B", "prior_tune_v1")'),
 ("new labels unchecked", '("cells", "labels", "f_B", "prior_tune_v1")', '("cells", "f_B", "prior_tune_v1")'),
 ("new start unchecked", '("cells", "labels", "f_B", "prior_tune_v1")', '("cells", "labels", "f_B")'),
 ("new sigma not finite", 'np.isfinite(s).all() and (s > 0).all()', '(s > 0).any()'),
 ("new sigma of zero", 'np.isfinite(s).all() and (s > 0).all()', 'np.isfinite(s).all() and (s >= 0).all()'),
 ("new parts unchecked", 'np.allclose((parts**2).sum(0), s**2, rtol=1e-9, atol=0)', 'True'),
 ("names of the parts unchecked", 'views[S]["sigma_by_block"].keys() == today[S]["sigma_by_block"].keys() and ', ''),
 ("starting-shape term unchecked", 'np.allclose(views[S]["sigma_by_block"]["C_model"], today[S]["sigma_by_block"]["C_model"], rtol=1e-12, atol=0)', 'True'),
 ("starting-shape term loose", 'today[S]["sigma_by_block"]["C_model"], rtol=1e-12', 'today[S]["sigma_by_block"]["C_model"], rtol=1e-9'),
 ("new correlation not symmetric", 'np.allclose(c, c.T, rtol=0, atol=1e-9)', 'True'),
 ("new correlation's diagonal", 'np.allclose(np.diag(c), 1, rtol=0, atol=1e-9)', 'True'),
 ("two files not compared", '        only_the_scaling(scaled, unscaled)\n', ''),
 ("two files: scaling in both", 'not np.any(y) and np.any(x) if part', 'np.any(x) if part'),
 ("two files: scaling in neither", 'not np.any(y) and np.any(x) if part', 'not np.any(y) if part'),
 ("two files: other parts loose", 'np.allclose(x, y, rtol=1e-12, atol=0)', 'np.allclose(x, y, rtol=1e-6, atol=0)'),
 ("two files: added covariance unchecked", '.min() > -1e-9', '.min() > -1e9'),
 ("new files read too late", "        only_the_scaling(scaled, unscaled)\n        runs, cut = read_80(rg, a.half_dir, files, want, graded)\n",
  "        runs, cut = read_80(rg, a.half_dir, files, want, graded)\n        only_the_scaling(scaled, unscaled)\n"),
]
t0 = time.time(); alive = 0
for i, (name, old, new) in enumerate(F[a:b], a):
    assert src.count(old) == 1, (name, src.count(old))
    cg = importlib.util.module_from_spec(T.spec)
    try: exec(compile(src.replace(old, new), "cover_generators.py", "exec"), cg.__dict__)
    except Exception as e: print("does not load", name, e); alive += 1; continue
    T.cg = cg
    s = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(c) for c in ((T.NewFile,)*(i >= 64) + (T.Limits, T.Note, T.Reading, T.ReadingNew, T.ReadingBare, T.NewFile, T.Zeros, T.Check135, T.Refusals)))
    r = unittest.TextTestRunner(stream=io.StringIO(), failfast=True).run(s)
    if r.wasSuccessful(): alive += 1; print("ALIVE", i, name, flush=True)
    T.Made.written.clear() if False else None
print(f"{len(F[a:b])} of {len(F)} faults, {alive} alive, {time.time()-t0:.0f} s")
