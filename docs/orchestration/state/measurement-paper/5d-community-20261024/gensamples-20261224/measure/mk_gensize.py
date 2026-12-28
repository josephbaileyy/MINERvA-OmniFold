#!/usr/bin/env python3
"""Write connect_gensize.sh, or check it: small139-20261222's launcher with its name, title, output folder and two script digests changed,
nothing else.

    python3 -B mk_gensize.py --repo <a clone with main> [--check]
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SMALL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/small139-20261222/connect_small139.sh"
SMALL_SHA = "7286b2782bda7c112e50ecdb91d30291c40bc5f6a5c8d1ebee12719a6df3d1fe"  # the bytes that submitted small139


def sha(b):
    return hashlib.sha256(b).hexdigest()


def once(b, old, new):
    if b.count(old) != 1:
        raise SystemExit(f"{old!r} occurs {b.count(old)} times, not once")
    return b.replace(old, new)


def generate(repo):
    sub = (HERE / "submit_remote.sh").read_bytes()
    c = re.search(rb"\nC=([0-9a-f]{40}) ", sub).group(1).decode()
    con = subprocess.run(["git", "-C", repo, "cat-file", "blob", f"{c}:{SMALL}"], capture_output=True, check=True).stdout
    if sha(con) != SMALL_SHA:
        raise SystemExit("small139's launcher is not the one that ran")
    con = once(con, b"(small139-20261222)", b"(gensamples-20261224)")
    con = once(con, b"/ibu-chi-data/small139\n", b"/ens-build-data/gensize\n")
    con = con.replace(b"small139", b"gensize")
    con = once(con, b"The rounding repeats and the closure runs at 139.57 MeV", b"Time and memory of larger GENIE and NuWro samples")
    for var, body in (("SL_SHA", sub), ("SF_SHA", (HERE / "fetch_remote.sh").read_bytes())):
        con = once(con, re.search(rf"\n{var}=[0-9a-f]{{64}}\n".encode(), con).group(0), f"\n{var}={sha(body)}\n".encode())
    return con


def main(argv):
    if len(argv) not in (2, 3) or argv[0] != "--repo" or argv[2:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_gensize.py --repo <clone> [--check]")
    p, body = HERE / "connect_gensize.sh", generate(argv[1])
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
