#!/usr/bin/env python3
"""Plant one fault at a time in a copy of the package and run the tests: each must be noticed.   faults_stepa_launch.py [JOBS [FIRST]]
The copy is a shared clone of HEAD with this folder's files put over it. A run that hits the time limit counts as not decided, not as noticed."""
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[8]
REL = PKG.relative_to(REPO)
S, F, C = "submit_remote.sh", "fetch_remote.sh", "connect_stepa.sh"
R, L = "Run", "Launcher"
FAULTS = [
    (R, S, "'$2 == j {f=1}", "'0 {f=1}"), (R, S, '$2 == j && $4 != "0"', '$2 == j && $4 == "0"'), (R, S, '[ -z "$cv" ] || stop', 'true || stop'), (R, S, '[ ! -e "$d" ] && [ ! -L "$d" ] || stop', 'true || stop'),
    (R, S, "n <= ($5 - $4) / 2", "1"), (R, S, '[ "${BASH_REMATCH[2]}" -ge "$NEED_INODES" ]', "true"), (R, S, "--parsable --hold", "--parsable"), (R, S, "NODE_FAIL|PREEMPTED", "NODE_FAIL|RUNNING"),
    (R, S, '"$DM" "$M") || stop "sbatch"', '"$DM") || stop "sbatch"'), (R, S, '"Account=$ACC" ', ""), (R, S, '"TimeLimit=$TL" ', ""),
    (R, S, r"\ QOS=regular(_[01])?\ ", r"\ QOS="), (R, S, r"\ NumNodes=1(-1)?\ ", r"\ NumNodes="), (R, S, r"\ Reason=JobHeld(User)?\ ", r"\ Reason="), (R, S, "\nSENT=1\n", "\n"),
    (R, S, 'scontrol release "$JOB" || stop "release $JOB"', 'scontrol release "$JOB"'), (R, S, 'timeout 20 scancel "$JOB"', "true"), (R, S, "\nSUMS_SHA=", "\nSUMS_SHA=0"),
    (R, S, "INODE_CAP=150", "INODE_CAP=5"), (R, S, "TL=01:30:00", "TL=04:00:00"), (R, S, 'echo "read back:', 'true "read back:'), (R, S, "W=$P/stepa-t1;", "W=$P/stepa-t2;"), (R, S, "$DM/$PKG/step-a/job.sh", "$DM/$PKG/read-test/job.sh"),
    (R, F, '! grep -qx "$id" <<< "$sq" ||', "true ||"), (R, F, '[ "$st" = "COMPLETED 0:0" ] ||', "true ||"), (R, F, '[ -f "$W/tables.sha256" ] && [ ! -L "$W/tables.sha256" ]', '[ -f "$W/tables.sha256" ]'), (R, F, 'echo "MISSING $f"; RC=3', 'echo "MISSING $f"'),
    (R, F, '-gt 2000000 ]', '-gt 9000000 ]'), (R, F, "-printf '%P\\n'", "-printf '%P %s bytes\\n'"), (R, F, '{print $1 "  " $3}', "1"), (R, F, '[ "$n" = "$TABLES" ] ||', "true ||"),
    (R, F, 'else echo "MISSING $W/tables.sha256"; RC=3', 'else echo "MISSING $W/tables.sha256"'), (R, F, "TABLES=1922", "TABLES=1921"), (R, F, '! -path "$W/tables/*" ', ""),
    (L, S, "NODE_H=1.5", "NODE_H=1.6"), (L, C, '[ ! -e "$STOPFILE" ] && [ ! -L "$STOPFILE" ] ||', "true ||"), (L, C, "SCRIPT=$SF; PIN=$SF_SHA", "SCRIPT=$SL; PIN=$SL_SHA"), (L, C, '[ "${l%% *}" = "$GOSHA" ] ||', "true ||"),
]


def one(k):
    group, name, old, new = FAULTS[k]
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / "r"
        g = lambda *a: subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *a], check=True, capture_output=True)
        g("clone", "-q", "--shared", "--no-checkout", str(REPO), str(d))
        g("-C", str(d), "sparse-checkout", "set", "--cone", "docs/orchestration/fleet-power", str(REL), str(REL.parent / "read-test"), str(REL.parent / "step-a"), "docs/orchestration/state/iterations-20261224/energy-constants-launch")
        g("-C", str(d), "checkout", "-q", "--detach")
        shutil.rmtree(d / REL, ignore_errors=True)
        shutil.copytree(PKG, d / REL, ignore=shutil.ignore_patterns("__pycache__"))
        p = d / REL / name
        t = p.read_text()
        if t.count(old) != 1:
            return k, f"BAD: {t.count(old)} places"
        p.write_text(t.replace(old, new))
        try:
            r = subprocess.run([sys.executable, "-B", str(d / REL / "tests/test_stepa_launch.py"), "-f", group], capture_output=True, text=True, timeout=300)
        except subprocess.TimeoutExpired:
            return k, "NOT DECIDED: time limit"
        if r.returncode and re.search(r"(?m)^FAILED \((failures|errors)=", r.stderr):
            return k, "noticed"
        return k, "NOT NOTICED" if r.returncode == 0 else "BAD: the tests did not run"


def main():
    n, todo = 0, range(int(sys.argv[2]) - 1 if sys.argv[2:] else 0, len(FAULTS))
    with ThreadPoolExecutor(int(sys.argv[1]) if sys.argv[1:] else 3) as ex:
        for k, what in ex.map(one, todo):
            n += what == "noticed"
            print(f"{k + 1:2d} {what}: {FAULTS[k][1]}: {FAULTS[k][2].strip()[:70]!r} -> {FAULTS[k][3].strip()[:40]!r}", flush=True)
    print(f"{n} of {len(todo)} faults noticed (numbers {todo.start + 1} to {todo.stop})")
    return n != len(todo) or not todo


if __name__ == "__main__":
    sys.exit(main())
