#!/usr/bin/env python3
"""Write this package's generated files, or check them (feat139-20261224).

    python3 -B mk_feat139.py            writes the three files below
    python3 -B mk_feat139.py --check    compares them; exit 1 on any difference

inputs.sha256        the three input files, with the sums that the program itself demands.
submit_remote.sh     small139's submit_head.sh with the edits in HEAD, the sent files, then submit_tail.sh.
connect_feat139.sh   winj139's launcher with the names changed, the hub's NERSC-STOP file as one gate more, and the fetch's s.out in the closed folder.
"""
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
C = "3d5062b8b043621f2bac1ede198d8445763f86a0"      # the frozen commit: the merge of #2893, which brings the program to main


def load(p):
    spec = importlib.util.spec_from_file_location(p.stem, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


W = load(ENS / "winj139-20261223/mk_winj139.py")
S, sha, once, END = W.S, W.sha, W.once, W.END
PROGRAM = S.REPO / "nd-unfolding/features139/features_139.py"
PATHS = {"npz": f"{S.PS}/{S.NPZ}", "bkg": f"{S.PS}/{S.BKG}", "ratio": f"{S.PS}/eav139-2k-pvl139-20261215/out/prep/ratios/L-5D-PV/tune_v1.json"}
SENT = ("inputs.sha256", "cone.txt", "job.sh")
TITLE = b"Added features and a changed resolution at 139.57 MeV"
HEAD = [
    (W.TITLE[0], TITLE), (b"(small139-20261222)", b"(feat139-20261224)"), (b"mk_small139.py", b"mk_feat139.py"),
    (b"sparse clone at the producer commit, checked; both inputs and v2's central re-hashed in full; ONE held job on one CPU node, read back,",
     b"sparse clone at the frozen commit, checked; the three input files hashed in full without moving their access times; ONE held job on one CPU node, read back,"),
    (f"C={S.C}; TAG=producer-abdc88c5-ki113\n".encode(), b"C=@C@\n"),
    (b"J=small139; ACC=m5425\n", b"J=feat139; ACC=m5425\nPY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n"),
    (b"TL=02:30:00; NODE_H=2.5                            # one node; the director's cap for both runs is 3 node-hours",
     b"TL=01:55:00; NODE_H=2                              # one node; the rules' limit is 2 node-hours"),
    (b"NEED_KIB=5242880; NEED_INODES=2000                 # 5 GiB: 0.75 GiB of clone, 81 products and the logs",
     b"NEED_KIB=2097152; NEED_INODES=1500                 # 2 GiB: 0.75 GiB of clone, ten small products and the logs"),
    (b"INODE_CAP=700                                      # the clone: 516 when measured (README); more is a STOP",
     b"INODE_CAP=1200                                     # the clone (README); more is a STOP"),
    (b"""old=$(compgen -G "$P/$J-*/status") && stop "a $J job has already started: $old"   # job.sh makes status/ first""",
     b"""old=$(compgen -G "$P/$J-*/tmp") && stop "a $J job has already started: $old"      # job.sh makes tmp/ first"""),
]
CLOSED = b"""if [ "$MODE" = fetch ]; then
  bad=$(safe_dir "$CLOSEDROOT") || { echo "REFUSED: the closed folder: $bad is not a plain directory of root or ours without group/other write"; exit 3; }
  st=$(pf_stat_mp "$CLOSEDROOT") && [ "$st" = "$ME 700" ] || { echo "REFUSED: the closed folder is owner and mode [$st], not $ME 700"; exit 3; }
fi
"""
SOUT = b"""SOUT=$OUT
if [ "$MODE" = fetch ]; then
  SOUT=$CLOSEDROOT/$MODE-$TS
  mkdir -m 0700 "$SOUT" || { echo "REFUSED: could not create $SOUT"; exit 3; }
  echo "s.out goes to $SOUT"
fi
"""
STOPFILE = b"""[ ! -e "$STOPFILE" ] && [ ! -L "$STOPFILE" ] || { echo "REFUSED: $STOPFILE exists: no new NERSC step"; exit 3; }\n"""


def before(b, anchor, new):
    return once(b, anchor, new + anchor)


def after(b, anchor, new):
    return once(b, anchor, anchor + new)


def expected():
    """The sums that the program demands, read from its text (importing it would need its libraries)."""
    row, = re.findall(r"(?ms)^SHA = (\{.*?\})$", PROGRAM.read_text())
    got = dict(re.findall(r'"(\w+)": "([0-9a-f]{64})"', row))
    if list(got) != list(PATHS):
        raise SystemExit("the program doesn't name the three input files")
    return got


def submit(commit, inputs):
    b = (W.SMALL / "submit_head.sh").read_bytes()
    for x, y in HEAD:
        b = once(b, x, y)
    out = [once(b, b"@C@", commit.encode())]
    for name in SENT:
        raw = inputs if name == "inputs.sha256" else (HERE / name).read_bytes()
        if name == "job.sh":
            raw = once(raw, b"\nC=@C@\n", f"\nC={commit}\n".encode())
        if not raw.endswith(b"\n") or END.encode() in raw or b"\0" in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        out.append(f"put {name} {sha(raw)} <<'{END}'\n".encode() + raw + f"{END}\n".encode())
    return b"".join(out) + (HERE / "submit_tail.sh").read_bytes()


def connect(sub, fetch):
    b = once(W.connect(sub, fetch), W.TITLE[1], TITLE)
    b = once(b, b"(winj139-20261223)", b"(feat139-20261224)").replace(b"winj139", b"feat139")
    b = once(b, b"by mk_feat139.py from arrays-a's connect_arrays_a.sh; do not hand-edit. Its gates, snapshot and step are unchanged.",
             b"by mk_feat139.py from winj139's connect_winj139.sh; do not hand-edit. One gate more: the hub's NERSC-STOP file.\n"
             b"# A fetch brings the results. So its s.out, a tar, goes only to CLOSEDROOT/fetch-<UTC>/, a folder on both closed lists that must be there already,\n"
             b"# ours and with mode 700. Nobody opens it: unpack139.py unpacks it there. The rest of OUT is committed.")
    b = once(b, b"submits ONE shared CPU job on m5425; fetch prints its log and results.", b"submits ONE CPU job on m5425; fetch brings its log and results.")
    b = after(b, b"REPOROOT=$HERE/../../../../../../..\n", b"CLOSEDROOT=/home/agent/ibu-chi-data/feat139-closed\nSTOPFILE=/home/agent/director-tools/hub/NERSC-STOP\n")
    b = before(b, b'[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]]', STOPFILE)
    b = before(b, b'bad=$(safe_dir "${SNAPROOT%/*}")', CLOSED)
    b = after(b, b'echo "OUT=$OUT"\n', SOUT)
    return once(b, b'> "$OUT/$x.out" 2> "$OUT/$x.err"', b'> "$SOUT/$x.out" 2> "$OUT/$x.err"')


def generate(commit=None):
    commit = commit or C
    if len(commit) != 40:
        raise SystemExit("C, the frozen commit, is not filled in")
    inputs = "".join(f"{h}  {PATHS[k]}\n" for k, h in expected().items()).encode()
    sub, fetch = submit(commit, inputs), (HERE / "fetch_remote.sh").read_bytes()
    return {"inputs.sha256": inputs, "submit_remote.sh": sub, "connect_feat139.sh": connect(sub, fetch)}


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_feat139.py [--check]")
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
