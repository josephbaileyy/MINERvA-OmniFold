"""Planted faults in the launch scripts: each must fail the tests meant to catch it.   python3 -B plant_launch.py [FIRST LAST]
Needs a checkout with the package in docs/orchestration/state/measurement-paper/v21-design/, and $FLEET_HOSTS_REPO (fleet_test_support.py)."""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PKG = Path(__file__).resolve().parent
REPO = PKG.parents[5]
REL = PKG.relative_to(REPO)
J, FE, MK = "job.sh", "fetch_remote.sh", "mk_pions.py"
FETCH, WRITE = "Remote.test_from_submit_to_the_fetch", "Package.test_write_and_check"
F = [
    (J, "READ=900", "READ=1300", "Package"), (J, "LISTS=400", "LISTS=700", "Package"), (J, "LIMIT=1800", "LIMIT=7200", "Package"), (J, "envs/omnifold_py310", "envs/omnifold_py311", "Package"),
    (J, "/merged/runEventLoop", "/merged2/runEventLoop", "Package"), (J, "envs/root_6_28", "envs/root_6_30", "Package"), (J, "--sums s1_npz_sha256.txt", "--sums s1.txt", FETCH),
    (J, "--manifests manifests", "--manifests .", FETCH), (J, "--carried carried", "--carried .", FETCH), (J, "--out out/read.txt", "--out read.txt", FETCH), (J, "--g0 .", "--g0 carried", FETCH),
    (FE, 'for f in "$PW"/out/*;', 'for f in "$PW"/out/fit*;', FETCH), (FE, '[ "$n" -le 1000000 ] ||', "true ||", FETCH), (FE, '== SIZES"; find "$PW"', '== SIZES"; find "$PW/out"', FETCH),
    (FE, 'readable plain file"; RC=3', 'readable plain file"', FETCH), (FE, "=~ ^pions-", "=~ pions-|x|", FETCH), (FE, "=~ ^pions-", "=~ ^p[a-z]*-", FETCH), (FE, " sent.sha256; do show", "; do show", FETCH),
    (MK, "        if sha(out[name]) != s:", "        if False:", "Package"), (MK, "    if sha(raw) != GOOD_OLD[name]:", "    if False:", "Package"),
    (MK, "    if not RULE or sha((HERE", "    if RULE and sha((HERE", "Package"), (MK, 'sha((HERE / "RULE.md").read_bytes()) != RULE', "False", "Package"),
    (MK, "    if len(found) != 1:", "    if not found:", "Package"), (MK, "    if len(rows) != 13:", "    if False:", "Package"),
    (MK, 'if not raw.endswith(b"\\n") or end', "if end", "Package"), (MK, 'or end.encode() in raw or', "or", "Package"), (MK, ' or b"\\0" in raw', "", "Package"),
    (MK, 'rows = [f"{selset}  {from_job(\'SELSET\')}"]', 'rows = [f"{selset}  {from_job(\'S1\')}"]', "Package"), (MK, "{from_job('S1')}/{name}", "{from_job('S1')}{name}", "Package"),
    (MK, 'OWN = ("job.sh", "pp_lists.py", ', 'OWN = ("job.sh", ', "Remote.test_submits_one_debug_job"), (MK, '    "manifests/1B_MC.txt": (', '    "1B_MC.txt": (', "Remote.test_submits_one_debug_job"),
    (MK, 'b"INPUTS-139.sha256", b"INPUTS-PIONS.sha256"', 'b"INPUTS-139.sha256", b"INPUTS-PION.sha256"', "Remote.test_submits_one_debug_job"), (MK, "str(len(pins.splitlines()))", "str(len(pins.splitlines()) - 1)", "Remote.test_submits_one_debug_job"),
    (MK, '\\\\ JobState=([A-Z_]+)\\\\  ]]', '\\\\ State=([A-Z_]+)\\\\  ]]', "Remote.test_submits_one_debug_job"), (MK, 'echo "$JOB|$J|$st"', 'echo "$JOB|$st"', "Remote.test_submits_one_debug_job"),
    (MK, 'connect(sha(sub), sha((HERE / "fetch_remote.sh").read_bytes()))', 'connect(sha(sub), sha(sub))', "Launcher"), (MK, 'connect(sha(sub), sha(', 'connect(sha(pins), sha(', "Launcher"),
    (MK, '.replace(b"gencmp139", b"pions")\n    con = once', '.replace(b"gencmp139", b"pion")\n    con = once', "Launcher"),
    (MK, 'if [ "$MODE" = fetch ]', 'if [ "$MODE" = submit ]', "Launcher"), (MK, 'but not s.out itself)"', 'and s.out itself)"', "Launcher"),
    (MK, "            rc |= not same", "            rc = not same", WRITE), (MK, "same = p.is_file() and p.read_bytes() == body", "same = p.is_file()", WRITE),
]


def one(k):
    name, a, b, test = F[k]
    with tempfile.TemporaryDirectory() as d:
        t = Path(d) / "repo"
        for p in (REL.parent / "proton-mult-g0-20261220", REL.parent / "proton-next-20261224", Path("2d-unfolding"), Path("nd-unfolding"), Path("docs/orchestration/fleet-power"),
                  Path("docs/orchestration/state/measurement-paper/5d-community-20261024"), Path("docs/orchestration/state/measurement-paper/phase1")):
            (t / p).parent.mkdir(parents=True, exist_ok=True)
            (t / p).symlink_to(REPO / p)
        shutil.copytree(PKG, t / REL, ignore=shutil.ignore_patterns("__pycache__"))
        p = t / REL / name
        x = p.read_text()
        assert x.count(a) == 1, (k, x.count(a), a)
        p.write_text(x.replace(a, b))
        r = subprocess.run([sys.executable, "-B", str(t / REL / "test_launch.py"), test], capture_output=True, text=True, timeout=110)
    bad = sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", r.stderr, re.M)))
    if not bad and r.returncode:                       # the generator refused, so no test could start: its own last line
        bad = "no package: " + r.stderr.strip().splitlines()[-1]
    if "FileNotFoundError" in str(bad):                # this copy lacks a file: that says nothing about the fault
        return f"NO RESULT {k} {bad}"
    return f"{'CAUGHT' if bad else 'SURVIVED'} {k} {name} {a[:60]!r} -> {b[:40]!r} {bad}"


if __name__ == "__main__":
    first, last = map(int, sys.argv[1:]) if sys.argv[1:] else (0, len(F))
    for k in range(first, min(last, len(F))):
        print(one(k), flush=True)
