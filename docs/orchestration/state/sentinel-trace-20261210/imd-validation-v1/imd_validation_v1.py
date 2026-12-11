"""v1 IMD validation record: the inverse-muon-decay term on the EVW5D central, in the five published bins it moves most.

A record only (the director's add-on to the IMD readout, 2026-12-10). It is not v1 note text, and it runs no NERSC job.

For each of five of Ref. [7]'s published bins (the three at pT [0,0.075) with p∥ [15,20), [20,40) and [40,60); pT
[0,0.075) × p∥ [10,15); and pT [0.075,0.15) × p∥ [20,40)), this prints:
- ours: the EVW5D-central projection onto the published grid, from ``proj5d-out.json``;
- IMD: the IMD density from ``imd_readout.imd_term`` on the same weights;
- ours + IMD, pub, and rel = value / pub − 1, before and after adding IMD;
- the pull on Ref. [7]'s total uncertainty only, (value − pub) / pub_total_unc;
- the IMD term's own weight spread, sqrt(Σ c_i²) / area over its rows, where c_i is a row's cross-section contribution,
  and the rows' effective count (Σ w)² / Σ w².

OUR v1 ENSEMBLE UNCERTAINTY IS NOT INCLUDED: the pulls use Ref. [7]'s total uncertainty alone. The weight spread is
the IMD term's MC-weight size at fixed weights, not a statistical or systematic uncertainty of the unfolding.

Controls (each refuses, exit 3):
- every input is sha-pinned;
- the density recomputed here equals the committed ``imd-term.json`` exactly;
- the per-row sum equals that density;
- "pull now" equals ``proj5d-out.json``'s own ``pull_pub``;
- each named bin is found exactly once among the 205.

    python3 -I -B imd_validation_v1.py --constants PATH --constants-sha SHA --evw5d PATH --weights-sha SHA --out DIR
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
READOUT = HERE.parent / "imd-readout"
PROJ = HERE.parents[1] / "proj5d-published-r2-20261210" / "proj5d-out.json"
sys.path.insert(0, str(READOUT))
import imd_readout as ir  # noqa: E402

BINS = ("pT [0,0.075) x p|| [20,40)", "pT [0,0.075) x p|| [15,20)", "pT [0,0.075) x p|| [40,60)",
        "pT [0,0.075) x p|| [10,15)", "pT [0.075,0.15) x p|| [20,40)")


def per_row(rows, pt, pz, w, k):
    """Each pinned row's published bin, weight and cross-section contribution, exactly as imd_readout.imd_term."""
    pt_r, pz_r, w_r = (np.asarray(a[rows], np.float64) for a in (pt, pz, w))
    contrib = k["cm2_per_m2"] * w_r / (k["flux"][ir.bins(ir.OUR_PT, pt_r)] * k["n_nucleons"] * k["data_pot"])
    return ir.bins(np.asarray(ir.PUB_PT), pt_r), ir.bins(np.asarray(ir.PUB_PZ), pz_r), w_r, contrib


def run(a) -> dict:
    rows = ir.load_rows(READOUT / "imd-rows.txt")
    k = ir.load_constants(ir.pinned(Path(a.constants), a.constants_sha))
    d = ir.from_evw5d(ir.pinned(Path(a.evw5d), a.weights_sha))
    ir.check_rows(rows, d["truth_pt"], d["truth_pz"], d["truth_q3"], d["fine_index"])
    term = ir.imd_term(rows, d["truth_pt"], d["truth_pz"], d["w_unfolded"], k)
    committed = json.loads((READOUT / "run-evw5d-central" / "imd-term.json").read_text())
    if committed["source"]["weights_sha256"] != a.weights_sha or committed["constants_sha256"] != a.constants_sha:
        raise ir.Refused("the committed imd-term.json is not of these weights and constants")
    dens = np.asarray(term["density_cm2_per_GeV2_per_nucleon"])
    if not np.array_equal(dens, np.asarray(committed["terms"][0]["density_cm2_per_GeV2_per_nucleon"])):
        raise ir.Refused("the recomputed IMD density differs from the committed imd-term.json")
    ip, iz, w_r, c = per_row(rows, d["truth_pt"], d["truth_pz"], d["w_unfolded"], k)
    area = np.multiply.outer(np.diff(ir.PUB_PT), np.diff(ir.PUB_PZ))
    s1, s2, sw, sw2, n = (np.zeros(area.shape) for _ in range(5))
    for arr, v in ((s1, c), (s2, c * c), (sw, w_r), (sw2, w_r * w_r), (n, np.ones_like(c))):
        np.add.at(arr, (ip, iz), v)
    if not np.allclose(s1 / area, dens, rtol=1e-12, atol=0.0):
        raise ir.Refused("the per-row sum is not the IMD density")
    proj = json.loads(PROJ.read_text())
    if proj["pins"]["weights.npz"] != a.weights_sha or proj["pins"]["constants.npz"] != a.constants_sha:
        raise ir.Refused("proj5d-out.json is not of these weights and constants")
    out = []
    for name in BINS:
        hits = [b for b in proj["bins"] if b["bin"] == name]
        if len(hits) != 1:
            raise ir.Refused(f"{name}: {len(hits)} bins in proj5d-out.json, not 1")
        b = hits[0]
        i, j = b["ip"] - 1, b["iz"] - 1
        ours, pub, sig, imd = b["ours"], b["pub"], b["pub_total_unc"], float(dens[i, j])
        pull_now = (ours - pub) / sig
        if not np.isclose(pull_now, b["pull_pub"], rtol=1e-12, atol=0.0):
            raise ir.Refused(f"{name}: pull now {pull_now} is not proj5d's pull_pub {b['pull_pub']}")
        spread = float(np.sqrt(s2[i, j]) / area[i, j])
        out.append({"bin": name, "ours": ours, "imd": imd, "ours_plus_imd": ours + imd, "pub": pub,
                    "pub_total_unc": sig, "pub_total_unc_rel": sig / pub,
                    "rel_now": ours / pub - 1, "rel_with_imd": (ours + imd) / pub - 1,
                    "pull_now": pull_now, "pull_with_imd": (ours + imd - pub) / sig,
                    "imd_share": imd / (ours + imd), "imd_rows": int(n[i, j]),
                    "imd_weight_spread": spread, "imd_weight_spread_rel": spread / imd if imd else None,
                    "imd_spread_over_pub_unc": spread / sig,
                    "imd_n_eff": float(sw[i, j] ** 2 / sw2[i, j]) if sw2[i, j] else 0.0})
    return {"schema": "imd-validation-v1/1",
            "status": "RECORD ONLY: v1 weights (EVW5D central), central values; our v1 ensemble uncertainty NOT included",
            "pins": {"evw5d_weights_npz_sha256": a.weights_sha, "evw5d_constants_npz_sha256": a.constants_sha,
                     **{str(f.relative_to(HERE.parents[4])): ir.sha256_file(f)
                        for f in (READOUT / "imd_readout.py", READOUT / "imd-rows.txt",
                                  READOUT / "run-evw5d-central" / "imd-term.json", PROJ)}},
            "integral_cm2_per_nucleon": term["integral_cm2_per_nucleon"], "n_rows": term["n_rows"], "bins": out}


def table(res) -> str:
    head = (f"{'bin':30s} {'ours':>10s} {'IMD':>10s} {'ours+IMD':>10s} {'pub':>10s} {'rel now':>8s} {'rel+IMD':>8s} "
            f"{'pull now':>8s} {'pull+IMD':>8s} {'pub unc':>7s} {'IMD spread':>10s} {'spr/IMD':>7s} {'rows':>5s} {'n_eff':>6s}")
    lines = [res["status"], f"IMD integral {res['integral_cm2_per_nucleon']:.6e} cm^2/nucleon over {res['n_rows']} rows",
             "values in cm^2/(GeV/c)^2/nucleon; pull = (value - pub) / Ref. [7] total uncertainty ONLY", head]
    for r in res["bins"]:
        lines.append(f"{r['bin']:30s} {r['ours']:10.4e} {r['imd']:10.4e} {r['ours_plus_imd']:10.4e} {r['pub']:10.4e} "
                     f"{r['rel_now']:+8.4f} {r['rel_with_imd']:+8.4f} {r['pull_now']:+8.3f} {r['pull_with_imd']:+8.3f} "
                     f"{r['pub_total_unc_rel']:7.3f} {r['imd_weight_spread']:10.4e} {r['imd_weight_spread_rel']:7.4f} "
                     f"{r['imd_rows']:5d} {r['imd_n_eff']:6.1f}")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    for opt in ("--constants", "--constants-sha", "--evw5d", "--weights-sha", "--out"):
        ap.add_argument(opt, required=True)
    a = ap.parse_args(argv)
    out = Path(a.out)
    try:
        if out.exists():
            raise ir.Refused(f"{out} exists")
        res = run(a)
    except (ir.Refused, OSError, ValueError, KeyError) as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 3
    out.mkdir()
    (out / "validation.json").write_text(json.dumps(res, indent=1) + "\n")
    (out / "validation.txt").write_text(table(res))
    sys.stdout.write(table(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
