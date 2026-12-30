"""Faults planted one at a time in pp_lists.py; each has to make a test fail. python3 -B plant_lists.py"""
import os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
F = [("q // 100 % 10", "q // 10 % 10"), ("(n1 == 0) & (n2 > 0) & (n3 > 0)", "(n1 == 0) & (n2 > 0)"), ("& ~charged & ~neutral", "& ~charged"), ("(n1 >= 3)", "(n1 >= 2)"),
     ("(n1 >= 3) & (n2 > 0) & (n3 > 0)", "(pdg > 0) & (n1 >= 3) & (n2 > 0) & (n3 > 0)"), ("(energy > PHOTON)", "(energy > 0)"), ("(energy > PHOTON)", "(energy >= PHOTON)"),
     ("(energy - M_P > PROTON)}", "(energy > PROTON)}") , ("(pdg == 2212) & (energy - M_P > PROTON)}", "(np.abs(pdg) == 2212) & (energy - M_P > PROTON)}"), ("a < 10**9", "a < 10**19"),
     ("PROTON, PROTON_OTHER = 110., 100.", "PROTON, PROTON_OTHER = 100., 110."), ("PROTON, PROTON_OTHER = 110., 100.", "PROTON, PROTON_OTHER = 110., 110."),
     ("(12, 13, 14, 16)", "(13,)"), ("(12, 13, 14, 16)", "(12, 14, 16)"), ("-energy[use]", "energy[use]"), ("< KEEP", "<= KEEP"), (".astype(np.float32).astype(float)\n", ".astype(float)\n"),
     ("(c <= e[-1])", "(c < e[-1])"), ('side="right"', 'side="left"'), ("- SHIFT *", "+ SHIFT *"), ("SHIFT * np.bincount(row[charged]", 'SHIFT * np.bincount(row[k["pion"]]'),
     ('* float(z["pot_scale"])', ""), ("ok = ok & ~empty", "ok = ok"), ("(empty & ok)", "empty"), ("has(charged & top)", 'has(k["pion"] & top)'), ("PROTON_OTHER) & top", "PROTON_OTHER)"),
     ("has(charged & top)", "has(charged)"), ('ev["other"] = none & (ev["meson"] | ev["heavy"] | ev["photon"])', 'ev["other"] = none & (ev["meson"] | ev["heavy"])'), ('& ~ev["meson"] & ~ev["heavy"]', ""),
     ("none & (kind == 8)", "none & (kind == 5)"), ("none & np.isin(kind, (2, 3, 4))", "none & np.isin(kind, (2, 3))"), ("        ev[name] = none & ev[name]\n", "        pass\n"),
     ("SHARE, FEW, KEEP, MAX_EMPTY = 0.05", "SHARE, FEW, KEEP, MAX_EMPTY = 0.06"), ("0.05, 1000,", "0.05, 900,"), ("share[~few] > SHARE).any()", "share[~few] > SHARE).all()"), ("share[~few] > SHARE", "share > SHARE"),
     ("share[~few] > SHARE", "share[~few] >= SHARE"), ('t["no_pion"], out', 't["weight"], out'), ("if h.hexdigest() != want:", "if False:"), ("if rows != n_rows:", "if False:"), ("if empty > MAX_EMPTY * inside:", "if False:"),
     ('open(out, "x"', 'open(out, "w"'), ("(energy[charged] - M_PI <= 0).any()", "False"), ("off[-1] != pdg.size", "False"), ("(np.diff(off) < 0).any()", "False"), ("if not np.isfinite(w[ok]).all():", "if False:"),
     ('if not (t["weight"] > 0).all():', "if False:"), ("if few.all():", "if False:"), ('letter, share, few = choose(table)', 'letter, share, few = choose(results[0][0])')]
bad = 0
for k, (a, b) in enumerate(F):
    with tempfile.TemporaryDirectory() as d:
        s = open(f"{HERE}/pp_lists.py").read()
        if s.count(a) != 1:
            print(k, "NOT PLANTED", s.count(a), a); bad += 1; continue
        open(f"{d}/pp_lists.py", "w").write(s.replace(a, b))
        shutil.copy(f"{HERE}/test_pp_lists.py", d)
        if not subprocess.run([sys.executable, "-B", "-m", "unittest", "-f", "test_pp_lists"], cwd=d, capture_output=True).returncode:
            print(k, "SURVIVED", a, "->", b); bad += 1
print(len(F) - bad, "of", len(F), "caught")
