#!/usr/bin/env python3
"""Write this package's generated files, or check them (tunes139-20261222).

    python3 -B mk_tunes139.py            writes INPUTS-T139.sha256, submit_remote.sh and connect_tunes139.sh
    python3 -B mk_tunes139.py --check    compares them; exit 1 on any difference

submit_remote.sh is gencmp139's submit_head.sh and submit_tail.sh, with the names below changed, round the sent files: job.sh, the
pins, and under repo/ the files tunes139.py reads, at their repository paths, so the driver runs there unchanged.
connect_tunes139.sh is gencmp139's launcher with its name changed.
"""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
REPO = HERE.parents[6]


def load(p):
    spec = importlib.util.spec_from_file_location(p.stem, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


K = load(ENS / "gencmpH139-20261222/mk_gencmpH139.py")
T = load(HERE / "tunes139.py")
M, sha, once = K.M, K.sha, K.once
CFS = "/global/cfs/cdirs/m3246/josephrb/f1-genie-v3-copy-20261215"
CARRIED = [HERE / "tunes139.py", T.PINS135, ENS.parent / "fd/f1-copy-20261215/f1_copy.py", T.CONFIG,
           *sorted((ENS / "gencmpH139-20261222/def135").rglob("*.py.txt")),
           *(REPO / f for f in (*M.TREE, *T.EXTRA, f"{T.G}/gen5d_to_rootpreds.py", "nd-unfolding/fd_f1_prep.py",
                                "nd-unfolding/pv-ladder/pvl_lib.py", "nd-unfolding/pv-ladder/pvl_ratios.py"))]


def inputs():
    cfg = json.loads(T.CONFIG.read_text())
    rung = cfg["rungs"]["L-5D-PV"]
    rows = [(s, f"{CFS}/{n}") for n, (_, s) in T.pins().items()]
    rows += [(r["sha256"], r["path"]) for r in (rung["npz"], rung["nc"]["e"], cfg["reference"])]
    return "".join(f"{h}  {p}\n" for h, p in sorted(rows, key=lambda r: r[1])).encode()


def submit(pins):
    old = ENS / "gencmp139-20261222"
    head = (old / "submit_head.sh").read_bytes().replace(b"gencmp139", b"tunes139")
    head = once(head, b"Table IV's generator rebuild", b"The two GENIE v3 tunes' truth ratios")
    head = once(head, b"# 5 GiB: 33 products of about 1.6 MB and the logs", b"# 5 GiB: four predictions, the ratio files and the logs")
    head = once(head, b"from submit_head.sh and submit_tail.sh", b"from gencmp139-20261222's submit_head.sh and submit_tail.sh")
    sent = [("INPUTS-T139.sha256", pins), ("job.sh", (HERE / "job.sh").read_bytes()),
            *((f"repo/{p.relative_to(REPO)}", p.read_bytes()) for p in CARRIED)]
    out = [head]
    for name, raw in sent:
        if not raw.endswith(b"\n") or M.END.encode() in raw or b"\0" in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        out.append(f"put {name} {sha(raw)} <<'{M.END}'\n".encode() + raw + f"{M.END}\n".encode())
    tail = once((old / "submit_tail.sh").read_bytes(), b"INPUTS-139.sha256", b"INPUTS-T139.sha256")
    # one line in sacct's form, job|name|state, from the scontrol row checked just above: cov2d's register step reads it
    tail = once(tail, b'echo "SUBMITTED job=', b'st=UNKNOWN; [[ $kv =~ \\ JobState=([A-Z_]+)\\  ]] && st=${BASH_REMATCH[1]}\necho "$JOB|$J|$st"\necho "SUBMITTED job=')
    return b"".join(out) + once(tail, b"@NPINS@", str(len(pins.splitlines())).encode())


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_tunes139.py [--check]")
    pins = inputs()
    sub = submit(pins)
    con = M.connect(sha(sub), sha((HERE / "fetch_remote.sh").read_bytes())).replace(b"gencmp139", b"tunes139")
    con = once(con, b"Table IV's generator rebuild at DEF 139", b"The two GENIE v3 tunes' truth ratios at DEF 139")
    rc = 0
    for name, body in {"INPUTS-T139.sha256": pins, "submit_remote.sh": sub, "connect_tunes139.sh": con}.items():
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
