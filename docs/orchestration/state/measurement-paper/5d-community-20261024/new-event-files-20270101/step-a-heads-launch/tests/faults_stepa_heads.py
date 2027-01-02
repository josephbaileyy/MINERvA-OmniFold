#!/usr/bin/env python3
"""Plant one fault at a time in a throw-away clone and run the tests: each fault has to be noticed.   python3 -B tests/faults_stepa_heads.py CLONE [processes]
CLONE is a clone that nobody needs; it is never pushed. HEADS_PY as for the tests. A time-out is inconclusive, not noticed."""
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REL = PKG.relative_to(Path(__file__).resolve().parents[8])
R, C = "read_remote.sh", "connect_heads.sh"
FAULTS = [
    ("another word than read is accepted", R, '[ "$1" = read ] ||', '[ -n "$1" ] ||'),
    ("more than one word is accepted", R, '[ "$#" -eq 1 ] &&', '[ "$#" -ge 1 ] &&'),
    ("the log's other lines come along", R, '(\\. Bailing)?$" "$LOG"', '.*" "$LOG"'),
    ("the log's line comes more than once", R, "| sort -u |", "| cat |"),
    ("no word when the log is missing", R, 'else echo "no log"; fi', "fi"),
    ("the package's sums aren't checked", R, "if hashlib.sha256(raw).hexdigest() != SUMS[name]:", "if False:"),
    ("access times move", R, "os.O_NOFOLLOW | os.O_NOATIME)", "os.O_NOFOLLOW)"),
    ("links are followed", R, "os.O_RDONLY | os.O_NOFOLLOW |", "os.O_RDONLY |"),
    ("the table code's own columns are left out of data", R, 'want["data"]["MasterAnaDev"] |= own - mc', "pass"),
    ("the table code's own columns are left out of the simulation", R, 'want["mc"]["MasterAnaDev"] |= own - data', "pass"),
    ("the truth tree's own columns are left out", R, 'want["mc"]["Truth"] |= mc', "pass"),
    ("the exposure is left out", R, 'd["Meta"] = {"POT_Used"}', "pass"),
    ("the type isn't looked at", R, 'f"{c} {t}" for c, t in leaves', 'f"{t}" for c, t in leaves'),
    ("whether a tree has rows is turned round", R, '"rows" if got[t][0] else "no rows"', '"no rows" if got[t][0] else "rows"'),
    ("a missing tree isn't named", R, '"no tree" if t not in got else', '"rows" if t not in got else'),
    ("a missing column counts as usual", R, 'got[t][1].get(c, "missing")', "got[t][1].get(c, describe([('TLeafD', c)]))"),
    ("files with another header aren't a kind of their own", R, "if r[3][c] != usual[c])), []).append", "if False)), []).append"),
    ("trees without rows aren't a kind of their own", R, "found.setdefault((r[2], tuple(", "found.setdefault((good[0][2], tuple("),
    ("the new files are read too", R, 'if r[1] == "old"]', "]"),
    ("the comparison with the new files always says yes", R, "same = hashlib", "same = True or hashlib"),
    ("the comparison with the new files always says no", R, "same = hashlib", "same = False and hashlib"),
    ("files that can't be read aren't named", R, 'print("   %s: %s" % (r[0], r[3]))', "pass"),
    ("files that can't be read are forgotten", R, "sys.exit(3 if bad or not jobs else 0)", "sys.exit(0)"),
    ("the exit code is lost", R, 'exit "$RC"', "exit 0"),
    ("the launcher sends another script", C, "SF=$HERE/read_remote.sh", "SF=$HERE/other_remote.sh"),
    ("the launcher's sum is another", C, "SF_SHA=", "SF_SHA=0"),
    ("the launcher asks for too little time", C, "WALL=1200", "WALL=60"),
    ("the remote limit is gone", C, "exec timeout -k 10 900 nice", "exec nice"),
]


def one(job):
    n, (what, name, old, new) = job
    d = Path(tempfile.mkdtemp(prefix="heads-fault-", dir="/dev/shm"))
    try:
        subprocess.run(["git", "clone", "-q", "--no-checkout", "--shared", str(CLONE), str(d / "c")], check=True)
        keep = ["docs/orchestration/fleet-power", str(REL.parent)]
        subprocess.run(["git", "-C", str(d / "c"), "sparse-checkout", "set", "--cone", *keep], check=True)
        subprocess.run(["git", "-C", str(d / "c"), "checkout", "-q", "--detach", HEAD], check=True)
        p = d / "c" / REL / name
        t = p.read_text()
        if t.count(old) != 1:
            return n, what, f"NOT PLANTED ({t.count(old)} places)"
        p.write_text(t.replace(old, new))
        if name == R:                                                      # the launcher's sum follows, so only the fault itself can be noticed
            subprocess.run([sys.executable, "-B", str(p.parent / "mk_connect.py")], check=True, capture_output=True)
        try:
            r = subprocess.run([sys.executable, "-B", str(p.parent / "tests/test_stepa_heads.py")], capture_output=True, text=True, timeout=300)
        except subprocess.TimeoutExpired:
            return n, what, "INCONCLUSIVE (time-out)"
        bad = [x.split()[1] for x in r.stderr.splitlines() if x.startswith(("FAIL:", "ERROR:"))]
        return n, what, f"noticed by {bad[0]}" if r.returncode and bad else "NOT NOTICED"
    finally:
        shutil.rmtree(d)


CLONE = Path(sys.argv[1]).resolve()
HEAD = subprocess.run(["git", "-C", str(CLONE), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
with tempfile.TemporaryDirectory(dir="/dev/shm") as cache:
    os.environ["HEADS_CACHE"] = cache                                      # the made-up event files don't depend on a fault: the first, faultless run makes them
    r = subprocess.run([sys.executable, "-B", str(CLONE / REL / "tests/test_stepa_heads.py")], capture_output=True, text=True)
    if r.returncode or "skipped" in r.stderr:
        raise SystemExit("without a fault the tests don't all pass:\n" + r.stderr[-1500:])
    made = {p.name: p.stat().st_size for p in Path(cache).iterdir()}
    with ThreadPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else 4) as pool:
        got = list(pool.map(one, enumerate(FAULTS, 1)))
    if made != {p.name: p.stat().st_size for p in Path(cache).iterdir()}:
        raise SystemExit("a fault changed the made-up event files")
for n, what, r in got:
    print(f"{n:3d}  {r:45s} {what}")
ok = sum(r.startswith("noticed") for *_, r in got)
print(f"{ok} of {len(FAULTS)} noticed, at {HEAD}")
sys.exit(ok != len(FAULTS))
