#!/usr/bin/env python3
"""Plants one fault at a time in a copy of this folder and asks whether the tests notice it.

    python3 -B faults_sr.py [--share K/N] [--jobs J] [--only TEXT] [--lgbm-python PYTHON]

Tests that need LightGBM itself run with ``--lgbm-python``; the others use stand-ins. Prints one line per fault that no test noticed, and a count.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
LGBM = ("test_sr_columns.py", "test_sr_loop.py", "test_sr_test0.py")
COL, LOOP, T0, PROBE, READ, DESIGN = "sr_columns.py", "sr_loop.py", "sr_test0.py", "sr_probe.py", "sr_read.py", "sr_design.py"
OF = {COL: "test_sr_columns.py", LOOP: "test_sr_loop.py", T0: "test_sr_test0.py", PROBE: "test_sr_probe.py", READ: "test_sr_read.py", DESIGN: "test_sr_loop.py"}
FAULTS = [  # file, what is there, what replaces it
    (COL, "ONE_IN = 1000", "ONE_IN = 100"),
    (COL, "MISSED_WITH_A_PARTICLE = 0.98", "MISSED_WITH_A_PARTICLE = 0.90"),
    (COL, '"proton": 938.27208816', '"proton": 939.27208816'),
    (COL, "SHARE = 200.0, 1000.0, 0.1", "SHARE = 200.0, 1000.0, 0.2"),
    (COL, "behind <= NEAR", "behind < NEAR"),
    (COL, "behind > FAR", "behind >= FAR"),
    (COL, "placed & (e > 0)", "(e > 0)"),
    (COL, "np.maximum(block[:, :, 0].astype(np.float64) - MASS[name], 0.0)", "(block[:, :, 0].astype(np.float64) - MASS[name])"),
    (COL, "0.0).sum(1) / 1000.0", "0.0).sum(1)"),
    (COL, "(v - mean[:, None]) ** 2", "np.abs(v - mean[:, None])"),
    (COL, "with_one * ONE_IN <= detected", "with_one * ONE_IN < detected"),
    (COL, 'if k != "atime_ns"}', '}'),
    (COL, "if unmoved(clouds) != before:", "if False:"),
    (PROBE, 'C.main(["--clouds", CLOUDS,', 'C.main(["--clouds", L.CLOUDS + "x",'),
    (LOOP, "SHUFFLE_SEED = 1", "SHUFFLE_SEED = 2"),
    (LOOP, "NEUTRON_BASE, NEUTRON_UNIT, NEUTRON_MOST = 1.3, 0.2, 5.0", "NEUTRON_BASE, NEUTRON_UNIT, NEUTRON_MOST = 1.3, 0.2, 6.0"),
    (LOOP, "if digest(extra) != want:", "if False:"),
    (LOOP, "return t[self.pr] if what == \"fit\" else t[~self.pr]", "return t[self.pr] if what == \"fit\" else t[self.pr][:1].repeat((~self.pr).sum(), 0)"),
    (LOOP, "    for half in (True, False):\n        rows", "    for half in (None,):\n        rows"),
    (LOOP, "columns[rng.permutation(rows)]", "columns[rng.permutation(len(columns))[:len(rows)]]"),
    (LOOP, "if t.true is None or self._role == \"step1\":", "if t.true is None or self._role in (\"step1\", \"reg\"):"),
    (LOOP, "for side in (half, ~half):\n        sel = m & side", "for side in (half | True,):\n        sel = m & side"),
    (LOOP, "if tracer.seen != dict.fromkeys(tracer.want, iters):", "if False:"),
    (LOOP, "every[det] = columns", "every[det] = columns[::-1]"),
    (DESIGN, "for t in (\"q3\", \"gibuu\", \"protons\") for s in SPLITS]", "for t in (\"q3\", \"gibuu\", \"nuwro\") for s in SPLITS]"),
    (T0, '"num_leaves": 63', '"num_leaves": 31'),
    (T0, "PATIENCE, HELD_OUT, HELD_OUT_SEED = 50, 0.1, 42", "PATIENCE, HELD_OUT, HELD_OUT_SEED = 50, 0.2, 42"),
    (T0, "judged = ~side", "judged = side"),
    (T0, "train = np.flatnonzero(side)", "train = np.arange(len(side))"),
    (T0, "sample_weight=w[rest]", "sample_weight=None"),
    (T0, "eval_sample_weight=[w[held]]", "eval_sample_weight=None"),
    (T0, "CLEARLY, HARDLY = 0.95, 0.98", "CLEARLY, HARDLY = 0.96, 0.98"),
    (T0, "CLEARLY, HARDLY = 0.95, 0.98", "CLEARLY, HARDLY = 0.95, 0.97"),
    (T0, "if all(x <= CLEARLY for x in v)", "if any(x <= CLEARLY for x in v)"),
    (T0, "if all(x > HARDLY for x in v)", "if any(x > HARDLY for x in v)"),
    (T0, "more[:, :2] = f[:, :2]", "more[:, :3] = f[:, :3]"),
    (T0, "more[:, NUMBER] = ev[\"n_protons\"]", "more[:, 0] = ev[\"n_protons\"]"),
    (T0, "TRUE_SHARE, LEARNER_TRUTHS = 0.25, (\"q3\", \"gibuu\", \"nuwro\")", "TRUE_SHARE, LEARNER_TRUTHS = 0.25, (\"q3\", \"gibuu\", \"nuwro\", \"protons\")"),
    (T0, "TRUE_SHARE, LEARNER_TRUTHS = 0.25,", "TRUE_SHARE, LEARNER_TRUTHS = 0.5,"),
    (T0, "EXPLAINED, TIMES = 0.5, 2.0", "EXPLAINED, TIMES = 0.4, 2.0"),
    (T0, "EXPLAINED, TIMES = 0.5, 2.0", "EXPLAINED, TIMES = 0.5, 1.5"),
    (T0, "said if strong or said == \"clearly more\" else None", "said"),
    (T0, "h.sum(1).ravel()", "h.sum(2).ravel()"),
    (T0, "rows[cell >= 0], cell[cell >= 0]", "rows, np.maximum(cell, 0)"),
    (T0, "> 1e-9 * np.max(true)", "> 1e9 * np.max(true)"),
    (T0, "[at[rows]]", "[at[rows] - 1]"),
    (PROBE, "TWICE = 2.0", "TWICE = 1.0"),
    (PROBE, "if k == 1:", "if k == iters_of_none:"),
    (PROBE, "(self.w_reco * x)[self.pr]", "(self.wt * x)[self.pr]"),
    (PROBE, "col[\"fifteen\"]\n", "col[\"fifteen\"][::-1]\n"),
    (PROBE, "if k[\"first\"] == \"shuffled\":", "if False:"),
    (PROBE, "no_background=True", "no_background=False"),
    (PROBE, "(col[\"four\"] if k[\"true\"] == \"four\" else S.constant(len(half)))[~half]", "S.constant(len(half))[~half]"),
    (PROBE, "r=r[rows], side=half[rows]", "r=r[rows], side=~half[rows]"),
    (PROBE, "ALONE = 1.5", "ALONE = 1.0"),
    (PROBE, "if code != own_digest():", "if False:"),
    (PROBE, "if hashlib.sha256(raw).hexdigest() != D_RUNS[truth, seed]:", "if False:"),
    (PROBE, "if sha256_path(f) != want:", "if False:"),
    (PROBE, "return [t for t in queued(run_dir, job) if not needs(t) & gone]", "return queued(run_dir, job)"),
    (PROBE, "if ev[\"extra_columns_checked\"] !=", "if False and ev[\"extra_columns_checked\"] !="),
    (PROBE, "and same_code_as_d(meta, dm))\n        if t == D.CONSTANT", ")\n        if t == D.CONSTANT"),
    (PROBE, "today is not None and all(", "True or all("),
    (PROBE, "if read_json(run_dir / \"manifest.json\") != manifest():", "if False:"),
    (PROBE, "if got != case_record(got.get(\"case\")):", "if False:"),
    (PROBE, "elif case_of(d) != a.case:", "elif False:"),
    (PROBE, "why = check_namespace(ns, t, run_dir)", "why = None"),
    (PROBE, "raise Refused(\"a regression takes no runner's arguments\")", "pass"),
    (PROBE, "if product_path(run_dir / \"runs\", t).exists():", "if False:"),
    (READ, "MAX_G, ALSO_SAID, MAX_LOSS = 1.00, 0.90, 1.10", "MAX_G, ALSO_SAID, MAX_LOSS = 0.90, 0.90, 1.10"),
    (READ, "MAX_G, ALSO_SAID, MAX_LOSS = 1.00, 0.90, 1.10", "MAX_G, ALSO_SAID, MAX_LOSS = 1.00, 0.90, 1.20"),
    (READ, "MAX_G, ALSO_SAID, MAX_LOSS = 1.00, 0.90, 1.10", "MAX_G, ALSO_SAID, MAX_LOSS = 1.00, 0.95, 1.10"),
    (READ, "R.gain(data, D.COMMON), []", "R.gain(data, JUDGED), []"),
    (READ, ", HERE.parents[7] / \"nd-unfolding/larger_trees\")", ")"),
    (READ, "ALONE = (\"protons\", \"neutrons\")", "ALONE = (\"protons\",)"),
    (READ, "ALONE = (\"protons\", \"neutrons\")", "ALONE = (\"neutrons\",)"),
    (READ, "data = e.table(kind, \"plain\", JUDGED)", "data = e.table(kind, \"m1\", JUDGED)"),
    (READ, "if done.get(\"controls_pass\") is not True", "if False and done.get(\"controls_pass\") is not True"),
    (READ, "if bad:\n        raise Refused(f\"no result", "if False:\n        raise Refused(f\"no result"),
    (READ, "            if Q.sha256_path(Q.product_path", "            if False and Q.sha256_path(Q.product_path"),
    (READ, "if set(self.sums) != names:", "if False:"),
    (READ, "if a.out.exists():", "if False:"),
    (READ, "if kind not in ran:", "if False:"),
]


def noticed(fault, python: dict) -> bool:
    name, old, new = fault
    text = (HERE / name).read_text()
    if text.count(old) < 1:
        raise SystemExit(f"{name}: the fault's place is gone: {old!r}")
    with tempfile.TemporaryDirectory(prefix="faults-sr-") as tmp:
        real, at = HERE.parents[7], Path(tmp)
        for part in HERE.relative_to(real).parts:  # links to everything beside the way down to this folder
            for f in real.iterdir():
                if f.name != part and f.name != ".git":
                    (at / f.name).symlink_to(f)
            real, at = real / part, at / part
            if real != HERE:
                at.mkdir()
        shutil.copytree(HERE, at, ignore=shutil.ignore_patterns("__pycache__"))
        (at / name).write_text(text.replace(old, new, 1))
        test = OF[name]
        env = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "TMPDIR": tmp}
        try:
            return subprocess.run([python[test], "-B", str(at / test), "-f"], env=env, capture_output=True, timeout=200).returncode != 0
        except subprocess.TimeoutExpired:
            return True


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--share", default="1/1")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", default="")
    ap.add_argument("--lgbm-python", default=sys.executable)
    a = ap.parse_args()
    k, n = (int(x) for x in a.share.split("/"))
    mine = [f for f in FAULTS if a.only in f[0]][k - 1::n]
    python = {t: a.lgbm_python if t in LGBM else sys.executable for t in OF.values()}
    for name in sorted({f[0] for f in mine}):  # without a fault the copy's tests pass: otherwise "noticed" means nothing
        if noticed((name, "", ""), python):
            raise SystemExit(f"{OF[name]} fails without any fault")
    with ThreadPoolExecutor(a.jobs) as pool:
        got = list(pool.map(lambda f: noticed(f, python), mine))
    for f, ok in zip(mine, got):
        if not ok:
            print(f"NOT NOTICED {f[0]}: {f[1]!r} -> {f[2]!r}")
    print(f"{sum(got)} of {len(mine)} faults noticed")
    return 0 if all(got) else 1


if __name__ == "__main__":
    sys.exit(main())
