#!/usr/bin/env python3
"""Table IV's four rebuilt generator rows at DEF 139 (gencmp139-20261222), run by job.sh:   rebuild139.py <PW>

It calls nd-unfolding/fd_gencmp_rebuild.py's main() unchanged, for genie_cv, genie_mec, nuwro_C12 and gibuu_C12 only (no
hydrogen). What this file sets, before that call:
  - every path the frozen modules read points at order 3's root (its staged raw copies, its 139 NuWro flat files and its 139
    products), at <PW>, at MP-5's direction pools, or at the CVMFS GiBUU flux; any other path refuses;
  - the pins are INPUTS-139.sha256 (every read is checked against them by the frozen reader);
  - the frozen code tree is <PW>/tree139, this repository's 139 converters; after it is loaded, both charged-pion masses must
    be 0.13957 or nothing is read.
B0 therefore compares each rebuilt generator-definition product, bit for bit, with order 3's 139 product. No variant of a
sample is written unless its B0 passes. Exit: that main()'s (0 every sample complete, 3 a sample stopped, 2 refused).
"""
import os
import sys
from pathlib import Path

ORDER3 = "/pscratch/sd/j/josephrb/eav139-order3-20261215"
POOL = "/pscratch/sd/j/josephrb/measurement-paper/phase1/mp5/run/pool"
MASS = 0.13957
SAMPLES = "genie_cv,genie_mec,nuwro_C12,gibuu_C12"


def redirect(gfr, sup, R, pw, order3=ORDER3):
    s5p, genie = f"{order3}/staged/s5p-20260926", f"{order3}/staged/MINERvA-OmniFold/3d-unfolding/genie"
    supp = f"{s5p}/gen5d_fluxfix/supp"
    gfr.S5P, gfr.REPO = s5p, f"{order3}/staged/MINERvA-OmniFold"
    gfr.DEFAULTS.update(out_dir=f"{pw}/unused/out", gen5d_dir=f"{order3}/gen5d", gen5d_tree=f"{pw}/tree139", genie_dir=genie,
                        gibuu_jobcard=f"{pw}/jobcard/gibuu_mefhc_numu.job", baseline_flux=f"{pw}/unused/flux",
                        mat_lib=f"{pw}/unused/mat_lib")
    sup.S5P, sup.OUT, sup.SUPP = s5p, f"{order3}/gen5d_fluxfix", supp
    sup.FLUX_SUPP = f"{supp}/flux_phi_t_50_100.root"
    sup.GRAPHS_50, sup.GRAPHS_100 = f"{supp}/xsec_graphs_regen_e50.root", f"{supp}/xsec_graphs_regen_e100.root"
    sup.SUPP_FILES = {"genie_cv": f"{supp}/genie_cv/genie_supp_cv.gst.root", "genie_mec": f"{supp}/genie_mec/genie_supp_mec.gst.root",
                      "nuwro": f"{order3}/gen5d_fluxfix/supp/nuwro/nuwro_supp_flat5d.root"}
    names = {"genie_cv": "genie_cv_xsec5d_full", "genie_mec": "genie_mec_xsec5d_full", "nuwro_C12": "nuwro_cv_xsec5d_full",
             "gibuu_C12": "gibuu_cv_xsec5d_fluxfix"}
    R.TARGETS = {k: (f"{sup.OUT}/{v}.npz", "xsec_flat", "sumw2_flat") for k, v in names.items()}
    paths = [v for v in gfr.DEFAULTS.values() if isinstance(v, str)] + [gfr.S5P, gfr.REPO, sup.S5P, sup.OUT, sup.SUPP, sup.FLUX_SUPP,
             sup.GRAPHS_50, sup.GRAPHS_100, *sup.SUPP_FILES.values(), *(t[0] for t in R.TARGETS.values())]
    bad = [p for p in paths if not p.startswith((f"{order3}/", f"{pw}/", "/cvmfs/"))]
    if bad:
        raise SystemExit(f"REFUSED: paths outside the declared roots: {bad}")


def guard_mass(gfr):
    load = gfr.load_g5

    def load_g5(tree):
        g5 = load(tree)
        got = (g5.g3d.MASS_PI_PM, g5.gib3d.MASS_PI)
        if got != (MASS, MASS):
            raise SystemExit(f"REFUSED: the charged-pion masses are {got}, not {MASS}")
        print(f"DEF 139: charged-pion mass {MASS} in both converters", flush=True)
        return g5
    gfr.load_g5 = load_g5


def pins(pw, src):
    """INPUTS-139.sha256 with @PW@ filled, written once into <PW>."""
    out = Path(pw) / "INPUTS-139.filled.sha256"
    with out.open("x") as fh:
        fh.write(Path(src).read_text().replace("@PW@", pw))
    return out


def main(pw, nproc=64, samples=SAMPLES):
    sys.dont_write_bytecode = True
    code = Path(pw) / "code"
    sys.path.insert(0, str(code / "nd-unfolding"))
    import fd_gencmp_rebuild as R
    if not str(Path(R.__file__).resolve()).startswith(str(code.resolve()) + os.sep):
        raise SystemExit(f"REFUSED: the driver is {R.__file__}, not <PW>/code's")
    redirect(R.gfr, R.sup, R, pw)
    guard_mass(R.gfr)
    p = pins(pw, Path(pw) / "INPUTS-139.sha256")
    return R.main(["--out", f"{pw}/out", "--samples", samples, "--inputs", str(p), "--pool-dir", POOL,
                   "--gen5d-tree-src", f"{pw}/tree139", "--nproc", str(nproc)])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: rebuild139.py <PW>")
    sys.exit(main(sys.argv[1]))
