#!/usr/bin/env python3
"""Write the launchers of all five steps, or check them: connect_fv2d.sh here and <step>/connect_fv2d_<step>.sh for the steps of mk_batch.py. Each is
small139-20261222's launcher with its name, title, output folder and two script digests changed, and the hub's NERSC-STOP file as one gate more.

    python3 -B mk_launch.py --repo <a clone with main> [--check]
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from mk_batch import PIN, STEPS  # noqa: E402

SMALL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/small139-20261222/connect_small139.sh"
SMALL_SHA = "7286b2782bda7c112e50ecdb91d30291c40bc5f6a5c8d1ebee12719a6df3d1fe"  # the bytes that submitted small139
GATE = b'[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK"'
STOPGATE = b'[ ! -e "$STOPFILE" ] && [ ! -L "$STOPFILE" ] || { echo "REFUSED: $STOPFILE is there: no new NERSC step"; exit 3; }\n'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def once(b, old, new):
    if b.count(old) != 1:
        raise SystemExit(f"{old!r} occurs {b.count(old)} times, not once")
    return b.replace(old, new)


def launcher(step, small, submit, fetch):
    """The launcher of one step from small139's and the step's two scripts."""
    title = b"first step" if step == "central" else STEPS[step][0].encode()
    root = b"REPOROOT=$HERE/../../../../../../.."
    con = small
    for old, new in ((b"The rounding repeats and the closure runs at 139.57 MeV", b"The run in pT and p-parallel at 139.57 MeV, " + title),
                     (b"(small139-20261222)", b"(unfold2d-20261226)"),
                     (b"submit makes one new PW, writes the package's files there, makes one sparse clone and submits ONE CPU job on m5425;",
                      b"submit makes one new PW with one sparse clone and submits ONE CPU " + (b"job" if step == "central" else b"array job") + b" on m5425;"),
                     (b"/ibu-chi-data/small139\n", b"/ens-build-data/fv2d\n"),
                     (root + b"\n", root + (b"" if step == "central" else b"/..") + b"\nSTOPFILE=/home/agent/director-tools/hub/NERSC-STOP\n"),
                     (b"by mk_small139.py from arrays-a's connect_arrays_a.sh; do not hand-edit. Its gates, snapshot and step are unchanged.",
                      b"by mk_launch.py from @SOURCE@'s launcher; do not hand-edit. One gate more: the hub's NERSC-STOP file."), (GATE, STOPGATE + GATE)):
        con = once(con, old, new)
    con = con.replace(b"connect_small139", name_of(step).split("/")[-1].removesuffix(".sh").encode()).replace(b"small139", b"fv2d-" + step.encode())
    con = once(con, b"@SOURCE@", b"small139-20261222")
    for var, body in (("SL_SHA", submit), ("SF_SHA", fetch)):
        con = once(con, re.search(rf"\n{var}=[0-9a-f]{{64}}\n".encode(), con).group(0), f"\n{var}={sha(body)}\n".encode())
    return con


def name_of(step):
    return "connect_fv2d.sh" if step == "central" else f"{step}/connect_fv2d_{step}.sh"


def small139(repo, commit):
    con = subprocess.run(["git", "-C", repo, "cat-file", "blob", f"{commit}:{SMALL}"], capture_output=True, check=True).stdout
    if sha(con) != SMALL_SHA:
        raise SystemExit("small139's launcher is not the one that ran")
    return con


def generate(repo):
    c = re.search(rb"\nC=([0-9a-f]{40}) ", (HERE / "submit_remote.sh").read_bytes()).group(1).decode()
    if c == "0" * 40:
        raise SystemExit("submit_remote.sh has no commit yet")
    if PIN == "0" * 40:
        raise SystemExit("mk_batch.py has no commit yet")
    small, out = small139(repo, c), {}
    for step in ("central", *STEPS):
        folder = (HERE / name_of(step)).parent
        out[name_of(step)] = launcher(step, small, (folder / "submit_remote.sh").read_bytes(), (folder / "fetch_remote.sh").read_bytes())
    return out


def main(argv):
    if len(argv) not in (2, 3) or argv[0] != "--repo" or argv[2:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_launch.py --repo <clone> [--check]")
    bad = 0
    for name, body in generate(argv[1]).items():
        p = HERE / name
        if argv[2:]:
            same = p.is_file() and p.read_bytes() == body
            bad += not same
        else:
            p.write_bytes(body)
            p.chmod(0o755)
        print("wrote" if not argv[2:] else "OK" if same else "DIFFERS", name, sha(body))
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
