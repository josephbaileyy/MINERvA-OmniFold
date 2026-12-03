"""Mutants for fdbias_truths.py: each mutates a copy outside the repository, runs test_fdbias_truths.py on it
(FDBIAS_TRUTHS_MODULE, FDBIAS_TRUTHS_REPO), and is KILLED only if a test in its target class fails. Exact-count anchors;
exit 0 only if every mutant is killed. One mutant per adapter is required by the director (2026-12-02)."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                      check=True).stdout.strip()
MUTANTS = [
    ("adapter-i-wrong-model", "AdapterI", 'return "eavail_shape", 1.0', 'return "ratio_nd", 1.0'),
    ("adapter-ii-wrong-model", "AdapterII", 'II_MODEL = {"s5p-coarse-ratio/1": "coarse_ratio", "s5p-fine-ratio/1": "fine_ratio"}',
     'II_MODEL = {"s5p-coarse-ratio/1": "fine_ratio", "s5p-fine-ratio/1": "coarse_ratio"}'),
    ("native-hijacked", "Identity", "return table[truth] if truth in table else original(truth)",
     'return table[truth] if truth in table else ("eavail_shape", 1.0)'),
    ("no-restore", "Undo", "        fd_1b_toys.truth_model, s5n_pseudo.truth_weight, s5n_pseudo.TRUTHS = saved\n", "        pass\n"),
    ("ii-installed-when-disabled", "Pins", '        if "II" in adapters:\n            s5p_truths.install(s5n_pseudo)',
     '        if True:\n            s5p_truths.install(s5n_pseudo)'),
    ("no-enable-check", "Pins", '            raise Refusal(f"{t} needs an adapter that is not enabled ({adapters})")', '            pass'),
    ("no-schema-check", "Pins", "    if schema not in want:\n        raise Refusal", "    if False:\n        raise Refusal"),
    ("no-pin-match", "Pins", "        if rel and hashlib.sha256((REPO / rel).read_bytes()).hexdigest() == pin:",
     '        if rel and rel.endswith("eavail-ratio-nuwro-over-genie.json"):'),
]
src = (HERE / "fdbias_truths.py").read_text()
surv = err = 0
env0 = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
with tempfile.TemporaryDirectory() as td:
    for name, target, old, new in MUTANTS:
        if src.count(old) != 1:
            print(f"MUTANT {name}: ERROR (anchor count {src.count(old)})"); err += 1; continue
        m = Path(td) / "fdbias_truths.py"; m.write_text(src.replace(old, new))
        r = subprocess.run([sys.executable, "-I", str(HERE / "test_fdbias_truths.py")], capture_output=True, text=True,
                           env={**env0, "FDBIAS_TRUTHS_MODULE": str(m), "FDBIAS_TRUTHS_REPO": REPO})
        failed = re.findall(r"^(?:FAIL|ERROR): \S+ \(__main__\.(\w+)\.", r.stderr, re.M)
        if target in failed:
            print(f"MUTANT {name}: KILLED by its target ({failed.count(target)} in {target}; {len(failed) - failed.count(target)} other)")
        else:
            print(f"MUTANT {name}: SURVIVED (failed classes: {sorted(set(failed))}; rc {r.returncode})"); surv += 1
print(f"MUTANTS {len(MUTANTS)}; not killed by their target: {surv}; anchor errors: {err}")
sys.exit(1 if surv or err else 0)
