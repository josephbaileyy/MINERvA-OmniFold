#!/usr/bin/env python3
"""Write this package's generated files, or check them (the first run of the missed-event test).

    python3 -B mk_met.py --repo <a clone with main> [--check]

code.sha256        the files the clone at NERSC holds (files.txt), each with its digest at commit C of submit_head.sh.
submit_remote.sh   submit_head.sh, each sent file in a quoted heredoc with its sha256, submit_tail.sh.
connect_met139.sh  small139-20261222's launcher with its name, title and two script digests changed, nothing else.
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


def sha(b):
    return hashlib.sha256(b).hexdigest()


def once(b, old, new):
    if b.count(old) != 1:
        raise SystemExit(f"{old!r} occurs {b.count(old)} times, not once")
    return b.replace(old, new)


def generate(repo):
    head = (HERE / "submit_head.sh").read_bytes()
    c = re.search(rb"\nC=([0-9a-f]{40}) ", head).group(1).decode()

    def blob(f):
        return subprocess.run(["git", "-C", repo, "cat-file", "blob", f"{c}:{f}"], capture_output=True, check=True).stdout
    gen = {"code.sha256": "".join(f"{sha(blob(f))}  {f}\n" for f in (HERE / "files.txt").read_text().split()).encode()}
    if re.search(rb'\nFENCE="([^"]*)" ', head).group(1).split() != (HERE / "fence.txt").read_bytes().split():
        raise SystemExit("submit_head.sh's FENCE is not fence.txt")
    sub = [head]
    for name in ("fence.txt", "inputs.txt", "code.sha256", "run_tests.py"):
        raw = gen.get(name) or (HERE / name).read_bytes()
        if not raw.endswith(b"\n") or END.encode() in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        sub.append(f"put {name} {sha(raw)} <<'{END}'\n".encode() + raw + f"{END}\n".encode())
    gen["submit_remote.sh"] = b"".join(sub) + (HERE / "submit_tail.sh").read_bytes()
    con = blob(SMALL)
    if sha(con) != SMALL_SHA:
        raise SystemExit("small139's launcher is not the one that ran")
    con = con.replace(b"small139", b"met139")
    con = once(con, b"The rounding repeats and the closure runs at 139.57 MeV", b"The missed-event test at 139.57 MeV, its first run")
    for var, body in (("SL_SHA", gen["submit_remote.sh"]), ("SF_SHA", (HERE / "fetch_remote.sh").read_bytes())):
        old = re.search(rf"\n{var}=[0-9a-f]{{64}}\n".encode(), con).group(0)
        con = once(con, old, f"\n{var}={sha(body)}\n".encode())
    gen["connect_met139.sh"] = con
    return gen


def main(argv):
    if len(argv) not in (2, 3) or argv[0] != "--repo" or argv[2:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_met.py --repo <clone> [--check]")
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
