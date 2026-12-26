#!/usr/bin/env python3
"""Compares the unfolding programs' cross sections bin by bin, against limits fixed beforehand.

  compare.py pair A.json B.json --limit 1e-8      two outputs; ends with PASS or FAIL. For a standing test.
  compare.py all  --runs DIR --out NEW.json       every comparison of the rules, controls first.
The difference in a bin is (B - A) / A, with A the 2D driver, over the 205 reported bins. In the other bins both must
be zero, or the difference is recorded."""
from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def reported(st: dict) -> np.ndarray:
    c = st["cells"]
    cells = np.asarray(json.loads((HERE.parents[1] / c["path"]).read_text())[c["key"]], int)
    if cells.size != c["n"] or np.unique(cells).size != c["n"] or cells.min() < 0 or cells.max() > 223:
        raise RuntimeError("the list of reported bins is not the declared one")
    return cells


def with_events(cells, per_bin, most: int) -> tuple[np.ndarray, list]:
    """The reported bins that hold simulated events, and the names of the others; too many of those is an error."""
    n = np.asarray(per_bin)
    if n.shape != (224,):
        raise RuntimeError("the list of events per bin does not have 224 bins")
    out = [bin_name(int(c)) for c in cells[n[cells] == 0]]
    if len(out) > most:
        raise RuntimeError(f"{len(out)} reported bins hold no simulated event: {out}")
    return cells[n[cells] > 0], out


def rel(a, b, cells) -> np.ndarray:
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.shape != (224,) or b.shape != (224,):
        raise RuntimeError("an output does not have 224 bins")
    if not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):
        raise RuntimeError("an output holds a value that is not finite")
    if np.any(a[cells] <= 0):
        raise RuntimeError("the 2D driver gives zero in a reported bin")
    return (b[cells] - a[cells]) / a[cells]


def stat_errors(path: Path, want: str, cells) -> np.ndarray:
    """The 2D result's statistical uncertainty in the reported bins, in the cross section's units."""
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != want:
        raise RuntimeError("the statistical covariance is not the declared file")
    rows = list(csv.reader(raw.decode().splitlines()))
    ids = [int(x) for x in rows[0][1:]]
    v = np.array([[float(x) for x in r[1:]] for r in rows[1:]])
    if ids != [int(r[0]) for r in rows[1:]] or ids != [int(c) for c in cells] or v.shape != (len(ids), len(ids)):
        raise RuntimeError("the statistical covariance has other bins")
    d = np.diag(v)
    if not np.all(np.isfinite(d)) or np.any(d <= 0):
        raise RuntimeError("the statistical covariance has a variance that is not positive")
    return np.sqrt(d)


def bin_name(cell: int) -> str:
    return f"pT bin {cell // 16 + 1}, p_par bin {cell % 16 + 1}"


def size(d, cells, sigma=None) -> dict:
    i = int(np.argmax(np.abs(d)))
    out = {"mean_abs": float(np.mean(np.abs(d))), "median_abs": float(np.median(np.abs(d))), "mean": float(np.mean(d)),
           "largest": float(d[i]), "largest_in": bin_name(int(cells[i]))}
    if sigma is not None:
        q = np.abs(d) / sigma
        j = int(np.argmax(q))
        out["over_stat"] = {"mean": float(q.mean()), "median": float(np.median(q)), "largest": float(q[j]),
                            "largest_in": bin_name(int(cells[j]))}
    return out


def seed_scale(ds: list, cells) -> float:
    """Mean absolute difference between two seeds of the 2D driver, over all pairs and bins."""
    return float(np.mean([np.mean(np.abs(rel(x, y, cells))) for x, y in itertools.combinations(ds, 2)]))


def shift_scale(ds: list, cells) -> float:
    """Common shift of all bins between two seeds of the 2D driver: root mean square, over all pairs, of the mean signed
    difference."""
    return float(np.sqrt(np.mean([np.mean(rel(x, y, cells)) ** 2 for x, y in itertools.combinations(ds, 2)])))


def verdict(like_seeds: bool, s: dict, lim: dict) -> str:
    """like_seeds: both limits from the training's own spread are met."""
    q = s.get("over_stat")
    if q is None:
        return "not judged: statistical uncertainty not given"
    small = q["mean"] <= lim["small_mean"] and q["largest"] <= lim["small_max"]
    if like_seeds and small:
        return "same within the limits"
    if small:
        return "not the same, but small against the statistical uncertainty: the director decides"
    if like_seeds:
        return "like another seed, but not small against the statistical uncertainty: the director decides"
    return "different"


def empty_in_a_replica(pairs, cells, most: int) -> np.ndarray:
    """Which bins BOTH programs give as zero in a replica: it drew none of the bin's few simulated events."""
    out = np.any([(np.asarray(a, float)[cells] == 0) & (np.asarray(b, float)[cells] == 0) for a, b in pairs], axis=0)
    if out.sum() > most:
        raise RuntimeError(f"{int(out.sum())} reported bins are empty in a replica")
    return out


def compare_all(x: dict, st: dict, cells, stat=None) -> dict:
    """stat: the 2D result's statistical uncertainty in these bins, in the cross section's units."""
    lim, out = st["limits"], {}
    central = np.mean([np.asarray(x[f"D_s{s}"], float)[cells] for s in (42, 43, 44, 45)], axis=0)
    sigma = None if stat is None else np.asarray(stat) / central

    def exact(a, b):
        d = rel(x[a], x[b], cells)
        s = size(d, cells, sigma)
        s["limit"], s["ok"] = lim["exact"], bool(np.max(np.abs(d)) <= lim["exact"])
        return s

    again, other = exact("D_small_s42", "D_small_s42_again"), exact("D_small_s42", "D_small_s43")
    out["controls"] = {"same seed again": again, "another seed": other, "ok": again["ok"] and not other["ok"]}
    out["general"] = {k: exact(a, b) for k, a, b in (("central", "D_small_s42", "G_s42"),
                                                      ("weight", "D_small_weight", "G_weight"),
                                                      ("momentum", "D_small_momentum", "G_momentum"))}
    d4 = [x[f"D_s{s}"] for s in (42, 43, 44, 45)]
    f4 = [x[n] for n in ("F", "F_shift1", "F_shift2", "F_shift3")]     # F's seed changes nothing: shifts instead
    scale, common = seed_scale(d4, cells), shift_scale(d4, cells)
    seeds = [size(rel(a, b, cells), cells, sigma) for a, b in itertools.combinations(d4, 2)]
    out["seed_scale"] = {"mean_abs": scale, "limit": lim["seed_factor"] * scale, "common_shift": common, "pairs": seeds}

    def like_seed(pairs, spread, cells=cells, sigma=sigma, scale=scale, common=common):
        """spread: of the pairs' mean, for programs that differ like seeds, in units of a single pair's."""
        t = float(np.mean([np.mean(np.abs(rel(a, b, cells))) for a, b in pairs]))
        s = size(np.mean([rel(a, b, cells) for a, b in pairs], axis=0), cells, sigma)
        s = {"pairs": len(pairs), "mean_abs_of_pairs": t, "mean_over_pairs": s, "limit": lim["seed_factor"] * scale}
        s["common_shift"], s["common_limit"] = s["mean_over_pairs"]["mean"], lim["shift_factor"] * spread * common
        s["ok"] = bool(t <= s["limit"] and abs(s["common_shift"]) <= s["common_limit"])
        s["verdict"] = verdict(s["ok"], s["mean_over_pairs"], lim)
        return s

    boot = [(x[f"D_boot{b}"], x[f"F_boot{b}"]) for b in (1, 2)]
    seed2 = [(x[f"D_boot{b}"], x[f"D_boot{b}_s43"]) for b in (1, 2)]
    gone = empty_in_a_replica(boot + seed2, cells, st["cells"]["most_without_events"])
    kept, sig = cells[~gone], None if sigma is None else sigma[~gone]
    scatter = float(np.mean([np.mean(np.abs(rel(a, b, kept))) for a, b in seed2]))     # a replica trains on fewer events
    out["seed_scale"]["bootstrap"] = {"mean_abs": scatter, "limit": lim["seed_factor"] * scatter, "common_shift": common * scatter / scale,
                                      "pairs": [size(rel(a, b, kept), kept, sig) for a, b in seed2]}
    out["five_d"] = {"central": like_seed([(a, b) for a in d4 for b in f4], 0.5),
                     "bootstrap": like_seed(boot, 0.5 ** 0.5, kept, sig, scatter, common * scatter / scale),
                     "weight": like_seed([(x["D_weight"], x["F_weight"])], 1.0),
                     "momentum": like_seed([(x["D_momentum"], x["F_momentum"])], 1.0)}
    out["five_d"]["bootstrap"]["left out, no event drawn"] = [bin_name(int(c)) for c in cells[gone]]
    out["refinement size, 2D driver, 400/31 against 100/8"] = size(rel(x["D_s42"], x["D_small_s42"], cells), cells, sigma)
    out["statement"] = ("the controls failed: no comparison counts" if not out["controls"]["ok"] else {
        "general": "same" if all(v["ok"] for v in out["general"].values()) else "not the same: look for the cause",
        "five_d": {k: v["verdict"] for k, v in out["five_d"].items()}})
    return out


def lost_events(info: dict, x: dict, cells, stat, limit: float) -> dict:
    """Events without a true value in a variable: their share per bin, and against the statistical uncertainty."""
    share = np.asarray(info["share_per_bin"], float)
    if share.shape != (224,):
        raise RuntimeError("the shares do not have 224 bins")
    central = np.mean([np.asarray(x[f"D_s{s}"], float)[cells] for s in (42, 43, 44, 45)], axis=0)
    s = size(share[cells], cells, np.asarray(stat) / central)
    return {"events": info["events"], "selected": info["selected"], "share_of_all": info["share_of_all"], "per_bin": s,
            "limit_over_stat": limit, "ok": bool(s["over_stat"]["largest"] <= limit)}


def load(path: Path, settings_sha=None) -> list:
    r = json.loads(path.read_text())
    if r.get("schema") != "one-program-run/1" or (settings_sha and r["settings_sha256"] != settings_sha):
        raise RuntimeError(f"{path.name} is not an output made with these settings")
    return r["xsec"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--settings", type=Path, default=HERE / "settings.json")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pair")
    p.add_argument("a", type=Path)
    p.add_argument("b", type=Path)
    p.add_argument("--limit", type=float, default=None, help="default: the settings' exact limit")
    p.add_argument("--sim", type=Path, default=None, help="leave out, and name, the bins without a simulated event")
    p.add_argument("--most-empty", type=int, default=None, help="default: the settings' number")
    q = sub.add_parser("all")
    q.add_argument("--runs", type=Path, required=True)
    q.add_argument("--sim", type=Path, required=True)
    q.add_argument("--stat", type=Path, required=True, help="the 2D result's statistical covariance (csv)")
    q.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    st = json.loads(a.settings.read_text())
    cells = reported(st)
    if a.cmd == "pair":                                   # exit code 0 means PASS and nothing else
        limit = st["limits"]["exact"] if a.limit is None else a.limit
        try:
            if a.sim is not None:
                n = json.loads((a.sim / "sim.json").read_text())["events_per_bin"]
                most = st["cells"]["most_without_events"] if a.most_empty is None else a.most_empty
                cells, empty = with_events(cells, n, most)
                print(f"{cells.size} bins compared; without a simulated event: {', '.join(empty) or 'none'}")
            d = rel(load(a.a), load(a.b), cells)
        except (RuntimeError, OSError, ValueError, KeyError, TypeError) as e:
            print(f"no comparison: {type(e).__name__}: {e}\nFAIL")
            return 1
        s = size(d, cells)
        ok = bool(np.max(np.abs(d)) <= limit)
        print(json.dumps(s))
        print(f"largest relative difference {s['largest']:.3e} in {s['largest_in']}; limit {limit:g}")
        print("PASS" if ok else "FAIL")
        return 0 if ok else 1
    if a.out.exists():
        print(f"STOP: {a.out} exists", file=sys.stderr)
        return 3
    from programs import sha256
    sha = sha256(a.settings)
    x = {n: load(a.runs / f"{n}.json", sha) for n in st["runs"]}
    stat = stat_errors(a.stat, st["stat"]["content_sha256"], cells)
    info = json.loads((a.sim / "sim.json").read_text())
    if info["settings_sha256"] != sha:
        raise RuntimeError("the simulated files were made with other settings")
    used, empty = with_events(cells, info["events_per_bin"], st["cells"]["most_without_events"])
    stat = stat[np.isin(cells, used)]
    res = compare_all(x, st, used, stat)
    res["reported bins without a simulated event, left out"] = empty
    res["events without a true value"] = lost_events(info["without_a_true_value"], x, used, stat, st["limits"]["lost_events"])
    outside = np.setdiff1d(np.arange(224), cells)
    res["outside the reported bins, not zero"] = {n: int(np.count_nonzero(np.asarray(v)[outside])) for n, v in x.items()}
    a.out.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res["statement"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
