#!/usr/bin/env python3
"""Mutant receipt for regen.py: each mutant is one textual change to a COPY of regen.py, in a temporary tree beside
byte-identical copies of regresp.py, regshape.py and regcov.py (never the live tree); test_regen.py runs against it
with REGEN_PATH. The unmutated copy runs first, the same way, and must pass.

Run: REGCOV_REPO=<worktree> python3 -I mutants_regen.py
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = (HERE / "regen.py").read_text()
MUTANTS = [
    ("b1-b2-sum-gone", "    if not np.array_equal(U[4] + U[5], U[1]):\n", "    if False:\n"),
    ("exceeds-T-gone", "    if np.any(U[:-1] > U[-1][None, :]):\n", "    if False:\n"),
    ("extra-count-gone", "        if int(m.sum()) != EXTRA_CELLS[r]:\n", "        if False:\n"),
    ("extra-edge-gone", "            if lo not in e or hi not in e:\n", "            if False:\n"),
    ("loader-pin-gone", "    if not path.is_file() or sha256_file(path) != want:\n        raise Stop(f\"C-IN harmonized",
     "    if not path.is_file():\n        raise Stop(f\"C-IN harmonized"),
    ("loader-int-shape-gone", "sh.dtype.kind not in \"iu\" or ", ""),
    ("loader-length-gone", "    if x.shape != (n_cells,) or s2.shape != x.shape:\n", "    if False:\n"),
    ("loader-finite-gone", "np.all(np.isfinite(x)) and ", ""),
    ("loader-negative-sumw2-gone", " and np.all(s2 >= 0)", ""),
    ("loader-key-check-gone", "        if k not in z.files:\n", "        if False:\n"),
    ("gT-positive-gone", "    if not g[-1] > 0:\n", "    if False:\n"),
    ("prev3-V5-gone", "    if not M.rel_close(Vf[np.ix_(rows, rows)], v12[\"shape\"][\"V5\"]):\n", "    if False:\n"),
    ("prev3-resp-gone", "    if not M.rel_close(Vresp[np.ix_(rows, rows)], v13[\"resp\"][\"V_resp5\"]):\n", "    if False:\n"),
    ("prev3-vrc-gone", "    if not M.rel_close(Vr_c, v13[\"resp\"][\"V_r_combined\"]):\n", "    if False:\n"),
    ("prev3-z-gone", "for k, mine in ((\"r\", r), (\"z_shape_combined_tune\", z)):", "for k, mine in ((\"r\", r),):"),
    ("context-classed", "        if R in WORDED:\n", "        if True:\n"),
    ("wording-from-gcv", "M.wording_class(row[\"contrasts\"][\"tune\"][\"z_shape\"])",
     "M.wording_class(row[\"contrasts\"][\"gcv\"][\"z_shape\"])"),
    ("zshape-no-vrho", "(r - rho) / math.sqrt(Vr[i, i] + vrho)", "(r - rho) / math.sqrt(Vr[i, i])"),
    ("zraw-no-Vg", "(f[i] - g[i]) / math.sqrt(Vc[i, i] + Vg[i, i])", "(f[i] - g[i]) / math.sqrt(Vc[i, i])"),
    ("mec-sigma-cv-dropped", "math.sqrt(Vgm[i, i] + Vgc[i, i])", "math.sqrt(Vgm[i, i])"),
    ("corr-wrong-index", "float(corr[4, 5])", "float(corr[4, 4])"),
    ("dr-sigma-no-pred", "D * math.sqrt(Vr[i, i] / r ** 2 + vrho / rho ** 2)", "D * math.sqrt(Vr[i, i] / r ** 2)"),
    ("stop-filter-gone", "        if not isinstance(e, tuple(stops)):\n            raise\n", "        raise\n"),
    ("regshape-stop-not-collected", "        stops.append(M.Stop)\n", ""),
    # v1.4.1 (D1-D7 and C-RUN1)
    ("wording-from-gib", "M.wording_class(row[\"contrasts\"][\"tune\"][\"z_shape\"])",
     "M.wording_class(row[\"contrasts\"][\"gib\"][\"z_shape\"])"),
    ("gib-label-charm-gone", "; charm hadrons left undecayed \"\n            \"(7.90e-3 of its in-grid rate), unlike the other predictions\"", "\""),
    ("gib-support-gone", " \"gib_support\": GIB_SUPPORT,", ""),
    ("gib-above-20-zero", "\"unavailable (not zero): GiBUU was generated below 20 GeV only\"", "0.0"),
    ("charm-bound-no-ratio", "GIB_CHARM_FRAC * float(gb[-1]) / float(gb[i])", "GIB_CHARM_FRAC"),
    ("psd-shares-gone", "    psd_r = M.psd(Vr, \"V_r field + response (8 shares)\", 6)\n", "    psd_r = psd\n"),
    ("prev3-rho-gone", "        if not M.rel_close(rho, v12[\"shape\"][\"regions\"][R][\"rho_tune\"]):\n", "        if False:\n"),
    ("mec-share-sigma-cv-dropped", "math.sqrt(vshare[\"gmec\"][i] + vshare[\"gcv\"][i])", "math.sqrt(vshare[\"gmec\"][i])"),
    ("nuwro-frozen-from-tune", "v12[\"shape\"][\"regions\"][R][\"rho_nuwro_ch\"]", "v12[\"shape\"][\"regions\"][R][\"rho_tune\"]"),
    ("split-info-everywhere", "        if R in (\"b1\", \"b2\"):\n", "        if True:\n"),
    ("run1-never-stops", "    if bad:\n        raise Stop(f\"C-RUN1", "    if False:\n        raise Stop(f\"C-RUN1"),
    ("run1-type-ignored", "type(n) is not type(o) or ", ""),
    ("run1-missing-ok", "                elif k not in n:\n                    bad.append(q + \" (missing)\")\n", "                elif k not in n:\n                    pass\n"),
    ("run1-not-called", "\"declared_changes\": run1_check(out, run1[\"gen\"])}", "\"declared_changes\": []}"),
    ("norm-not-wired", "    norm_left = M.norm_cancels(J, C_norm, Vr)\n", "    norm_left = 0.0\n"),
    ("vc-without-resp", "    Vc = Vf + Vresp\n    psd = M.psd(Vc", "    Vc = Vf\n    psd = M.psd(Vc"),
]


def run_tests(copy: Path) -> tuple[int, list[str]]:
    env = dict(os.environ, REGEN_PATH=str(copy), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "test_regen.py")], capture_output=True, text=True,
                       env=env, cwd=str(HERE))
    return p.returncode, sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", p.stderr, re.M)))


def main() -> int:
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
        root = Path(t) / "regcov-copy"
        (root / "shape" / "resp").mkdir(parents=True)
        (root / "shape" / "gen").mkdir(parents=True)
        (root / "regcov.py").write_bytes((HERE.parents[1] / "regcov.py").read_bytes())
        (root / "shape" / "regshape.py").write_bytes((HERE.parent / "regshape.py").read_bytes())
        (root / "shape" / "resp" / "regresp.py").write_bytes((HERE.parent / "resp" / "regresp.py").read_bytes())
        copy = root / "shape" / "gen" / "regen.py"
        copy.write_text(SRC)
        rc, failed = run_tests(copy)
        print(f"BASELINE rc={rc} failed={failed}")
        if rc != 0:
            print("BASELINE FAILED: no mutant verdict is valid")
            return 4
        killed = 0
        for name, old, new in MUTANTS:
            if SRC.count(old) != 1:
                print(f"{name}: INVALID (anchor found {SRC.count(old)} times)")
                return 5
            copy.write_text(SRC.replace(old, new))
            rc, failed = run_tests(copy)
            killed += rc != 0
            print(f"{name}: {'KILLED' if rc else 'SURVIVED'} rc={rc} by={failed}")
        print(f"TALLY killed={killed} survived={len(MUTANTS) - killed} of {len(MUTANTS)}")
        return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
