#!/usr/bin/env python3
"""Make connect_stepa.sh from energy-constants-launch's launcher by the edits below; nothing else differs.   mk_connect.py [--check]"""
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[3] / "iterations-20261224/energy-constants-launch/connect_constants.sh"
SRC_SHA = "4e8fbc8854abcaaee7ddbe443ccbbd82ff75eb9ace31c4f0f559e4777b344979"
OUT = HERE / "connect_stepa.sh"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def edits():
    return [
        ("# Science's energy-constants job: the launcher (energy-constants-launch): ONE attached connect to saul per call. GENERATED\n"
         "# by mk_connect.py from factor167-20261227's connect_factor167.sh; do not hand-edit. As there: the hub's NERSC-STOP file is one gate\n"
         "# more; a fetch's s.out, a tar of the job's files, goes only to CLOSEDROOT/fetch-<UTC>/, a folder on both closed lists that must be there already, ours and with mode 700;\n"
         "# and the rest of OUT is committed. The submit script lies beside this file again.\n",
         "# Steps 0 and A of the rerun on MINERvA's new event files: the launcher (step-a-launch): ONE attached connect to saul per call. GENERATED\n"
         "# by mk_connect.py from energy-constants-launch's connect_constants.sh; do not hand-edit. As there, but without a closed folder: a fetch brings text only, into OUT.\n"),
        ("#   connect_constants.sh <sha256", "#   connect_stepa.sh <sha256"),
        ("# submit makes one sparse clone and the job's two folders and submits ONE CPU job on m5425; fetch prints names, sizes and sums and brings the job's files. The\n",
         "# submit makes one sparse clone and the job's two folders and submits ONE CPU job on m5425; fetch prints the job's log and the tables' names and sums. The\n"),
        ("OUTROOT=/Users/josephbailey/ibu-chi-data/energy-constants\n", "OUTROOT=/Users/josephbailey/ibu-chi-data/stepa\n"),
        ("CLOSEDROOT=/home/agent/ibu-chi-data/energy-constants-closed\n", ""),
        ("SL_SHA=fa94676fdd8d9ac617ad9b6c6031a9daebafd8ad13c6aa836f93c0c8ede9bba9\n", f"SL_SHA={sha(HERE / 'submit_remote.sh')}\n"),
        ("SF_SHA=8fa003e9c1a8e5e388f11379116779bff1fbc682d77d3fe83cd1df922d958b5d\n", f"SF_SHA={sha(HERE / 'fetch_remote.sh')}\n"),
        ("""if [ "$MODE" = fetch ]; then
  bad=$(safe_dir "$CLOSEDROOT") || { echo "REFUSED: the closed folder: $bad is not a plain directory of root or ours without group/other write"; exit 3; }
  st=$(pf_stat_mp "$CLOSEDROOT") && [ "$st" = "$ME 700" ] || { echo "REFUSED: the closed folder is owner and mode [$st], not $ME 700"; exit 3; }
fi
""", ""),
        ("""SOUT=$OUT
if [ "$MODE" = fetch ]; then
  SOUT=$CLOSEDROOT/$MODE-$TS
  mkdir -m 0700 "$SOUT" || { echo "REFUSED: could not create $SOUT"; exit 3; }
  echo "s.out goes to $SOUT"
fi
""", ""),
        ('> "$SOUT/$x.out"', '> "$OUT/$x.out"'),
    ]


def make():
    if sha(SRC) != SRC_SHA:
        raise SystemExit("the first job's launcher is another file")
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
