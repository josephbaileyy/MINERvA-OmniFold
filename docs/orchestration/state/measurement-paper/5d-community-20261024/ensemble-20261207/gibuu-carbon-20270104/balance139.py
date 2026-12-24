#!/usr/bin/env python3
"""Do GiBUU's DIS events lose energy? The balance of events generated with rescattering off (gibuu-carbon-20270104).

    balance139.py <out.json> <losses.npz> <carbon FinalEvents.dat> x8 -- <hydrogen> x4 -- <hydrogen, old settings> x4

Per event with a muon of positive weight:  L = E_nu + E(struck nucleon) - E(muon) - sum E(hadrons)   [GeV].
With rescattering off the hadrons stay inside the nucleus, and the energy GiBUU writes for a nucleon includes the potential there. So every
final row with ID 1 gets its free energy, sqrt(p^2 + 0.938^2), from the written momentum. The struck nucleon is the one row with perweight 0;
GiBUU writes its free energy, and a control checks that. DIS is production_ID 34. 2p2h events (35, 36) are left out: they have two struck
nucleons and GiBUU writes one. The other events show whether the written momenta balance.
The last four are the hydrogen tasks again, same seeds, with the note's own output settings. They show whether the two settings that this
test changes (inclusiveAnalysis, minimumEnergy) alter more than which slow nucleons are written.
The rules are the plan's with its change 1 (free energies), fixed before any event was read. losses.npz holds the DIS losses that
shift139.py adds back. Exit: 0 written (question 1 answered, or carbon not usable: see the json), 3 a control failed.
"""
import json
import sys

import numpy as np

DIS, TWO_NUCLEON = 34, (35, 36)
MUON_IDS = (901, 902, 903)
NUCLEON, LAST_BARYON, M_N = 1, 100, 0.938              # GiBUU's IDs (mesons start at 101) and its nucleon mass, GeV
N_TASKS = {"C12": 8, "H": 4}
MEV = 1000.0
LOSS_MIN, N_ERRORS, ERROR_MAX = 10.0, 5.0, 2.0         # question 1, MeV
STRUCK_TOL, BALANCE_TOL = 0.1, 1.0                     # MeV
SHARE_C = 0.99                                         # carbon: momentum balance, and the number of baryon rows
H_MEDIAN, H_TOL, H_BALANCED = 45.0, 5.0, 0.999         # hydrogen: known loss, and non-DIS events within 1 MeV
SETTINGS_ERRORS, SETTINGS_LOSS = 3.0, 2.0              # old against new settings: cross section per channel, DIS median loss in MeV
CHANNELS = {"quasielastic": (1, 1), "Delta": (2, 2), "higher resonances": (3, 31), "one pion, no resonance": (32, 33), "DIS": (34, 34), "other": (35, 999)}
REMAINS = "This test doesn't measure the energy that a DIS nucleon loses on its way out of the nucleus."
KEYS = ("L", "dp", "nu", "w", "prod", "baryons", "struck_off")


class ControlFailed(Exception):
    pass


def events(d):
    """Per event (muon present, positive weight): L, the largest momentum imbalance, E_nu - E_mu, weight, production_ID, baryon rows."""
    d = np.atleast_2d(d)
    key = d[:, 0].astype(np.int64) * 10_000_000 + d[:, 1].astype(np.int64)
    u, inv = np.unique(key, return_inverse=True)
    n, ids = u.size, d[:, 2].astype(int)
    lep = np.isin(ids, MUON_IDS)
    struck = (d[:, 4] == 0) & ~lep
    final_n = (ids == NUCLEON) & ~struck
    baryon = (ids >= 1) & (ids <= LAST_BARYON) & ~struck
    one = (np.bincount(inv[lep], minlength=n) == 1)
    n_struck = np.bincount(inv[struck], minlength=n)
    free = np.sqrt((d[:, 9:12] ** 2).sum(axis=1) + M_N ** 2)
    e = np.where(final_n, free, d[:, 8])
    sign = np.where(struck, -1.0, 1.0)
    out, px, py, pz = (np.bincount(inv, sign * x, minlength=n) for x in (e, d[:, 9], d[:, 10], d[:, 11]))
    enu, emu, w, off = (np.zeros(n) for _ in range(4))
    prod = np.zeros(n, int)
    enu[inv[lep]], emu[inv[lep]], w[inv[lep]] = d[lep, 14], d[lep, 8], d[lep, 4]
    prod[inv[lep]] = d[lep, 13].astype(int)
    off[inv[struck]] = np.abs(d[struck, 8] - free[struck])
    ok = one & (w > 0)
    r = {"L": enu - out, "dp": np.max(np.abs([px, py, enu - pz]), axis=0), "nu": enu - emu, "w": w, "prod": prod,
         "baryons": np.bincount(inv[baryon], minlength=n), "struck_off": off}
    return {k: v[ok] for k, v in r.items()} | {"one_struck": bool(ok.any() and np.all(n_struck[ok] == 1)),
                                               "potential": (d[:, 8] - free)[final_n & ok[inv]]}


def groups(e):
    """DIS, and every other event except 2p2h."""
    dis = e["prod"] == DIS
    return dis, ~dis & ~np.isin(e["prod"], TWO_NUCLEON)


def whole(e):
    """DIS events without a missing nucleon: DIS makes baryons in pairs beside the one that was there, so their number is odd."""
    return (e["prod"] == DIS) & (e["baryons"] % 2 == 1)


def median(x, w):
    """The weighted median."""
    o = np.argsort(x, kind="stable")
    c = np.cumsum(w[o])
    return float(x[o][np.searchsorted(c, 0.5 * c[-1])])


def median_error(x):
    """Statistical error of the median, from the order statistics half a root N to each side."""
    s, n = np.sort(x), x.size
    k = 0.5 * np.sqrt(n)
    return float(s[min(n - 1, int(np.ceil(n / 2 + k)))] - s[max(0, int(np.floor(n / 2 - k)))]) / 2


def summary(e):
    dis, other = groups(e)
    good = whole(e)
    if good.sum() < 100 or other.sum() < 100:
        raise ControlFailed(f"too few events: {int(good.sum())} DIS, {int(other.sum())} others")
    q = lambda x: [float(v) for v in np.quantile(x, [0.16, 0.5, 0.84])]  # noqa: E731
    L, w = MEV * e["L"], e["w"]
    return {"n_DIS": int(dis.sum()), "n_other": int(other.sum()), "one_struck_nucleon": e["one_struck"],
            "struck_energy_off_MeV_max": float(MEV * e["struck_off"].max()),
            "written_minus_free_energy_of_final_nucleons_MeV_q16_50_84": q(MEV * e["potential"]) if e["potential"].size else None,
            "L_DIS_MeV_q16_50_84": q(L[dis]), "L_other_MeV_q16_50_84": q(L[other]),
            "L_DIS_MeV_weighted_median": median(L[good], w[good]), "L_DIS_MeV_unweighted_median": float(np.median(L[good])),
            "negative_losses_weight_share": float(w[good & (L < 0)].sum() / w[good].sum()),
            "n_DIS_nucleon_missing": int((dis & ~good).sum()),
            "DIS_odd_baryons_share": float(good.sum() / dis.sum()),
            "other_one_baryon_share": float(np.mean(e["baryons"][other] == 1)),
            "other_momentum_within_1_MeV": float(np.mean(MEV * e["dp"][other] <= BALANCE_TOL)),
            "other_balanced_within_1_MeV": float(np.mean(np.abs(L[other]) <= BALANCE_TOL))}


def sentence(answer, D=None):
    """Question 1 in words. What the test doesn't measure always stands beside the answer (the director, 2026-12-24)."""
    s = {"YES": f"GiBUU's DIS events on carbon lose energy: {D or 0:.0f} MeV (median).",
         "NO": f"GiBUU's DIS events on carbon lose less than {LOSS_MIN:.0f} MeV (median) where they are made.",
         "NOT SETTLED": "Whether GiBUU's DIS events on carbon lose energy is not settled."}[answer]
    return f"{s} {REMAINS}"


def settings(new, old):
    """Hydrogen with the new and the old output settings, same seed: cross section (sum of weights) per channel, and the DIS loss."""
    ch, ok = {}, True
    for name, (lo, hi) in CHANNELS.items():
        a, b = (e["w"][(e["prod"] >= lo) & (e["prod"] <= hi)] for e in (new, old))
        if a.size + b.size:
            d, err = float(a.sum() - b.sum()), float(np.sqrt((a ** 2).sum() + (b ** 2).sum()))
            ch[name] = {"n_new": int(a.size), "n_old": int(b.size), "new_over_old": float(a.sum() / b.sum()) if b.size else None, "difference_in_errors": d / err}
            ok &= abs(d) <= SETTINGS_ERRORS * err
    m = [float(MEV * np.median(e["L"][whole(e)])) if whole(e).any() else float("nan") for e in (new, old)]
    err = [float(MEV * median_error(e["L"][whole(e)])) if whole(e).any() else float("nan") for e in (new, old)]
    a, b = ({*zip(e["prod"].tolist(), e["w"].tolist(), e["nu"].tolist())} for e in (new, old))      # the muon decides which event it is
    return {"channels": ch, "DIS_median_loss_MeV_new_old": m, "its_errors_MeV": err, "events_new_old_shared": [int(new["w"].size), int(old["w"].size), len(a & b)]}, bool(ok and abs(m[0] - m[1]) <= SETTINGS_LOSS)


def question1(per_task):
    """YES / NO / NOT SETTLED from the tasks' median DIS loss, in MeV."""
    d = np.asarray(per_task, float)
    mean, err = float(d.mean()), float(d.std(ddof=1) / np.sqrt(d.size))
    if mean >= LOSS_MIN and mean >= N_ERRORS * err:
        a = "YES"
    elif mean < LOSS_MIN and err < ERROR_MAX:
        a = "NO"
    else:
        a = "NOT SETTLED"
    return {"answer": a, "sentence": sentence(a, mean), "D_MeV": mean, "error_MeV": err, "per_task_MeV": d.tolist()}


def join(es):
    return {k: np.concatenate([e[k] for e in es]) for k in (*KEYS, "potential")} | {"one_struck": all(e["one_struck"] for e in es)}


def run(carbon, hydrogen, old):
    if (len(carbon), len(hydrogen), len(old)) != (N_TASKS["C12"], N_TASKS["H"], N_TASKS["H"]):
        raise ControlFailed(f"{len(carbon)} carbon, {len(hydrogen)} hydrogen and {len(old)} old-setting tasks")
    c, h = [events(d) for d in carbon], [events(d) for d in hydrogen]
    C, H = join(c), join(h)
    compared, settings_ok = settings(H, join([events(d) for d in old]))
    c12, hyd = summary(C), summary(H)
    ctl = {
        "one struck nucleon in every event": C["one_struck"] and H["one_struck"],
        "the struck nucleon's energy is free, within 0.1 MeV": max(c12["struck_energy_off_MeV_max"], hyd["struck_energy_off_MeV_max"]) <= STRUCK_TOL,
        "hydrogen DIS median loss is 45 +- 5 MeV": abs(hyd["L_DIS_MeV_q16_50_84"][1] - H_MEDIAN) <= H_TOL,
        "hydrogen non-DIS events balance": hyd["other_balanced_within_1_MeV"] >= H_BALANCED,
        "the changed output settings leave hydrogen's cross sections and DIS loss alone": settings_ok}
    carbon_ctl = {
        "momentum balances in 99% of the non-DIS events": c12["other_momentum_within_1_MeV"] >= SHARE_C,
        "one baryon in 99% of the non-DIS events": c12["other_one_baryon_share"] >= SHARE_C,
        "an odd number of baryons in 99% of the DIS events": c12["DIS_odd_baryons_share"] >= SHARE_C}
    res = {"C12": c12, "H": hyd, "settings": compared, "controls": ctl, "controls_pass": all(ctl.values()), "carbon_controls": carbon_ctl,
           "carbon_usable": all(carbon_ctl.values())}
    if res["carbon_usable"]:
        res["question1"] = question1([median(MEV * e["L"][whole(e)], e["w"][whole(e)]) for e in c])
    else:
        res["question1"] = {"answer": "NOT SETTLED", "sentence": sentence("NOT SETTLED"), "why": "a carbon control failed"}
    losses = {}
    for name, e in (("C12", C), ("H", H)):
        good = whole(e)
        losses.update({f"{name}_loss": e["L"][good], f"{name}_nu": e["nu"][good], f"{name}_w": e["w"][good]})
    return res, losses


def main(argv):
    if len(argv) < 7 or argv.count("--") != 2:
        print(__doc__)
        return 2
    i = argv.index("--")
    j = argv.index("--", i + 1)
    load = lambda p: np.loadtxt(p, comments="#")  # noqa: E731
    try:
        res, losses = run([load(p) for p in argv[2:i]], [load(p) for p in argv[i + 1:j]], [load(p) for p in argv[j + 1:]])
    except ControlFailed as e:
        print("STOP", e)
        return 3
    with open(argv[0], "x") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps(res["controls"]), "controls_pass", res["controls_pass"])
    print(json.dumps(res["carbon_controls"]), "carbon_usable", res["carbon_usable"])
    if not res["controls_pass"]:
        return 3
    print("SETTINGS", json.dumps({k: v for k, v in res["settings"].items() if k != "channels"}))
    print("QUESTION 1", res["question1"]["answer"] + ":", res["question1"]["sentence"])
    np.savez(argv[1], **losses, carbon_usable=np.asarray(res["carbon_usable"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
