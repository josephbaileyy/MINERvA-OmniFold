"""IMD query, laptop verifier and readout. Checks the connect's OUT, then prints the readings README.md section 4 fixes.

Usage: python3 -I -B imd_verify.py OUT_DIR
  OUT_DIR is connect_imd.sh's OUT: s.out (the JSON), s.err, s-rc.txt, script-sha256.txt.

Verify (any failure: exit 7, "VERIFY REFUSED: ..."):
  V1 s-rc.txt is 0, the last line of s.err is imd_remote.DONE, and the line before it gives s.out's byte count and sha256;
  V2 script-sha256.txt names the reader whose sha256 the connect pins (READER_SHA, held equal by a test);
  V3 s.out is one JSON document with no NaN or Infinity, schema imd-query/1, controls Q0-Q4 literally true;
  V4 every input's sha256, bytes and path are S1_PINS's, and its atime and identity are unchanged;
  V5 each population's rows, recomputed from the JSON, reproduce ROW_PINS (count, row digest, (pT, p_par) digest);
     every column has one entry per row (VEC4: four), fs_offsets are consistent, and the census sums to 32,849,103.
Then the readout (exit 0, last line "VERIFY OK q3=1327 W=1474").
"""
import collections
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import imd_remote as R  # noqa: E402

READER_SHA = "fecfa0444379dda9a4d87d37c49141c6abb7225ac80d00bce8865c4a14cea014"
M_MU, M_E = 105.6583755, 0.51099895            # MeV, PDG 2024 (as ../imd-threshold.txt)
E_TH = (M_MU ** 2 - M_E ** 2) / (2 * M_E)       # MeV; 10923.1 (../imd-threshold.txt prints 10.9231 GeV)
NUCLEAR = 10 ** 9                                # |pdg| >= 1e9: nuclei and GENIE pseudo-particles
TOL_MEV = 1.0                                    # the IMD rule's tolerances (README section 4), fixed before reading


class Bad(Exception):
    pass


def reject_constant(x):
    raise Bad(f"V3: the JSON holds {x}")


def verify(out):
    out = Path(out)
    rc = (out / "s-rc.txt").read_text().strip()
    if rc != "0":
        raise Bad(f"V1: s-rc.txt is {rc!r}")
    err = (out / "s.err").read_text().splitlines()
    if not err or err[-1] != R.DONE:
        raise Bad(f"V1: the last stderr line is {err[-1] if err else None!r}, not {R.DONE!r}")
    ss = (out / "script-sha256.txt").read_text().split()
    if not ss or ss[0] != READER_SHA:
        raise Bad(f"V2: script-sha256.txt names {ss[:1]}, not {READER_SHA}")
    raw = (out / "s.out").read_bytes()
    want = f"json bytes {len(raw)} sha256 {hashlib.sha256(raw).hexdigest()}"
    if len(err) < 2 or err[-2] != want:
        raise Bad(f"V1: the reader's digest line {err[-2] if len(err) > 1 else None!r} is not s.out's {want!r}")
    text = raw.decode()
    if text.count("\n") != 1 or not text.endswith("\n"):
        raise Bad("V3: s.out is not exactly one line")
    res = json.loads(text, parse_constant=reject_constant)
    if res.get("schema") != R.SCHEMA:
        raise Bad(f"V3: schema {res.get('schema')!r}")
    if res.get("controls") != {"Q0": True, "Q1": True, "Q2": True, "Q3": True, "Q4": True}:
        raise Bad(f"V3: controls {res.get('controls')!r}")
    if sorted(res["inputs"]) != sorted(R.PLAYLISTS):
        raise Bad("V4: the inputs are not the 12 playlists")
    for p, (sha, nbytes, _, _) in R.S1_PINS.items():
        i = res["inputs"][p]
        if (i["sha256"], i["bytes"], i["path"]) != (sha, nbytes, f"{R.S1_DIR}/s1_{p}.npz"):
            raise Bad(f"V4: {p} input {i['path']} {i['sha256']} {i['bytes']} is not the pin")
        if i["atime_ns_before"] != i["atime_ns_after"]:
            raise Bad(f"V4: {p} atime moved {i['atime_ns_before']} -> {i['atime_ns_after']}")
    if sum(res["intType_census_all_rows"].values()) != R.N_MCGEN:
        raise Bad("V5: the intType census does not sum to 32,849,103")
    for pop, (n, rows_sha, ptpz_sha) in R.ROW_PINS.items():
        d = res["populations"][pop]
        rows = np.asarray(d["row"], "<i8")
        if d["n"] != n or rows.size != n:
            raise Bad(f"V5: {pop} has {rows.size} rows, not {n}")
        if hashlib.sha256(rows.tobytes()).hexdigest() != rows_sha:
            raise Bad(f"V5: {pop} rows do not reproduce {rows_sha}")
        pp = np.column_stack([np.asarray(d["g2_MC"], float), np.asarray(d["g2_MC_pz"], float)]).astype("<f4")
        if hashlib.sha256(pp.tobytes()).hexdigest() != ptpz_sha:
            raise Bad(f"V5: {pop} (pT, p_par) do not reproduce {ptpz_sha}")
        for k in R.SCALARS + ("playlist",):
            if k in ("g2_MC_q3", "g2_MC_W") and k not in d:
                continue
            if len(d[k]) != n:
                raise Bad(f"V5: {pop} column {k} has {len(d[k])} entries")
        for k in R.VEC4:
            if len(d[k]) != n or any(len(v) != 4 for v in d[k]):
                raise Bad(f"V5: {pop} column {k} is not {n} x 4")
        off = d["fs_offsets"]
        if len(off) != n + 1 or off[0] != 0 or any(b < a for a, b in zip(off, off[1:])):
            raise Bad(f"V5: {pop} fs_offsets inconsistent")
        if any(len(d[k]) != off[-1] for k in R.FS):
            raise Bad(f"V5: {pop} particle columns are not {off[-1]} long")
        if [b - a for a, b in zip(off, off[1:])] != d["mc_nFSPart"]:
            raise Bad(f"V5: {pop} fs_offsets disagree with mc_nFSPart")
    return res


def census(xs):
    return dict(sorted(collections.Counter(xs).items(), key=lambda kv: (-kv[1], str(kv[0]))))


def readout(res):
    """README section 4's readings. Descriptive; the mc_intType codes are printed raw (no name is assigned here)."""
    lines = [f"host {res['host']} {res['start_utc']} -> {res['end_utc']} wall {res['wall_s']} s; "
             f"non-finite output values written as null: {res['nonfinite_output_values']}",
             f"R0 mc_intType census, all {R.N_MCGEN} rows: {res['intType_census_all_rows']}"]
    for pop in ("q3_undefined", "W_undefined"):
        d = res["populations"][pop]
        n, off = d["n"], d["fs_offsets"]
        fs = [tuple(sorted(d["fs_pdg"][off[i]:off[i + 1]])) for i in range(n)]
        light = [tuple(x for x in f if abs(x) < NUCLEAR) for f in fs]
        lines.append(f"[{pop}] n={n}")
        lines.append(f"  R1 mc_intType {census(d['mc_intType'])}")
        lines.append(f"  R1 mc_current {census(d['mc_current'])}; mc_incoming {census(d['mc_incoming'])}")
        lines.append(f"  R4 mc_targetNucleon {census(d['mc_targetNucleon'])}; mc_targetZ {census(d['mc_targetZ'])}")
        lines.append(f"  R2 final-state PDG sets without |pdg|>=1e9 (top 8): {dict(list(census(light).items())[:8])}")
        lines.append(f"  R2 rows with any |pdg|>=1e9: {sum(1 for a, b in zip(fs, light) if a != b)}")
        enu = np.asarray([math.nan if x is None else x for x in d["mc_incomingE"]], float)
        lines.append(f"  R3 mc_incomingE MeV min {np.nanmin(enu):.3f} median {np.nanmedian(enu):.3f}; "
                     f"share >= E_th - {TOL_MEV} MeV ({E_TH:.3f}): {np.mean(enu >= E_TH - TOL_MEV):.4f}")
        if pop == "q3_undefined":
            sfs = np.asarray([math.nan if any(x is None for x in d["fs_E"][off[i]:off[i + 1]])
                              else sum(d["fs_E"][off[i]:off[i + 1]]) for i in range(n)])
            resid = enu + M_E - sfs
            lines.append(f"  R5 rows with a null FS energy or E_nu (not counted by the rule): {int(np.isnan(resid).sum())}")
            lines.append(f"  R5 |E_nu + m_e - sum E_FS| MeV: max {np.nanmax(np.abs(resid)):.4g}, "
                         f"median {np.nanmedian(np.abs(resid)):.4g}")
            rule = [(lt == (12, 13)) and inc == 14 and e >= E_TH - TOL_MEV and bool(abs(r) < TOL_MEV)
                    for lt, inc, e, r in zip(light, d["mc_incoming"], enu, resid)]
            lines.append(f"  IMD rule (README 4): {sum(rule)} of {n} rows satisfy all four parts "
                         f"(FS {{nu_e, mu-}} = (12, 13) without nuclear codes; mc_incoming 14; E_nu >= E_th - 1 MeV; "
                         f"|E_nu + m_e - sum E_FS| < 1 MeV)")
    return lines


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        res = verify(argv[0])
    except (Bad, OSError, ValueError, KeyError, TypeError) as e:
        print(f"VERIFY REFUSED: {type(e).__name__}: {e}")
        return 7
    for ln in readout(res):
        print(ln)
    print("VERIFY OK q3=1327 W=1474")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
