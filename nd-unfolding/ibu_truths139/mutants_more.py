"""Planted faults for more_truths139.py: each one is put into a copy of the program, and its tests must notice it. python3 -B mutants_more.py"""
import concurrent.futures as cf
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEXT = (HERE / "more_truths139.py").read_text()
FAULTS = [
    ('first for t, (_, first, _, _)', 'first + 1 for t, (_, first, _, _)'),
    ('d["w_truth"], rat, 1.0)\n    return s5e', 'd["w_truth"], rat, 0.9)\n    return s5e'),
    ('s5e_deform.ratio_weight(d["MCgen"], d["edges"], d["w_truth"], rat, 1.0)', 's5e_deform.ratio_weight(d["MCgen"], d["edges"], d["w_reco"], rat, 1.0)'),
    ('if tuple(rat["axes"]) != RUNG[1]:', 'if False:'),
    ('closure_inputs(d, np.ones(len(r)))', 'closure_inputs(d, r)'),
    ('pvl_lib.closure_inputs(d, r)', 'pvl_lib.closure_inputs(d, r * r)'),
    ('bench.truth(np.ones(len(r)), seed)', 'bench.truth(r, seed)'),
    ('d["w_truth"], d["w_reco"]), exp', 'd["w_truth"], d["w_reco"] * r), exp'),
    ('full_experiment(bench, r) if t == FULL else half_experiment(bench, r, SEED[t])', 'half_experiment(bench, r, SEED.get(t, 818000))'),
    ('for t in TRUTHS:\n        res = half', 'for t in TRUTHS[:4]:\n        res = half'),
    ('"rms_b"], w["rms_b"])]', '"rms_b"], q["rms_b"])]'),
    ('[(q["rho"], w["rho"])]', '[]'),
    ('or q["cells_in_rho"] != w["n_S"]', ''),
    ('apart["all of the simulation"] = abs(', 'apart["all of the simulation"] = 0 * abs('),
    ('"pass": max(apart.values()) <= M.TOLERANCE135', '"pass": True'),
    ('path if sha is None else M.pinned(path, sha)', 'path'),
    ('or meta.get("code_sha256") != code()', ''),
    ('or meta.get("truths") != list(TRUTHS)', ''),
    ('M.pinned((closure_dir if t == FULL else run_dir) / path, listed[path])', '(closure_dir if t == FULL else run_dir) / path'),
    ('(meta.get("closure"), meta', '(True, meta'),
    ('(meta.get("pseudo_seed"), meta', '(SEED[t], meta'),
    ('SEED[t], RATIO[t][1])', 'SEED[t], said[1])'),
    ('or meta.get("input_npz_sha256") != M.EVENTS["v2"]:\n            raise Stop(f"{path}: isn', 'or False:\n            raise Stop(f"{path}: isn'),
    ('M.agree(mine[f"{t}__xtrue_flat"], true)', 'M.agree(true, true)'),
    ('M.agree(ours, np.array(theirs, float))', 'M.agree(ours, ours)'),
    ('"pseudo_signal_events": "expected_signal"', '"pseudo_signal_events": "pseudo_signal_events"'),
    ('"template_weight_in_window": "template_weight_in_window"}', '}'),
    ('grade["verdict"] == "exceeds"', 'grade["verdict"] != "exceeds"'),
    ('d.get("read") != "shapes" or', ''),
    ('!= {k: bound[k] for k in ("without", "with", "shifts")}', '== {}'),
    ('set(out) != set(TRUTHS) or', ''),
    ('or any(set(v) != {"without", "with"} for v in out.values())', ''),
    ('rows[f"IBU, {M.PRIMARY}"]["grades"]', 'rows["IBU, 10"]["grades"]'),
    ('if m == "with" else "without it"', 'if m == "without" else "without it"'),
    ('"OmniFold": omnifold[t][m]', '"OmniFold": omnifold[t]["with"]'),
    ('== (i, o)]', '== (o, i)]'),
    ('M.grades(fd, row["bias"], cov, t)', 'M.grades(fd, row["bias"], cov, "W2")'),
    ('if len(lines) == 1 else None', 'if lines else None'),
    ('mine = load_mine(a.mine, mine_sha)', 'mine = load_mine(a.mine)'),
    ('if "not equal" in (same', 'if "never" in (same'),
    ('json.loads(M.pinned(path, sha).read_text())\n    if d.get', 'json.loads(path.read_text())\n    if d.get'),
    ('"135" if folder is None else "139"', '"135"'),
    ('raise Stop(f"{a.out} exists', 'print(f"{a.out} exists'),
    ('f"{len(TRUTHS)} truths" ', 'f"{len(TRUTHS)} truths {M.KS}" '),
    ('    for rel, sha in CODE.items():\n        M.pinned(M.REPO / rel, sha)\n', ''),
]


def one(i):
    old, new = FAULTS[i]
    if TEXT.count(old) != 1:
        return i, "NOT PLACED"
    with tempfile.TemporaryDirectory() as t:
        nd = Path(t) / "nd-unfolding"
        nd.mkdir()
        for p in HERE.parent.iterdir():
            if p.name != HERE.name:
                (nd / p.name).symlink_to(p)
        for p in HERE.parents[1].iterdir():
            if p.name != "nd-unfolding":
                (Path(t) / p.name).symlink_to(p)
        (nd / HERE.name).mkdir()
        for name in ("ibu_truths139.py", "test_ibu_truths139.py", "test_more_truths139.py"):
            (nd / HERE.name / name).write_bytes((HERE / name).read_bytes())
        (nd / HERE.name / "more_truths139.py").write_text(TEXT.replace(old, new) if i >= 0 else TEXT)
        r = subprocess.run([sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider", "-x", "-q", str(nd / HERE.name / "test_more_truths139.py")],
                           capture_output=True, text=True, env=os.environ | {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
    return i, "noticed" if r.returncode == 1 else f"NOT NOTICED (rc {r.returncode})"


if __name__ == "__main__":
    FAULTS.append(("import argparse\n", "import argparse  # no fault\n"))
    with cf.ThreadPoolExecutor(int(os.environ.get("WORKERS", "1"))) as pool:
        said = dict(pool.map(one, range(len(FAULTS))))
    clean = said.pop(len(FAULTS) - 1)
    for i, x in said.items():
        if x != "noticed":
            print(x, FAULTS[i])
    print(f"{sum(x == 'noticed' for x in said.values())} of {len(said)} faults noticed; without a fault the tests {'pass' if clean == 'NOT NOTICED (rc 0)' else 'FAIL'}")
