#!/usr/bin/env python3
"""Write this package's generated files, or check them (the three jobs of the loop tests).

    python3 -B mk_loop.py --repo <a clone with main> [--check]

code.sha256             the files the clone at NERSC holds (files.txt), each with its digest at commit C of submit_head.sh.
submit_remote.sh        the first job's login step: submit_head.sh, each sent file in a quoted heredoc with its sha256, submit_tail.sh.
submit_rest.sh          the later jobs' login step: submit_rest.in.sh with C, the fence, the digests of code.sha256 and fence.txt, the job script,
                        which is newer than C's (JOB), and test D's repair (REPAIR), which C doesn't have.
connect_loop_first.sh   small139-20261222's launcher with its name, title and two script digests changed; its fetch names the first job.
connect_loop_rest.sh    the same launcher with one argument more: both steps take the first job's folder and the job, trees or nets. It looks for the
                        stop file, with the two lines of ../copy-home/connect_loop_copy.sh.
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
END = "@@END-OF-SENT-FILE@@"
SMALL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/small139-20261222/connect_small139.sh"
SMALL_SHA = "7286b2782bda7c112e50ecdb91d30291c40bc5f6a5c8d1ebee12719a6df3d1fe"  # the bytes that submitted small139
OLD_TITLE = "The rounding repeats and the closure runs at 139.57 MeV"
JOB = "nd-unfolding/loop_tests/sbatch_lp.sh"  # of this package's own checkout, not of C
JOB_SHA = "95eddc59098fbdc319ec65cb753db6fda3d1f2e2ed97cf1876268a50ffed2a24"  # it waits for the runs still going when one fails, and calls REPAIR
REPAIR = "nd-unfolding/loop_tests/lp_repair.py"  # likewise; the job script names its sha256 too
REPAIR_SHA = "29cf5e80be46d4a6ff79d5dabf246e9afb238ba132c6585f318cbc9a61d31c3c"
STOPFILE = "STOPFILE=/home/agent/director-tools/hub/NERSC-STOP"
STOPCHECK = '[ ! -e "$STOPFILE" ] && [ ! -L "$STOPFILE" ] || { echo "REFUSED: $STOPFILE exists: no new NERSC step"; exit 3; }'
DRY = '[ -z "${ENS_DRY_RUN+x}" ] || { echo "REFUSED: ENS_DRY_RUN is set in the launcher\'s environment (this class has no dry run)"; exit 2; }'
NAME = "connect_loop139.sh"  # what the first replacement makes of the launcher's own name
USAGE = "<sha> <token> submit | fetch <PW name> [--check-only]"
CALL = "<sha256 of this file named in the GO> <cov2d window token>"
JOBCHECK = '[[ "$PWN" =~ ^loop139-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a loop139 PW name"; exit 2; }'
FIRST = (  # (old, new, how often old occurs)
    (NAME, "connect_loop_first.sh", 2),
    (OLD_TITLE, "The loop tests, their first job", 1),
    ('bash -s fetch $PWN" ;;', 'bash -s fetch $PWN first" ;;', 1),
)
REST = (  # as the missed-event test's launch-rest/mk_rest.py, which made its launcher for the later jobs in the same way
    (NAME, "connect_loop_rest.sh", 2),
    (OLD_TITLE, "The loop tests, their two later jobs", 1),
    (f"{CALL} submit [--check-only]", f"{CALL} submit <PW name> trees|nets [--check-only]", 1),
    (f"{CALL} fetch <PW name> [--check-only]", f"{CALL} fetch <PW name> trees|nets [--check-only]", 1),
    ("# submit makes one new PW, writes the package's files there, makes one sparse clone and submits ONE CPU job on m5425; fetch prints its logs. The\n",
     "# submit works in the first job's PW and its clone and submits ONE CPU job on m5425; fetch prints its logs. The\n", 1),
    (USAGE, "<sha> <token> submit|fetch <PW name> trees|nets [--check-only]", 3),
    ('  submit) [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; }', '  submit) [ "$#" -eq 5 ] || { [ "$#" -eq 6 ] && [ "$6" = --check-only ]; }', 1),
    ("          FLAG=${4:-}; SCRIPT=$SL;", "          PWN=$4; JOBM=$5; FLAG=${6:-}; SCRIPT=$SL;", 1),
    ('bash -s submit" ;;', 'bash -s submit $PWN $JOBM" ;;', 1),
    ('  fetch)  [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; }', '  fetch)  [ "$#" -eq 5 ] || { [ "$#" -eq 6 ] && [ "$6" = --check-only ]; }', 1),
    ("          PWN=$4; FLAG=${5:-}; SCRIPT=$SF;", "          PWN=$4; JOBM=$5; FLAG=${6:-}; SCRIPT=$SF;", 1),
    (f"          {JOBCHECK}\n", "", 1),
    ("mode $MODE, script $PIN", "mode $MODE $PWN $JOBM, script $PIN", 1),
    ('bash -s fetch $PWN" ;;', 'bash -s fetch $PWN $JOBM" ;;', 1),
    ('\nesac\n[ -z "${ENS_DRY_RUN+x}" ]', f'\nesac\n{JOBCHECK}\n[[ "$JOBM" =~ ^(trees|nets)$ ]] || {{ echo "REFUSED: the job is trees or nets"; exit 2; }}\n[ -z "${{ENS_DRY_RUN+x}}" ]', 1),
    ("\nSL=$HERE/submit_remote.sh\n", "\nSL=$HERE/submit_rest.sh\n", 1),
    ("\nHOST_L=saul.nersc.gov\n", f"\nHOST_L=saul.nersc.gov\n{STOPFILE}\n", 1),
    (f"{DRY}\n", f"{DRY}\n{STOPCHECK}\n", 1),
)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def launcher(small, edits, submit):
    t = small.decode().replace("small139", "loop139")
    for old, new, n in edits:
        if t.count(old) != n:
            raise SystemExit(f"{old!r} occurs {t.count(old)} times, not {n}")
        t = t.replace(old, new)
    for var, body in (("SL_SHA", submit), ("SF_SHA", (HERE / "fetch_remote.sh").read_bytes())):
        t, n = re.subn(rf"\n{var}=[0-9a-f]{{64}}\n", f"\n{var}={sha(body)}\n", t)
        if n != 1:
            raise SystemExit(f"{var} occurs {n} times, not once")
    return t.encode()


def generate(repo):
    head = (HERE / "submit_head.sh").read_bytes()
    c = re.search(rb"\nC=([0-9a-f]{40}) ", head).group(1).decode()

    def blob(f):
        return subprocess.run(["git", "-C", repo, "cat-file", "blob", f"{c}:{f}"], capture_output=True, check=True).stdout
    gen = {"code.sha256": "".join(f"{sha(blob(f))}  {f}\n" for f in (HERE / "files.txt").read_text().split()).encode()}
    fence, names = (HERE / "fence.txt").read_bytes(), re.search(rb'\nFENCE="([^"]*)" ', head).group(1)
    if names.split() != fence.split():
        raise SystemExit("submit_head.sh's FENCE is not fence.txt")
    sub = [head]
    for name in ("fence.txt", "inputs.txt", "code.sha256", "run_tests.py"):
        raw = gen.get(name) or (HERE / name).read_bytes()
        if not raw.endswith(b"\n") or END.encode() in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        sub.append(f"put {name} {sha(raw)} <<'{END}'\n".encode() + raw + f"{END}\n".encode())
    gen["submit_remote.sh"] = b"".join(sub) + (HERE / "submit_tail.sh").read_bytes()
    rest, (job, repair) = (HERE / "submit_rest.in.sh").read_text(), [(HERE.parents[6] / f).read_bytes() for f in (JOB, REPAIR)]
    for f, body, want in ((JOB, job, JOB_SHA), (REPAIR, repair, REPAIR_SHA)):
        if sha(body) != want or not body.endswith(b"\n") or END.encode() in body:
            raise SystemExit(f"{f} is not the reviewed one, or cannot be carried in a heredoc")
    if job.count(f"\nREPAIR_SHA={REPAIR_SHA}\n".encode()) != 1:
        raise SystemExit(f"{JOB} asks for another {REPAIR}")
    for old, new in (("@JOB_SHA@", JOB_SHA), ("@JOB@", job.decode()), ("@REPAIR_SHA@", REPAIR_SHA), ("@REPAIR@", repair.decode()), ("@C@", c), ("@CODE_SHA@", sha(gen["code.sha256"])), ("@FENCE_SHA@", sha(fence)), ("@FENCE@", names.decode())):
        if rest.count(old) != 1:
            raise SystemExit(f"{old} occurs {rest.count(old)} times, not once")
        rest = rest.replace(old, new)
    gen["submit_rest.sh"] = rest.encode()
    small = blob(SMALL)
    if sha(small) != SMALL_SHA:
        raise SystemExit("small139's launcher is not the one that ran")
    gen["connect_loop_first.sh"] = launcher(small, FIRST, gen["submit_remote.sh"])
    gen["connect_loop_rest.sh"] = launcher(small, REST, gen["submit_rest.sh"])
    return gen


def main(argv):
    if len(argv) not in (2, 3) or argv[0] != "--repo" or argv[2:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_loop.py --repo <clone> [--check]")
    rc = 0
    for name, body in generate(argv[1]).items():
        p = HERE / name
        if argv[2:]:
            same = p.is_file() and p.read_bytes() == body
            rc |= not same
            print("OK" if same else "DIFFERS", name, sha(body))
        else:
            p.write_bytes(body)
            p.chmod(0o755 if name.endswith(".sh") else 0o644)
            print("wrote", name, sha(body))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
