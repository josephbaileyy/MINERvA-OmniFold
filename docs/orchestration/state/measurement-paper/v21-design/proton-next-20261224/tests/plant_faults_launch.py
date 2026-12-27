"""Planted faults in the launch scripts: each must fail the tests meant to catch it.   python3 -B tests/plant_faults_launch.py [workers [numbers, by comma]]"""
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[5]
REL = PKG.relative_to(REPO)
J, FE, MK = "job.sh", "fetch_remote.sh", "mk_pnext.py"
F = [
    (J, '|| end 2 "STOP bad PW [$PW]"', "|| true", "Job.test_a_bad_start_stops_before_the_reading"),
    (J, 'sent.sha256 || end 2 "STOP a sent file changed"', "sent.sha256 || true", "Job.test_a_bad_start_stops_before_the_reading"),
    (J, '|| end 2 "STOP $PY lacks numpy, uproot or awkward"', "|| true", "Job.test_a_bad_start_stops_before_the_reading"),
    (J, '|| end 2 "STOP $ENVF lacks numpy, scikit-learn or LightGBM"', "|| true", "Job.test_a_bad_start_stops_before_the_reading"),
    (J, '[ "$r" -eq 0 ] || [ "$r" -eq 3 ] || end 4 "STOP the reading"', "true", "Job.test_a_stopped_simulation_part_gives_no_fit"),
    (J, '|| [ "$r" -eq 3 ] ||', "||", "Job.test_a_stopped_data_part_still_gives_the_fit"),
    (J, '[ "$r" -eq 0 ] || end 3', "true || end 3", "Job.test_a_stopped_data_part_still_gives_the_fit"),
    (J, 'timeout -k 10 "$READ" ', "", "Job.test_the_reading_and_the_fit_have_a_time_limit"),
    (J, 'timeout -k 10 "$left" ', "", "Job.test_the_reading_and_the_fit_have_a_time_limit"),
    (J, '[ "$left" -ge "$MINFIT" ] ||', "true ||", "Job.test_the_reading_and_the_fit_have_a_time_limit"),
    (J, "- RESERVE - $(date", "- $(date", "Job.test_the_reading_and_the_fit_have_a_time_limit"),
    (J, '[ "$f" -eq 0 ] && ', "", "Job.test_a_failed_fit_or_a_changed_file"),
    (J, ' && [ -s out/fit.txt ]', "", "Job.test_a_failed_fit_or_a_changed_file"),
    (J, "sent.sha256 out/events.sha256 ||", "sent.sha256 ||", "Job.test_a_failed_fit_or_a_changed_file"),
    (J, "sent.sha256 out/events.sha256 ||", "out/events.sha256 ||", "Job.test_a_failed_fit_or_a_changed_file"),
    (J, "READ=1200", "READ=1600", "Package"),
    (J, "LIMIT=1800", "LIMIT=7200", "Package"),
    (J, "envs/omnifold_py310", "envs/omnifold_py311", "Package"),
    (J, "/merged/runEventLoop", "/merged2/runEventLoop", "Package"),
    (J, "--out out/read.txt", "--out read.txt", "Job.test_from_submit_to_the_fetch"),
    (FE, 'for f in "$PW"/out/*;', 'for f in "$PW"/out/fit*;', "Job.test_from_submit_to_the_fetch"),
    (FE, '[ "$n" -le 1000000 ] ||', "true ||", "Job.test_from_submit_to_the_fetch"),
    (FE, '== SIZES"; find "$PW"', '== SIZES"; find "$PW/out"', "Job.test_from_submit_to_the_fetch"),
    (FE, 'readable plain file"; RC=3', 'readable plain file"', "Job.test_from_submit_to_the_fetch"),
    (FE, "=~ ^pnext-", "=~ pnext-|x|", "Job.test_from_submit_to_the_fetch"),
    (MK, "        if sha(out[f]) != s:", "        if False:", "Package"),
    (MK, "runEventLoopOmniFold_G2_FPS_MEFHC.root", "runEventLoopOmniFold_G2_MEFHC.root", "Package"),
    (MK, "a44b2fcfbdca3ad9", "a44b2fcfbdca3ad8", "Package"),
    (MK, '    if sha((HERE / "RULE.md").read_bytes()) != RULE:', "    if False:", "Package"),
    (MK, '27360e7d60fb88f8', '27360e7d60fb88f9', "Package"),
    (MK, 'for f in ("1B_MC.txt", "1B_Data.txt"):', 'for f in ("1B_MC.txt",):', "Remote"),
]


def one(k):
    name, a, b, test = F[k]
    with tempfile.TemporaryDirectory() as d:
        t = Path(d) / "repo"
        # the package is copied, everything else it uses is linked
        for p in (REL.parent / "proton-mult-g0-20261220", Path("2d-unfolding"), Path("nd-unfolding"), Path("docs/orchestration/fleet-power"),
                  Path("docs/orchestration/state/measurement-paper/5d-community-20261024"), Path("docs/orchestration/state/v2-20261130"),
                  Path("docs/orchestration/state/data-survey-20261022")):
            (t / p).parent.mkdir(parents=True, exist_ok=True)
            (t / p).symlink_to(REPO / p)
        shutil.copytree(PKG, t / REL, ignore=shutil.ignore_patterns("__pycache__"))
        p = t / REL / name
        x = p.read_text()
        assert x.count(a) == 1, (k, x.count(a))
        p.write_text(x.replace(a, b))
        r = subprocess.run([sys.executable, "-B", str(t / REL / "tests/test_launch.py"), test], capture_output=True, text=True, timeout=110)
    bad = sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", r.stderr, re.M)))
    if not bad and r.returncode:                       # the generator refused, so no test could start: its own last line
        bad = "no package: " + r.stderr.strip().splitlines()[-1]
    if "FileNotFoundError" in bad:                     # this copy lacks a file: that says nothing about the fault
        return "NO RESULT %d %s" % (k, bad)
    return "%s %d %s %r -> %r %s" % ("CAUGHT" if bad else "SURVIVED", k, name, a[:60], b[:40], bad)


if __name__ == "__main__":
    todo = [int(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else range(len(F))
    with ThreadPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 4) as ex:
        for line in ex.map(one, todo):
            print(line, flush=True)
