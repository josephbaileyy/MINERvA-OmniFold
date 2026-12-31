#!/usr/bin/env python3
"""Do GiBUU's DIS events lose energy? The balance of events generated with rescattering off (gibuu-carbon-20270104).

    balance139.py <out.json> <losses.npz> <carbon FinalEvents.dat> x8 -- <carbon init dir> x8 -- <hydrogen FinalEvents.dat> x4 -- <hydrogen init dir> x4 -- <hydrogen, old settings> x4

Per event with a muon of positive weight:
  FinalEvents.dat:    L       = E_nu + E(struck nucleon) - E(muon) - sum E(hadrons)          [GeV]
                      (every final row with ID 1 gets free energy sqrt(p^2 + 0.938^2))
  PertParticles_Init: L_init  = E_nu + E(struck nucleon) - E(muon) - sum E_free(primary hadrons) [GeV]
                      (written before forceDecays; p from _ALL.dat (4e15.7), mass from _2.dat (F10.4);
                       E_free = sqrt(px^2 + py^2 + pz^2 + m^2), free of hadron potential artifacts for every primary hadron).

The struck nucleon is the one row with perweight 0 in FinalEvents.dat; GiBUU writes its free energy, and a control checks that.
DIS is production_ID 34. 2p2h events (35, 36) are left out: they have two struck nucleons and GiBUU writes one.
Question 1 (D) and C1 come from L_init over all DIS events with an odd number of baryon rows in PertParticles_Init (CHANGE-2).
The last four are the hydrogen tasks again, same seeds, with the note's own output settings; they are compared with a paired error
on matched (run, event) keys (with err == 0 passing iff d == 0).
Exit: 0 written (question 1 answered, or carbon not usable: see the json), 3 a control failed.
"""
import json
import sys
from pathlib import Path

import numpy as np

DIS, TWO_NUCLEON = 34, (35, 36)
MUON_IDS = (901, 902, 903)
NUCLEON, LAST_BARYON, M_N = 1, 100, 0.938              # GiBUU's IDs (mesons start at 101) and its nucleon mass, GeV
N_TASKS = {"C12": 8, "H": 4}
MEV = 1000.0
LOSS_MIN, N_ERRORS, ERROR_MAX = 10.0, 5.0, 2.0         # question 1, MeV
STRUCK_TOL, BALANCE_TOL = 0.1, 1.0                     # MeV
SHARE_C = 0.99                                         # carbon: momentum, baryon count, and init match shares
H_MEDIAN, H_TOL, H_BALANCED = 45.0, 5.0, 0.999         # hydrogen: known DIS loss and non-DIS balance within 1 MeV
H_INIT_DIFF_SHARE = 0.99                               # hydrogen non-DIS: |L_init - L_final| <= 1 MeV
SETTINGS_ERRORS, SETTINGS_LOSS = 3.0, 2.0              # paired settings & H init-vs-final median limits
CHANNELS = {"quasielastic": (1, 1), "Delta": (2, 2), "higher resonances": (3, 31), "one pion, no resonance": (32, 33), "DIS": (34, 34), "other": (35, 999)}
REMAINS = "This test doesn't measure the energy that a DIS nucleon loses on its way out of the nucleus."
INIT_ALL, INIT_2 = "PertParticles_Init_ALL.dat", "PertParticles_Init_2.dat"
KEYS = ("ev_key", "ev_id", "L", "dp", "nu", "w", "prod", "baryons", "struck_off",
        "matched", "L_init", "dp_init", "baryons_init")


class ControlFailed(Exception):
    pass


def read_init(init_dir):
    """Read PertParticles_Init_ALL.dat and _2.dat from init_dir, verify row-for-row identity, and sum primary hadrons per firstEvent."""
    d = Path(init_dir)
    p_all, p_2 = d / INIT_ALL, d / INIT_2
    for p in (p_all, p_2):
        if not p.is_file() or p.stat().st_size == 0:
            raise ControlFailed(f"missing or empty {p}")
    with p_all.open() as fh:
        all_lines = [ln.rstrip("\r\n") for ln in fh if ln.strip() and not ln.lstrip().startswith(("Ensemb|", "#"))]
    with p_2.open() as fh:
        two_lines = [ln.rstrip("\r\n") for ln in fh if ln.strip() and not ln.lstrip().startswith("#")]
    if not all_lines or len(all_lines) != len(two_lines):
        raise ControlFailed(f"row count mismatch in {d}: {INIT_ALL}={len(all_lines)}, {INIT_2}={len(two_lines)}")

    n = len(all_lines)
    fe = np.empty(n, dtype=np.int64)
    pid = np.empty(n, dtype=np.int64)
    px = np.empty(n, dtype=float)
    py = np.empty(n, dtype=float)
    pz = np.empty(n, dtype=float)
    mass = np.empty(n, dtype=float)
    for idx, (la, l2) in enumerate(zip(all_lines, two_lines)):
        parts = la.split("|")
        if len(parts) < 5:
            raise ControlFailed(f"bad {INIT_ALL} line {idx + 1} in {d}: expected >=5 '|' fields")
        if len(parts[2]) != 60:
            raise ControlFailed(f"bad {INIT_ALL} momentum field width on line {idx + 1} in {d}: {len(parts[2])} != 60")
        if len(l2) < 58:
            raise ControlFailed(f"bad {INIT_2} line length {idx + 1} in {d}: {len(l2)} < 58")
        try:
            ens_a = int(parts[0])
            num_a = int(parts[1].split("[", 1)[1].split("]", 1)[0])
            pid_a = int(parts[1].split(":", 1)[1][0:3])
            px_a = float(parts[2][15:30])
            py_a = float(parts[2][30:45])
            pz_a = float(parts[2][45:60])
            fe_a = int(parts[4].split("[", 1)[0].split()[1])

            num_2 = int(l2[0:10])
            ens_2 = int(l2[10:20])
            m_2 = float(l2[20:30])
            fe_2 = int(l2[50:58])
        except (ValueError, IndexError) as exc:
            raise ControlFailed(f"parse error at row {idx + 1} in {d}: {exc}") from exc
        if (num_a, ens_a, fe_a) != (num_2, ens_2, fe_2):
            raise ControlFailed(
                f"row mismatch at row {idx + 1} in {d}: ALL={(num_a, ens_a, fe_a)} vs _2={(num_2, ens_2, fe_2)}"
            )
        fe[idx], pid[idx], px[idx], py[idx], pz[idx], mass[idx] = fe_a, pid_a, px_a, py_a, pz_a, m_2

    u, inv = np.unique(fe, return_inverse=True)
    e_free = np.sqrt(px ** 2 + py ** 2 + pz ** 2 + mass ** 2)
    baryon = (pid >= 1) & (pid <= LAST_BARYON)
    return {
        "first_event": u,
        "e_free": np.bincount(inv, e_free, minlength=u.size),
        "px": np.bincount(inv, px, minlength=u.size),
        "py": np.bincount(inv, py, minlength=u.size),
        "pz": np.bincount(inv, pz, minlength=u.size),
        "baryons": np.bincount(inv[baryon], minlength=u.size),
        "n_rows": n,
    }


def events(d):
    """Per event (muon present, positive weight) from FinalEvents.dat."""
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
    enu, emu, w, off, e_s = (np.zeros(n) for _ in range(5))
    px_s, py_s, pz_s, px_m, py_m, pz_m = (np.zeros(n) for _ in range(6))
    prod = np.zeros(n, int)
    enu[inv[lep]], emu[inv[lep]], w[inv[lep]] = d[lep, 14], d[lep, 8], d[lep, 4]
    px_m[inv[lep]], py_m[inv[lep]], pz_m[inv[lep]] = d[lep, 9], d[lep, 10], d[lep, 11]
    prod[inv[lep]] = d[lep, 13].astype(int)
    off[inv[struck]] = np.abs(d[struck, 8] - free[struck])
    e_s[inv[struck]] = d[struck, 8]
    px_s[inv[struck]], py_s[inv[struck]], pz_s[inv[struck]] = d[struck, 9], d[struck, 10], d[struck, 11]
    ok = one & (w > 0)
    ev_id = u % 10_000_000
    r = {
        "ev_key": u, "ev_id": ev_id, "L": enu - out, "dp": np.max(np.abs([px, py, enu - pz]), axis=0),
        "nu": enu - emu, "w": w, "prod": prod, "baryons": np.bincount(inv[baryon], minlength=n), "struck_off": off,
        "enu": enu, "emu": emu, "e_s": e_s, "px_s": px_s, "py_s": py_s, "pz_s": pz_s,
        "px_m": px_m, "py_m": py_m, "pz_m": pz_m,
    }
    return {k: v[ok] for k, v in r.items()} | {
        "one_struck": bool(ok.any() and np.all(n_struck[ok] == 1)),
        "potential": (d[:, 8] - free)[final_n & ok[inv]],
    }


def events_with_init(d, init):
    """Join FinalEvents.dat per-event records with PertParticles_Init sums on firstEvent == col 2."""
    ev = events(d)
    ev_id = ev["ev_id"]
    fe = init["first_event"]
    pos = np.searchsorted(fe, ev_id)
    matched = (pos < fe.size) & (fe[np.minimum(pos, max(fe.size - 1, 0))] == ev_id) if fe.size else np.zeros(ev_id.size, bool)
    m = ev_id.size
    L_init = np.full(m, np.nan)
    dp_init = np.full(m, np.nan)
    b_init = np.zeros(m, dtype=int)
    if np.any(matched):
        idx = pos[matched]
        e_h = init["e_free"][idx]
        px_h, py_h, pz_h = init["px"][idx], init["py"][idx], init["pz"][idx]
        L_init[matched] = ev["enu"][matched] + ev["e_s"][matched] - ev["emu"][matched] - e_h
        dp_init[matched] = np.max(np.abs([
            ev["px_m"][matched] + px_h - ev["px_s"][matched],
            ev["py_m"][matched] + py_h - ev["py_s"][matched],
            ev["enu"][matched] - (ev["pz_m"][matched] + pz_h - ev["pz_s"][matched]),
        ]), axis=0)
        b_init[matched] = init["baryons"][idx]
    keep = ("ev_key", "ev_id", "L", "dp", "nu", "w", "prod", "baryons", "struck_off", "one_struck", "potential")
    return {k: ev[k] for k in keep} | {"matched": matched, "L_init": L_init, "dp_init": dp_init, "baryons_init": b_init}


def groups(e):
    """DIS, and every other event except 2p2h."""
    dis = e["prod"] == DIS
    return dis, ~dis & ~np.isin(e["prod"], TWO_NUCLEON)


def whole(e):
    """DIS events without a missing nucleon in FinalEvents.dat."""
    return (e["prod"] == DIS) & (e["baryons"] % 2 == 1)


def whole_init(e):
    """DIS events matched to PertParticles_Init with an odd number of primary baryon rows."""
    return (e["prod"] == DIS) & e["matched"] & (e["baryons_init"] % 2 == 1)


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
    good_i = whole_init(e)
    non2p2h = dis | other
    other_m = other & e["matched"]
    dis_m = dis & e["matched"]
    both_dis = good & good_i
    if good.sum() < 100 or good_i.sum() < 100 or other.sum() < 100 or other_m.sum() < 100:
        raise ControlFailed(
            f"too few events: DIS_final={int(good.sum())}, DIS_init={int(good_i.sum())}, other={int(other.sum())}, other_init={int(other_m.sum())}"
        )
    q = lambda x: [float(v) for v in np.quantile(x, [0.16, 0.5, 0.84])]  # noqa: E731
    L, Li, w = MEV * e["L"], MEV * e["L_init"], e["w"]
    dL_dis = L[both_dis] - Li[both_dis]
    dL_oth = L[other_m] - Li[other_m]
    return {
        "n_DIS": int(dis.sum()), "n_other": int(other.sum()), "one_struck_nucleon": e["one_struck"],
        "struck_energy_off_MeV_max": float(MEV * e["struck_off"].max()),
        "written_minus_free_energy_of_final_nucleons_MeV_q16_50_84": q(MEV * e["potential"]) if e["potential"].size else None,
        "init_matched_share_non2p2h": float(np.mean(e["matched"][non2p2h])),
        "init_matched_share_DIS": float(np.mean(e["matched"][dis])),
        "L_DIS_MeV_q16_50_84": q(L[dis]), "L_other_MeV_q16_50_84": q(L[other]),
        "L_DIS_MeV_weighted_median": median(L[good], w[good]), "L_DIS_MeV_unweighted_median": float(np.median(L[good])),
        "L_init_DIS_MeV_q16_50_84": q(Li[dis_m]), "L_init_other_MeV_q16_50_84": q(Li[other_m]),
        "L_init_DIS_MeV_weighted_median": median(Li[good_i], w[good_i]),
        "L_init_DIS_MeV_unweighted_median": float(np.median(Li[good_i])),
        "L_final_minus_L_init_DIS_MeV_q16_50_84": q(dL_dis) if dL_dis.size else None,
        "L_final_minus_L_init_other_MeV_q16_50_84": q(dL_oth) if dL_oth.size else None,
        "DIS_init_final_within_1_MeV": float(np.mean(np.abs(dL_dis) <= BALANCE_TOL)) if dL_dis.size else 0.0,
        "other_init_final_within_1_MeV": float(np.mean(np.abs(dL_oth) <= BALANCE_TOL)) if dL_oth.size else 0.0,
        "negative_losses_weight_share": float(w[good_i & (Li < 0)].sum() / w[good_i].sum()),
        "n_DIS_nucleon_missing": int((dis & ~good).sum()),
        "n_DIS_init_even_baryons": int((dis_m & ~good_i).sum()),
        "DIS_odd_baryons_share": float(good.sum() / dis.sum()),
        "DIS_odd_baryons_share_init": float(good_i.sum() / dis_m.sum()) if dis_m.any() else 0.0,
        "other_one_baryon_share": float(np.mean(e["baryons"][other] == 1)),
        "other_one_baryon_share_init": float(np.mean(e["baryons_init"][other_m] == 1)),
        "other_momentum_within_1_MeV": float(np.mean(MEV * e["dp"][other] <= BALANCE_TOL)),
        "other_momentum_within_1_MeV_init": float(np.mean(MEV * e["dp_init"][other_m] <= BALANCE_TOL)),
        "other_balanced_within_1_MeV": float(np.mean(np.abs(L[other]) <= BALANCE_TOL)),
        "other_balanced_within_1_MeV_init": float(np.mean(np.abs(Li[other_m]) <= BALANCE_TOL)),
    }


def sentence(answer, D=None, err=None):
    """Question 1 in words. What the test doesn't measure always stands beside the answer (the director, 2026-12-24)."""
    s = {"YES": f"GiBUU's DIS events on carbon lose energy: {D or 0:.0f} MeV (median).",
         "NO": f"GiBUU's DIS events on carbon lose less than {LOSS_MIN:.0f} MeV where they are made (median, {D or 0:.1f} +- {err or 0:.1f} MeV).",
         "NOT SETTLED": "Whether GiBUU's DIS events on carbon lose energy is not settled."}[answer]
    return f"{s} {REMAINS}"


def _paired_channel_stats(new_tasks, old_tasks, lo, hi):
    """Paired difference and error across task pairs matched by (run, event) key."""
    d_tot, var_tot, n_new, n_old, sum_new, sum_old = 0.0, 0.0, 0, 0, 0.0, 0.0
    for en, eo in zip(new_tasks, old_tasks):
        mn = (en["prod"] >= lo) & (en["prod"] <= hi)
        mo = (eo["prod"] >= lo) & (eo["prod"] <= hi)
        kn, wn = en["ev_key"][mn], en["w"][mn]
        ko, wo = eo["ev_key"][mo], eo["w"][mo]
        n_new += int(kn.size)
        n_old += int(ko.size)
        sum_new += float(wn.sum())
        sum_old += float(wo.sum())
        if kn.size + ko.size == 0:
            continue
        all_k = np.union1d(kn, ko)
        a = np.zeros(all_k.size, dtype=float)
        b = np.zeros(all_k.size, dtype=float)
        if kn.size:
            a[np.searchsorted(all_k, kn)] = wn
        if ko.size:
            b[np.searchsorted(all_k, ko)] = wo
        dw = a - b
        d_tot += float(dw.sum())
        var_tot += float((dw ** 2).sum())
    err = float(np.sqrt(var_tot))
    ok = (d_tot == 0.0) if err == 0.0 else (abs(d_tot) <= SETTINGS_ERRORS * err)
    diff_in_err = 0.0 if (d_tot == 0.0 and err == 0.0) else (None if err == 0.0 else d_tot / err)
    return {
        "n_new": n_new, "n_old": n_old,
        "new_over_old": float(sum_new / sum_old) if sum_old else None,
        "difference": d_tot, "error": err, "difference_in_errors": diff_in_err, "pass": bool(ok),
    }


def settings(new_tasks, old_tasks):
    """Hydrogen new vs old output settings, same seeds: paired channel cross sections and unweighted DIS median loss (FinalEvents.dat)."""
    ch, ok = {}, True
    for name, (lo, hi) in CHANNELS.items():
        stats = _paired_channel_stats(new_tasks, old_tasks, lo, hi)
        if stats["n_new"] + stats["n_old"]:
            ch[name] = stats
            ok &= stats["pass"]
    new, old = join_lite(new_tasks), join_lite(old_tasks)
    m = [float(MEV * np.median(e["L"][whole(e)])) if whole(e).any() else float("nan") for e in (new, old)]
    err = [float(MEV * median_error(e["L"][whole(e)])) if whole(e).any() else float("nan") for e in (new, old)]
    dk = []
    for en, eo in zip(new_tasks, old_tasks):
        gn, go = whole(en), whole(eo)
        if gn.any() and go.any():
            dk.append(float(MEV * (np.median(en["L"][gn]) - np.median(eo["L"][go]))))
    paired_med_err = float(np.std(dk, ddof=1) / np.sqrt(len(dk))) if len(dk) > 1 else 0.0
    a, b = ({*zip(e["prod"].tolist(), e["w"].tolist(), e["nu"].tolist())} for e in (new, old))
    med_ok = np.isfinite(m[0]) and np.isfinite(m[1]) and abs(m[0] - m[1]) <= SETTINGS_LOSS
    return {
        "channels": ch, "DIS_median_loss_MeV_new_old": m, "its_errors_MeV": err,
        "paired_median_diff_MeV": float(m[0] - m[1]), "paired_median_error_MeV": paired_med_err,
        "events_new_old_shared": [int(new["w"].size), int(old["w"].size), len(a & b)],
    }, bool(ok and med_ok)


def question1(per_task):
    """YES / NO / NOT SETTLED from the tasks' weighted median DIS L_init loss, in MeV."""
    d = np.asarray(per_task, float)
    mean, err = float(d.mean()), float(d.std(ddof=1) / np.sqrt(d.size))
    if mean >= LOSS_MIN and mean >= N_ERRORS * err:
        a = "YES"
    elif mean < LOSS_MIN and err < ERROR_MAX:
        a = "NO"
    else:
        a = "NOT SETTLED"
    return {"answer": a, "sentence": sentence(a, mean, err), "D_MeV": mean, "error_MeV": err, "per_task_MeV": d.tolist()}


def join_lite(es):
    keep = ("ev_key", "ev_id", "L", "dp", "nu", "w", "prod", "baryons", "struck_off")
    return {k: np.concatenate([e[k] for e in es]) for k in (*keep, "potential")} | {"one_struck": all(e["one_struck"] for e in es)}


def join(es):
    return {k: np.concatenate([e[k] for e in es]) for k in (*KEYS, "potential")} | {"one_struck": all(e["one_struck"] for e in es)}


def _format_fail_details(flags, details):
    return [f"CONTROL FAIL: {k} ({details[k]})" for k, v in flags.items() if not v]


def run(carbon, carbon_init, hydrogen, hydrogen_init, old):
    """Run balance and all CHANGE-1 / CHANGE-2 controls.

    carbon_init / hydrogen_init may be directory paths (read via read_init) or pre-parsed dicts from read_init.
    """
    if (len(carbon), len(carbon_init), len(hydrogen), len(hydrogen_init), len(old)) != (
        N_TASKS["C12"], N_TASKS["C12"], N_TASKS["H"], N_TASKS["H"], N_TASKS["H"]
    ):
        raise ControlFailed(
            f"{len(carbon)} carbon, {len(carbon_init)} carbon init, {len(hydrogen)} hydrogen, "
            f"{len(hydrogen_init)} hydrogen init and {len(old)} old-setting tasks"
        )
    as_init = lambda x: x if isinstance(x, dict) else read_init(x)  # noqa: E731
    c = [events_with_init(d, as_init(i)) for d, i in zip(carbon, carbon_init)]
    h = [events_with_init(d, as_init(i)) for d, i in zip(hydrogen, hydrogen_init)]
    o = [events(d) for d in old]
    C, H = join(c), join(h)
    compared, settings_ok = settings(h, o)
    c12, hyd = summary(C), summary(H)
    init_final_diff = hyd["L_init_DIS_MeV_unweighted_median"] - hyd["L_DIS_MeV_unweighted_median"]
    bad_ch = [f"{k}: d={v['difference']:.6g}, err={v['error']:.6g}" for k, v in compared["channels"].items() if not v["pass"]]
    settings_detail = (
        f"bad_channels={bad_ch}, DIS_median_diff={compared['paired_median_diff_MeV']:.3f} MeV (limit <= {SETTINGS_LOSS:.1f} MeV)"
    )

    ctl = {
        "at least 99% of non-2p2h events match PertParticles_Init": (
            c12["init_matched_share_non2p2h"] >= SHARE_C and hyd["init_matched_share_non2p2h"] >= SHARE_C
        ),
        "at least 99% of DIS events match PertParticles_Init": (
            c12["init_matched_share_DIS"] >= SHARE_C and hyd["init_matched_share_DIS"] >= SHARE_C
        ),
        "one struck nucleon in every event": C["one_struck"] and H["one_struck"],
        "the struck nucleon's energy is free, within 0.1 MeV": (
            max(c12["struck_energy_off_MeV_max"], hyd["struck_energy_off_MeV_max"]) <= STRUCK_TOL
        ),
        "hydrogen DIS median L_init loss is 45 +- 5 MeV": abs(hyd["L_init_DIS_MeV_unweighted_median"] - H_MEDIAN) <= H_TOL,
        "hydrogen DIS median L_init and L_final agree within 2 MeV": abs(init_final_diff) <= SETTINGS_LOSS,
        "hydrogen non-DIS events balance": (
            hyd["other_balanced_within_1_MeV_init"] >= H_BALANCED
            and hyd["other_balanced_within_1_MeV"] >= H_BALANCED
            and hyd["other_init_final_within_1_MeV"] >= H_INIT_DIFF_SHARE
        ),
        "the changed output settings leave hydrogen's cross sections and DIS loss alone": settings_ok,
    }
    ctl_details = {
        "at least 99% of non-2p2h events match PertParticles_Init": (
            f"C12={c12['init_matched_share_non2p2h']:.6f}, H={hyd['init_matched_share_non2p2h']:.6f}, limit >= {SHARE_C:.2f}"
        ),
        "at least 99% of DIS events match PertParticles_Init": (
            f"C12={c12['init_matched_share_DIS']:.6f}, H={hyd['init_matched_share_DIS']:.6f}, limit >= {SHARE_C:.2f}"
        ),
        "one struck nucleon in every event": f"C12={C['one_struck']}, H={H['one_struck']}",
        "the struck nucleon's energy is free, within 0.1 MeV": (
            f"C12_max={c12['struck_energy_off_MeV_max']:.4f} MeV, H_max={hyd['struck_energy_off_MeV_max']:.4f} MeV, limit <= {STRUCK_TOL:.1f} MeV"
        ),
        "hydrogen DIS median L_init loss is 45 +- 5 MeV": (
            f"measured={hyd['L_init_DIS_MeV_unweighted_median']:.3f} MeV, limit={H_MEDIAN:.1f} +- {H_TOL:.1f} MeV"
        ),
        "hydrogen DIS median L_init and L_final agree within 2 MeV": (
            f"diff={init_final_diff:+.3f} MeV (L_init={hyd['L_init_DIS_MeV_unweighted_median']:.3f}, "
            f"L_final={hyd['L_DIS_MeV_unweighted_median']:.3f}), limit <= {SETTINGS_LOSS:.1f} MeV"
        ),
        "hydrogen non-DIS events balance": (
            f"L_init={hyd['other_balanced_within_1_MeV_init']:.6f} (limit >= {H_BALANCED}), "
            f"L_final={hyd['other_balanced_within_1_MeV']:.6f} (limit >= {H_BALANCED}), "
            f"|L_init-L_final|<=1MeV={hyd['other_init_final_within_1_MeV']:.6f} (limit >= {H_INIT_DIFF_SHARE})"
        ),
        "the changed output settings leave hydrogen's cross sections and DIS loss alone": settings_detail,
    }
    carbon_ctl = {
        "momentum balances in 99% of the non-DIS events": c12["other_momentum_within_1_MeV"] >= SHARE_C,
        "one baryon in 99% of the non-DIS events": c12["other_one_baryon_share"] >= SHARE_C,
        "an odd number of baryons in 99% of the DIS events": c12["DIS_odd_baryons_share"] >= SHARE_C,
        "momentum balances in 99% of the non-DIS init events": c12["other_momentum_within_1_MeV_init"] >= SHARE_C,
        "one baryon in 99% of the non-DIS init events": c12["other_one_baryon_share_init"] >= SHARE_C,
        "an odd number of baryons in 99% of the DIS init events": c12["DIS_odd_baryons_share_init"] >= SHARE_C,
    }
    carbon_ctl_details = {
        "momentum balances in 99% of the non-DIS events": f"measured={c12['other_momentum_within_1_MeV']:.6f}, limit >= {SHARE_C:.2f}",
        "one baryon in 99% of the non-DIS events": f"measured={c12['other_one_baryon_share']:.6f}, limit >= {SHARE_C:.2f}",
        "an odd number of baryons in 99% of the DIS events": f"measured={c12['DIS_odd_baryons_share']:.6f}, limit >= {SHARE_C:.2f}",
        "momentum balances in 99% of the non-DIS init events": f"measured={c12['other_momentum_within_1_MeV_init']:.6f}, limit >= {SHARE_C:.2f}",
        "one baryon in 99% of the non-DIS init events": f"measured={c12['other_one_baryon_share_init']:.6f}, limit >= {SHARE_C:.2f}",
        "an odd number of baryons in 99% of the DIS init events": f"measured={c12['DIS_odd_baryons_share_init']:.6f}, limit >= {SHARE_C:.2f}",
    }

    res = {
        "C12": c12, "H": hyd, "settings": compared,
        "controls": ctl, "control_details": ctl_details, "controls_pass": all(ctl.values()),
        "carbon_controls": carbon_ctl, "carbon_control_details": carbon_ctl_details,
        "carbon_usable": all(carbon_ctl.values()),
    }
    if res["carbon_usable"]:
        res["question1"] = question1([median(MEV * e["L_init"][whole_init(e)], e["w"][whole_init(e)]) for e in c])
    else:
        res["question1"] = {"answer": "NOT SETTLED", "sentence": sentence("NOT SETTLED"), "why": "a carbon control failed"}
    losses = {}
    for name, e in (("C12", C), ("H", H)):
        good = whole_init(e)
        losses.update({f"{name}_loss": e["L_init"][good], f"{name}_nu": e["nu"][good], f"{name}_w": e["w"][good]})
    return res, losses


def _split_groups(argv):
    """Split args on four '--' markers: C12 FinalEvents, C12 init dirs, H FinalEvents, H init dirs, H old FinalEvents."""
    marks = [i for i, a in enumerate(argv) if a == "--"]
    if len(marks) != 4:
        return None
    a, b, c, d = marks
    return argv[2:a], argv[a + 1:b], argv[b + 1:c], argv[c + 1:d], argv[d + 1:]


def main(argv):
    groups_arg = _split_groups(argv) if len(argv) >= 9 else None
    if groups_arg is None:
        print(__doc__)
        return 2
    c_files, c_inits, h_files, h_inits, o_files = groups_arg
    load = lambda p: np.loadtxt(p, comments="#")  # noqa: E731
    try:
        res, losses = run([load(p) for p in c_files], c_inits, [load(p) for p in h_files], h_inits, [load(p) for p in o_files])
    except ControlFailed as e:
        print("STOP", e)
        return 3
    with open(argv[0], "x") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps(res["controls"]), "controls_pass", res["controls_pass"])
    for line in _format_fail_details(res["controls"], res["control_details"]):
        print(line)
    print(json.dumps(res["carbon_controls"]), "carbon_usable", res["carbon_usable"])
    for line in _format_fail_details(res["carbon_controls"], res["carbon_control_details"]):
        print(line)
    if not res["controls_pass"]:
        return 3
    print("SETTINGS", json.dumps({k: v for k, v in res["settings"].items() if k != "channels"}))
    print("QUESTION 1", res["question1"]["answer"] + ":", res["question1"]["sentence"])
    np.savez(argv[1], **losses, carbon_usable=np.asarray(res["carbon_usable"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
