#!/usr/bin/env python3
"""Plant one fault at a time in a copy of the package and run the case that should notice it.   faults_job.py [JOBS [FIRST [LAST]]], with the variables of test_job.py and NEWREAD_REPO.
A run that hits the time limit counts as not decided, not as noticed."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
J, I, R = "job.sh", "rootio.py", "reading.py"
W = ("", "Reading")
FAULTS = [                                # case, test, file, old, new
    ("good", "Job.test_good", J, 'logs+=("$W', 'logs=("$W'), ("good", "Job.test_good", J, 'cd / && rm -rf -- "${T:?}"', "true"), ("signal", "Job.test_stops", J, "tree $$; wait", "true"),
    ("flux moved", "Job.test_stops", J, "flux check || rc=2", "flux check"), ("value", "Job.test_another_output_is_a_stop_verdict", J, 'whole and slim" || SAME=no', 'whole and slim" || true'),
    ("slim crash", "Job.test_another_output_is_a_stop_verdict", J, "else SAME=no; fi", "else :; fi"), ("slim crash", "Job.test_another_output_is_a_stop_verdict", J, 'grep -hE "Can', 'true "Can'),
    ("unreached", "Job.test_the_store", J, '[ -n "$DOOR" ] ||', "true ||"), ("unreached", "Job.test_the_store", J, 'finish 4 "NOT', 'finish 2 "NOT'), ("other size", "Job.test_the_store", J, '["size"] == int(n), p', '["size"], p'),
    ("one bad copy", "Job.test_the_store", J, 'wait "$k" || bad=1', 'wait "$k"'), ("no far slim", "Job.test_the_store", J, "FROM=mem; REMOTE=null", "FROM=far; REMOTE=null"),
    ("changed file", "Job.test_stops", J, "--strict PACKAGE.sha256 ) ||", "--strict PACKAGE.sha256 ) || true ||"), ("other commit", "Job.test_stops", J, '[ "$h" = "$M" ] &&', "true &&"),
    ("other source", "Job.test_stops", J, '= "$want" ] ||', '!= "" ] ||'), ("other patch", "Job.test_stops", J, '= "$PATCHED" ] ||', '!= "" ] ||'), ("no room", "Job.test_stops", J, '-ge "$NEED_SHM_KIB"', '-ge 0'),
    ("not empty", "Job.test_stops", J, '&& [ -z "$(ls -A "$W")" ]', ""), ("no build", "Job.test_stops", J, "wait $B ||", "wait $B || true ||"),
    ("good", "Job.test_good", I, 'tree.SetBranchStatus("*", 0)', "pass"), ("good", "Job.test_good", I, "min(int(rows), tree.GetEntries())", "-1"),
    ("one bad copy", "Job.test_the_store", I, "!= int(size)", "== 0"),
    ("value", "Job.test_another_output_is_a_stop_verdict", R, 'x[k].member("fVal") != y[k].member("fVal")', "False"), ("differs", "Job.test_another_output_is_a_stop_verdict", R, "need(kinds[0] == kinds[1]", "need(True"),
    ("other columns", "Job.test_stops", R, "if new[c] != old[k][n][c]", "if False"), ("other columns", "Job.test_stops", R, "sorted(set(old[k][n]) - set(new))", "[]"),
    ("good", "Job.test_good", R, "{cols} columns, {bad}", "{cols} columns, {rows} rows, {bad}"), ("good", "Job.test_good", J, 'rm -rf "$T"/run-* "$T"/*.root', "true"),
    (*W, R, "for x in (np.asarray(b.data), b.byte_offsets)", "for x in (np.asarray(b.data),)"), ("not emptied", "Job.test_stops", J, '[ ! -e "$T" ] || echo "MEM', 'true || echo "MEM'),
    (*W, R, "< REMOTE_H", "<= REMOTE_H + 1"), (*W, R, "<= MEMORY_H", "<= MEMORY_H + 1"), (*W, R, 't["same"] == "no"', "False"), (*W, R, 'need(t["same"] in ("yes", "no")', "need(True"), (*W, R, "len(names) == int(n) and", ""),
    (*W, R, "and which not in out", ""), (*W, R, 'set(out) == {"truth", "mc", "data"} and', ""), (*W, R, '"mc": 10698265309826', '"mc": 10698265309827'), (*W, R, "/ 3600", "/ 3000"),
]


def one(k):
    case, test, name, old, new = FAULTS[k]
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / "read-test"
        shutil.copytree(PKG, d, ignore=shutil.ignore_patterns("__pycache__"))
        t = (d / name).read_text()
        if t.count(old) != 1:
            return k, f"BAD: {t.count(old)} places"
        (d / name).write_text(t.replace(old, new))
        try:
            r = subprocess.run([sys.executable, "-B", str(d / "tests/test_job.py"), test], capture_output=True, text=True, timeout=300, env={**os.environ, "NEWREAD_KEEP": "", **({"NEWREAD_CASES": case} if case else {})})
        except subprocess.TimeoutExpired:
            return k, "NOT DECIDED: time limit"
        if r.returncode and re.search(r"(?m)^FAILED \(failures=", r.stderr):
            return k, "noticed"
        return k, "NOT NOTICED" if r.returncode == 0 else "BAD: the tests did not run: " + r.stderr[-300:]


def main():
    a = [int(x) for x in sys.argv[1:]]
    n, todo = 0, range((a[1] if a[1:] else 1) - 1, a[2] if a[2:] else len(FAULTS))
    with ThreadPoolExecutor(a[0] if a else 3) as ex:
        for k, what in ex.map(one, todo):
            n += what == "noticed"
            print(f"{k + 1:2d} {what}: {FAULTS[k][0] or 'rule'}: {FAULTS[k][2]}: {FAULTS[k][3].strip()[:60]!r} -> {FAULTS[k][4].strip()[:40]!r}", flush=True)
    print(f"{n} of {len(todo)} faults noticed (numbers {todo.start + 1} to {todo.stop})")
    return n != len(todo) or not todo


if __name__ == "__main__":
    sys.exit(main())
