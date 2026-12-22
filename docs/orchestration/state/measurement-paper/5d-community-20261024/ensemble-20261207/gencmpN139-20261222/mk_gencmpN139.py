#!/usr/bin/env python3
"""Write this package's generated files, or check them (gencmpN139-20261222); needs numpy.

    python3 -B mk_gencmpN139.py [--check]

NATIVE.sha256       the 138 native flat files (fd/gencmp/receipts/native_pins.sha256) and the 135 rebuild's 8 arrays (readout/rebuild_d.json).
NATIVE-RAW.sizes    the 138 event files beside them and their sizes, from the listing in the hydrogen submit's receipt (no digest exists).
REF135-N.json       the 135 rebuild's file order and its recorded arrays.
INPUTS-N139.sha256  the pinned inputs a NuWro rebuild reads: the hydrogen package's list without the GENIE and GiBUU ones.
submit_remote.sh, connect_gencmpN139.sh   from the hydrogen package's sources, by the replacements below.
"""
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS, REPO = HERE.parent, HERE.parents[6]
HYD = ENS / "gencmpH139-20261222"
spec = importlib.util.spec_from_file_location("mk_gencmpH139", HYD / "mk_gencmpH139.py")
K = importlib.util.module_from_spec(spec)
spec.loader.exec_module(K)
M, sha, once = K.M, K.sha, K.once
FD = ENS.parent / "fd/gencmp"
ROOT135 = "/pscratch/sd/j/josephrb/gencmp-20261101/d/"
LISTING = HYD / "receipts/submit-20261222T065709Z/s.out.txt"
NOT_READ = re.compile(r"genie_cv|/genie_mefhc_|/xsec_graphs|/flux_mefhc_numu\.root$|/MINERvA_MEflux\.dat$|^@PW@/jobcard/")


def native():
    flat = re.findall(r"^([0-9a-f]{64})  (\S+)$", (FD / "receipts/native_pins.sha256").read_text(), re.M)
    rec = json.loads((FD / "readout/rebuild_d.json").read_text())
    a, order = rec["argv"], {}
    i, j = a.index("--nuwro-chnative-main"), a.index("--nuwro-chnative-supp")
    order = {"main": [p[len(ROOT135 + "gen/"):] for p in a[i + 1:j]], "supp": [p[len(ROOT135 + "gen/"):] for p in a[j + 1:]]}
    var = {k: v for k, v in rec["outputs"].items() if k.startswith("nuwro_CHnative_")}
    body = LISTING.read_text().split("== NAMES gencmp-20261101/d/gen\n", 1)[1].split("== NAMES ", 1)[0]
    raw = re.findall(r"^(\d+) (\S+)/nuwro\.root$", body, re.M)
    names = sorted(f"{ROOT135}gen/{r}" for v in order.values() for r in v)
    if ((len(order["main"]), len(order["supp"]), len(var)) != (128, 10, 8) or sorted(p for _, p in flat) != names
            or sorted(f"{ROOT135}gen/{d}/flat5d.root" for _, d in raw) != names or not rec["status"]["nuwro_CHnative"]["complete"]
            or any(v["path"] != f"{ROOT135}rebuild/{k}.npz" for k, v in var.items())):
        raise SystemExit("the 135 records do not name one set of 128 + 10 files and 8 arrays")
    rows = flat + [(v["sha256"], v["path"]) for v in var.values()]
    return {"NATIVE.sha256": "".join(f"{h}  {p}\n" for h, p in sorted(rows, key=lambda r: r[1])).encode(),
            "NATIVE-RAW.sizes": "".join(f"{n}  {ROOT135}gen/{d}/nuwro.root\n" for n, d in sorted(raw, key=lambda r: r[1])).encode(),
            "REF135-N.json": (json.dumps({"order": order, "variants": var}, indent=1, sort_keys=True) + "\n").encode()}


def inputs(t135):
    rows = [ln.split("  ", 1) for ln in K.inputs(t135).decode().splitlines()]
    rows = [(h, p) for h, p in rows if not NOT_READ.search(p)]
    if len([p for _, p in rows if not p.startswith("@PW@/")]) != 9:
        raise SystemExit("the NuWro inputs are not phi_t, two fluxes and six pools")
    return "".join(f"{h}  {p}\n" for h, p in rows).encode()


def submit(gen, t135):
    macro = (HYD / "def135/nuwro_to_flat_5d.C").read_bytes()
    if sha(macro) != K.MACRO135:
        raise SystemExit("def135/nuwro_to_flat_5d.C is not the 135 macro")
    G, old = "3d-unfolding/genie", ENS / "gencmp139-20261222"
    sent = [*gen.items(), *((f, (HERE / f).read_bytes()) for f in ("job.sh", "nat139.py")), ("hyd139.py", (HYD / "hyd139.py").read_bytes()),
            ("rebuild139.py", (old / "rebuild139.py").read_bytes()), ("setup_nuwro.sh", (REPO / f"{G}/setup_nuwro.sh").read_bytes()),
            ("macro135/nuwro_to_flat_5d.C", macro), ("macro139/nuwro_to_flat_5d.C", (REPO / f"{G}/nuwro_to_flat_5d.C").read_bytes()),
            *((f"code/{f}", (REPO / f).read_bytes()) for f in M.CODE),
            *((f"tree139/{f}", (REPO / f).read_bytes()) for f in M.TREE), *((f"tree135/{f}", b) for f, b in sorted(t135.items()))]
    head = (old / "submit_head.sh").read_bytes().replace(b"gencmp139", b"gencmpN139")
    head = once(head, b"\nJ=gencmpN139\n", b"\nJ=gencmpn139\n")          # lowercase: the window guard and the job registry take nothing else
    head = once(head, b"PW=$P/$J-$(date ", b"PW=$P/gencmpN139-$(date ")
    head = once(head, b"Table IV's generator rebuild", b"Native NuWro on CH")
    head = once(head, b"# 5 GiB: 33 products of about 1.6 MB and the logs", b"# 5 GiB: 2.9 GB staged, 276 flat files, 16 arrays")
    head = once(head, b"from submit_head.sh and submit_tail.sh", b"from gencmp139-20261222's submit_head.sh and submit_tail.sh, and submit_extra.sh")
    out = [head]
    for name, raw in sent:
        if not raw.endswith(b"\n") or M.END.encode() in raw or b"\0" in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        out.append(f"put {name} {sha(raw)} <<'{M.END}'\n".encode() + raw + f"{M.END}\n".encode())
    tail = once((old / "submit_tail.sh").read_bytes(), b"INPUTS-139.sha256", b"INPUTS-N139.sha256")
    tail = once(tail, b"@NPINS@", str(len(gen["INPUTS-N139.sha256"].splitlines())).encode())
    tail = once(tail, b"JOB=$(sbatch ", (HERE / "submit_extra.sh").read_bytes() + b"JOB=$(sbatch ")
    # one line in sacct's form, job|name|state, from the scontrol row checked just above: cov2d's register step reads it
    tail = once(tail, b'echo "SUBMITTED job=', b'st=UNKNOWN; [[ $kv =~ \\ JobState=([A-Z_]+)\\  ]] && st=${BASH_REMATCH[1]}\necho "$JOB|$J|$st"\necho "SUBMITTED job=')
    return b"".join(out) + tail


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_gencmpN139.py [--check]")
    t135 = K.tree135()
    gen = {"INPUTS-N139.sha256": inputs(t135), **native()}
    sub = submit(gen, t135)
    con = M.connect(sha(sub), sha((HERE / "fetch_remote.sh").read_bytes())).replace(b"gencmp139", b"gencmpN139")
    con = once(con, b"Table IV's generator rebuild at DEF 139", b"Native NuWro on CH at DEF 139")
    rc = 0
    for name, body in {**gen, "submit_remote.sh": sub, "connect_gencmpN139.sh": con}.items():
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
    raise SystemExit(main())
