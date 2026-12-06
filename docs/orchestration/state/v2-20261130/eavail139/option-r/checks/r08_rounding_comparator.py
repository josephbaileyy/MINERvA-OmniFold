#!/usr/bin/env python3
"""EAVAIL139 C-SIZE R08 breach (a4088950): an INDICATIVE comparison, not a calibrated test, of each cell's
|Delta_exact - Delta_first| against the fit's measured response to tiny (rounding-scale) input changes (the director,
2026-12-06; the seed scatter is exactly zero by C-ZERO-SEED, so it cannot attribute anything).

Operands, pinned by sha256:
- csize-unfolded.json (C-SIZE unfolded, a4088950, #1772): per cell delta_exact, delta_first and s = sqrt(C_cc)/f135.
- fd_stab.json (FD-STAB A1R readout-2) cell_sd.control: F's per-cell rounding SD, RELATIVE (X / X_base, base and 51
  jitters, ddof 1; estimator_stability_analyze.cell_sd, ENS1-DECLARATION section 5.2: "F's per-cell rounding SD s_F
  from FD-STAB's control base and 51 jitters"). This is ONE fit's spread, like O5 and the 135 central, which are each one
  fit.
- ens1_stage1.json numerical_uncertainty.cells_relative (ENS1-DECLARATION section 7.2: "the SD over k of the base
  input's 96 fits divided by sqrt(96) ... as a relative value on the 16 cells"): times sqrt(96), a second estimate of
  one fit's relative rounding SD, printed beside the first.

Per cell: dev = |delta_exact - delta_first| (a fraction); sd_pair = sqrt(2) * sd_single, the SD of the difference of
two independent single fits; ratio = dev / sd_pair; and dev, sd_pair in units of s.

The rule, fixed before the run (sent to the director with this script's sha): R08 is "covered" if dev_R08 <=
2 * sd_pair_R08 (cell_sd.control), and the record then reads "consistent with classifier-fit noise between the two
inputs"; otherwise "not covered by rounding-scale fit noise; an open item for v2". The caveat is printed with the
reading: a rounding-scale perturbation of a fixed input is not the 139.57 input change, so the comparison is indicative
only. Exit 0 = computed; 2 = an operand failure.
"""
import hashlib
import json
import math
import sys
from pathlib import Path

CSIZE_SHA256 = "ba042894be6d938eb0c08d0045a5a19192c8d9621b7deeebad3c6887981475dc"
FDSTAB_SHA256 = "653356ae56087ea74621e61a60c829d63be9a9f15b0b35941e641b22f0be8ea3"
ENS1_SHA256 = "7f5a9ce4da8f59f3284715ff6f14f8106034b42c0301ad04979a8ed6b461ad99"
CELLS = [f"R{c:02d}" for c in range(16)]
K_COVER = 2.0
CAVEAT = ("indicative, not a calibrated test: the comparator is the fit's response to rounding-scale perturbations of a "
          "fixed input, not to the 139.57 MeV input change")


class OperandError(Exception):
    pass


def load(path: Path, want: str, what: str) -> dict:
    if not path.is_file():
        raise OperandError(f"{what}: {path} is not a file")
    b = path.read_bytes()
    if hashlib.sha256(b).hexdigest() != want:
        raise OperandError(f"{what}: sha256 differs from the pinned {want}")
    return json.loads(b)


def vec16(x, what: str):
    if not isinstance(x, list) or len(x) != 16 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in x):
        raise OperandError(f"{what} is not 16 finite numbers")
    return [float(v) for v in x]


def compare(csize: dict, fdstab: dict, ens1: dict) -> dict:
    cells = csize.get("cells")
    if not isinstance(cells, list) or [c.get("cell") for c in cells] != CELLS:
        raise OperandError("csize-unfolded.json cells are not R00-R15 in order")
    sd1 = vec16(fdstab["cell_sd"]["control"], "fd_stab cell_sd.control")
    sd1b = [v * math.sqrt(96) for v in vec16(ens1["numerical_uncertainty"]["cells_relative"], "ens1 cells_relative")]
    if not all(v > 0 for v in sd1):
        raise OperandError("a non-positive single-fit SD")
    rows = []
    for k, c in enumerate(cells):
        dev = abs(float(c["delta_exact"]) - float(c["delta_first"]))
        s = float(c["s"])
        if not (math.isfinite(dev) and s > 0):
            raise OperandError(f"{CELLS[k]}: dev or s not usable")
        sp = math.sqrt(2) * sd1[k]
        rows.append({"cell": CELLS[k], "dev": dev, "s": s, "dev_over_s": dev / s, "sd_single": sd1[k],
                     "sd_pair": sp, "sd_pair_over_s": sp / s, "ratio": dev / sp,
                     "sd_single_ens1": sd1b[k], "ratio_ens1": dev / (math.sqrt(2) * sd1b[k]) if sd1b[k] > 0 else None,
                     "csize_pass": bool(c["pass"])})
    r08 = rows[8]
    covered = r08["dev"] <= K_COVER * r08["sd_pair"]
    return {"rule": f"covered iff dev_R08 <= {K_COVER} * sqrt(2) * cell_sd.control[R08]", "caveat": CAVEAT,
            "r08": {"dev": r08["dev"], "sd_pair": r08["sd_pair"], "ratio": r08["ratio"], "covered": covered},
            "reading": ("consistent with classifier-fit noise between the two inputs" if covered
                        else "not covered by rounding-scale fit noise; an open item for v2"),
            "cells": rows}


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else argv
    if len(a) != 4:
        print("usage: r08_rounding_comparator.py <csize-unfolded.json> <fd_stab.json> <ens1_stage1.json> <out.json>")
        return 2
    out = Path(a[3])
    if out.exists():
        print(f"R08-ROUNDING :: OPERAND out {out} exists")
        return 2
    try:
        rec = compare(load(Path(a[0]), CSIZE_SHA256, "csize-unfolded.json"),
                      load(Path(a[1]), FDSTAB_SHA256, "fd_stab.json"),
                      load(Path(a[2]), ENS1_SHA256, "ens1_stage1.json"))
    except (OperandError, KeyError, TypeError, ValueError) as e:
        print(f"R08-ROUNDING :: OPERAND {type(e).__name__}: {e}")
        return 2
    rec["code_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    out.write_text(json.dumps(rec, indent=1) + "\n")
    r = rec["r08"]
    print(f"R08-ROUNDING :: R08 dev {r['dev']:.5f} vs 2*sd_pair {2 * r['sd_pair']:.5f} (ratio {r['ratio']:.1f}): "
          f"{rec['reading']} [{CAVEAT}]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
