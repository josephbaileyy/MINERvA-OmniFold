"""Faults planted one at a time in pp_read.py; each has to make a test fail. python3 -B plant_read.py [first last]"""
import os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
F = [("np.radians(20.0)", "np.radians(25.0)"), ("return ok & (angle < MAX_ANGLE)", "return ok"), ("(pz >= BOX[1][0]) & (pz <= BOX[1][1])\n        angle", "(pz <= BOX[1][1])\n        angle"),
     ('lines[-1] != "== PP-LISTS-END rc=0"', "False"), ('lines[0] != "== PP-LISTS v1"', "False"), ('not in ([["A"]], [["B"]])', 'not in ([["A"]], [["B"]], [["C"]])'), ('said not in ([["A"]], [["B"]])', "not said"),
     ('if letter == "A" else', 'if letter == "B" else'), ('has["pion"] | has["meson"] | has["heavy"] | has["photon"]', 'has["pion"] | has["meson"] | has["heavy"]'),
     ('| has["heavy"] |', '|'), ('has["pion"] | has["meson"] |', 'has["pion"] |'), ('has["pi0"] & ~has["pi+"] & ~has["pi-"]', 'has["pi0"] & ~has["pi+"]'), ('has["pi0"] & ~has["pi+"] & ~has["pi-"]', 'has["pi0"] & ~has["pi-"]'),
     ('"negative_only": has["pi-"] & ~has["pi+"]', '"negative_only": has["pi-"]'), ("NEAR, NONE = 1e4, 0.01", "NEAR, NONE = 1e4, 0.03"), ("NEAR, NONE = 1e4, 0.01", "NEAR, NONE = 1e4, 0.001"),
     ("(energy[charged] - L.M_PI <= 0).any()", "False"), ('if not np.isfinite(energy[k["pion"] | (pdg == 2212) | (pdg == 22)]).all():', "if False:"), ("| (pdg == 2212) | (pdg == 22)]", "| (pdg == 22)]"), ("(pdg == 2212) | (pdg == 22)]", "(pdg == 2212)]"),
     ("if inside.sum() != n_phase_space:", "if False:"), ("use = has_list & ~near", "use = has_list"), ("has_list = inside & (size > 0)", "has_list = inside"), ("        if wrong:\n", "        if False:\n"), ("if (ev[name][use] == 0).all():", "if False:"),
     ('- L.SHIFT * a["n_charged"]', '+ L.SHIFT * a["n_charged"]'), ('- L.SHIFT * a["n_charged"]', '- L.SHIFT * a["positive"]'), ("grid = inside & (L.fine", "grid = (L.fine"), ("empty.sum() > L.MAX_EMPTY * grid.sum()", "False"), ("keep = grid & ~empty", "keep = grid"),
     ("passed & np.all([np.isfinite(ev[b]) for b in SIM5], axis=0) &", "passed &"), ('& (ev["sim"] <= BOX[0][1])', ""), ('(ev["sim_pz"] >= BOX[1][0]) & ', ""), ('& (ev["sim_pz"] <= BOX[1][1])', ""),
     ("(w >= 0) & (w < MAX_WEIGHT)", "(w < MAX_WEIGHT)"), ("& (w < MAX_WEIGHT)", ""), ("keep & seen)):", "keep)):"), ('(("w_truth", keep), ("w_reco", keep & seen))', '(("w_reco", keep & seen),)'),
     ('np.where(seen, ev["w_reco"], 0.0)', 'ev["w_reco"]'), ("np.where(seen, ev[b], -9999.0)", "ev[b]"), ('out["detected"] = seen[keep]', 'out["detected"] = passed[keep]'), ("np.flatnonzero(keep[passed])", "np.arange(keep[passed].sum())"),
     ("ak.sum(values == 1, axis=1)", "ak.num(values, axis=1)"), ("ak.max(", "ak.min("), ("np.isfinite(entries), entries, NONE", "True, entries, NONE"), ("np.where(np.isfinite(v) & (v >= 0), v, NONE)", "v"), ("(v >= 0), v", "(v > 0), v"),
     ("ak.to_numpy(ak.num(v, axis=1)) != t[branch", "ak.to_numpy(ak.num(v, axis=1)) == t[branch"), ("order[pos]", "pos"), ("key.size != n_expected or", ""), ("or twice or", "or"), ("or twice_ana or", "or"), ("or none:", "or False:"),
     ("if len(set(paths)) != len(paths):", "if False:"), ("    if bad:\n", "    if False:\n"), ('and "*" not in g)', ")"), ("t.num_entries == 0", "False"), ("ev[name][~ev[\"detected\"]] = NONE", "pass"), ("        if same:\n", "        if False:\n"),
     ("x[2] == s and n not in left_out", "n not in left_out"), ("if got != selset_sha:", "if False:"), ('open(out, "x"', 'open(out, "w"'), ("mine = np.isin(bkg[\"mc_run\"], sorted(runs))", "mine = np.ones(bkg[\"mc_run\"].size, bool)"),
     ('mine = np.isin(t["mc_run"].array(library="np"), sorted(runs))', 'mine = np.ones(t.num_entries, bool)'), ('for b in TRUE5], axis=1)', 'for b in TRUE5[:2] + TRUE5[3:] + TRUE5[2:3]], axis=1)')]
a, b = (int(x) for x in sys.argv[1:3]) if len(sys.argv) > 2 else (0, len(F))
bad = 0
for k, (x, y) in list(enumerate(F))[a:b]:
    with tempfile.TemporaryDirectory() as d:
        s = open(f"{HERE}/pp_read.py").read()
        if s.count(x) != 1:
            print(k, "NOT PLANTED", s.count(x), x); bad += 1; continue
        open(f"{d}/pp_read.py", "w").write(s.replace(x, y))
        for f in ("test_pp_read.py", "pp_lists.py", "pp_fit.py", "g0_produce.py"):
            shutil.copy(f"{HERE}/{f}", d)
        shutil.copytree(f"{HERE}/carried", f"{d}/carried", ignore=shutil.ignore_patterns("__pycache__"))
        if not subprocess.run([sys.executable, "-B", "-W", "ignore", "-m", "unittest", "-f", "test_pp_read"], cwd=d, capture_output=True).returncode:
            print(k, "SURVIVED", x, "->", y); bad += 1
print(min(b, len(F)) - a - bad, "of", min(b, len(F)) - a, "caught")
