#!/usr/bin/env python3
"""Make connect_heads.sh from step-a-launch's launcher by the edits below; nothing else differs.   mk_connect.py [--check]"""
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "step-a-launch/connect_stepa.sh"
SRC_SHA = "66b54389a10bebe3adc88e8020076b99d2179b20a839d58be5677faa075139c4"
OUT = HERE / "connect_heads.sh"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def cut(t, a, b):
    """The text from a up to b, b left out."""
    i = t.index(a)
    return t[i:t.index(b, i)]


def edits(t):
    usage = 'echo "REFUSED: usage: <sha> <token> submit | fetch [--check-only]"'
    return [
        (cut(t, "# Steps 0 and A of the rerun", "#   connect_stepa.sh <sha256"),
         "# The headers of step A's old event files (step-a-heads-launch): the launcher: ONE attached connect to saul per call, one mode, read. GENERATED\n"
         "# by mk_connect.py from step-a-launch's connect_stepa.sh; do not hand-edit. Text only comes back, into OUT. It starts no job.\n"),
        ("#   connect_stepa.sh <sha256 of this file named in the GO> <cov2d window token> submit | fetch [--check-only]\n",
         "#   connect_heads.sh <sha256 of this file named in the GO> <cov2d window token> read [--check-only]\n"),
        (cut(t, "# submit makes one sparse clone", "# script goes on stdin"), "# read prints which columns are missing or have another type in the old event files, and one line of a log. The\n"),
        (cut(t, "SL=$HERE/submit_remote.sh\n", "GOSHA=${1:-}"), f"SF=$HERE/read_remote.sh\nSF_SHA={sha(HERE / 'read_remote.sh')}\n"),
        (cut(t, "  submit) [", "  fetch)  ["), ""),
        (cut(t, "  fetch)  [", "  *) echo"),
         '  read)   [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } || { ' + usage.replace("submit | fetch", "read") + '; exit 2; }\n'
         "          FLAG=${4:-}; SCRIPT=$SF; PIN=$SF_SHA; WALL=1200\n"
         '          RCMD="exec timeout -k 10 900 nice -n 19 bash -s read" ;;\n'),
        ("  *) " + usage, "  *) " + usage.replace("submit | fetch", "read")),
    ]


def make():
    if sha(SRC) != SRC_SHA:
        raise SystemExit("step A's launcher is another file")
    t = SRC.read_text()
    for old, new in edits(t):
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
