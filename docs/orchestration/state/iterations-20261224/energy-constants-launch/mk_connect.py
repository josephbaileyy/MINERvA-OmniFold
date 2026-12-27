#!/usr/bin/env python3
"""Make connect_constants.sh from factor167-20261227's launcher by the edits below; nothing else differs.   mk_connect.py [--check]"""
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / "measurement-paper/5d-community-20261024/ensemble-20261207/factor167-20261227/connect_factor167.sh"
SRC_SHA = "769f6bda2d8e4326d742b35949b16ff72fd5f7af13f360e50b51e1966fcc9ca3"
OUT = HERE / "connect_constants.sh"
USE = 'echo "REFUSED: usage: <sha> <token> submit | fetch{} [--check-only]"; exit 2;'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def edits():
    return [
        ("# The factor on the measured available energy, 1.67 against 1.17: the launcher (factor167-20261227): ONE attached connect to saul per call. GENERATED\n"
         "# by mk_factor167.py from shapes139-20261225's connect_shapes139.sh; do not hand-edit. As there:",
         "# Science's energy-constants job: the launcher (energy-constants-launch): ONE attached connect to saul per call. GENERATED\n"
         "# by mk_connect.py from factor167-20261227's connect_factor167.sh; do not hand-edit. As there:"),
        ("a fetch's s.out, a tar of the products, goes", "a fetch's s.out, a tar of the job's files, goes"),
        ("#   connect_factor167.sh <sha256 of this file named in the GO> <cov2d window token> submit [--check-only]\n"
         "#   connect_factor167.sh <sha256 of this file named in the GO> <cov2d window token> fetch <PW name> [--check-only]\n"
         "# submit makes one new PW, writes the package's files there, makes one sparse clone and submits ONE CPU job on m5425; fetch prints its logs and brings the products. The\n",
         "#   connect_constants.sh <sha256 of this file named in the GO> <cov2d window token> submit | fetch [--check-only]\n"
         "# submit makes one sparse clone and the job's two folders and submits ONE CPU job on m5425; fetch prints names, sizes and sums and brings the job's files. The\n"),
        ("OUTROOT=/Users/josephbailey/ibu-chi-data/factor167\n", "OUTROOT=/Users/josephbailey/ibu-chi-data/energy-constants\n"),
        ("REPOROOT=$HERE/../../../../../../..\n", "REPOROOT=$HERE/../../../../..\n"),
        ("CLOSEDROOT=/home/agent/ibu-chi-data/factor167-closed\n", "CLOSEDROOT=/home/agent/ibu-chi-data/energy-constants-closed\n"),
        ("SL_SHA=91d3161b61e6dab5cfccf678b437f0fad791c13f8b64967a212fa7fdf7432673\n", f"SL_SHA={sha(HERE / 'submit_remote.sh')}\n"),
        ("SF_SHA=0d81ba9538d13bfaac99617f9ffa3d7467ef29b215144c378fadc74323d0a4b0\n", f"SF_SHA={sha(HERE / 'fetch_remote.sh')}\n"),
        ('  submit) [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } || { ' + USE.format(" <PW name>"),
         '  submit) [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } || { ' + USE.format("")),
        ('  fetch)  [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } || { ' + USE.format(" <PW name>"),
         '  fetch)  [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } || { ' + USE.format("")),
        ("          PWN=$4; FLAG=${5:-}; SCRIPT=$SF; PIN=$SF_SHA; WALL=1200\n"
         '          [[ "$PWN" =~ ^factor167-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a factor167 PW name"; exit 2; }\n'
         '          RCMD="exec timeout -k 10 900 nice -n 19 bash -s fetch $PWN" ;;\n',
         "          FLAG=${4:-}; SCRIPT=$SF; PIN=$SF_SHA; WALL=1200\n"
         '          RCMD="exec timeout -k 10 900 nice -n 19 bash -s fetch" ;;\n'),
        ("  *) " + USE.format(" <PW name>").rstrip(";"), "  *) " + USE.format("").rstrip(";")),
    ]


def make():
    if sha(SRC) != SRC_SHA:
        raise SystemExit("the 1.67 launcher is another file")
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
