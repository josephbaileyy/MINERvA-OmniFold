#!/usr/bin/env python3
"""Do GiBUU's DIS events lose energy? The balance of events generated with rescattering off (gibuu-carbon-20270104).

    balance139.py <out.json> <losses.npz> <carbon FinalEvents.dat> x8 -- <hydrogen FinalEvents.dat> x2

Per event with a muon of positive weight:  L = E_nu + E(struck nucleon) - E(muon) - sum E(hadrons)   [GeV].
The struck nucleon is the one row with perweight 0. DIS is production_ID 34. The comparison group is every other event except
2p2h (35, 36): those have two struck nucleons and GiBUU writes one, so L means nothing there.
The rules are the plan's, fixed by the director on 2026-12-24 before any event was read. losses.npz holds the DIS losses that
shift139.py adds back. Exit: 0 written (question 1 answered, or carbon not usable: see the json), 3 a control failed.
"""
import json
import sys

import numpy as np

DIS, TWO_NUCLEON = 34, (35, 36)
MUON_IDS = (901, 902, 903)
N_TASKS = {"C12": 8, "H": 2}
MEV = 1000.0
LOSS_MIN, N_ERRORS, ERROR_MAX = 10.0, 5.0, 2.0         # question 1, MeV
WIDTH_MAX = 40.0                                       # carbon: 68% width of the comparison group, MeV
H_MEDIAN, H_TOL, H_BALANCED = 45.0, 5.0, 0.999         # hydrogen: known loss, and non-DIS events within 1 MeV


class ControlFailed(Exception):
    pass


def events(d):
    """Per event (muon present, positive weight): L, pT imbalance, E_nu - E_mu, weight, production_ID; and the row check."""
    d = np.atleast_2d(d)
    key = d[:, 0].astype(np.int64) * 10_000_000 + d[:, 1].astype(np.int64)
    u, inv = np.unique(key, return_inverse=True)
    n = u.size
    lep = np.isin(d[:, 2].astype(int), MUON_IDS)
    struck = (d[:, 4] == 0) & ~lep
    one = (np.bincount(inv[lep], minlength=n) == 1)
    n_struck = np.bincount(inv[struck], minlength=n)
    sign = np.where(struck, -1.0, 1.0)
    out = np.bincount(inv, sign * d[:, 8], minlength=n)          # E(muon) + sum E(hadrons) - E(struck)
    px = np.bincount(inv, sign * d[:, 9], minlength=n)
    py = np.bincount(inv, sign * d[:, 10], minlength=n)
    enu, emu, w = (np.zeros(n) for _ in range(3))
    prod = np.zeros(n, int)
    enu[inv[lep]], emu[inv[lep]], w[inv[lep]] = d[lep, 14], d[lep, 8], d[lep, 4]
    prod[inv[lep]] = d[lep, 13].astype(int)
    ok = one & (w > 0)
    return {"L": (enu - out)[ok], "pt": np.hypot(px, py)[ok], "nu": (enu - emu)[ok], "w": w[ok], "prod": prod[ok],
            "one_struck": bool(ok.any() and np.all(n_struck[ok] == 1))}


def groups(e):
    dis = e["prod"] == DIS
    return dis, ~dis & ~np.isin(e["prod"], TWO_NUCLEON)


def summary(e):
    dis, other = groups(e)
    if dis.sum() < 100 or other.sum() < 100:
        raise ControlFailed(f"too few events: {int(dis.sum())} DIS, {int(other.sum())} others")
    q = lambda x: [float(v) for v in np.quantile(x, [0.16, 0.5, 0.84])]  # noqa: E731
    return {"n_DIS": int(dis.sum()), "n_other": int(other.sum()), "one_struck_nucleon": e["one_struck"],
            "L_DIS_MeV_q16_50_84": q(MEV * e["L"][dis]), "L_other_MeV_q16_50_84": q(MEV * e["L"][other]),
            "pt_DIS_MeV_median": float(np.median(MEV * e["pt"][dis])),
            "other_balanced_within_1_MeV": float(np.mean(np.abs(MEV * e["L"][other]) <= 1.0))}


def question1(diffs):
    """YES / NO / NOT SETTLED from the tasks' median(DIS) - median(other), in MeV."""
    d = np.asarray(diffs, float)
    mean, err = float(d.mean()), float(d.std(ddof=1) / np.sqrt(d.size))
    if mean >= LOSS_MIN and mean >= N_ERRORS * err:
        a = "YES"
    elif mean < LOSS_MIN and err < ERROR_MAX:
        a = "NO"
    else:
        a = "NOT SETTLED"
    return {"answer": a, "D_MeV": mean, "error_MeV": err, "per_task_MeV": d.tolist()}


def join(es):
    return {k: np.concatenate([e[k] for e in es]) for k in ("L", "pt", "nu", "w", "prod")} | {"one_struck": all(e["one_struck"] for e in es)}


def run(carbon, hydrogen):
    if (len(carbon), len(hydrogen)) != (N_TASKS["C12"], N_TASKS["H"]):
        raise ControlFailed(f"{len(carbon)} carbon and {len(hydrogen)} hydrogen tasks")
    c, h = [events(d) for d in carbon], [events(d) for d in hydrogen]
    C, H = join(c), join(h)
    res = {"C12": summary(C), "H": summary(H), "controls": {}}
    med = res["H"]["L_DIS_MeV_q16_50_84"][1]
    lo, mid, hi = res["C12"]["L_other_MeV_q16_50_84"]
    ctl = res["controls"] = {
        "one struck nucleon in every event": C["one_struck"] and H["one_struck"],
        "hydrogen DIS median loss is 45 +- 5 MeV": abs(med - H_MEDIAN) <= H_TOL,
        "hydrogen non-DIS events balance": res["H"]["other_balanced_within_1_MeV"] >= H_BALANCED}
    res["controls_pass"] = all(ctl.values())
    res["carbon_usable"] = bool((hi - lo) <= WIDTH_MAX)
    res["carbon_other_width68_MeV"] = hi - lo
    if res["carbon_usable"]:
        diffs = []
        for e in c:
            dis, other = groups(e)
            diffs.append(MEV * (np.median(e["L"][dis]) - np.median(e["L"][other])))
        res["question1"] = question1(diffs)
    else:
        res["question1"] = {"answer": "NOT SETTLED", "why": "the comparison group is wider than 40 MeV"}
    losses = {}
    for name, e, off in (("C12", C, mid / MEV), ("H", H, 0.0)):
        dis, _ = groups(e)
        losses.update({f"{name}_loss": e["L"][dis] - off, f"{name}_nu": e["nu"][dis], f"{name}_w": e["w"][dis]})
    return res, losses


def main(argv):
    if len(argv) < 5 or argv.count("--") != 1:
        print(__doc__)
        return 2
    i = argv.index("--")
    load = lambda p: np.loadtxt(p, comments="#")  # noqa: E731
    try:
        res, losses = run([load(p) for p in argv[2:i]], [load(p) for p in argv[i + 1:]])
    except ControlFailed as e:
        print("STOP", e)
        return 3
    with open(argv[0], "x") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps(res["controls"]), "controls_pass", res["controls_pass"])
    if not res["controls_pass"]:
        return 3
    np.savez(argv[1], **losses, carbon_usable=np.asarray(res["carbon_usable"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
