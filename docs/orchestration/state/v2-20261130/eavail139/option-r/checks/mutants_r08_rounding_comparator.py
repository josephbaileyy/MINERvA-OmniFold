#!/usr/bin/env python3
"""Mutants for r08_rounding_comparator.py: one exact replacement each in a temporary copy, run under its tests; a
baseline of the unmutated copy must pass first. Exit 0 only if every mutant is killed."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC, TEST = "r08_rounding_comparator.py", "test_r08_rounding_comparator.py"
M = [("K_COVER_3", "K_COVER = 2.0", "K_COVER = 3.0"),
     ("NO_SQRT2", "sp = math.sqrt(2) * sd1[k]", "sp = sd1[k]"),
     ("R07", "r08 = rows[8]", "r08 = rows[7]"),
     ("LE_TO_LT_SHRUNK", 'covered = r08["dev"] <= K_COVER * r08["sd_pair"]', 'covered = r08["dev"] < 0.99 * K_COVER * r08["sd_pair"]'),
     ("NO_ABS", 'dev = abs(float(c["delta_exact"]) - float(c["delta_first"]))', 'dev = float(c["delta_first"]) - float(c["delta_exact"])'),
     ("ORDER_OFF", 'if not isinstance(cells, list) or [c.get("cell") for c in cells] != CELLS:', 'if not isinstance(cells, list):'),
     ("SD_POSITIVE_OFF", 'if not all(v > 0 for v in sd1):', 'if False:'),
     ("PIN_OFF", 'if hashlib.sha256(b).hexdigest() != want:', 'if False:'),
     ("ENS1_NO_SQRT96", 'sd1b = [v * math.sqrt(96) for v in', 'sd1b = [v for v in'),
     ("OUT_EXISTS_OFF", "    if out.exists():\n", "    if False:\n")]


def main():
    src = (HERE / SRC).read_text()
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        shutil.copyfile(HERE / TEST, d / TEST)
        run = lambda: subprocess.run([sys.executable, "-B", TEST], cwd=d, capture_output=True).returncode
        (d / SRC).write_text(src)
        if run() != 0:
            print("BASELINE FAILED"); return 2
        print("BASELINE ok")
        surv = []
        for n, o, w in M:
            if src.count(o) != 1:
                print(f"{n}: ANCHOR"); return 2
            (d / SRC).write_text(src.replace(o, w))
            r = run()
            print(f"{n}: {'KILLED' if r else 'SURVIVED'}")
            if not r:
                surv.append(n)
    print(f"{len(M) - len(surv)}/{len(M)} killed" + (f"; survivors {surv}" if surv else ""))
    return 0 if not surv else 1


if __name__ == "__main__":
    sys.exit(main())
