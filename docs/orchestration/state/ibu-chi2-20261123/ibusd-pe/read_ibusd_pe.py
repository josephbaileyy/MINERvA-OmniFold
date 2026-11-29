"""IBUSD-PE read: the four OmniFold-IBU distances on the published pT edges, under DECLARATION.txt's controls C1-C5.

Every control runs before any output is printed. On a failure it prints "IBUSD-PE-REFUSED: <control>: <detail>" and
exits 9, printing no output value.

run (from the repo root): python3 -I -B docs/orchestration/state/ibu-chi2-20261123/ibusd-pe/read_ibusd_pe.py
"""
import hashlib
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
LANE = "docs/orchestration/state/ibu-chi2-20261123"
NEW = (f"{LANE}/tier1/signed/readout.json", "a1979963a024d07786ce9e5c8cf85bcef2a26bb1f1e134b3cfacce720200b75d")
P1A = (f"{LANE}/regenA/out/e_P1a_chi2_paperonly.log", "6e827b6835541d5932784e97ebab3ab6cb0bb033588761c5f3d6d306027bc1a4")
LADDER = (f"{LANE}/regenA3/out/ladder.json", "565d1f99a3bd702bb1bd7279e97a571eaa6786941b48310fba290c17ec85422a")
OLD = ("docs/orchestration/state/2d-closeout/ibukt-signed-data-a2-20261119/readout.json",
       "a4ec72c1369d763469af1105839c944bee5487d8a69ecd6947d92fac6912317c")
OLD_VALUES = {(5, "refined"): 1.623219, (5, "signed"): 1.620874, (10, "refined"): 3.120436, (10, "signed"): 3.065877}
OUTPUTS = [("ibusd-k5-ref", 5, "refined"), ("ibusd-k5-sig", 5, "signed"),
           ("ibusd-k10-ref", 10, "refined"), ("ibusd-k10-sig", 10, "signed")]


class Refused(Exception):
    pass


def pinned(rel_sha, control):
    rel, want = rel_sha
    b = (ROOT / rel).read_bytes()
    got = hashlib.sha256(b).hexdigest()
    if got != want:
        raise Refused(f"{control}: {rel} sha256 {got} != pin {want}")
    return b


def check():
    new = json.loads(pinned(NEW, "C1"))
    d = new["distances"]

    log = pinned(P1A, "C2").decode()
    hits = re.findall(r"PAPER \(stat\+syst\)\s+chi2 =\s*([0-9.]+)\s+ndf = 205\s", log)
    if len(hits) != 1:
        raise Refused(f"C2: {len(hits)} PAPER (stat+syst) lines in {P1A[0]}")
    er = d["E_R"]
    if er["ndf"] != 205 or f"{er['chi2']:.2f}" != hits[0]:
        raise Refused(f"C2: E_R chi2 {er['chi2']!r} ndf {er['ndf']!r} vs log {hits[0]}")

    ladder = json.loads(pinned(LADDER, "C3"))["sets"]["e"]["D_IBU_every_K"]
    for k in (5, 10):
        x, ref = d[str(k)]["refined_vs_publication"]["chi2_ndf"], ladder[str(k)]
        if not (isinstance(x, float) and abs(x / ref - 1) <= 1e-6):
            raise Refused(f"C3: K{k} refined_vs_publication {x!r} vs ladder {ref!r}")

    out = {}
    for name, k, arm in OUTPUTS:
        r = d[str(k)][f"er_vs_{arm}"]
        if r["ndf"] != 205 or not math.isfinite(r["chi2_ndf"]) or abs(r["chi2"] / 205 - r["chi2_ndf"]) > 1e-12:
            raise Refused(f"C4: {name} ndf {r['ndf']!r} chi2 {r['chi2']!r} chi2_ndf {r['chi2_ndf']!r}")
        out[name] = r

    old = json.loads(pinned(OLD, "C5"))["distances"]
    for (k, arm), want in OLD_VALUES.items():
        x = old[str(k)][f"er_vs_{arm}"]["chi2_ndf"]
        if abs(x - want) >= 1e-6:
            raise Refused(f"C5: OLD K{k} {arm} {x!r} vs {want}")
    return out


def main():
    try:
        out = check()
    except (Refused, KeyError, TypeError, ValueError) as e:
        print(f"IBUSD-PE-REFUSED: {type(e).__name__}: {e}")
        return 9
    print("C1-C5 PASS")
    for name, r in out.items():
        print(f"{name}\tchi2={r['chi2']!r}\tndf={r['ndf']}\tchi2_ndf={r['chi2_ndf']!r}\tprinted={r['chi2_ndf']:.3f}")
    print("IBUSD-PE OK 4")
    return 0


if __name__ == "__main__":
    sys.exit(main())
