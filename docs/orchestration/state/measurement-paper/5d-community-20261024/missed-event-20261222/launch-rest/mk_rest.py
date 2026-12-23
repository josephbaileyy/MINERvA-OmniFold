#!/usr/bin/env python3
"""Write this package's launcher, or check it (the main job and Part B of the missed-event test).

    python3 -B mk_rest.py --repo <a clone with main> [--check]

connect_met139_rest.sh   the first run's launcher (launch/connect_met139.sh at commit BASE) with its name, title, usage and two script digests
                         changed, and one argument more: both steps take the first run's folder and the job, main or partb.
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = "connect_met139_rest.sh"
BASE = "445a30c5747fd5801a60e27cf94a5c4520fd01e1"  # the merge of #2736, from which the first run is launched
FIRST = "docs/orchestration/state/measurement-paper/5d-community-20261024/missed-event-20261222/launch/connect_met139.sh"
FIRST_SHA = "74bdcdaee7ba1b3297961cf0ee3b6db1aea450eca57911272c90fd8b67dc7cdc"
USAGE = "<sha> <token> submit | fetch <PW name> [--check-only]"
NEW_USAGE = "<sha> <token> submit|fetch <PW name> main|partb [--check-only]"
JOBCHECK = '[[ "$PWN" =~ ^met139-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a met139 PW name"; exit 2; }'
EDITS = (  # (old, new, how often old occurs)
    ("connect_met139.sh", OUT, 2),
    ("The missed-event test at 139.57 MeV, its first run", "The missed-event test at 139.57 MeV, its main job and Part B", 1),
    (f"{OUT} <sha256 of this file named in the GO> <cov2d window token> submit [--check-only]",
     f"{OUT} <sha256 of this file named in the GO> <cov2d window token> submit <PW name> main|partb [--check-only]", 1),
    (f"{OUT} <sha256 of this file named in the GO> <cov2d window token> fetch <PW name> [--check-only]",
     f"{OUT} <sha256 of this file named in the GO> <cov2d window token> fetch <PW name> main|partb [--check-only]", 1),
    ("# submit makes one new PW, writes the package's files there, makes one sparse clone and submits ONE CPU job on m5425; fetch prints its logs. The\n",
     "# submit works in the first run's PW and its clone and submits ONE CPU job on m5425; fetch prints its logs. The\n", 1),
    (USAGE, NEW_USAGE, 3),
    ('  submit) [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; }', '  submit) [ "$#" -eq 5 ] || { [ "$#" -eq 6 ] && [ "$6" = --check-only ]; }', 1),
    ("          FLAG=${4:-}; SCRIPT=$SL;", f"          PWN=$4; JOBM=$5; FLAG=${{6:-}}; SCRIPT=$SL;", 1),
    ("bash -s submit\" ;;", "bash -s submit $PWN $JOBM\" ;;", 1),
    ('  fetch)  [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; }', '  fetch)  [ "$#" -eq 5 ] || { [ "$#" -eq 6 ] && [ "$6" = --check-only ]; }', 1),
    ("          PWN=$4; FLAG=${5:-}; SCRIPT=$SF;", "          PWN=$4; JOBM=$5; FLAG=${6:-}; SCRIPT=$SF;", 1),
    (f"          {JOBCHECK}\n", "", 1),
    ("mode $MODE, script $PIN", "mode $MODE $PWN $JOBM, script $PIN", 1),
    ("bash -s fetch $PWN\" ;;", "bash -s fetch $PWN $JOBM\" ;;", 1),
    ('\nesac\n[ -z "${ENS_DRY_RUN+x}" ]', f'\nesac\n{JOBCHECK}\n[[ "$JOBM" =~ ^(main|partb)$ ]] || {{ echo "REFUSED: the job is main or partb"; exit 2; }}\n[ -z "${{ENS_DRY_RUN+x}}" ]', 1),
)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def first(repo):
    b = subprocess.run(["git", "-C", repo, "cat-file", "blob", f"{BASE}:{FIRST}"], capture_output=True, check=True).stdout
    if sha(b) != FIRST_SHA:
        raise SystemExit("the first run's launcher is not the approved one")
    return b.decode()


def generate(repo):
    t = first(repo)
    for old, new, n in EDITS:
        if t.count(old) != n:
            raise SystemExit(f"{old!r} occurs {t.count(old)} times, not {n}")
        t = t.replace(old, new)
    for var, name in (("SL_SHA", "submit_remote.sh"), ("SF_SHA", "fetch_remote.sh")):
        t, n = re.subn(rf"\n{var}=[0-9a-f]{{64}}\n", f"\n{var}={sha((HERE / name).read_bytes())}\n", t)
        if n != 1:
            raise SystemExit(f"{var} occurs {n} times, not once")
    return t.encode()


def main(argv):
    if len(argv) not in (2, 3) or argv[0] != "--repo" or argv[2:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_rest.py --repo <clone> [--check]")
    body, p = generate(argv[1]), HERE / OUT
    if argv[2:]:
        same = p.is_file() and p.read_bytes() == body
        print("OK" if same else "DIFFERS", OUT, sha(body))
        return 0 if same else 1
    p.write_bytes(body)
    p.chmod(0o755)
    print("wrote", OUT, sha(body))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
