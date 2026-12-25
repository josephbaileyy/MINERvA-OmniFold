#!/usr/bin/env python3
"""Question 2 of gibuu-carbon-20270104: does the lost energy matter for GiBUU in the eight compared regions?

    evaluate139.py <repository> <balance.json> <shift139.npz> <out.json>

Runs at home on the fetched files. The measured values and their covariance are version 2's committed data product, and GiBUU's
present prediction is Stage G's; both are pinned below. It writes and prints only CHANGES, never version 2's own chi2.
NEGLIGIBLE needs, for C1 and for C2: every region moves by at most 0.1 of its reported uncertainty, and GiBUU's total chi2 changes by
less than 2.3. The shape-only change is written down but decides nothing. The limits are the director's (2026-12-24), fixed before
any event was read. If a carbon control failed, C2 decides alone and the answer says so, with hydrogen's share of whole DIS events
(an odd number of baryons). That share has a limit on carbon and none on hydrogen, so it always stands beside the answer.
Exit: 0 answered, 3 a control failed (nothing written).
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

FD = "docs/orchestration/state/v2-5d-20261222/fd/with-vf/"
DATA_PRODUCT = (FD + "data-product/fd_data_product_vf.json", "c1b18eeffdaa08d9383d93e746319b8ea507a474091148d6b50250d9223038f2")
STAGE_G = (FD + "readout/vf-with-S/fd_g_readout.json", "8db967bd645754770edc8dc83709d1bc413e143f3ffa78d42eeb61910fbcc77e")
COV_KEY = "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"
MAX_SHIFT, MAX_DCHI2 = 0.1, 2.3
TOL = 1e-10


class ControlFailed(Exception):
    pass


def need(ok, why):
    if not ok:
        raise ControlFailed(why)


def pinned(repo, spec):
    b = (Path(repo) / spec[0]).read_bytes()
    need(hashlib.sha256(b).hexdigest() == spec[1], f"{Path(spec[0]).name} is not the pinned file")
    return json.loads(b)


def changes(f, C, base, case, cells, compare):
    """Shift per region in units of the reported uncertainty, and the two chi2 changes."""
    (g0, V0), (g1, V1) = base, case
    a, b = compare(f, g0, V0, C, cells, "reported"), compare(f, g1, V1, C, cells, "reported")
    idx = np.asarray(cells)
    z = (g1 - g0)[idx] / np.sqrt(np.diag(C)[idx])
    return {"shift_over_uncertainty": {f"R{c:02d}": float(v) for c, v in zip(cells, z)},
            "shift_percent": {f"R{c:02d}": float(100 * (g1[c] / g0[c] - 1)) for c in cells},
            "delta_chi2_total": b["total"]["chi2"] - a["total"]["chi2"],
            "delta_chi2_shape_only": b["shape_only"]["chi2"] - a["shape_only"]["chi2"]}


def small(ch):
    return bool(max(abs(v) for v in ch["shift_over_uncertainty"].values()) <= MAX_SHIFT and abs(ch["delta_chi2_total"]) < MAX_DCHI2)


def evaluate(U, f, C, stage_g, balance, z, cells, compare):
    need(balance.get("controls_pass") is True, "the balance controls did not pass")
    usable, share = balance["carbon_usable"], float(balance["H"]["DIS_odd_baryons_share"])
    want = ["C0", "C1", "C2"] if usable else ["C0", "C2"]
    need(sorted(z) == sorted(f"{c}_{k}" for c in want for k in ("xsec", "sumw2")), f"the shift file holds {sorted(z)}")
    got = {}
    for c in want:
        g, V = np.zeros(len(f)), np.zeros(len(f))
        g[cells], V[cells] = U[cells] @ z[f"{c}_xsec"], (U[cells] ** 2) @ z[f"{c}_sumw2"]
        need(np.all(g[cells] > 0), f"{c}: a region is not positive")
        got[c] = (g, V)
    entry = [p for p in stage_g["predictions"] if p["name"] == "gibuu"]
    need(len(entry) == 1 and entry[0]["cells"] == [f"R{c:02d}" for c in cells], "Stage G's GiBUU entry has other regions")
    need(np.allclose(got["C0"][0][cells], entry[0]["g"], rtol=TOL, atol=0), "C0 is not the prediction that Stage G compares")
    need(np.allclose(np.asarray(f)[cells], entry[0]["f"], rtol=TOL, atol=0), "the measured values differ between the two files")
    res = {c: changes(f, C, got["C0"], got[c], cells, compare) for c in want[1:]}
    ok = {c: small(r) for c, r in res.items()}
    return {"schema": "gibuu-carbon/1", "status": "PRELIMINARY (not released): version 2, 139.57 MeV definition",
            "limits": {"shift_over_uncertainty": MAX_SHIFT, "delta_chi2_total": MAX_DCHI2},
            "question1": balance["question1"]["answer"], "question1_sentence": balance["question1"]["sentence"],
            "question2": "NEGLIGIBLE" if all(ok.values()) else "NOT NEGLIGIBLE",
            "decided_by": want[1:], "hydrogen_DIS_odd_baryons_share": share,
            "label": None if usable else f"decided with hydrogen's loss alone: a carbon control failed. {100 * share:.1f}% of hydrogen's DIS events "
                                                 "have an odd number of baryons; the others are left out",
            "within_limits": ok, "cases": res}


def main(argv):
    if len(argv) != 4:
        print(__doc__)
        return 2
    repo, bal, shift, out = argv
    sys.path.insert(0, str(Path(repo) / "nd-unfolding"))
    import fd_g_compare as fg
    import fd_gencmp as G
    try:
        dp, sg = pinned(repo, DATA_PRODUCT), pinned(repo, STAGE_G)
        with np.load(shift, allow_pickle=False) as npz:
            z = {k: np.asarray(npz[k], float) for k in npz.files}
        r = evaluate(G.cell_matrix(), np.asarray(dp["f"], float), np.asarray(dp["matrices"][COV_KEY], float), sg,
                     json.loads(Path(bal).read_text()), z, list(fg.GIBUU_CELLS), fg.compare)
    except ControlFailed as e:
        print("STOP", e)
        return 3
    r["inputs_sha256"] = {Path(p).name: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in (bal, shift)}
    with open(out, "x") as fh:
        json.dump(r, fh, indent=1)
    print(json.dumps({k: r[k] for k in ("question1", "question1_sentence", "question2", "decided_by", "label", "hydrogen_DIS_odd_baryons_share", "within_limits")}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
