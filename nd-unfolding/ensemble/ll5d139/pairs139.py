#!/usr/bin/env python3
"""Amendment 4 to LL5D-139: the joint tests of E_avail with q3 and of E_avail with W at 139.57 MeV, with 2,000 statistical replicas per tune.

    pairs139.py <files> --hadronic-readout F --hadronic-bins F (each with its --expect-...-sha256 H) --amendment F --expect-amendment-sha256 H --out NEW_DIR

<files> are those of joint205_139.py, with the same three groups of members (first, own, new); --hadronic-readout and --hadronic-bins are what hadronic139.py
wrote for the group ``own``: the bound result with 50 replicas. It runs once, after the class check of the new replicas.

Nothing is new here but the two tests' covariance: definitions, conditions and limits are HADRONIC-COV-135's (v2_covcmp.py, v2_hadronic_cov.py, sigma_units.py,
replica_noise.py, unchanged), the seeds reading D's, the files' checks joint205_139.py's. Beside the two tests, with no verdict: E_avail, q3 and W again, and
every single bin, with 2,000 replicas next to 50.

Controls, each a STOP with nothing written: 1 to 3 in the readers; 4, with 50 replicas these functions give back hadronic139.py's counts and sigmas; 5, planted
shortfalls. OUTPUT ONLY AT THE VERY END: one new folder with ``pairs.json``, ``bins.tsv`` and ``record.json``. Standard output has checksums only.

MEASURES, when run: a joint count per pair and tune. CANNOT AUTHORIZE: a change to an error bar, a central value or a bound verdict, or a sentence in the note.
Exit: 0 written, 3 STOP.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import bind139  # noqa: E402
import ens_ll5d_139 as e139  # noqa: E402
import hadronic139 as had  # noqa: E402
import joint205_139 as j205  # noqa: E402
import read139  # noqa: E402
from read139 import need  # noqa: E402

SCHEMA = "ll5d139-pairs/1"
RC_STOP = 3
N_VECTORS = 2_000_000
TESTS = {"pairs": 5, "single": 3}                                   # the divisors of the joint limits: HADRONIC-COV-135's, and reading D's
#: the first column of HADRONIC-COV-135's table of permitted statements, word for word (a test compares them)
ROWS = ("no bin low, joint low", "some bins low, joint not low", "some bins low, joint low", "nothing low", "no joint test")
COLUMNS = ("sigma", "covered", "target_used")


def programs() -> SimpleNamespace:
    """hadronic139's programs, with its bins in the place where joint205_139's reader looks for the muon step's."""
    p = had.programs()
    p.reader = SimpleNamespace(v=p.v, run=SimpleNamespace(**{**vars(p.run), "Place": lambda cells, definition: had.Place(cells, definition, p)}))
    return p


def limits(p) -> dict:
    return {k: p.h.family_limits(joint_tests=n) for k, n in TESTS.items()}


def limit_of(s: str, lim: dict, p) -> float:
    return lim["pairs" if s in p.h.PAIRS else "single"]["joint"]


def bound_result(a) -> tuple[dict, list[dict]]:
    """hadronic139.py's output for the group that decides, at its checksums."""
    d = json.loads(read139.pinned(a.hadronic_readout, a.expect_hadronic_readout_sha256))
    need((d.get("schema"), d.get("definition")) == ("ll5d139-hadronic/1", "139"), "not reading D's readout")
    head, *rows = [x.split("\t") for x in read139.pinned(a.hadronic_bins, a.expect_hadronic_bins_sha256).decode().splitlines()]
    return d["facts"], [dict(zip(head, r, strict=True)) for r in rows]


# ------------------------------------------------------------------------------------------------------ the measurement

def experiments(t: str, s: str, use, at: dict, w: dict, m: dict, v) -> dict:
    """The 300 of one tune in the tested bins, as hadronic139.rebuilt forms them."""
    names = [f"ll5d_{t}_toy_all_{x}" for x in m["ll5d"].TOY_SEEDS[t]]
    raw, T = (np.array([w["got"][n][k][s][use] for n in names]) for k in ("X", "T"))
    need((T.mean(axis=0) > 0).all(), f"{t}: a truth that is not positive in a tested bin")
    return {"T": T, "after": v.after_the_steps(raw, [w["got"][n]["draw"] for n in names], at["shifts"])}


def rebuilt(t: str, s: str, use, replicas, w: dict, m: dict, p) -> dict:
    """One spectrum at one tune with these replicas, in units of each bin's sigma (LL5D-139's Amendment 3)."""
    at = j205.covariance(t, "own", replicas, s, use, w, m, p.v)
    u, e = p.units.in_sigma(at), experiments(t, s, use, at, w, m, p.v)
    return {"at": u, "conditioning": p.units.conditioning(at, at["n_stat"]), "of": len(e["T"]), "sigma": u["sigma"] / e["T"].mean(axis=0), "errors": (e["after"] - e["T"]) / u["sigma"]}


def counted(x: dict, joint: bool, p) -> dict:
    return {**x, "covered": p.v.counts(x["errors"], x["at"]["C"], joint)}


def control4(t: str, s: str, x: dict, told: dict, rows: list[dict]) -> None:
    """With the 50 old replicas: every count and sigma of reading D, and its joint count where it has one."""
    mine = [r for r in rows if r["spectrum"] == s and r["state"] == "tested"]
    need(len(mine) == len(x["sigma"]) and [int(r[f"{t}_covered"]) for r in mine] == x["covered"]["bins"].tolist() and
         np.allclose([float(r[f"{t}_sigma"]) for r in mine], x["sigma"], rtol=1e-9, atol=0), f"control 4: {t}: {s}: these functions don't give reading D's bins")
    j = told[s]["tunes"][t]["joint"]
    need((None if j is None else j["covered"]) == x["covered"]["joint"], f"control 4: {t}: {s}: these functions don't give reading D's joint count")


def one_spectrum(i: int, s: str, w: dict, lists: dict, told: dict, rows: list[dict], lim: dict, m: dict, p) -> dict:
    v, h, old = p.v, p.h, m["ll5d_b"].STAT_REPLICAS
    b = h.tested(s, lists[s], [w["got"][n]["X"][s] for n in ("data_b-_j-", *(f"ll5d_{t}_central_T" for t in v.TUNES))])
    use, limit, bins_at = b["use"], limit_of(s, lim, p), lim["pairs"]["bins"][s]
    before = {t: counted(rebuilt(t, s, use, old, w, m, p), told[s]["tunes"][t]["joint"] is not None, p) for t in v.TUNES}
    for t in v.TUNES:
        control4(t, s, before[t], told, rows)
    new = {t: rebuilt(t, s, use, range(1, j205.N_ALL + 1), w, m, p) for t in v.TUNES}
    joint = bool(b["joint_allowed"] and all(x["conditioning"]["holds"] for x in new.values()))      # HADRONIC-COV-135, section 2: at both tunes
    out = {"bins": b, "tunes": {}, "sigma_50": {t: x["sigma"] for t, x in before.items()}, "covered_50": {t: x["covered"]["bins"] for t, x in before.items()}}
    for t in v.TUNES:
        x = counted(new[t], joint, p)
        q = v.targets(x["at"], had.SEEDS[t][i], joint, N_VECTORS)
        low_bins = [h.low_count(y, bins_at) for y in q["bins_used"]]
        k = h.low_count(q["joint_used"], limit) if joint else None
        noise = p.noise(x["at"], had.NOISE_SEEDS[t][i], low_bins, k)
        c = x["covered"]["joint"]
        out["tunes"][t] = {**{y: x[y] for y in ("conditioning", "of", "sigma")}, "covered": x["covered"]["bins"], "target_used": q["bins_used"], "joint": None if not joint else {
            "covered": c, "of": x["of"], "target": q["joint"], "target_used": q["joint_used"], "probability": v.low_probability(c, q["joint_used"]), "limit": limit,
            "largest_low_count": k, "low": bool(c <= k), "chance_low_without_noise": noise["joint_without"], "chance_low_with_noise": noise["joint_with"],
            "seeds": {"target": q["seed"], "noise": noise["seed"]}, "replicas": x["at"]["n_stat"]}}
    return out


def outcome(tunes: dict) -> str:
    says = [x["joint"] and x["joint"]["low"] for x in tunes.values()]
    return "not evaluated" if None in says else "low" if any(says) else "not low"


def row(bins_low: bool, joint: str) -> str:
    """Which row of HADRONIC-COV-135's table applies to a pair, with the bound result for its single bins."""
    if joint == "not evaluated":
        return ROWS[4]
    return (ROWS[2] if bins_low else ROWS[0]) if joint == "low" else ROWS[1] if bins_low else ROWS[3]


def differences(s: str, told: dict, r: dict) -> list[str]:
    """The tunes at which the joint test of a single spectrum comes out differently with 2,000 replicas. The verdict stays the bound one."""
    said = lambda j: "not evaluated" if j is None else "low" if j["low"] else "not low"  # noqa: E731
    return [t for t, x in r["tunes"].items() if said(x["joint"]) != said(told[s]["tunes"][t]["joint"])]


def controls5(lim: dict, p) -> dict:
    return {k: p.h.control6(x) for k, x in lim.items()}


def why_not(r: dict) -> str | None:
    if not r["bins"]["joint_allowed"]:
        return "a tested bin's central value is not positive at a tune or on data"
    fails = [t for t, x in r["tunes"].items() if not x["conditioning"]["holds"]]
    return f"a condition on the matrix fails at {' and '.join(fails)}" if fails else None


def table(res: dict, p) -> str:
    """Every bin with both covariances. The verdict of a single bin is reading D's, and isn't repeated here."""
    lines = ["\t".join(["spectrum", "bin", "name", "state", *(f"{t}_{c}" for t in p.v.TUNES for c in (*(f"{x}_2000" for x in COLUMNS), "sigma_50", "covered_50", "of"))])]
    for s, r in res.items():
        b, at = r["bins"], 0
        for i in range(p.h.N_BINS[s]):
            line = [s, i, had.bin_name(s, i, p)]
            if b["use"][i]:
                line.append("tested")
                for t in p.v.TUNES:
                    x = r["tunes"][t]
                    line += [repr(float(x["sigma"][at])), int(x["covered"][at]), repr(float(x["target_used"][at])), repr(float(r["sigma_50"][t][at])), int(r["covered_50"][t][at]), x["of"]]
                at += 1
            else:
                line += ["empty" if i in b["empty"] else "not evaluated"] + ["-"] * (6 * len(p.v.TUNES))
            lines.append("\t".join(map(str, line)))
    return "\n".join(lines) + "\n"


def compute(a, m: dict, p) -> tuple[dict, dict, str]:
    lim = limits(p)
    controls = {"5": controls5(lim, p)}
    read139.pinned(a.amendment, a.expect_amendment_sha256)
    files = p.run.Files()
    files.raw(p.v.REPO / had.PINS["amendment 3"][0], had.PINS["amendment 3"][1], "amendment 3")
    lists = had.empty_lists(files, p)
    told, rows = bound_result(a)
    w = j205.load(a, m, p.reader, toys=True)
    got = w["got"]
    controls |= {"3_resum_max_rel": w["resum"], "3_sums_max_rel": max(g[k]["sums"] for g in got.values() for k in ("X", "T") if k in g), "2_existing_replicas_equal": j205.N_CONTROLS,
                 "projection_max_rel": had.committed_centrals(got["data_b-_j-"]["X"], files, p), "lateral_signs": w["signs"]}
    res = {s: one_spectrum(i, s, w, lists, told, rows, lim, m, p) for i, s in enumerate(p.h.SPECTRA)}
    controls["4"] = "with 50 replicas, equal to reading D in every tested bin and joint count"
    say = lambda s, **more: {"tested": int(res[s]["bins"]["use"].sum()), "joint": outcome(res[s]["tunes"]), "not_evaluated_because": why_not(res[s]),  # noqa: E731
                             "tunes": {t: {"joint": x["joint"], "conditioning": x["conditioning"]} for t, x in res[s]["tunes"].items()}, **more}
    pairs = {s: say(s, bins_low_in_reading_d=[x["bin"] for x in told[s]["low_bins"]], row=row(bool(told[s]["low_bins"]), outcome(res[s]["tunes"]))) for s in p.h.PAIRS}
    single = {s: say(s, bound_with_50={t: told[s]["tunes"][t]["joint"] for t in p.v.TUNES}, differs_at=differences(s, told, res[s])) for s in p.h.SINGLE}
    doc = {"pairs": pairs, "beside_no_verdict": single, "limits": {k: x["joint"] for k, x in lim.items()}, "vectors": N_VECTORS, "replicas": j205.N_ALL,
           "sensitivity_true_60_58_55": [0.66, 0.87, 0.98], "by_hand": "whether the row for a difference between 135 and 139.57 MeV applies",
           "tested_covariance": "2,000 statistical replicas, without the added fluctuation, detector-response and run-period terms; not the printed one", "controls": controls}
    return doc, {**w["seen"], **files.seen}, table(res, p)


# --------------------------------------------------------------------------------------------------------------- main

def parse(argv) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="pairs139.py", allow_abbrev=False)
    for k in ("producer-repo", "root", "assembly", "out", *(f"{g}-{d}" for g in ("first", "own", "new") for d in ("unfolds", "unions"))):
        p.add_argument(f"--{k}", type=Path, required=True)
    p.add_argument("--pins", type=Path, default=bind139.PINS)
    p.add_argument("--expect-pins-sha256", required=True)
    for k in (*j205.SHARED, "hadronic-readout", "hadronic-bins", "amendment"):
        p.add_argument(f"--{k}", type=Path, required=True)
        p.add_argument(f"--expect-{k}-sha256", required=True)
    return p.parse_args(argv)


def run(a) -> dict[str, str]:
    """Everything, then the output: all files or none."""
    need(not a.out.exists() and a.out.parent.is_dir(), f"{a.out.name} exists, or its folder does not")
    pins = bind139.read_pins(a.pins)
    need(pins["sha256"] == a.expect_pins_sha256, f"{a.pins.name} is not the pins file given")
    bind139.require(pins, bind139.NEEDS["muon"])                    # before any producer import
    proof = e139.class_proof(a.producer_repo)
    mods, before = e139.load(a.producer_repo)
    p = programs()
    code = p.run.code_record()                                      # from a clean checkout, and before a value is read
    with bind139.bound("muon", pins) as binding:
        doc, seen, tsv = compute(a, bind139.modules(), p)
    after = e139.loaded(mods)
    need(before["pass"] and after["pass"], "a loaded module is not the producer checkout's own")
    dump = lambda d: json.dumps(p.run.plain(d), indent=1, sort_keys=True, allow_nan=False) + "\n"  # noqa: E731
    texts = {"bins.tsv": tsv, "pairs.json": dump({"schema": SCHEMA, "definition": "139", "amendment_sha256": a.expect_amendment_sha256, "classes_sha256": j205.classes(a),
                                                  "reading_d_sha256": {k: getattr(a, f"expect_hadronic_{k}_sha256") for k in ("readout", "bins")}, **doc})}
    texts["record.json"] = dump({"schema": f"{SCHEMA}-record", "inputs_sha256": seen, "binding": binding, "proof": proof, "loaded_before": before, "loaded_after": after,
                                 **code, "numpy": np.__version__, "outputs_sha256": {k: p.run.sha(x.encode()) for k, x in texts.items()}})
    return p.had.write(a.out, texts)


def main(argv=None) -> int:
    a = parse(argv)
    try:
        out = run(a)
    except (Exception, SystemExit) as x:
        print(had.stop_line(x), flush=True)
        return RC_STOP
    for k, x in out.items():
        print(f"{x}  {k}")
    print("LL5D139-PAIRS written: the values are only in the files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
