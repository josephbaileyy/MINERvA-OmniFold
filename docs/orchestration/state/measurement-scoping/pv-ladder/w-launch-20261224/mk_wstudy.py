#!/usr/bin/env python3
"""Write this package's generated files, or check them (w-launch-20261224).

    python3 -B mk_wstudy.py            writes INPUTS-WSTUDY.sha256, order.txt, submit_remote.sh and connect_wstudy.sh
    python3 -B mk_wstudy.py --check    compares them; exit 1 on any difference

submit_remote.sh is gencmp139's submit_head.sh and submit_tail.sh round the sent files, as tunes139-20261222's (run on 2026-12-23), with
the names, the time limit and the queue changed. The sent files are job.sh, preflight.py, the pins, the row order and, under repo/,
every program and file that w_study_runs.json pins, at its repository path and sha256. connect_wstudy.sh is gencmp139's launcher with its name changed.
"""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
OLD = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/gencmp139-20261222"
PLAN = "nd-unfolding/pv-ladder/w_study_runs.json"
EXITW = "nd-unfolding/fs4_row_exit.py"
STAGE = "/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs"
LADDER = "/pscratch/sd/j/josephrb/pv-ladder-20261024"
AT = {"npz": f"{STAGE}/of_inputs_5d.npz", "bkg": f"{STAGE}/bkg_dump.npz", "reference": f"{LADDER}/products/L-5D-PV_e_tune_v1.npz",
      **{v: f"{LADDER}/prep/ratios/L-5D-PV/{v}.json" for v in ("tune_v1", "genie_mec", "nuwro", "gibuu")}}
CARRIED = ("cells", "sigma")                                             # the run list's two inputs that are repository files
FIRST = ["replay", "4D-nominal", "5D-round-0", "5D-closure"]             # one row of each kind, in the order job.sh reads them

spec = importlib.util.spec_from_file_location("mk_gencmp139", OLD / "mk_gencmp139.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
sha = M.sha


def once(b, old, new):
    if b.count(old) != 1:
        raise SystemExit(f"edit not unique ({b.count(old)}): {old[:70]!r}")
    return b.replace(old, new)


def carried(plan):
    """{repository path: bytes} of every file under repo/; each one the run list pins must be the pinned file."""
    pins = {**plan["programs"], **{plan["inputs"][k]["path"]: plan["inputs"][k]["sha256"] for k in CARRIED}}
    out = {f: (REPO / f).read_bytes() for f in (*pins, PLAN, EXITW)}
    for f, s in pins.items():
        if sha(out[f]) != s:
            raise SystemExit(f"{f} is not the file w_study_runs.json pins")
    return out


def pins(plan):
    if set(plan["inputs"]) != {*AT, *CARRIED}:
        raise SystemExit("the run list's inputs are not the ones placed here")
    return "".join(f"{plan['inputs'][k]['sha256']}  {p}\n" for k, p in sorted(AT.items(), key=lambda r: r[1])).encode()


def order(plan):
    rest = [r for r in plan["runs"] if r not in FIRST]
    if len(rest) + len(FIRST) != len(plan["runs"]):
        raise SystemExit("a first row is not in the run list")
    return "".join(f"{r}\n" for r in FIRST + rest).encode()


def submit(plan, inputs, rows):
    head = (OLD / "submit_head.sh").read_bytes().replace(b"gencmp139", b"wstudy")
    head = once(head, b"Table IV's generator rebuild at DEF 139", b"The comparison with and without W")
    head = once(head, b"(wstudy-20261222)", b"(w-launch-20261224)")
    head = once(head, b"from submit_head.sh and submit_tail.sh", b"from gencmp139-20261222's submit_head.sh and submit_tail.sh")
    head = once(head, b"submits ONE debug job", b"submits ONE job")
    head = once(head, b"TL=00:30:00; NODE_H=0.5; ", b"TL=02:00:00; NODE_H=2.0; ")
    head = once(head, b"# 5 GiB: 33 products of about 1.6 MB and the logs", b"# 5 GiB: 33 products of about 0.1 MB and the logs")
    sent = [("INPUTS-WSTUDY.sha256", inputs), ("order.txt", rows), *((f, (HERE / f).read_bytes()) for f in ("job.sh", "preflight.py")),
            *((f"repo/{f}", b) for f, b in carried(plan).items())]
    out = [head]
    for name, raw in sent:
        if not raw.endswith(b"\n") or M.END.encode() in raw or b"\0" in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        out.append(f"put {name} {sha(raw)} <<'{M.END}'\n".encode() + raw + f"{M.END}\n".encode())
    tail = once((OLD / "submit_tail.sh").read_bytes(), b"INPUTS-139.sha256", b"INPUTS-WSTUDY.sha256")
    tail = once(tail, b"@NPINS@", str(len(inputs.splitlines())).encode())
    tail = once(tail, b" -q debug ", b" -q regular ")
    tail = once(tail, b'" QOS=debug "* || $kv == *" QOS=gpu_debug "*', b'" QOS=regular "* || $kv == *" QOS=gpu_regular "*')
    tail = once(tail, b"is not one debug node", b"is not one regular node")
    # as tunes139: one line in sacct's form, job|name|state, which cov2d's register step reads
    tail = once(tail, b'echo "SUBMITTED job=', b'st=UNKNOWN; [[ $kv =~ \\ JobState=([A-Z_]+)\\  ]] && st=${BASH_REMATCH[1]}\necho "$JOB|$J|$st"\necho "SUBMITTED job=')
    return b"".join(out) + tail


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_wstudy.py [--check]")
    plan = json.loads((REPO / PLAN).read_text())
    inputs, rows = pins(plan), order(plan)
    sub = submit(plan, inputs, rows)
    con = M.connect(sha(sub), sha((HERE / "fetch_remote.sh").read_bytes()))
    con = once(con, b"/Users/josephbailey/ibu-chi-data/gencmp139", b"/Users/josephbailey/fs4-readout-data/wstudy")
    con = once(con, b"(gencmp139-20261222)", b"(w-launch-20261224)").replace(b"gencmp139", b"wstudy")
    con = once(con, b"Table IV's generator rebuild at DEF 139", b"The comparison with and without W")
    con = once(con, b"submits ONE debug job", b"submits ONE job")
    rc = 0
    for name, body in {"INPUTS-WSTUDY.sha256": inputs, "order.txt": rows, "submit_remote.sh": sub, "connect_wstudy.sh": con}.items():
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
