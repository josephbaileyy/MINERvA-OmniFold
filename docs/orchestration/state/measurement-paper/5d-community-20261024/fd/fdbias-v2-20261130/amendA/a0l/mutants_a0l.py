"""Mutants for a0l.py: each mutates a copy outside the repository, runs test_a0l.py on it (A0L_MODULE, A0L_REPO), and
is KILLED only if a test in its target class fails. Exact-count anchors; exit 0 only if every mutant is killed."""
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
    ("native-any-schema", "Classify", 'if model == "ratio_nd" and schema == NATIVE_SCHEMA:', 'if model == "ratio_nd":'),
    ("eavail-native", "Classify", 'if (model, schema) == ADAPTER_I:\n        return "ADAPTER-I"',
     'if (model, schema) == ADAPTER_I:\n        return "NATIVE"'),
    ("unknown-as-native", "Classify", 'if not found:\n        return "UNKNOWN-NOT-COMMITTED"',
     'if not found:\n        return "NATIVE"'),
    ("adapter2-any", "Classify", 'if model == "f4" and schema in ADAPTER_II_SCHEMAS:', 'if model == "f4":'),
    ("family-unknown-counts", "Family", 'if "UNKNOWN-NOT-COMMITTED" in v:\n        return "NO-NATIVE-MEMBER-UNLESS-UNKNOWN-RESOLVES"',
     'if "UNKNOWN-NOT-COMMITTED" in v:\n        return "HAS-NATIVE-MEMBER"'),
    ("closure-pin-floor", "Spec", 'return "closure", ratio[entry["name"]]', 'return "closure", ratio.get("floor", "x")'),
    ("no-blind", "Controls", 'if got != AMENDMENT_SHA256:', 'if False:'),
    ("no-pin", "Controls", "        if got != want:\n            raise Refusal(f\"C-PIN", "        if False:\n            raise Refusal(f\"C-PIN"),
    ("no-cap", "Controls", "            if n not in text:", "            if False:"),
    ("sums-first-line", "Lookup", "        if sha == pin:\n            return name.removeprefix(\"./\")",
     "        return name.removeprefix(\"./\")"),
    ("build-drops-gibuu-a7", "Family", '"GiBUU": ("stage0c_gibuu", "A7_gibuu")', '"GiBUU": ("stage0c_gibuu",)'),
]
src = (HERE / "a0l.py").read_text()
surv = err = 0
with tempfile.TemporaryDirectory() as td:
    for name, target, old, new in MUTANTS:
        if src.count(old) != 1:
            print(f"MUTANT {name}: ERROR (anchor count {src.count(old)})"); err += 1; continue
        m = Path(td) / "a0l.py"; m.write_text(src.replace(old, new))
        r = subprocess.run([sys.executable, "-I", str(HERE / "test_a0l.py")], capture_output=True, text=True,
                           env={**os.environ, "A0L_MODULE": str(m), "A0L_REPO": REPO})
        failed = re.findall(r"^(?:FAIL|ERROR): \S+ \(__main__\.(\w+)\.", r.stderr, re.M)
        if target in failed:
            print(f"MUTANT {name}: KILLED by its target ({failed.count(target)} in {target}; {len(failed) - failed.count(target)} other)")
        else:
            print(f"MUTANT {name}: SURVIVED (failed classes: {sorted(set(failed))})"); surv += 1
print(f"MUTANTS {len(MUTANTS)}; not killed by their target: {surv}; anchor errors: {err}")
sys.exit(1 if surv or err else 0)
