#!/usr/bin/env python3
"""Plant one fault at a time in a copy of the package and run the tests: each must be noticed.   faults_planes.py [JOBS [FIRST [LAST]]]
The copy is a shared clone of HEAD with this folder's files put over it. A run that hits the time limit counts as not decided, not as noticed."""
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[6]
REL = PKG.relative_to(REPO)
S, F, U = "submit_remote.sh", "fetch_remote.sh", "unpack_planes.py"
R, L = "Run", "Launcher"
FAULTS = [
    (R, S, "|movedpass|", "|"), (R, S, "|energy_constants|", "|"), (R, S, "|c6a|", "|"), (R, S, "|rdx_s|", "|"), (R, S, "'^(planes|", "'^("),
    (R, S, '[ -z "$un" ] || stop', "true || stop"), (R, S, "NF && !($2 in w)", "NF && 0"), (R, S, "for (i = 1; i <= n; i++) w[a[i]]", "w[a[1]]"),
    (R, S, """grep -qE "$NEVER" || stop""", """grep -qE "$NEVER" || true"""), (R, S, '-le "$MAX_KIB" ]', '-ge 0 ]'), (R, S, '-le "$MAX_INODES" ]', '-ge 0 ]'),
    (R, S, "NFILES=12", "NFILES=11"),
    (R, S, '$2 == j && $4 != "0"', '$2 == j && $4 == "0"'),
    (R, S, '[ -z "$cv" ] || stop', 'true || stop'), (R, S, '[ ! -e "$d" ] && [ ! -L "$d" ] || stop', 'true || stop'),
    (R, S, "n <= ($5 - $4) / 2", "1"), (R, S, '[ "${BASH_REMATCH[2]}" -ge "$NEED_INODES" ]', "true"),
    (R, S, '[ "$n" -eq "$NFILES" ] && [ "$want" = "$have" ] || stop', "true || stop"), (R, S, 'u " regular file " $2', 'u " regular file " $2 + 1'),
    (R, S, "--parsable --hold", "--parsable"), (R, S, "NODE_FAIL|PREEMPTED", "NODE_FAIL|RUNNING"), (R, S, '"$DM" "$M") || stop "sbatch"', '"$DM") || stop "sbatch"'),
    (R, S, '"Account=$ACC" ', ""), (R, S, '"TimeLimit=$TL" ', ""), (R, S, r"\ QOS=regular(_[01])?\ ", r"\ QOS="), (R, S, r"\ NumNodes=1(-1)?\ ", r"\ NumNodes="),
    (R, S, r"\ Reason=JobHeld(User)?\ ", r"\ Reason="), (R, S, "\nSENT=1\n", "\n"), (R, S, 'scontrol release "$JOB" || stop "release $JOB"', 'scontrol release "$JOB"'),
    (R, S, 'timeout 20 scancel "$JOB"', "true"), (R, S, "SUMS_SHA=349", "SUMS_SHA=348"), (R, S, "SB_SHA=1a", "SB_SHA=1b"), (R, S, "LIST_SHA=9", "LIST_SHA=8"), (R, S, "INODE_CAP=150", "INODE_CAP=50"),
    (R, F, '! grep -qx "$id" <<< "$q" ||', "true ||"), (R, F, '&& [ -z "$other" ] ||', "||"), (R, F, "exec 3>&1 1>&2", "exec 3>&1"),
    (R, F, 'sha256sum -c --quiet --strict SHA256SUMS ) > /dev/null 2>&1', "true )"), (R, F, '| grep -vx SHA256SUMS |', "|"), (R, F, '|| RC=5', "|| RC=0"),
    (R, F, '= "$(printf', '!= "$(printf'), (R, F, 'row "$W" "$f"; done', 'row "$W" "$f"; cat "$W/$f"; done'),
    (R, U, "== want[n]", "!= 0"), (R, U, "set(got) == set(want)", "True"), (R, U, "and m.name not in got", ""),
    (R, U, 'and re.search(rf"(?m)^SENT {len(want)} of 9 files$", log)', ""),
    (L, S, "NODE_H=0.1", "NODE_H=0.2"), (L, "connect_planes.sh", '[ ! -e "$STOPFILE" ] && [ ! -L "$STOPFILE" ] ||', "true ||"),
    (L, "connect_planes.sh", '  SOUT=$CLOSEDROOT/$MODE-$TS\n', "  SOUT=$OUT/x\n"), (L, "connect_planes.sh", '[ "$st" = "$ME 700" ] ||', "true ||"),
    (L, "connect_planes.sh", "bash -s submit $4", "bash -s submit none"),
    (L, "connect_planes.sh", "SCRIPT=$SF; PIN=$SF_SHA", "SCRIPT=$SL; PIN=$SL_SHA"),
]


def one(k):
    group, name, old, new = FAULTS[k]
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / "r"
        g = lambda *a: subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *a], check=True, capture_output=True)
        g("clone", "-q", "--shared", "--no-checkout", str(REPO), str(d))
        g("-C", str(d), "sparse-checkout", "set", "--cone", "docs/orchestration/fleet-power", str(REL), str(REL.parent / "energy-constants-launch"), str(REL.parent / "simulated-planes"),
          "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/factor167-20261227")
        g("-C", str(d), "checkout", "-q", "--detach")
        shutil.rmtree(d / REL, ignore_errors=True)
        shutil.copytree(PKG, d / REL, ignore=shutil.ignore_patterns("__pycache__"))
        p = d / REL / name
        t = p.read_text()
        if t.count(old) != 1:
            return k, f"BAD: {t.count(old)} places"
        p.write_text(t.replace(old, new))
        try:
            r = subprocess.run([sys.executable, "-B", str(d / REL / "tests/test_planes_launch.py"), "-f", group], capture_output=True, text=True, timeout=300)
        except subprocess.TimeoutExpired:
            return k, "NOT DECIDED: time limit"
        if r.returncode and re.search(r"(?m)^FAILED \((failures|errors)=", r.stderr):
            return k, "noticed"
        return k, "NOT NOTICED" if r.returncode == 0 else "BAD: the tests did not run"


def main():
    n, todo = 0, range(int(sys.argv[2]) - 1 if sys.argv[2:] else 0, int(sys.argv[3]) if sys.argv[3:] else len(FAULTS))
    with ThreadPoolExecutor(int(sys.argv[1]) if sys.argv[1:] else 3) as ex:
        for k, what in ex.map(one, todo):
            n += what == "noticed"
            print(f"{k + 1:2d} {what}: {FAULTS[k][1]}: {FAULTS[k][2].strip()[:70]!r} -> {FAULTS[k][3].strip()[:40]!r}", flush=True)
    print(f"{n} of {len(todo)} faults noticed (numbers {todo.start + 1} to {todo.stop})")
    return n != len(todo) or not todo


if __name__ == "__main__":
    sys.exit(main())
