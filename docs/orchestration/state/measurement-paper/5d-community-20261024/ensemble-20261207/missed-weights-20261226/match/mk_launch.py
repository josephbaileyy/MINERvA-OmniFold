#!/usr/bin/env python3
"""Write connect_missmap.sh, or check it: small139-20261222's launcher with its name, title, output folder and two script
digests changed, and the hub's NERSC-STOP file as one gate more.

    python3 -B mk_launch.py --repo <a clone with main> [--check]
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SMALL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/small139-20261222/connect_small139.sh"
SMALL_SHA = "7286b2782bda7c112e50ecdb91d30291c40bc5f6a5c8d1ebee12719a6df3d1fe"  # the bytes that submitted small139
EDITS = [
    (b"The rounding repeats and the closure runs at 139.57 MeV", b"The match of the missed events with their true weights", 1),
    (b"(small139-20261222)", b"(missed-weights-20261226/match)", 1),
    (b"submit makes one new PW, writes the package's files there, makes one sparse clone and submits ONE CPU job on m5425;",
     b"submit makes one new PW with one sparse clone and submits ONE CPU job on m5425;", 1),
    (b"/ibu-chi-data/small139\n", b"/ens-build-data/missmap\n", 1),
    (b"REPOROOT=$HERE/../../../../../../..\n", b"REPOROOT=$HERE/../../../../../../../..\nSTOPFILE=/home/agent/director-tools/hub/NERSC-STOP\n", 1),
    (b"small139", b"missmap", None),
    (b"by mk_missmap.py from arrays-a's connect_arrays_a.sh; do not hand-edit. Its gates, snapshot and step are unchanged.",
     b"by mk_launch.py from small139's launcher; do not hand-edit. One gate more: the hub's NERSC-STOP file.", 1)]
GATE = b'[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK"'
STOPGATE = b'[ ! -e "$STOPFILE" ] && [ ! -L "$STOPFILE" ] || { echo "REFUSED: $STOPFILE is there: no new NERSC step"; exit 3; }\n'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def once(b, old, new):
    if b.count(old) != 1:
        raise SystemExit(f"{old!r} occurs {b.count(old)} times, not once")
    return b.replace(old, new)


def generate(repo):
    sub = (HERE / "submit_remote.sh").read_bytes()
    c = re.search(rb"\nC=([0-9a-f]{40}) ", sub).group(1).decode()
    if c == "0" * 40:
        raise SystemExit("submit_remote.sh has no commit yet")
    con = subprocess.run(["git", "-C", repo, "cat-file", "blob", f"{c}:{SMALL}"], capture_output=True, check=True).stdout
    if sha(con) != SMALL_SHA:
        raise SystemExit("small139's launcher is not the one that ran")
    for old, new, n in EDITS:
        con = con.replace(old, new) if n is None else once(con, old, new)
    con = once(con, GATE, STOPGATE + GATE)
    for var, body in (("SL_SHA", sub), ("SF_SHA", (HERE / "fetch_remote.sh").read_bytes())):
        con = once(con, re.search(rf"\n{var}=[0-9a-f]{{64}}\n".encode(), con).group(0), f"\n{var}={sha(body)}\n".encode())
    return con


def main(argv):
    if len(argv) not in (2, 3) or argv[0] != "--repo" or argv[2:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_launch.py --repo <clone> [--check]")
    p, body = HERE / "connect_missmap.sh", generate(argv[1])
    if argv[2:]:
        same = p.is_file() and p.read_bytes() == body
        print("OK" if same else "DIFFERS", p.name, sha(body))
        return int(not same)
    p.write_bytes(body)
    p.chmod(0o755)
    print("wrote", p.name, sha(body))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
