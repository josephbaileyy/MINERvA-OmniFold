#!/usr/bin/env python3
"""Write this package's generated files, or check them (movedcmp-20261231).

    python3 -B mk_movedcmp.py            writes the files below
    python3 -B mk_movedcmp.py --check    compares them; exit 1 on any difference

Everything comes from movedpass-20261226's generator, with the edits below: another code commit, another job, and 1L's file from the first run in place of the event files.
config.json          the first package's, unchanged
files.tsv            what the job reads on scratch: version 2's 187 saved files, and 1L's file with its size
submit_remote.sh     the login step
connect_movedcmp.sh  the launcher; its gates are unchanged
"""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
C = "2b54440c83decf44d3d4530afe8725c6cf58b378"      # the frozen commit: the corrected comparison
spec = importlib.util.spec_from_file_location("mk_movedpass", HERE.parent / "movedpass-20261226/mk_movedpass.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
RUN = f"{M.PS}/movedpass-20261231T201141Z/work"     # the first run (job 64282472); only its comparison failed
ROOT_FILE, ROOT_SIZE, ROOT_SHA = f"{RUN}/1L.root", 22403459, "fc228b7a0cc6938e38c21c1283024d4a451ef5212c51b2f0fdfdbe0aa6d82f5c"
TITLE = b"The counting pass's comparison again, on the file of its first run"
SENT = ("config.json", "files.tsv", "cone.txt", "job.sh")
HEAD = [
    (M.TITLE, TITLE), (b"(movedpass-20261226)", b"(movedcmp-20261231)"), (b"mk_movedpass.py", b"mk_movedcmp.py"), (b"J=movedpass; ACC=m5425\n", b"J=movedcmp; ACC=m5425\n"),
    (b"TL=01:30:00; CPUS=16; MEM=29G; NODE_H=0.1          # 16 of a node's 256 CPUs for 1:30 h is 0.094 node-hours",
     b"TL=00:30:00; CPUS=34; MEM=60G; NODE_H=0.07         # 34 of a node's 256 CPUs for 0:30 h is 0.066 node-hours; the first comparison took 105 s"),
    (b"# 2 GiB: 0.76 GiB of clone, the event rows of the smallest run period and the logs", b"# 2 GiB: 0.76 GiB of clone and the logs"),
]


def files():
    rows = [ln.split("\t") for ln in M.files().decode().splitlines()]
    saved = M.config()["sha256"]
    rows = [r for r in rows if r[0] in saved] + [[ROOT_FILE, str(ROOT_SIZE)]]
    return "".join(f"{p}\t{n}\n" for p, n in sorted(rows)).encode()


def made():
    return {"config.json": M.made()["config.json"], "files.tsv": files()}


def submit(commit, replace):
    """``replace``: made-up files in place of the made ones, for the tests."""
    have = made() | replace
    old = M.HEAD, M.SENT, M.HERE, M.made
    try:
        M.SENT, M.HERE, M.made = SENT, HERE, lambda: have
        return M.edited(M.submit(commit, {}), HEAD)
    finally:
        M.HEAD, M.SENT, M.HERE, M.made = old


def connect(sub, fetch):
    b = M.once(M.connect(sub, fetch), M.TITLE, TITLE)
    b = M.once(b, b"(movedpass-20261226)", b"(movedcmp-20261231)")
    b = M.once(b, b"by mk_movedpass.py from REF-G1's replay launcher;", b"by mk_movedcmp.py from the counting pass's launcher;")
    return b.replace(b"movedpass", b"movedcmp")


def generate(commit=None):
    sub, fetch = submit(commit or C, {}), (HERE / "fetch_remote.sh").read_bytes()
    return {**made(), "submit_remote.sh": sub, "connect_movedcmp.sh": connect(sub, fetch)}


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_movedcmp.py [--check]")
    rc = 0
    for name, body in generate().items():
        p = HERE / name
        if sys.argv[1:]:
            same = p.is_file() and p.read_bytes() == body
            rc |= not same
            print(f"{'OK' if same else 'DIFFERS'} {name} {M.sha(body)}")
        else:
            p.write_bytes(body)
            p.chmod(0o755 if name.endswith(".sh") else 0o644)
            print(f"wrote {name} {M.sha(body)}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
