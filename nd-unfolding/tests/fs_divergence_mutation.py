#!/usr/bin/env python3
"""Mutation check of the fix study's step (ii) code: each mutant must make tests/test_fs_divergence.py fail.

    python -B nd-unfolding/tests/fs_divergence_mutation.py [--python PY]

Runs on a copy of nd-unfolding/ (and step2/connect/) in a private temporary directory (never the live tree), baseline first: the unmutated
copy must pass. One mutant at a time, serially.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ND = Path(__file__).resolve().parents[1]
# step2/connect/, relative to nd-unfolding/
CONNECT = ("../docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
           "fix-study-20261209/step2/connect/")

MUTANTS = [
    ("fs_divergence_analyze.py", 'ORDER = (("input", "INPUT-CROSSING-FIRST"), ("structure", "STRUCTURE-FIRST"), ("leaf", "LEAF-ONLY"),\n         ("score", "SCORE-CROSSING-FIRST"), ("update", "UPDATE-FIRST"))',
     'ORDER = (("input", "INPUT-CROSSING-FIRST"), ("leaf", "LEAF-ONLY"), ("structure", "STRUCTURE-FIRST"),\n         ("score", "SCORE-CROSSING-FIRST"), ("update", "UPDATE-FIRST"))', "within-stage order"),
    ("fs_divergence_analyze.py", '    elif differ:\n        rec["status"] = "REPEAT BROKEN"', '    elif False:\n        rec["status"] = "REPEAT BROKEN"',
     "G0 (b) dropped"),
    ("fs_divergence_analyze.py", '    if not all(a.values()):', '    if False:', "G0 (a) dropped"),
    ("fs_divergence_analyze.py", '    if g0rec["status"] != "HOLDS":', '    if g0rec["status"] == "NEVER":', "jitters read after a failed G0"),
    ("fs_divergence_analyze.py", '            if sha256_path(self.div / name) != h:', '            if False:', "trace hashes unchecked"),
    ("fs_divergence_analyze.py", '    out["structure_declared"] = not th_eq', '    out["structure_declared"] = not thb_eq',
     "declared structure read in bin space"),
    ("fs_divergence_analyze.py", '        crossed.append(int((leaves(text, xb, threads) != leaves(text, xj, threads)).any(axis=1).sum()))',
     '        crossed.append(0)', "scoring not read"),
    ("fs_divergence_analyze.py", '"reading": study_reading(pairs, "bin_space"), "reading_declared": study_reading(pairs, "declared"),',
     '"reading": study_reading(pairs, "declared"), "reading_declared": study_reading(pairs, "declared"),',
     "A1 primary reading reverted to declared"),
    ("fs_divergence_probe.py", '            raise Refusal(f"JITTER NOT APPLIED: {json.dumps(trace.J)}")', '            pass',
     "J not enforced"),
    ("fs_divergence_probe.py", '    if len(pairs) != 1 or pairs[0] not in allowed:', '    if len(pairs) < 1:', "pair check loosened"),
    ("fs_divergence_probe.py", '        if prev is not None and prev["digest"] == dig and prev["dataset_params"] == dsp:',
     '        if prev is not None:', "partition reused for a different matrix"),
    (CONNECT + "fs2_submit.sh", "STAGE=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs\nNPZ=$STAGE/of_inputs_5d.npz",
     "STAGE=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs\nNPZ=/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz",
     "the submit script reads a protected original"),
    ("sbatch_fs2.sh", "#SBATCH --export=ALL,HOME=/global/homes/j/josephrb",
     "#SBATCH --export=ALL,HOME=/global/homes/j/josephrb\n# scratch /pscratch/sd/j/josephrb", "the job names an ancestor of a protected path"),
    (CONNECT + "fs2_submit.sh", "sbatch --time=$TLIMIT --qos=$QOS --job-name", "sbatch --time=$TLIMIT --job-name",
     "the real sbatch drops the debug QOS"),
    (CONNECT + "fs2_submit.sh", 'if [ "$tl" != "$TLIMIT" ] || [ "$qos_ok" != 1 ]; then', 'if [ "$tl" != "$TLIMIT" ]; then',
     "the QOS readback is not enforced"),
    (CONNECT + "fs2_launch.sh", '[[ $TOKEN =~ ^ACK-COV2D-[A-Za-z0-9-]{1,80}$ ]] || { echo', '[[ $TOKEN =~ ^ACK-COV2D- ]] || { echo',
     "the launcher accepts a malformed token"),
    (CONNECT + "fs2_submit.sh", '[[ $TOKEN =~ ^ACK-COV2D-[A-Za-z0-9-]{1,80}$ ]] || { rm -f', '[[ -n x ]] || { rm -f',
     "the submit script runs without a window token"),
]


def run_tests(py: str, root: Path) -> int:
    env = dict(os.environ, OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
               PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run(["nice", "-n", "19", py, "-B", "-W", "ignore", "-m", "unittest",
                        str(root / "nd-unfolding" / "tests" / "test_fs_divergence.py")],
                       capture_output=True, text=True, env=env, cwd=root)
    return r.returncode


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--python", default=sys.executable)
    a = ap.parse_args()
    base = os.environ.get("TMPDIR") or None
    with tempfile.TemporaryDirectory(dir=base) as t:
        root = Path(t).resolve() / "c"  # unittest maps a path to a module only if it is under the cwd, unaliased
        shutil.copytree(ND, root / "nd-unfolding", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (root / "2d-unfolding").mkdir()  # s5n_pseudo.code_digests hashes the driver (read, never imported here)
        shutil.copy2(ND.parent / "2d-unfolding" / "unfold_2d_omnifold_unbinned.py", root / "2d-unfolding")
        shutil.copytree((ND / CONNECT).resolve(), (root / "nd-unfolding" / CONNECT).resolve())  # tests.Paths reads it
        rc = run_tests(a.python, root)
        print(f"baseline rc={rc}", flush=True)
        if rc != 0:
            print("BASELINE FAILS: no mutant is read")
            return 2
        killed = 0
        for f, old, new, what in MUTANTS:
            p = root / "nd-unfolding" / f
            text = p.read_text()
            if text.count(old) != 1:
                print(f"MISSING {what}: the anchor is not unique in {f}")
                return 2
            p.write_text(text.replace(old, new))
            rc = run_tests(a.python, root)
            p.write_text(text)
            ok = rc != 0
            killed += ok
            print(f"{'KILLED' if ok else 'SURVIVED'} rc={rc} {what}", flush=True)
        print(f"{killed}/{len(MUTANTS)} killed")
        return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
