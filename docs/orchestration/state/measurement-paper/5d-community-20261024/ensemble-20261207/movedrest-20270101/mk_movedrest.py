#!/usr/bin/env python3
"""Write this package's generated files, or check them (movedrest-20270101).

    python3 -B mk_movedrest.py            writes the files below
    python3 -B mk_movedrest.py --check    compares them; exit 1 on any difference

Everything comes from movedpass-20261226's generator, with the edits below: the corrected comparison's commit, a larger job, and eleven run periods in place of 1L.
config.json           the first package's, unchanged
files.tsv             what the job reads on scratch: version 2's 187 saved files, the event files of the periods in periods.txt, and 1L's file with its size
submit_remote.sh      the login step
connect_movedrest.sh  the launcher; its gates are unchanged
"""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
C = "2b54440c83decf44d3d4530afe8725c6cf58b378"      # the frozen commit: the corrected comparison, which passed on 1L (job 64291980)
spec = importlib.util.spec_from_file_location("mk_movedpass", HERE.parent / "movedpass-20261226/mk_movedpass.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
RUN = f"{M.PS}/movedpass-20261231T201141Z/work"     # the first run (job 64282472): 1L's file, for the comparison of all twelve periods
ROOT_FILE, ROOT_SIZE, ROOT_SHA = f"{RUN}/1L.root", 22403459, "fc228b7a0cc6938e38c21c1283024d4a451ef5212c51b2f0fdfdbe0aa6d82f5c"
TITLE = b"The pass over the simulation's event files for the other eleven run periods"
HEAD = [
    (M.TITLE, TITLE), (b"(movedpass-20261226)", b"(movedrest-20270101)"), (b"mk_movedpass.py", b"mk_movedrest.py"), (b"J=movedpass; ACC=m5425\n", b"J=movedrest; ACC=m5425\n"),
    (b"TL=01:30:00; CPUS=16; MEM=29G; NODE_H=0.1          # 16 of a node's 256 CPUs for 1:30 h is 0.094 node-hours",
     b"TL=04:00:00; CPUS=56; MEM=104G; NODE_H=0.9         # 56 of a node's 256 CPUs for 4:00 h is 0.875 node-hours; 1L took 306 s, and the largest period has 15.4 times its entries"),
    (b"NEED_KIB=2097152; NEED_INODES=1000                 # 2 GiB: 0.76 GiB of clone, the event rows of the smallest run period and the logs",
     b"NEED_KIB=5242880; NEED_INODES=3000                 # 5 GiB: 0.81 GiB of clone, about 2 GB of event rows (1L: 22 MB) and the logs"),
]


def files():
    old = M.HERE
    try:
        M.HERE = HERE                                            # periods.txt is this package's
        rows = [ln.split("\t") for ln in M.files().decode().splitlines()] + [[ROOT_FILE, str(ROOT_SIZE)]]
    finally:
        M.HERE = old
    return "".join(f"{p}\t{n}\n" for p, n in sorted(rows)).encode()


def made():
    return {"config.json": M.made()["config.json"], "files.tsv": files()}


def submit(commit, replace):
    """``replace``: made-up files in place of the made ones, for the tests."""
    have = made() | replace
    old = M.HERE, M.made
    try:
        M.HERE, M.made = HERE, lambda: have
        return M.edited(M.submit(commit, {}), HEAD)
    finally:
        M.HERE, M.made = old


def connect(sub, fetch):
    b = M.once(M.connect(sub, fetch), M.TITLE, TITLE)
    b = M.once(b, b"(movedpass-20261226)", b"(movedrest-20270101)")
    b = M.once(b, b"by mk_movedpass.py from REF-G1's replay launcher;", b"by mk_movedrest.py from the counting pass's launcher;")
    return b.replace(b"movedpass", b"movedrest")


def generate(commit=None):
    sub, fetch = submit(commit or C, {}), (HERE / "fetch_remote.sh").read_bytes()
    return {**made(), "submit_remote.sh": sub, "connect_movedrest.sh": connect(sub, fetch)}


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_movedrest.py [--check]")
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
