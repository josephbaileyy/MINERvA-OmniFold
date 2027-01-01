#!/usr/bin/env python3
"""Make connect_planes.sh from energy-constants-launch's launcher by the edits below; nothing else differs.   mk_connect.py [--check]"""
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "energy-constants-launch/connect_constants.sh"
SRC_SHA = "4e8fbc8854abcaaee7ddbe443ccbbd82ff75eb9ace31c4f0f559e4777b344979"
OUT = HERE / "connect_planes.sh"
OLD_USE = 'echo "REFUSED: usage: <sha> <token> submit | fetch [--check-only]"; exit 2'
USE = 'echo "REFUSED: usage: <sha> <token> submit <none | name[,name...]> | fetch [--check-only]"; exit 2'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def edits():
    return [
        ("# Science's energy-constants job: the launcher (energy-constants-launch): ONE attached connect to saul per call. GENERATED\n"
         "# by mk_connect.py from factor167-20261227's connect_factor167.sh;",
         "# Science's planes job: the launcher (simulated-planes-launch): ONE attached connect to saul per call. GENERATED\n"
         "# by mk_connect.py from energy-constants-launch's connect_constants.sh;"),
        ("#   connect_constants.sh <sha256 of this file named in the GO> <cov2d window token> submit | fetch [--check-only]\n",
         "#   connect_planes.sh <sha256 of this file named in the GO> <cov2d window token> submit <names> | fetch [--check-only]\n"
         "# <names>: our other jobs that the signed form lets run beside this one, as name[,name...], or `none`.\n"),
        ("OUTROOT=/Users/josephbailey/ibu-chi-data/energy-constants\n", "OUTROOT=/Users/josephbailey/ibu-chi-data/simulated-planes\n"),
        ("SL_SHA=fa94676fdd8d9ac617ad9b6c6031a9daebafd8ad13c6aa836f93c0c8ede9bba9\n", f"SL_SHA={sha(HERE / 'submit_remote.sh')}\n"),
        ("SF_SHA=8fa003e9c1a8e5e388f11379116779bff1fbc682d77d3fe83cd1df922d958b5d\n", f"SF_SHA={sha(HERE / 'fetch_remote.sh')}\n"),
        ('  submit) [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } || { ' + OLD_USE + "; }\n          FLAG=${4:-}; SCRIPT=$SL;",
         '  submit) [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } || { ' + USE + "; }\n"
         '          [[ "$4" =~ ^[A-Za-z0-9_]+(,[A-Za-z0-9_]+)*$ ]] || { echo "REFUSED: not a list of job names"; exit 2; }\n'
         "          FLAG=${5:-}; SCRIPT=$SL;"),
        ('nice -n 19 bash -s submit" ;;', 'nice -n 19 bash -s submit $4" ;;'),
        ('  fetch)  [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } || { ' + OLD_USE, '  fetch)  [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } || { ' + USE),
        ("  *) " + OLD_USE, "  *) " + USE),
    ]


def make():
    if sha(SRC) != SRC_SHA:
        raise SystemExit("the constants launcher is another file")
    t = SRC.read_text()
    for old, new in edits():
        if t.count(old) != 1:
            raise SystemExit(f"{t.count(old)} places, not one: {old[:90]!r}")
        t = t.replace(old, new)
    return t


def main(argv):
    if argv not in ([], ["--check"]):
        raise SystemExit(__doc__)
    if argv:
        ok = OUT.is_file() and OUT.read_text() == make()
        print("OK" if ok else "DIFFERS", OUT.name)
        return 0 if ok else 1
    OUT.write_text(make())
    OUT.chmod(0o755)
    print(sha(OUT), OUT.name)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
