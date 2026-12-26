"""Planted faults in two_variable_inputs.py: each must make its tests fail. Run where ROOT and pytest are, with 2d-unfolding
on PYTHONPATH if this checkout lacks it: python3 -B mutants_inputs.py <empty scratch folder>. Tracked files stay as they are."""
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = "two_variable_inputs.py"
MUTS = {
    "1 any number of rows on top": ("need(0 <= n_new - n_old <= limit,", "need(0 <= n_new - n_old,"),
    "2 a column isn't compared": ("same &= a[i:i + m] == b[j:j + m]", "same = a[i:i + m] == b[j:j + m]"),
    "3 rows after the last old one are lost": ("top + list(range(i, n_new))", "top"),
    "4 selection flag not compared": ('sig["pass_reco"], sig["pass_truth"], sig["w_truth"], sig["w_reco"]],\n', 'sig["pass_truth"], sig["pass_truth"], sig["w_truth"], sig["w_reco"]],\n'),
    "5 weights compared in single precision": ('np.asarray(old["w_truth"], float), np.asarray(old["w_reco"], float)], 0 if central', 'sig["w_truth"][:len(og)], sig["w_reco"][:len(og)]], 0 if central'),
    "6 too few on top is fine": ("need(central or a.part or top.size >= ON_TOP[0],", "need(True or top.size >= ON_TOP[0],"),
    "7 the central file may gain rows": ('0 if central else ON_TOP[1], "simulated events")', 'ON_TOP[1], "simulated events")'),
    "8 data against today's file not checked": ('need(np.array_equal(measured, np.asarray(old["measured"])[:, :2])', 'need(True or np.array_equal(measured, np.asarray(old["measured"])[:, :2])'),
    "9 data against the central file not checked": ('need(a.part or np.array_equal(measured', 'need(True or np.array_equal(measured'),
    "10 a run period must have the central data": ('need(a.part or np.array_equal(measured', 'need(np.array_equal(measured'),
    "11 exposure not checked": ('need(float(old["data_pot"]) == data_pot', 'need(True or float(old["data_pot"]) == data_pot'),
    "12 edges not checked": ('need(np.array_equal(np.asarray(old[f"edges_{k}"], float), edges[k])', 'need(True or np.array_equal(np.asarray(old[f"edges_{k}"], float), edges[k])'),
    "13 denominator not checked": ("need(np.allclose(rows, denom, rtol=1e-3, atol=0.0)", "need(True or np.allclose(rows, denom, rtol=1e-3, atol=0.0)"),
    "14 the third variables stay": ('und.collect_signal_nd(light(f.Get("mc_signal_reco")), [], *box, scale, use_weights=True)\n    td',
                                    'und.collect_signal_nd(f.Get("mc_signal_reco"), [dict(und.EXTRA_AXES[x], name=x) for x in ("eavail", "q3", "W")], *box, scale, use_weights=True)\n    td'),
    "15 background not compared": ('b_top = on_top([bkg[:, 0], bkg[:, 1], b_w], [o_bkg[:, 0], o_bkg[:, 1], np.asarray(ob["bkg_w"], float)]', 'b_top = on_top([bkg[:, 0], bkg[:, 1]], [o_bkg[:, 0], o_bkg[:, 1]]'),
    "16 no POT scale": ("data_pot, _, scale = u2d.get_pot_scales(f)", "data_pot, _, scale = *u2d.get_pot_scales(f)[:2], 1.0"),
    "17 selected weight in place of the true": ('w_truth=sig["w_truth"], w_reco=sig["w_reco"], measured_weights', 'w_truth=sig["w_reco"], w_reco=sig["w_reco"], measured_weights'),
    "18 measured muon in place of the true": ("MCgen=gen, MCreco=reco,", "MCgen=reco, MCreco=reco,"),
    "19 finished files not checked": ("p.exists() and sha256(p) == r[\"files\"][p.name] for p in files)", "p.exists() for p in files)"),
    "20 a file without its record is overwritten": ("    if left:\n", "    if False:\n"),
    "21 detector: today's weights not compared": ("np.array_equal(w[rest], old[rest], equal_nan=True)", "True"),
    "22 detector: the lost events keep the central weight": ("            w = np.asarray(col).astype(np.float32)\n            old = np.load(a.old_dir / f\"{u}_{key}.npy\")\n",
                                                            "            w = np.asarray(col).astype(np.float32)\n            old = np.load(a.old_dir / f\"{u}_{key}.npy\")\n            w[lost] = old[lost]\n"),
    "23 detector: weights that aren't numbers pass": ("need(np.isfinite(w[lost]).all() and", "need(True or"),
    "24 detector: rows not aligned with the central file": ('np.asarray(z["w_truth"], float), np.asarray(z["w_reco"], float)], 0, "simulated events")\n    rest',
                                                           'sig["w_truth"], sig["w_reco"]], 0, "simulated events")\n    rest'),
    "25 detector: the older set always equals": ("bool(b.dtype == w.dtype and np.array_equal(b, w, equal_nan=True))", "True"),
    "26 detector: true and selected weights swapped": ('(("wt", sig["extra_wt"][k]), ("wr", sig["extra_wr"][k]))', '(("wt", sig["extra_wr"][k]), ("wr", sig["extra_wt"][k]))'),
    "27 check: not finite isn't counted": ("int((~np.isfinite(l)).sum())", "0"),
    "28 check: negative isn't reported": ('if row["not_finite"] or row["negative"]:', 'if row["not_finite"] > 9:'),
    "29 check: the others are all events": ('("others", ok & ~is_lost)', '("others", ok)'),
    "30 check: ratio to the wrong central weight": ('(("wt", "w_truth"), ("wr", "w_reco")):\n            first', '(("wt", "w_reco"), ("wr", "w_truth")):\n            first'),
    "31 any number of lost events": ("need(rows.size == MISSING,", "need(True or rows.size == MISSING,"),
    "32 a missing branch passes": ("need(bool(tree.GetBranch(b)),", "need(True or bool(tree.GetBranch(b)),"),
    "33 background not compared with its own weights": ("np.asarray(ob[\"bkg_w\"], float)], 0 if central else 100", "b_w[:len(o_bkg)]], 0 if central else 100"),
    "34 the background file names another event file": ('"npz_sha256": sha256(a.out), "axes": []', '"npz_sha256": sha256(a.old_npz), "axes": []'),
}
RUN = "import sys; sys.path.extend(p for p in sys.argv[1].split(':') if p); import pytest; sys.exit(pytest.main(['-p','no:cacheprovider','-q','-x','test_two_variable_inputs.py']))"


def one(item):
    name, change = item
    repo = Path(sys.argv[1]).resolve() / name.split()[0]
    shutil.copytree(HERE.parent, repo / "nd-unfolding", ignore=lambda d, n: [x for x in n if x == "__pycache__" or (Path(d) == HERE.parent and x != "one_program" and not x.endswith(".py"))])
    f = repo / "nd-unfolding/one_program" / P
    text = f.read_text()
    if change:
        assert text.count(change[0]) == 1, f"{name}: found {text.count(change[0])} times"
        f.write_text(text.replace(*change))
    r = subprocess.run([sys.executable, "-B", "-c", RUN, os.environ.get("PYTEST_FROM", "")], cwd=f.parent, capture_output=True, text=True,
                       env=dict(os.environ, PYTHONPATH=os.environ.get("PYTHONPATH", str(HERE.parents[1] / "2d-unfolding"))))
    shutil.rmtree(repo)
    return name, r.returncode, (r.stdout.strip().splitlines() or [r.stderr[-200:]])[-1]


def main():
    assert not any(Path(sys.argv[1]).iterdir()), "the scratch folder must be empty"
    name, rc, last = one(("0", None))
    print(f"BASELINE rc {rc}: {last}", flush=True)
    if rc:
        return 1
    killed = 0
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "1"))) as ex:
        for name, rc, last in ex.map(one, MUTS.items()):
            killed += rc == 1
            print(f"{'KILLED' if rc == 1 else 'MISSED'} {name}: {last}", flush=True)
    print(f"killed {killed} of {len(MUTS)}")
    return int(killed != len(MUTS))


if __name__ == "__main__":
    sys.exit(main())
