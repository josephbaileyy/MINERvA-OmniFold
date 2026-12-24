#!/usr/bin/env python3
"""Write this package's generated files, or check them (gencmpH139-20261222); needs numpy.

    python3 -B mk_gencmpH139.py [--check]

INPUTS-H139.sha256  the pinned non-hydrogen inputs: gencmp139-20261222's own list without the carbon events and products this
                    job does not read, plus the 135 converters and order 3's < 50 GeV GENIE product.
HYDROGEN.sha256     the 30 NuWro flat files and 80 GiBUU files, from fd/gencmp/INPUTS.sha256.
REF135.json         array digests of the committed 135 records, and the 135 rebuild's recorded files.
submit_remote.sh, connect_gencmpH139.sh   from gencmp139-20261222's, by the replacements below.
NUWRO-RAW.sizes is a source, not generated: the 30 NuWro event files beside those flat files and their sizes, from the
listing in cmodel139-20261222's fetch of 04:49Z (no digest of them exists). Its paths are checked against the flat files'.
"""
import hashlib  # noqa: F401
import importlib.util
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ENS, REPO = HERE.parent, HERE.parents[6]
OLD = ENS / "gencmp139-20261222"
spec = importlib.util.spec_from_file_location("mk_gencmp139", OLD / "mk_gencmp139.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
sha = M.sha
PINS135 = ENS.parent / "fd/gencmp/INPUTS.sha256"
P1 = REPO / "docs/orchestration/state/measurement-paper/phase1"
MACRO135 = "01e89fb215f1641554b750377e33ba01c1f4bc9462ccd45ae969a4499dbd9b81"
NOT_READ = re.compile(r"/FinalEvents\.dat$|/genie_mefhc_mec_ALL\.gst\.root$|/genie_supp_mec\.gst\.root$|/nuwro_(supp_)?flat5d(_p\d)?\.root$"
                      r"|/(genie_mec|nuwro_cv|gibuu_cv)_xsec5d\w*\.npz$")


def tree135():
    """The 135 converters: def135/<path>.txt where today's file differs, else this repository's; every one checked against its 135 pin."""
    out = {}
    for h, rel in re.findall(r"^([0-9a-f]{64})  \S+/s5p-20260926/gen5d/code/tree/(\S+\.py)$", PINS135.read_text(), re.M):
        p = HERE / "def135" / f"{rel}.txt"
        body = (p if p.is_file() else REPO / rel).read_bytes()
        if sha(body) != h:
            raise SystemExit(f"{rel} is not the pinned 135 converter")
        out[rel] = body
    if len(out) != 12:
        raise SystemExit(f"{len(out)} converters, not 12")
    return out


def inputs(t135):
    rows = [ln.split("  ", 1) for ln in M.inputs().decode().splitlines()]
    rows = [(h, p) for h, p in rows if not NOT_READ.search(p)]
    rows += [(sha(b), f"@PW@/tree135/{r}") for r, b in t135.items()]
    prod = dict(ln.split()[::-1] for ln in (M.R11 / "products.sha256").read_text().splitlines())
    p = f"{M.ROOT}/gen5d_fluxfix/genie_cv_xsec5d.npz"
    rows.append((prod[p], p))
    return "".join(f"{h}  {p}\n" for h, p in sorted(rows, key=lambda r: r[1])).encode()


def hydrogen():
    t = PINS135.read_text()
    a = re.findall(r"^([0-9a-f]{64})  (/pscratch/\S+/mp3b/runA/gen/H_(?:main|supp)/c\d+/a\d/flat5d\.root)$", t, re.M)
    b = re.findall(r"^([0-9a-f]{64})  (/pscratch/\S+/mp3c/prod/task\d+/FinalEvents\.dat)$", t, re.M)
    raw = (HERE / "NUWRO-RAW.sizes").read_bytes()
    events = re.findall(r"^\d+  (\S+/)nuwro\.root$", raw.decode(), re.M)
    if (len(a), len(b)) != (30, 80) or sorted(events) != sorted(p[:-len("flat5d.root")] for _, p in a):
        raise SystemExit("the hydrogen lists are not 30 flat files with their event files, and 80 GiBUU files")
    return ("".join(f"{h}  {p}\n" for h, p in a + b).encode(), raw)


def digest(z, k):
    a = np.ascontiguousarray(z[k])
    if a.dtype != np.float64 or a.shape != (65856,):
        raise SystemExit(f"{k}: {a.dtype} {a.shape}")
    return sha(a.tobytes())


def ref135():
    pins = dict(ln.split(None, 1)[::-1] for ln in PINS135.read_text().splitlines() if ln and not ln.startswith("#"))

    def npz(rel):
        p = P1 / rel
        if sha(p.read_bytes()) != pins[str(p.relative_to(REPO))]:
            raise SystemExit(f"{rel} is not the pinned record")
        return np.load(p, allow_pickle=False)
    nw, gb = npz("mp3b/runA/out_r2/build_k1/mp3b_fine_nuwro.npz"), npz("mp3c/out_b/eval_frozen/mp3c_fine_gibuu_frozen.npz")
    ga, ge = npz("mp3c/out_b/eval_alt/mp3c_fine_gibuu_alt.npz"), npz("mp3a/out/build/mp3a_fine_genie_cv.npz")
    h = {"xsec_flat": "xsec_H", "sumw2_flat": "sumw2_H", "nevt_flat": "nevt_H"}
    rb = json.loads((ENS.parent / "fd/gencmp/readout/rebuild_b.json").read_text())
    fz = json.loads((P1 / "mp3a/out/build/mp3a_build.json").read_text())["generators"]["genie_cv"]["frozen_products"]
    out = {"gen": {"nuwro_H": {k: digest(nw, v) for k, v in h.items()}, "gibuu_H": {k: digest(gb, v) for k, v in h.items()}},
           "alt": {**{k: digest(gb, k) for k in h.values()}, "xsec_H_alt": digest(ga, "xsec_H"), "sumw2_H_alt": digest(ga, "sumw2_H")},
           "genie": {k: digest(ge, k) for k in ("xsec_H1", "sumw2_H1", "nevt_H1", "xsec_C12", "sumw2_C12", "nevt_C12")},
           "genie_products": {Path(r["path"]).stem: r["sha256"] for r in fz.values()},
           "variants": {k: v for k, v in rb["outputs"].items() if "_H_" in k}}
    if len(out["variants"]) != 16 or set(out["genie_products"]) != {"genie_cv_xsec5d", "genie_cv_xsec5d_full"}:
        raise SystemExit("the 135 records are not 16 variants and two GENIE products")
    return (json.dumps(out, indent=1, sort_keys=True) + "\n").encode()


def once(b, old, new):
    if b.count(old) != 1:
        raise SystemExit(f"edit not unique ({b.count(old)}): {old[:70]!r}")
    return b.replace(old, new)


def submit(gen, t135):
    macro = (HERE / "def135/nuwro_to_flat_5d.C").read_bytes()
    if sha(macro) != MACRO135:
        raise SystemExit("def135/nuwro_to_flat_5d.C is not the 135 macro")
    G = "3d-unfolding/genie"
    code = [*M.CODE, "measurement-paper/phase1/mp3a/mp3a_build.py", "measurement-paper/phase1/mp3c/mp3c_bcheck.py"]
    sent = [*gen.items(), *((f, (HERE / f).read_bytes()) for f in ("job.sh", "hyd139.py")),
            ("rebuild139.py", (OLD / "rebuild139.py").read_bytes()), ("setup_nuwro.sh", (REPO / f"{G}/setup_nuwro.sh").read_bytes()),
            ("macro135/nuwro_to_flat_5d.C", macro), ("macro139/nuwro_to_flat_5d.C", (REPO / f"{G}/nuwro_to_flat_5d.C").read_bytes()),
            ("jobcard/gibuu_mefhc_numu.job", (REPO / M.JOBCARD).read_bytes()), *((f"code/{f}", (REPO / f).read_bytes()) for f in code),
            *((f"tree139/{f}", (REPO / f).read_bytes()) for f in M.TREE), *((f"tree135/{f}", b) for f, b in sorted(t135.items()))]
    head = (OLD / "submit_head.sh").read_bytes().replace(b"gencmp139", b"gencmpH139")
    # the Slurm job name is lowercase, the only form the window guard and the job registry accept; folder names keep the H
    head = once(head, b"\nJ=gencmpH139\n", b"\nJ=gencmph139\n")
    head = once(head, b"PW=$P/$J-$(date ", b"PW=$P/gencmpH139-$(date ")
    head = once(head, b"Table IV's generator rebuild", b"The generator records' hydrogen half")
    head = once(head, b"# 5 GiB: 33 products of about 1.6 MB and the logs", b"# 5 GiB: 1.6 GB staged, 60 flat files, about 40 arrays")
    head = once(head, b"from submit_head.sh and submit_tail.sh", b"from gencmp139-20261222's submit_head.sh and submit_tail.sh, and submit_extra.sh")
    out = [head]
    for name, raw in sent:
        if not raw.endswith(b"\n") or M.END.encode() in raw or b"\0" in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        out.append(f"put {name} {sha(raw)} <<'{M.END}'\n".encode() + raw + f"{M.END}\n".encode())
    tail = once((OLD / "submit_tail.sh").read_bytes(), b"INPUTS-139.sha256", b"INPUTS-H139.sha256")
    tail = once(tail, b"@NPINS@", str(len(gen["INPUTS-H139.sha256"].splitlines())).encode())
    tail = once(tail, b"JOB=$(sbatch ", (HERE / "submit_extra.sh").read_bytes() + b"JOB=$(sbatch ")
    return b"".join(out) + tail


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_gencmpH139.py [--check]")
    t135 = tree135()
    hyd, raw = hydrogen()
    gen = {"INPUTS-H139.sha256": inputs(t135), "HYDROGEN.sha256": hyd, "NUWRO-RAW.sizes": raw, "REF135.json": ref135()}
    sub = submit(gen, t135)
    con = M.connect(sha(sub), sha((HERE / "fetch_remote.sh").read_bytes())).replace(b"gencmp139", b"gencmpH139")
    con = once(con, b"Table IV's generator rebuild at DEF 139", b"The generator records' hydrogen half at DEF 139")
    rc = 0
    for name, body in {**gen, "submit_remote.sh": sub, "connect_gencmpH139.sh": con}.items():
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
