#!/usr/bin/env python3
"""Native NuWro on CH at DEF 139 (gencmpN139-20261222), the sample gnat compares with carbon plus hydrogen. job.sh runs, in order:

    nat139.py <PW> stage        copy the 138 event files, their 138 flat files and the 135 rebuild's 8 arrays into <PW>/stage (O_NOATIME)
    (job.sh: the 135 macro nuwro_to_flat_5d.C on the 138 event files, into flat135/)
    nat139.py <PW> flats 135    every flat135 file against its pinned file; nothing at 139 runs unless all 138 pass
    (job.sh: the 139 macro on the same files, into flat139/)
    nat139.py <PW> flats 139    every flat139 file against both
    nat139.py <PW> gen 135|139  fd_gencmp_rebuild.py's main(), unchanged, for nuwro_CHnative

RULES, fixed before the run; every comparison with a 135 record is bit for bit.
  stage   flat files and 135 arrays at their recorded sha256; event files, which have none, at the size listed at 06:57Z.
  flats   the 135 macro on each event file must give the pinned 135 flat file in all 12 branches and nTotal, which also identifies the
          event file. The 139 file must equal it in every branch but eavail, where (eavail135 - eavail139) / 0.00457 GeV is a whole
          number of charged pions, >= 0, to 1e-6.
  135     all eight variants equal the 135 rebuild's own arrays (xsec, sumw2, nevt), from the re-made 135 flat files in the 135 run's
          file order. None may be missing.
  139     no native product at 139 exists to compare with, so the driver's B0 is its alignment test only.
A failure stops everything after it; the flats step checks all 138 files first and names every one that fails. Exit 0 pass, 3 a control failed, 2 refused. It uses hyd139.py's driver set-up and comparison.
"""
import glob
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

import hyd139 as H

ROOT135 = "/pscratch/sd/j/josephrb/gencmp-20261101/d/"
N_FILES = {"main": 128, "supp": 10}


def ref(pw):
    r = json.loads((pw / "REF135-N.json").read_text())
    if {k: len(set(v)) for k, v in r["order"].items()} != N_FILES or len(r["variants"]) != 8:
        H.refuse("REF135-N.json does not hold 128 + 10 files and 8 variants")
    return r


def cmd_stage(pw):
    R, _ = H.load_driver(pw)
    todo = [(p, h, None) for h, p in H.rows(pw / "NATIVE.sha256")] + [(p, None, int(n)) for n, p in H.rows(pw / "NATIVE-RAW.sizes")]
    out = []
    for p, want, size in sorted(todo, key=lambda t: t[0]):
        if not p.startswith(ROOT135):
            H.refuse(f"unexpected path {p}")
        buf, rec = R.read_noatime(p)
        if (want and rec["sha256"] != want) or (size is not None and len(buf) != size):
            H.refuse(f"{p}: sha256 {rec['sha256']}, {len(buf)} bytes; expected {want or size}")
        t = pw / "stage" / p[len(ROOT135):]
        t.parent.mkdir(parents=True, exist_ok=True)
        with t.open("xb") as fh:
            fh.write(buf)
        out.append(f"{rec['sha256']}  {p}\n")
    if len(out) != 284:
        H.refuse(f"{len(out)} files, not 284")
    (pw / "stage.sha256").write_text("".join(out))
    print(f"STAGE OK {len(out)} files", flush=True)
    return 0


def cmd_flats(pw, d):
    R, _ = H.load_driver(pw)
    ROOT = R.gfr.import_root()
    order = ref(pw)["order"]
    pions, bad = {}, {}
    for r in [*order["main"], *order["supp"]]:
        x, z = (R.mp3b.flat_arrays(ROOT, f"{pw}/{t}/{r}") for t in ("flat135", "stage/gen"))
        y = x if d == "135" else R.mp3b.flat_arrays(ROOT, f"{pw}/flat139/{r}")
        why, n = H.compare_flats(x, y, z)
        pions[r] = n
        if why:
            bad[r] = why
    (pw / "out").mkdir(exist_ok=True)
    (pw / f"out/flats{d}.json").write_text(json.dumps({"files": len(pions), "charged_pions": pions, "failed": bad}, indent=1) + "\n")
    for r, why in bad.items():
        print(f"FLAT FAILED {r}: {why}", flush=True)
    if bad:
        raise H.Failed(f"flats {d}: {len(bad)} of {len(pions)} files failed, each named above")
    if d == "139" and not sum(pions.values()):
        raise H.Failed("flats 139: no charged pion in any file")
    print(f"FLATS {d} OK {len(pions)} files" + (f"; 139 differs by {sum(pions.values())} charged pions x 0.00457 GeV" if d == "139" else ", 135 bit for bit"), flush=True)
    return 0


def cmd_gen(pw, d, nproc=64):
    R, W = H.load_driver(pw)
    H.configure(R, W, pw, d)
    rec = ref(pw)
    files = {k: [f"{pw}/flat{d}/{r}" for r in v] for k, v in rec["order"].items()}
    have = glob.glob(f"{pw}/flat{d}/*/c*/a*/flat5d.root")
    if sorted(have) != sorted(files["main"] + files["supp"]):
        H.refuse(f"flat{d} does not hold exactly the 138 files")
    pins = pw / f"INPUTS-{d}.filled.sha256"
    with pins.open("x") as fh:
        for h, p in H.rows(pw / "INPUTS-N139.sha256"):
            fh.write(f"{h}  {p.replace('@PW@', str(pw))}\n")
        for p in files["main"] + files["supp"]:
            fh.write(f"{hashlib.sha256(Path(p).read_bytes()).hexdigest()}  {p}\n")
    out = pw / f"out/n{d}"
    rc = R.main(["--out", str(out), "--samples", "nuwro_CHnative", "--inputs", str(pins), "--pool-dir", W.POOL, "--gen5d-tree-src", f"{pw}/tree{d}",
                 "--nproc", str(nproc), "--nuwro-chnative-main", *files["main"], "--nuwro-chnative-supp", *files["supp"]])
    if rc:
        return rc
    names = sorted(rec["variants"])
    if sorted(p.stem for p in out.glob("*.npz")) != names:
        raise H.Failed(f"{d}: the rebuild did not write the eight variants")
    if d == "135":
        for name in names:
            with np.load(pw / f"stage/rebuild/{name}.npz", allow_pickle=False) as a, np.load(out / f"{name}.npz", allow_pickle=False) as b:
                bad = [k for k in H.KEYS if a[k].dtype != b[k].dtype or not np.array_equal(a[k], b[k])]
            if bad:
                raise H.Failed(f"135 {name}: {bad} differ from the 135 rebuild's")
        print("GEN 135 OK: all 8 variants equal the 135 rebuild's bit for bit", flush=True)
    else:
        print("GEN 139 OK", flush=True)
    return 0


def main(argv):
    if len(argv) == 2 and argv[1] == "stage":
        return cmd_stage(Path(argv[0]))
    if len(argv) == 3 and argv[1] in ("flats", "gen") and argv[2] in H.MASSES:
        return {"flats": cmd_flats, "gen": cmd_gen}[argv[1]](Path(argv[0]), argv[2])
    H.refuse("usage: nat139.py <PW> stage | flats|gen 135|139")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
