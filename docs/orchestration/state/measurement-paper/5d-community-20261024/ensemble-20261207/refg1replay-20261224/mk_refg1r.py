#!/usr/bin/env python3
"""Write this package's generated files, or check them (refg1replay-20261224).

    python3 -B mk_refg1r.py            writes the four files below
    python3 -B mk_refg1r.py --check    compares them; exit 1 on any difference

inputs.sha256        the two 135 MeV input files, with the paths and sums in the replay's configuration.
submit_tail.sh       winj139's, with TAIL's edits: cone.txt holds patterns and not directories, because the program needs three files under docs and whole
                     directories would bring about 1,900 others. Same O_NOATIME check, same held job in the shared queue.
submit_remote.sh     winj139's submit_head.sh edits, then HEAD's, the sent files, then submit_tail.sh.
connect_refg1r.sh    winj139's launcher with the names changed and the hub's NERSC-STOP file as one gate more.
"""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
C = "f61760991d4981949833f7ba7287f8bacc58400d"      # the frozen commit: the merge of #2810, which brings the program to main


def load(p):
    spec = importlib.util.spec_from_file_location(p.stem, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


F = load(ENS / "feat139-20261224/mk_feat139.py")
W = F.W
S, sha, once, END = W.S, W.sha, W.once, W.END
CONFIG = S.REPO / "nd-unfolding/ref_g1_139/config-replay135.json"
SENT = ("inputs.sha256", "cone.txt", "job.sh")
TITLE = b"REF-G1-139's replay on the 135 MeV inputs"
HEAD = [
    (W.TITLE[1], TITLE), (b"(winj139-20261223)", b"(refg1replay-20261224)"), (b"mk_winj139.py", b"mk_refg1r.py"),
    (b"both event files hashed in full", b"both input files hashed in full"),
    (b"J=winj139; ACC=m5425\n", b"J=refg1r; ACC=m5425\n"),
    (b"TL=02:25:00; CPUS=52; MEM=96G; NODE_H=0.5          # 52 of a node's 256 CPUs for 2:25 h is 0.49 node-hours; the declaration's limit is 0.5",
     b"TL=00:30:00; CPUS=12; MEM=22G; NODE_H=0.03         # 12 of a node's 256 CPUs for 0:30 h is 0.024 node-hours; gibu1 alone took 49 s"),
    (b"NEED_KIB=2097152; NEED_INODES=1500                 # 2 GiB: 0.75 GiB of clone, 7 small products and the logs",
     b"NEED_KIB=3145728; NEED_INODES=1000                 # 3 GiB: 0.75 GiB of clone, 1.5 GiB of staged inputs while the job runs, and the logs"),
    (b"INODE_CAP=1200                                     # the clone (README); more is a STOP",
     b"INODE_CAP=900                                      # the clone (README); more is a STOP"),
]
TAIL = [(b"only cone.txt's directories, no user", b"only what cone.txt's patterns name, no user"), (b"sparse-checkout set --cone ", b"sparse-checkout set --no-cone "),
        (b"# Both event files, there and with their full sums.", b"# Both input files, there and with their full sums."),
        (b'stop "an event file is missing,', b'stop "an input file is missing,')]


def edited(b, edits):
    for x, y in edits:
        b = once(b, x, y)
    return b


def inputs():
    i = json.loads(CONFIG.read_text())["inputs"]
    return "".join(f"{i[k + '_sha256']}  {i[k]}\n" for k in ("of_inputs_5d", "bkg_dump")).encode()


def tail():
    return edited((ENS / "winj139-20261223/submit_tail.sh").read_bytes(), TAIL)


def submit(commit, files):
    out = [once(edited((W.SMALL / "submit_head.sh").read_bytes(), W.HEAD + HEAD), b"@C@", commit.encode())]
    for name in SENT:
        raw = files if name == "inputs.sha256" else (HERE / name).read_bytes()
        if name == "job.sh":
            raw = once(raw, b"\nC=@C@\n", f"\nC={commit}\n".encode())
        if not raw.endswith(b"\n") or END.encode() in raw or b"\0" in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        out.append(f"put {name} {sha(raw)} <<'{END}'\n".encode() + raw + f"{END}\n".encode())
    return b"".join(out) + tail()


def connect(sub, fetch):
    b = once(W.connect(sub, fetch), W.TITLE[1], TITLE)
    b = once(b, b"(winj139-20261223)", b"(refg1replay-20261224)").replace(b"winj139", b"refg1r")
    b = once(b, b"by mk_refg1r.py from arrays-a's connect_arrays_a.sh; do not hand-edit. Its gates, snapshot and step are unchanged.",
             b"by mk_refg1r.py from winj139's connect_winj139.sh; do not hand-edit. One gate more: the hub's NERSC-STOP file.")
    b = once(b, b"fetch prints its log and results.", b"fetch prints its log and brings the two units as a tar.")
    b = F.after(b, b"REPOROOT=$HERE/../../../../../../..\n", b"STOPFILE=/home/agent/director-tools/hub/NERSC-STOP\n")
    return F.before(b, b'[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]]', F.STOPFILE)


def generate(commit=None):
    commit = commit or C
    if len(commit) != 40:
        raise SystemExit("C, the frozen commit, is not filled in")
    sub, fetch = submit(commit, inputs()), (HERE / "fetch_remote.sh").read_bytes()
    return {"inputs.sha256": inputs(), "submit_tail.sh": tail(), "submit_remote.sh": sub, "connect_refg1r.sh": connect(sub, fetch)}


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_refg1r.py [--check]")
    rc = 0
    for name, body in generate().items():
        p = HERE / name
        if sys.argv[1:]:
            same = p.is_file() and p.read_bytes() == body
            rc |= not same
            print(f"{'OK' if same else 'DIFFERS'} {name} {sha(body)}")
        else:
            p.write_bytes(body)
            p.chmod(0o755 if name.endswith(".sh") else 0o644)
            print(f"wrote {name} {sha(body)}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
