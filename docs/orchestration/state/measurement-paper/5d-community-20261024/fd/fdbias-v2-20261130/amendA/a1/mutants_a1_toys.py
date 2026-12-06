#!/usr/bin/env python3
"""Mutant receipt for a1_toys.py: each mutant is one textual change (every occurrence) to a COPY in a temporary
directory, never the live tree. test_a1_toys.py runs against the copy, with A1_TOYS_PATH naming the copy and
A1_TOYS_REPO naming this repository (the copy lies outside it). The unmutated copy runs first and must pass.
Run: python3 -I -B mutants_a1_toys.py [name ...]
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           check=True).stdout.strip())
SRC = (HERE / "a1_toys.py").read_text()
MUTANTS = [
    ("seed-formula", "    return SEED_BASE + BLOCK * k_of(truth) + t\n", "    return SEED_BASE + BLOCK * k_of(truth) + t + 1\n"),
    ("n-bound-off", "1 <= n <= BLOCK and", "1 <= n and"),
    ("duplicate-check-off", "        if s in seen:\n", "        if False:\n"),
    ("range-check-off", "            if lo <= s <= hi:\n", "            if False:\n"),
    ("extra-check-off", "    if clash:\n", "    if False:\n"),
    ("formula-check-off", "        if not (isinstance(t, int) and 0 <= t < BLOCK) or k != k_of(tr) or s != SEED_BASE + BLOCK * k + t:\n", "        if False:\n"),
    ("t-bound-off", "if not (isinstance(t, int) and 0 <= t < BLOCK) or k != k_of(tr)", "if k != k_of(tr)"),
    ("replay-seed-check-off", "        if s not in ll5d.TOY_SEEDS[truth]:\n", "        if False:\n"),
    ("block-check-off", "    if not (isinstance(s, int) and lo <= s < lo + BLOCK):\n", "    if False:\n"),
    ("ut-stop-off", "    if not (np.all(np.isfinite(ut)) and np.all(ut > 0)):\n", "    if False:\n"),
    ("ut-stop-allows-zero", "np.all(ut > 0)):", "np.all(ut >= 0)):"),
    ("reading-check-off", "    if reading not in ll5d.READINGS:\n        raise Refusal(f\"reading", "    if False:\n        raise Refusal(f\"reading"),
    ("r-ignored", "    ui, ub, _, nrec = ll5d_b.nature_inputs(world, load, tags, r)\n    exp, x_true = mc.toy_experiment(inputs, bkg, ui, ub, r, s)\n",
     "    r = np.ones_like(r)\n    ui, ub, _, nrec = ll5d_b.nature_inputs(world, load, tags, r)\n    exp, x_true = mc.toy_experiment(inputs, bkg, ui, ub, r, s)\n"),
    ("r-stage-ll5d-guard-off", '    if "ll5d" in sys.modules or "fd_1b_c2" in sys.modules:\n', "    if False:\n"),
    ("load-r-inputs-check-off", '    if rec.get("inputs_sha256") != world_inputs_sha256:\n', "    if False:\n"),
    ("load-r-sha-check-off", '    if hashlib.sha256(raw).hexdigest() != rec.get("r_sha256"):\n', "    if False:\n"),
    ("load-r-negative-ok", " or np.any(r < 0):", ":"),
    ("load-r-truth-check-off", '    if rec.get("schema") != R_SCHEMA or rec.get("truth") != truth or rec.get("k") != k_of(truth):\n', "    if False:\n"),
    ("toy-stage-record-check-off", '    if truth not in REPLAY and (r_record is None or r_record.get("truth") != truth):\n', "    if False:\n"),
    ("inventory-partial-off", "    if left:\n", "    if False:\n"),
    ("inventory-exact-off", "    if have != want:\n", "    if False:\n"),
    ("capture-skips-surrogate", "    E = np.asarray(X_hat - np.array(X_true), float)\n", "    E = np.asarray(np.array(X_raw) - np.array(X_true), float)\n"),
    ("c-blind-off", "    if bad:\n        raise Refusal(f\"C-BLIND", "    if False:\n        raise Refusal(f\"C-BLIND"),
    ("c-allow-basename-off", "            if name in TABLE_NAMES and not self.open_tables:\n", "            if False:\n"),
    ("c-allow-ancestor-off", '        if kind != "commit" or anc != 0:\n', "        if False:\n"),
    ("c-sign-sigma-off", "        if np.any(1.0 + sigma <= 0):\n", "        if False:\n"),
    ("c-sign-tolerance-loose", "C_SIGN_REL = 1e-12", "C_SIGN_REL = 1e-9"),
    ("c-sign-positive-off", "    if np.any(UT <= 0) or np.any(X_Tk <= 0):\n", "    if False:\n"),
    ("c-sign-shape-off", "    if not (X_k.shape == X_0.shape == UT.shape == r.shape and X_Tk.shape == r.shape[-1:]):\n", "    if False:\n"),
    ("c-sign-lhs-finite-off", "    if not np.all(np.isfinite(lhs)):\n", "    if False:\n"),
    ("c-allow-pin-off", "        if freeze_commit != pinned_freeze:\n", "        if False:\n"),
    ("denominator-stop-off", '    if not res["passes"]:\n', "    if False:\n"),
    ("no-draw-norm-off", 'norm = bool(abs(a.sum() - ref.sum()) <= 1e-9 * ref.sum())', 'norm = True'),
    ("no-draw-bins-loose", "1e-9 * np.abs(ref) + 1e-15 * mx", "1e-3 * np.abs(ref) + 1e-15 * mx"),
    ("prepare-twice-ok", "    if _PREPARED:\n", "    if False:\n"),
    ("prepare-r-twice-ok", "    if _PREPARED_R:\n", "    if False:\n"),
    ("fine-guard-off", '    if truth in FINE and external_npz != "A0-N":\n', "    if False:\n"),
    ("central-seed-swapped", 'est = ll5d_b.SEED_CHECK if role == "seed" else toys.ESTIMATOR_SEED', 'est = toys.ESTIMATOR_SEED'),
    ("seed-check-off", "    if not np.array_equal(a, b_):\n", "    if False:\n"),
    ("order-swapped", 'TRUTHS = ("nominal", "A7_mnvtune", "W2"', 'TRUTHS = ("A7_mnvtune", "nominal", "W2"'),
]


def run_tests(copy: Path):
    env = dict(os.environ, A1_TOYS_PATH=str(copy), A1_TOYS_REPO=str(REPO), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "test_a1_toys.py")], capture_output=True, text=True,
                       env=env, cwd=str(HERE), timeout=1800)
    return p.returncode, sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", p.stderr, re.M)))


def main(argv=None) -> int:
    only = set(sys.argv[1:] if argv is None else argv)
    with tempfile.TemporaryDirectory() as t:
        copy = Path(t) / "a1_toys.py"
        copy.write_text(SRC)
        rc, failed = run_tests(copy)
        print("baseline: rc=%d failed=%s" % (rc, failed), flush=True)
        if rc != 0:
            print("RC=2 (the unmutated copy must pass)")
            return 2
        todo = [m for m in MUTANTS if not only or m[0] in only]
        killed = 0
        for name, old, new in todo:
            n = SRC.count(old)
            if n == 0:
                print("%s: NOT APPLIED (text absent)" % name, flush=True)
                continue
            copy.write_text(SRC.replace(old, new))
            rc, failed = run_tests(copy)
            killed += rc != 0
            print("%s: %s rc=%d occurrences=%d by=%s" % (name, "KILLED" if rc else "SURVIVED", rc, n, failed), flush=True)
        print("TALLY killed=%d survived=%d of %d" % (killed, len(todo) - killed, len(todo)))
        return 0 if killed == len(todo) else 1


if __name__ == "__main__":
    sys.exit(main())
