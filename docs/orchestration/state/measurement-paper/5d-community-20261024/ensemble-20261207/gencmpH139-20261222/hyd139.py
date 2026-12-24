#!/usr/bin/env python3
"""The generator records' hydrogen half at DEF 139 (gencmpH139-20261222). job.sh runs, in this order, one process each:

    hyd139.py <PW> stage        copy the hydrogen event files into <PW>/stage (O_NOATIME, pinned where a pin exists)
    (job.sh: nuwro_to_flat_5d.C on the 30 NuWro event files, the 135 macro into flat135/, the 139 macro into flat139/)
    hyd139.py <PW> flats        the two re-flattenings' control
    hyd139.py <PW> gen 135|139  fd_gencmp_rebuild.py's main(), unchanged, for nuwro_H and gibuu_H
    hyd139.py <PW> alt 135|139  GiBUU hydrogen under MP3-C's alternative (b) weight (gch's CH_alt_weight row)
    hyd139.py <PW> genie 135|139  mp3a_build.one(), unchanged, for GENIE CV's hydrogen (gch's CH_genie_hydrogen row)

RULES, fixed before the run. Every comparison with a 135 record is bit for bit: the tolerance is zero.
  flats      the 135 macro on each event file must give the pinned 135 flat file in all 12 branches and nTotal (this is also
             what identifies the event file, which has no pin). The 139 file must equal it in every branch but eavail, and
             (eavail135 - eavail139) / 0.00457 GeV must be a whole number of charged pions, >= 0, to 1e-6.
  135        gen: xsec, sumw2, nevt of both generators equal the committed MP3-B / MP3-C arrays (REF135.json, array digests).
             The other seven variants of each are compared with the 135 rebuild's own files when those still exist with their
             recorded sha256; a file that is gone is reported NOT COMPARED, one that differs stops the job.
             alt: both weights' H arrays equal the committed ones. genie: H1's arrays equal MP3-A's; it needs the two frozen
             135 GENIE products, and if either is gone it reports NOT DONE and the 139 step rests on its own control.
  139        gen: no 139 hydrogen product exists to compare with, so the driver's B0 is its alignment test only.
             alt: its frozen-weight arrays must equal the 139 gen product. genie: the frozen control inside mp3a_build, bit
             for bit against order 3's 139 GENIE products.
A 135 failure stops the job before the 139 step of the same kind. Exit 0 pass, 3 a control failed, 2 refused.
"""
import glob
import hashlib
import json
import os
import re
import sys
import types
from pathlib import Path

import numpy as np

MASSES = {"135": 0.135, "139": 0.13957}
S5P135 = "/pscratch/sd/j/josephrb/s5p-20260926"
MP3B = "/pscratch/sd/j/josephrb/measurement-paper/phase1/mp3b/runA/gen/"
MP3C = "/pscratch/sd/j/josephrb/measurement-paper/phase1/mp3c/prod/"
PROD = ("genie_cv_xsec5d.npz", "genie_cv_xsec5d_full.npz")
KEYS = ("xsec_flat", "sumw2_flat", "nevt_flat")


class Failed(SystemExit):
    def __init__(self, msg):
        print(f"CONTROL FAILED: {msg}", flush=True)
        super().__init__(3)


def refuse(msg):
    print(f"REFUSED: {msg}", flush=True)
    raise SystemExit(2)


def adigest(a):
    a = np.ascontiguousarray(a)
    if a.dtype != np.float64 or a.shape != (65856,):
        refuse(f"an array is {a.dtype} {a.shape}")
    return hashlib.sha256(a.tobytes()).hexdigest()


def rows(path):
    out = [ln.split(None, 1) for ln in Path(path).read_text().splitlines() if ln and not ln.startswith("#")]
    return [(a, b.strip()) for a, b in out]


def load_driver(pw):
    """The unchanged driver and gencmp139's redirect(), from <PW>/code and <PW>."""
    sys.dont_write_bytecode = True
    for p in (f"{pw}/code/nd-unfolding", f"{pw}/code/measurement-paper/phase1/mp3a"):
        sys.path.insert(0, p)
    sys.path.insert(0, str(pw))
    import fd_gencmp_rebuild as R
    import rebuild139 as W
    for m, want in ((R, f"{pw}/code/"), (W, f"{pw}/")):
        if not str(Path(m.__file__).resolve()).startswith(str(Path(want).resolve()) + os.sep):
            refuse(f"{m.__name__} is {m.__file__}")
    return R, W


def configure(R, W, pw, d):
    """redirect() to order 3's inputs, then this package's own: DEF d's converters and flat files, the staged hydrogen."""
    W.redirect(R.gfr, R.sup, R, str(pw), W.ORDER3)
    R.gfr.DEFAULTS["gen5d_tree"] = f"{pw}/tree{d}"
    R.MP3B_GEN, R.MP3C_PROD = f"{pw}/flat{d}", f"{pw}/stage/gibuu"
    R.TARGETS = {}                       # no npz target: the 135 comparison is by array digest, in cmd_gen
    W.MASS = MASSES[d]
    W.guard_mass(R.gfr)


# ---- stage


def cmd_stage(pw):
    R, _ = load_driver(pw)
    pins = {p: h for h, p in rows(pw / "HYDROGEN.sha256")}
    todo = [(p, h, None) for p, h in pins.items()] + [(p, None, int(n)) for n, p in rows(pw / "NUWRO-RAW.sizes")]
    out = []
    for p, want, size in sorted(todo, key=lambda t: t[0]):
        rel = p[len(MP3B):] if p.startswith(MP3B) else "gibuu/" + p[len(MP3C):] if p.startswith(MP3C) else refuse(f"unexpected path {p}")
        buf, rec = R.read_noatime(p)
        if (want and rec["sha256"] != want) or (size is not None and len(buf) != size):
            refuse(f"{p}: sha256 {rec['sha256']}, {len(buf)} bytes; expected {want or size}")
        t = pw / "stage" / rel
        t.parent.mkdir(parents=True, exist_ok=True)
        with t.open("xb") as fh:
            fh.write(buf)
        out.append(f"{rec['sha256']}  {p}\n")
    (pw / "stage.sha256").write_text("".join(out))
    print(f"STAGE OK {len(out)} files", flush=True)
    return 0


# ---- flats


def compare_flats(a135, a139, ref):
    """(problem or None, charged pions). Each argument is (branches, nTotal)."""
    (x, nx), (y, ny), (z, nz) = a135, a139, ref
    if not (nx == ny == nz):
        return f"nTotal {nx}, {ny}, {nz}", 0
    for k in z:
        if x[k].dtype != z[k].dtype or not np.array_equal(x[k], z[k], equal_nan=True):
            return f"135 {k} is not the pinned file's", 0
        if k != "eavail" and (y[k].dtype != z[k].dtype or not np.array_equal(y[k], z[k], equal_nan=True)):
            return f"139 {k} differs from 135", 0
    n = (x["eavail"] - y["eavail"]) / (MASSES["139"] - MASSES["135"])
    k = np.rint(n)
    if not (np.all(np.isfinite(n)) and np.all(np.abs(n - k) < 1e-6) and np.all(k >= 0)):
        return "eavail135 - eavail139 is not a whole number of charged pions", 0
    return None, int(k.sum())


def cmd_flats(pw):
    R, _ = load_driver(pw)
    ROOT = R.gfr.import_root()
    rel = sorted(os.path.relpath(p, pw / "stage") for p in glob.glob(f"{pw}/stage/H_*/c*/a*/flat5d.root"))
    if len(rel) != 30:
        refuse(f"{len(rel)} staged flat files, not 30")
    pions, bad = {}, {}
    for r in rel:
        why, n = compare_flats(*(R.mp3b.flat_arrays(ROOT, f"{pw}/{t}/{r}") for t in ("flat135", "flat139", "stage")))
        pions[r] = n
        if why:
            bad[r] = why
    (pw / "out").mkdir(exist_ok=True)
    (pw / "out/flats.json").write_text(json.dumps({"files": len(rel), "charged_pions": pions, "failed": bad}, indent=1) + "\n")
    if bad or not sum(pions.values()):
        raise Failed(f"flats: {bad or 'no charged pion in any file'}")
    print(f"FLATS OK 30 files, 135 bit for bit; 139 differs by {sum(pions.values())} charged pions x 0.00457 GeV", flush=True)
    return 0


# ---- gen


def write_pins(pw, d):
    """INPUTS-H139.sha256 with @PW@ filled, the staged GiBUU files' pins and this DEF's flat files."""
    out = [(h, p.replace("@PW@", str(pw))) for h, p in rows(pw / "INPUTS-H139.sha256")]
    out += [(h, f"{pw}/stage/gibuu/{p[len(MP3C):]}") for h, p in rows(pw / "HYDROGEN.sha256") if p.startswith(MP3C)]
    flats = sorted(glob.glob(f"{pw}/flat{d}/H_*/c*/a*/flat5d.root"))
    if len(flats) != 30:
        refuse(f"{len(flats)} flat{d} files, not 30")
    out += [(hashlib.sha256(Path(p).read_bytes()).hexdigest(), p) for p in flats]
    f = pw / f"INPUTS-{d}.filled.sha256"
    with f.open("x") as fh:
        fh.write("".join(f"{h}  {p}\n" for h, p in out))
    return f


def cmd_gen(pw, d, nproc=64):
    R, W = load_driver(pw)
    configure(R, W, pw, d)
    out = pw / f"out/h{d}"
    rc = R.main(["--out", str(out), "--samples", "nuwro_H,gibuu_H", "--inputs", str(write_pins(pw, d)), "--pool-dir", W.POOL,
                 "--gen5d-tree-src", f"{pw}/tree{d}", "--nproc", str(nproc)])
    if rc:
        return rc
    if d == "139":
        print("GEN 139 OK", flush=True)
        return 0
    ref = json.loads((pw / "REF135.json").read_text())
    for s in ("nuwro_H", "gibuu_H"):
        with np.load(out / f"{s}_gen.npz", allow_pickle=False) as z:
            got = {k: adigest(z[k]) for k in KEYS}
        if got != ref["gen"][s]:
            raise Failed(f"135 {s}: the rebuilt arrays are not the committed ones ({[k for k in KEYS if got[k] != ref['gen'][s][k]]})")
        print(f"135 {s} gen equals the committed record bit for bit", flush=True)
    n, gone = 0, []
    for name, r in sorted(ref["variants"].items()):
        if not os.path.isfile(r["path"]):
            gone.append(name)
            continue
        buf, rec = R.read_noatime(r["path"])
        if rec["sha256"] != r["sha256"]:
            raise Failed(f"{r['path']} is not the recorded file")
        import io
        with np.load(io.BytesIO(buf), allow_pickle=False) as a, np.load(out / f"{name}.npz", allow_pickle=False) as b:
            if not all(np.array_equal(a[k], b[k]) for k in KEYS):
                raise Failed(f"135 {name} differs from the 135 rebuild's")
        n += 1
    print(f"GEN 135 OK; variants equal to the 135 rebuild's: {n} of {len(ref['variants'])}; NOT COMPARED (gone): {gone}", flush=True)
    return 0


# ---- alt


def cmd_alt(pw, d, nproc=64):
    R, W = load_driver(pw)
    configure(R, W, pw, d)
    b = R.mp3c
    sys.modules.setdefault("s5p_joint", types.ModuleType("s5p_joint"))   # mp3c_bcheck's main() needs it; slopes() and s_weight() do not
    import mp3c_bcheck as bc
    R.gfr.import_root()
    g5 = R.gfr.load_g5(f"{pw}/tree{d}")
    b.G5 = g5
    files = sorted(glob.glob(f"{pw}/stage/gibuu/task*/FinalEvents.dat"))
    if len(files) != 80:
        refuse(f"{len(files)} staged GiBUU files, not 80")
    a, M, _, enu, al = b.events(files, nproc)
    z, _, _ = R.gfr.load_phi_t(R.sup.OUT)
    g_edges, fcut, phi_g, _, _ = b.gibuu_density(R.gfr.DEFAULTS["gibuu_jobcard"])
    r, zero = b.weights(a, g_edges, phi_g, z["edges"], z["phi_t_density"], float(z["Phi_t"]))
    if zero or not al:
        raise Failed(f"alt {d}: zero-flux event {zero}, alignment {al}")
    s = bc.s_weight(a["enu"], g_edges, bc.slopes(enu, g_edges, fcut))
    xf, vf, nf = b.build(g5, a, M, r)
    xa, va, _ = b.build(g5, a, M, r * s)
    got = {k: adigest(v) for k, v in (("xsec_H", xf), ("sumw2_H", vf), ("nevt_H", nf), ("xsec_H_alt", xa), ("sumw2_H_alt", va))}
    if d == "135":
        want = json.loads((pw / "REF135.json").read_text())["alt"]
    else:
        with np.load(pw / "out/h139/gibuu_H_gen.npz", allow_pickle=False) as q:
            want = {f"{k[:-5]}_H": adigest(q[k]) for k in KEYS}
    bad = [k for k in want if got[k] != want[k]]
    if bad:
        raise Failed(f"alt {d}: {bad} are not the reference's")
    np.savez(pw / f"out/gibuu_H_alt_{d}.npz", xsec_flat=xa, sumw2_flat=va, nevt_flat=nf)
    print(f"ALT {d} OK: {len(want)} arrays equal the reference bit for bit", flush=True)
    return 0


# ---- genie


def cmd_genie(pw, d):
    R, W = load_driver(pw)
    configure(R, W, pw, d)
    ref = json.loads((pw / "REF135.json").read_text())
    if d == "135":
        R.sup.OUT = f"{S5P135}/gen5d_fluxfix"
        gone = [n for n in PROD if not os.path.isfile(f"{R.sup.OUT}/{n}")] + [n for n in ("phi_t.npz", "phi_t.json") if not os.path.isfile(f"{R.sup.OUT}/{n}")]
        if gone:
            print(f"GENIE 135 NOT DONE: gone from {R.sup.OUT}: {gone}", flush=True)
            return 0
        want = {f"{k}.npz": h for k, h in ref["genie_products"].items()}
    else:
        want = {n: h for h, p in rows(pw / "INPUTS-H139.sha256") for n in PROD if p == f"{R.sup.OUT}/{n}"}
    if set(want) != set(PROD):
        refuse(f"no pin for {set(PROD) - set(want)}")
    for n in PROD:
        if R.read_noatime(f"{R.sup.OUT}/{n}")[1]["sha256"] != want[n]:
            refuse(f"{R.sup.OUT}/{n} is not the pinned product")
    pins = R.read_pins([pw / "INPUTS-H139.sha256"])
    g = R.gfr.DEFAULTS["genie_dir"]
    for p in (f"{g}/genie_mefhc_cv_ALL.gst.root", f"{g}/xsec_graphs.root", f"{g}/flux_mefhc_numu.root", R.sup.SUPP_FILES["genie_cv"],
              R.sup.GRAPHS_100, R.sup.FLUX_SUPP):
        if p not in pins or R.read_noatime(p)[1]["sha256"] != pins[p]:
            refuse(f"{p} is unpinned or differs from its pin")
    import mp3a_build as m
    ROOT = R.gfr.import_root()
    g5 = R.gfr.load_g5(f"{pw}/tree{d}")
    out = pw / f"out/genie{d}"
    out.mkdir(parents=True)
    rec = m.one(ROOT, g5, "genie_cv", str(out))
    (out / "mp3a_build.json").write_text(json.dumps(rec, indent=1, default=float) + "\n")
    c, n = [rec[k] for k in ("control_main", "control_full")], rec["normalisation_recomputed"]
    if not (all(x["bitwise_equal"] and x["sumw2_bitwise"] for x in c) and n["A_bitwise"] and n["B_bitwise"] and rec["gst"]["matches_product_meta"]
            and rec["supplement_file"]["matches_product_meta"]):
        raise Failed(f"genie {d}: the frozen product is not reproduced bit for bit")
    if d == "135":
        with np.load(out / "mp3a_fine_genie_cv.npz", allow_pickle=False) as z:
            bad = [k for k, h in ref["genie"].items() if adigest(z[k]) != h]
        if bad:
            raise Failed(f"genie 135: {bad} are not MP3-A's")
    print(f"GENIE {d} OK", flush=True)
    return 0


def main(argv):
    if len(argv) == 2 and argv[1] in ("stage", "flats"):
        return {"stage": cmd_stage, "flats": cmd_flats}[argv[1]](Path(argv[0]))
    if len(argv) == 3 and argv[1] in ("gen", "alt", "genie") and argv[2] in MASSES:
        return {"gen": cmd_gen, "alt": cmd_alt, "genie": cmd_genie}[argv[1]](Path(argv[0]), argv[2])
    refuse("usage: hyd139.py <PW> stage | flats | gen|alt|genie 135|139")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
