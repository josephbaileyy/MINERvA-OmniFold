"""Planted faults: each must make the tests fail. Run: python3 -B mutants.py <empty scratch folder>. Tracked files stay as they are."""
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
S = Path(sys.argv[1]).resolve()
assert S.is_dir() and not any(S.iterdir()), f"{S} must be an empty folder"
MS, PR, CO, SO, S5 = "make_sim.py", "programs.py", "compare.py", "same_output.py", "../s5c_unfold.py"

# name: (file, old, new)
MUTS = {
    "S1 real data may be read": (MS, "if key not in self._ok or key in FORBIDDEN:", "if False:"),
    "S2 the settings may ask for real data": (MS, "        if bad:\n", "        if False:\n"),
    "S3 the samples overlap": (MS, "np.sort(p[n_each:])", "np.sort(p[n_each - 1:-1])"),
    "S4 no truth change in the pseudo-data": (MS, "rng.poisson(w_r[sel] * change)", "rng.poisson(w_r[sel])"),
    "S5 pseudo-data without background": (MS, "[np.repeat(reco[sel], n_sig, axis=0), np.repeat(bkg[s], n_b, axis=0)]",
                                         "[np.repeat(reco[sel], n_sig, axis=0)]"),
    "S6 ROOT truth from other rows": (MS, 'sig = {"MC": g[:, 0]', 'sig = {"MC": g[::-1, 0]'),
    "S7 no POT scale": (MS, '"w_reco": w_r[a] / scale,', '"w_reco": w_r[a],'),
    "S8 the files keep the unvaried momentum": (MS, "reco5[:, :2] = rk", "reco5[:, :2] = r"),
    "S9 the background keeps the unvaried momentum": (MS, "rk, tk = r * k, tb * k", "rk, tk = r * k, tb * (2 - k)"),
    "S10 events leave the window unnoticed": (MS, "pr = p_r[a] & in_window(rk[:, 0], rk[:, 1], edges)", "pr = p_r[a]"),
    "S11 weights vary in one form only": (MS, '{"wt": (w_t[a] * fac)', '{"wt": (w_t[a] * 1)'),
    "S12 the background's variation differs": (MS, '"bkgw": (bkg_w[t][tw] * v["background"])', '"bkgw": (bkg_w[t][tw])'),
    "S13 events outside the phase space are used": (MS, "rows = np.flatnonzero(p_t)", "rows = np.flatnonzero(p_t | p_r)"),
    "S14 any input file": (MS, 'if sha256(path) != st["inputs"][key]["sha256"]:', "if False:"),
    "S15 any number of nucleons": (MS, 'if float(ev["n_nucleons"]) != st["sim"]["n_nucleons"]:', "if False:"),
    "S16 any bin edges": (MS, "if [list(ev[f", "if False and [list(ev[f"),
    "S17 an old folder is reused": (MS, "    if a.out.exists():", "    if False:"),
    "S18 a coarse shift": (MS, "* 2.0 ** -25", "* 2.0 ** -20"),
    "P1 replicas without the third stream": (PR, '"--bootstrap-streams", "three"', '"--bootstrap-streams", "two"'),
    "P2 the momentum run reads the central file": (PR, '"momentum.root" if vary', '"cv.root" if vary'),
    "P3 the general program takes a replica": (PR, 'if "boot" in run or "refine" in run:', "if False:"),
    "P4 no refinement size": (PR, 'cmd += ["--branch-select", "all", "--refine-n-estimators", str(n), "--refine-num-leaves", str(leaves)]',
                              'cmd += ["--branch-select", "all"]'),
    "P5 no weight variation": (PR, 'cmd += ["--universe"', '[] + ["--universe"'),
    "P6 changed simulated files pass": (PR, "        if sha256(sim / n) != s:", "        if False:"),
    "P7 files of other settings pass": (PR, 'if info["settings_sha256"] != sha256(settings):', "if False:"),
    "P8 LightGBM takes every core": (PR, '"LOKY_MAX_CPU_COUNT": n, ', ""),
    "C1 the exact limit on the mean": (CO, 'bool(np.max(np.abs(d)) <= lim["exact"])', 'bool(np.mean(np.abs(d)) <= lim["exact"])'),
    "C2 the controls don't count": (CO, '"ok": again["ok"] and not other["ok"]}', '"ok": True}'),
    "C3 the second control doesn't count": (CO, 'again["ok"] and not other["ok"]', 'again["ok"]'),
    "C4 another factor on the seeds": (CO, '"mean_over_pairs": s, "limit": lim["seed_factor"] * scale}', '"mean_over_pairs": s, "limit": scale}'),
    "C5 the common shift alone decides": (CO, 's["ok"] = bool(t <= s["limit"] and ', 's["ok"] = bool('),
    "C22 the common shift doesn't count": (CO, ' and abs(s["common_shift"]) <= s["common_limit"])', ")"),
    "C23 only a shift upwards counts": (CO, 'abs(s["common_shift"]) <=', 's["common_shift"] <='),
    "C24 the seeds' scatter as the scale of a common shift": (CO, "np.mean(rel(x, y, cells)) ** 2", "np.mean(np.abs(rel(x, y, cells))) ** 2"),
    "C25 one limit for any number of pairs": (CO, 'lim["shift_factor"] * spread * common', 'lim["shift_factor"] * common'),
    "C26 like a seed is enough": (CO, "    if like_seeds and small:", "    if like_seeds:"),
    "C29 zero in one program alone is left out": (CO, "== 0) & (np.asarray(b", "== 0) | (np.asarray(b"),
    "C30 any number of bins empty in a replica": (CO, "if out.sum() > most:", "if False:"),
    "C31 the uncertainty keeps a replica's empty bins": (CO, "else sigma[~gone]\n", "else sigma[:int((~gone).sum())]\n"),
    "C32 the replicas use the central yardstick": (CO, "kept, sig, scatter, common * scatter / scale)", "kept, sig)"),
    "C27 the largest share isn't judged": (CO, 's["over_stat"]["largest"] <= limit)', 's["over_stat"]["mean"] <= limit)'),
    "S19 the sample's events without a true value": (MS, "without_a_true_value(gen, p_t, p_r, w_t, edges)}", "without_a_true_value(gen[a], p_t[a], p_r[a], w_t[a], edges)}"),
    "S20 only the last variable is looked at": (MS, "(gen < -9000).any(axis=1)", "(gen[:, 4] < -9000)"),
    "S21 the variation's weights in double precision": (MS, "(w_t[a] * fac).astype(np.float32)", "(w_t[a] * fac)"),
    "C6 one large bin is overlooked": (CO, 'and q["largest"] <= lim["small_max"]', ""),
    "C7 a missing uncertainty reads as small": (CO, "    if q is None:\n        return \"not judged: statistical uncertainty not given\"\n",
                                                "    if q is None:\n        return \"same within the limits\"\n"),
    "C8 not finite passes": (CO, "if not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):", "if False:"),
    "C9 zero in a reported bin passes": (CO, "if np.any(a[cells] <= 0):", "if False:"),
    "C10 other settings pass": (CO, '(settings_sha and r["settings_sha256"] != settings_sha)', "False"),
    "C11 the wrong bin is named": (CO, "cell % 16 + 1", "cell % 16"),
    "C12 empty bins stay in": (CO, "return cells[n[cells] > 0], out", "return cells, out"),
    "C13 any number of empty bins": (CO, "if len(out) > most:", "if False:"),
    "C14 a result is overwritten": (CO, "    if a.out.exists():", "    if False:"),
    "C15 the uncertainty keeps the empty bins": (CO, "stat = stat[np.isin(cells, used)]", "stat = stat[:used.size]"),
    "C16 any covariance file": (CO, "if hashlib.sha256(raw).hexdigest() != want:", "if False:"),
    "C17 variances in place of uncertainties": (CO, "return np.sqrt(d)", "return d"),
    "C18 a covariance of other bins": (CO, "or ids != [int(c) for c in cells]", ""),
    "C19 the pair always ends with 0": (CO, "        return 0 if ok else 1\n", "        return 0\n"),
    "C20 an unreadable output ends with 0": (CO, "FAIL\")\n            return 1", "FAIL\")\n            return 0"),
    "C21 the uncertainty isn't relative": (CO, "stat is None else np.asarray(stat) / central", "stat is None else np.asarray(stat)"),
    "C28 the uncertainty beside the lost events isn't relative": (CO, "cells, np.asarray(stat) / central)", "cells, np.asarray(stat))"),
    "B1 a different byte passes": (SO, "        ok &= same\n", ""),
    "B2 the repeat doesn't count": (SO, "return bool(ok and again and other), lines", "return bool(ok and other), lines"),
    "B3 the blind control doesn't count": (SO, "return bool(ok and again and other), lines", "return bool(ok and again), lines"),
    "B4 only the cross section must differ": (SO, "for d in differ for n in rec[\"before\"][\"central\"])", "for d in differ for n in [\"cross section\"])"),
    "V1 the denominator isn't checked": (S5, "raise RuntimeError(", "print("),
    "V2 single precision is refused": (S5, "rtol=1e-6, atol=0.0", "rtol=1e-9, atol=0.0"),
    "V3 a loose denominator": (S5, "rtol=1e-6, atol=0.0", "rtol=1e-5, atol=0.0"),
}


def suite(repo):
    r = subprocess.run([sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider", "-q", "-x", "test_one_program.py",
                        "test_select_variables.py"], cwd=repo / "nd-unfolding/one_program", capture_output=True, text=True)
    return r.returncode, (r.stdout.strip().splitlines() or [""])[-1]


def main():
    copy = S / "repo"
    for d in ("nd-unfolding", "2d-unfolding", "unbinned_unfolding"):
        shutil.copytree(REPO / d, copy / d, ignore=shutil.ignore_patterns("__pycache__"))
    rc, last = suite(copy)
    print(f"BASELINE rc {rc}: {last}")
    if rc:
        return 1
    here, missed = copy / "nd-unfolding/one_program", []
    settings = here / "settings.json"
    kept_settings = settings.read_text()
    for name, (f, old, new) in MUTS.items():
        p = here / f
        text = p.read_text()
        if f == S5:
            i = text.index("def select_variables")
            assert old in text[i:], name
            changed = text[:i] + text[i:].replace(old, new)
            import hashlib
            settings.write_text(kept_settings.replace(hashlib.sha256(text.encode()).hexdigest(),
                                                      hashlib.sha256(changed.encode()).hexdigest()))
        else:
            assert text.count(old) == 1, f"{name}: found {text.count(old)} times"
            changed = text.replace(old, new)
        p.write_text(changed)
        rc, last = suite(copy)
        p.write_text(text)
        settings.write_text(kept_settings)
        print(f"{'KILLED' if rc == 1 else 'MISSED'} {name}: {last}", flush=True)
        if rc != 1:
            missed.append(name)
    print(f"killed {len(MUTS) - len(missed)} of {len(MUTS)}")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
