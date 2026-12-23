#!/usr/bin/env python3
"""Write this package's generated files, or check them (winj139-20261223).

    python3 -B mk_winj139.py            writes the three files below
    python3 -B mk_winj139.py --check    compares them; exit 1 on any difference

inputs.sha256        the two event files, with the sums that the program itself demands.
submit_remote.sh     small139's submit_head.sh with the edits in HEAD, the sent files, then submit_tail.sh.
connect_winj139.sh   small139's launcher with the names changed.
"""
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
SMALL = ENS / "small139-20261222"
C = ""                                              # the frozen commit: the merge that brings the program to main. Filled in before use


def load(p):
    spec = importlib.util.spec_from_file_location(p.stem, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


S = load(SMALL / "mk_small139.py")
sha, once, END = S.sha, S.once, S.M.END
PROGRAM = S.REPO / "nd-unfolding/winj139/w_injection_139.py"
PATHS = {"135": f"{S.PS}/ensemble-stage-20261208/inputs/of_inputs_5d.npz",     # cov2d, 2026-12-23: a copy that its list doesn't protect
         "139.57": f"{S.PS}/{S.NPZ}"}
SENT = ("inputs.sha256", "cone.txt", "job.sh")
TITLE = (b"The rounding repeats and the closure runs at 139.57 MeV", b"The injected W shape at 139.57 MeV")
HEAD = [
    TITLE, (b"(small139-20261222)", b"(winj139-20261223)"), (b"mk_small139.py", b"mk_winj139.py"),
    (b"sparse clone at the producer commit, checked; both inputs and v2's central re-hashed in full; ONE held job on one CPU node, read back,\n# then released.",
     b"sparse clone at the frozen commit, checked; both event files hashed in full without moving their access times; ONE held job in the shared\n# queue, read back, then released."),
    (f"C={S.C}; TAG=producer-abdc88c5-ki113\n".encode(), b"C=@C@\n"),
    (b"J=small139; ACC=m5425\n", b"J=winj139; ACC=m5425\nPY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n"),
    (b"TL=02:30:00; NODE_H=2.5                            # one node; the director's cap for both runs is 3 node-hours",
     b"TL=02:25:00; CPUS=52; MEM=96G; NODE_H=0.5          # 52 of a node's 256 CPUs for 2:25 h is 0.49 node-hours; the declaration's limit is 0.5"),
    (b"NEED_KIB=5242880; NEED_INODES=2000                 # 5 GiB: 0.75 GiB of clone, 81 products and the logs",
     b"NEED_KIB=2097152; NEED_INODES=1500                 # 2 GiB: 0.75 GiB of clone, 7 small products and the logs"),
    (b"INODE_CAP=700                                      # the clone: 516 when measured (README); more is a STOP",
     b"INODE_CAP=1200                                     # the clone (README); more is a STOP"),
    (b"""old=$(compgen -G "$P/$J-*/status") && stop "a $J job has already started: $old"   # job.sh makes status/ first""",
     b"""old=$(compgen -G "$P/$J-*/tmp") && stop "a $J job has already started: $old"      # job.sh makes tmp/ first"""),
]


def expected():
    """The sums that the program demands, read from its text (importing it would need its libraries)."""
    text = PROGRAM.read_text()
    row, = re.findall(r'(?m)^SHA = (\{.*\})$', text)
    got = dict(re.findall(r'"([\d.]+)": "([0-9a-f]{64})"', row))
    if list(got) != list(PATHS):
        raise SystemExit("the program doesn't name the two event files")
    return got


def submit(commit, inputs):
    b = (SMALL / "submit_head.sh").read_bytes()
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
    b = S.connect(sub).replace(b"small139", b"winj139")
    b = once(b, sha((SMALL / "fetch_remote.sh").read_bytes()).encode(), sha(fetch).encode())
    b = once(b, *TITLE)
    b = once(b, b"(winj139-20261222)", b"(winj139-20261223)")
    return once(b, b"submits ONE CPU job on m5425; fetch prints its logs.", b"submits ONE shared CPU job on m5425; fetch prints its log and results.")


def generate(commit=None):
    commit = commit or C
    if len(commit) != 40:
        raise SystemExit("C, the frozen commit, is not filled in")
    inputs = "".join(f"{h}  {PATHS[m]}\n" for m, h in expected().items()).encode()
    sub, fetch = submit(commit, inputs), (HERE / "fetch_remote.sh").read_bytes()
    return {"inputs.sha256": inputs, "submit_remote.sh": sub, "connect_winj139.sh": connect(sub, fetch)}


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_winj139.py [--check]")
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
