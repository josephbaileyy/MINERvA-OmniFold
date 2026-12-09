#!/usr/bin/env python3
"""Writes INPUTS.tsv: every release-manifest row with the role it has in the fine-muon-grid closure and coverage test
(DECLARATION.md section 3). It reads only RELEASE-MANIFEST.tsv; it opens no data or pseudo-experiment file.

    python3 -I make_inputs.py            # write INPUTS.tsv next to this file (refuses to overwrite)
    python3 -I make_inputs.py --check    # exit 1 unless INPUTS.tsv equals what this script would write

It stops, writing nothing, if any manifest row has no role, or if a role's count differs from the declaration's.
"""
import csv
import io
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = HERE.parent / "release-finegrid-20261207" / "RELEASE-MANIFEST.tsv"
OUT = HERE / "INPUTS.tsv"
F0 = "closure and coverage (F0, 8,545)"
C_MODEL_FILES = {"L-5D-PV_e_tune_v1.npz", "L-5D-PV_e_genie_mec.npz", "L-5D-PV_e_nuwro.npz", "L-5D-PV_e_gibuu.npz"}
C_RESP_SPECIES = {"proton", "meson", "em", "other"}
C_PL_USED = {"5b_PA_b-_j-.npz", "5b_PB_b-_j-.npz", "5b_PC_b-_j-.npz", "truth_PA.npz", "truth_PB.npz", "truth_PC.npz"}

# role -> the count DECLARATION.md section 3 states
EXPECTED = {
    "CAL-CLOSURE": 220,       # s5e 120, Stage 0c GiBUU 20, A7 f4 80
    "CAL-DESCRIPTIVE": 2,     # the noise-free NuWro closure and its Tune v1 floor
    "HELDOUT-TOY": 1200,      # LL5D toys, 600 per held-out tune (300 per reading)
    "HELDOUT-NULL": 454,      # LL5D null roles, 227 per held-out tune
    "BAND": 254,              # central 1, C_stat 50, universes 175, laterals 10, C_resp 8, C_PL,5D 6, C_model 4
    "NOT-USED": 8450,         # A7 calibration 7,176 and power 1,147; LL5D extras 8; C_seed 80; C_resp 4; C_PL,5D 32;
                              # model spread 3
}


def role(r: dict) -> tuple[str, str]:
    e, s, n = r["ensemble"], r["set"], r["file_name"]
    if e == F0:
        if s.startswith("s5e/") or s == "Stage 0c GiBUU" or s.startswith("A7 f4/"):
            return "CAL-CLOSURE", "the same-seed reference of a rerun graded for closure at a calibration truth (sections 3.4, 4.1, 4.2)"
        if s == "NuWro closure":
            return "CAL-DESCRIPTIVE", "noise-free closure, printed only (section 4.7)"
        if s.startswith("A7 calibration/") or s.startswith("A7 power/"):
            return "NOT-USED", "nuisance draws with the truth held fixed: the mean is not the bias (section 3.2)"
    if e == "LL5D toys":
        return "HELDOUT-TOY", "the same-seed reference of a rerun toy: closure and coverage at a held-out tune (sections 3.4, 4.1-4.4)"
    if e == "LL5D null roles":
        return "HELDOUT-NULL", "the same-seed reference of a rerun null role: 226 unfolds that build C_T, and one seed-45 control (section 4.4)"
    if e == "LL5D extras":
        return "NOT-USED", "LL5D's clipped-mean and procedure-control unfolds (section 3.2)"
    if e == "central (CV) result":
        return "BAND", "F: the data central value, for the lateral surrogate, the data band and control 4"
    if e == "laterals":
        return "BAND", "control 4; the branch-50 printed band; the data lateral endpoints of C_T and the toys' surrogate; the reference of ibu-chi's lateral products (control 9 (b))"
    if e in ("C_stat set A", "universes"):
        return "BAND", "control 4; the branch-50 data band printed at the fine-grid binnings (C_e); the reference of ibu-chi's matching products (control 9 (b))"
    if e == "C_seed":
        return "NOT-USED", "bitwise equal to seed 42: C_seed is zero (section 5)"
    if e == "C_resp":
        if s in C_RESP_SPECIES:
            return "BAND", "control 4; the branch-50 data band at the fine-grid binnings (C_resp), the measurement's fine-grid band"
        return "NOT-USED", "not summed into C_resp, or a 16-cell matrix"
    if e == "C_PL,5D":
        if n in C_PL_USED:
            return "BAND", "control 4; the branch-50 data band at the fine-grid binnings (C_PL,5D), the measurement's fine-grid band"
        return "NOT-USED", "not in P_rel: ALL, or a period bootstrap replica (noise reference only)"
    if e == "model spread":
        if n in C_MODEL_FILES:
            return "BAND", "the fractional C_model at the fine-grid binnings (data band and C_T)"
        return "NOT-USED", "a closure file (used through its F0 row) or a 16-cell matrix"
    raise SystemExit(f"no role for manifest row: {e} / {s} / {n}")


def build() -> str:
    with MANIFEST.open(newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    out = io.StringIO()
    w = csv.writer(out, delimiter="\t", lineterminator="\n")
    w.writerow(["role", "use", "manifest_line", "ensemble", "set", "file_name", "sha256", "bytes", "location",
                "verification"])
    counts, nbytes, tape = Counter(), Counter(), Counter()
    for i, r in enumerate(rows, start=2):
        ro, use = role(r)
        counts[ro] += 1
        nbytes[ro] += int(r["bytes"])
        if r["location"].startswith("hpss:"):
            tape[ro] += int(r["bytes"])
        w.writerow([ro, use, i, r["ensemble"], r["set"], r["file_name"], r["sha256"], r["bytes"], r["location"],
                    r["verification"]])
    if dict(counts) != EXPECTED:
        raise SystemExit(f"role counts {dict(counts)} differ from the declaration's {EXPECTED}")
    for ro in EXPECTED:
        print(f"{ro}\t{counts[ro]} files\t{nbytes[ro]} B\t{tape[ro]} B on tape", file=sys.stderr)
    return out.getvalue()


def main() -> int:
    text = build()
    if sys.argv[1:] == ["--check"]:
        ok = OUT.exists() and OUT.read_text() == text
        print("INPUTS.tsv " + ("matches" if ok else "DIFFERS"), file=sys.stderr)
        return 0 if ok else 1
    if sys.argv[1:]:
        raise SystemExit(__doc__)
    if OUT.exists():
        raise SystemExit(f"refusing to overwrite {OUT}")
    OUT.write_text(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
