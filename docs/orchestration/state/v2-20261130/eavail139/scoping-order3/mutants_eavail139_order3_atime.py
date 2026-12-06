#!/usr/bin/env python3
"""Mutants for eavail139_order3_atime.py: one exact replacement each in a temporary copy, run under the tests; a
baseline of the unmutated copy must pass first. Exit 0 only if every mutant is killed."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC, TEST = "eavail139_order3_atime.py", "test_eavail139_order3_atime.py"
MUTANTS = [
    ("FOLLOW_LINKS", "s = e.stat(follow_symlinks=False)", "s = e.stat(follow_symlinks=True)"),
    ("DEPTH_OFF_BY_ONE", "if stat.S_ISDIR(s.st_mode) and d + 1 < depth:", "if stat.S_ISDIR(s.st_mode) and d < depth:"),
    ("WARN_50", "WARN_DAYS, PURGE_DAYS = 49, 56", "WARN_DAYS, PURGE_DAYS = 51, 56"),
    ("PURGE_70", "WARN_DAYS, PURGE_DAYS = 49, 56", "WARN_DAYS, PURGE_DAYS = 49, 70"),
    ("AGE_FROM_MTIME", "if age(r[4]) >= WARN_DAYS]", "if age(r[3]) >= WARN_DAYS]"),
    ("NO_RELATION_CHECK", "    if bad:\n        print(json.dumps({\"refused\": \"protected relation\"", "    if False:\n        print(json.dumps({\"refused\": \"protected relation\""),
    ("NO_ABOVE", '    if q.startswith(p + "/"):\n        return "ABOVE"', '    if False:\n        return "ABOVE"'),
    ("NO_LIST_SHA", "if hashlib.sha256(PROTECTED.encode()).hexdigest() != PROTECTED_SHA256:", "if False:"),
    ("MISSING_RC0", "rc = rc or 6", "rc = rc or 0"),
    ("NO_BUDGET", "if len(out) >= budget:", "if False:"),
    ("NO_REALPATH_CHECK", "    if linked:\n", "    if False:\n"),
    ("OPENS_FILE", "s = e.stat(follow_symlinks=False)", "s = e.stat(follow_symlinks=False); open(e.path, 'rb').close() if e.is_file(follow_symlinks=False) else None"),
]


def main():
    src = (HERE / SRC).read_text()
    with tempfile.TemporaryDirectory(prefix="o3-mut-") as t:
        d = Path(t)
        shutil.copyfile(HERE / TEST, d / TEST)
        run = lambda: subprocess.run(["nice", "-n", "10", sys.executable, "-B", TEST], cwd=d,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300).returncode
        (d / SRC).write_text(src)
        if run() != 0:
            print("BASELINE FAILED"); return 2
        print("BASELINE ok")
        surv = []
        for name, old, new in MUTANTS:
            if src.count(old) != 1:
                print(f"{name}: ANCHOR count {src.count(old)}"); return 2
            (d / SRC).write_text(src.replace(old, new))
            rc = run()
            print(f"{name}: {'KILLED' if rc else 'SURVIVED'}")
            if rc == 0:
                surv.append(name)
    print(f"{len(MUTANTS) - len(surv)}/{len(MUTANTS)} killed" + (f"; survivors {surv}" if surv else ""))
    return 0 if not surv else 1


if __name__ == "__main__":
    sys.exit(main())
