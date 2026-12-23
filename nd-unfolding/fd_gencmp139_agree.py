#!/usr/bin/env python3
"""gnat's agreement test at DEF 139, and nothing else: does native NuWro on CH agree with carbon plus hydrogen? (DIR-RULING-GNAT-AGREE-1222)

    fd_gencmp139_agree.py --carbon <gencmp139 PW dir> --hydrogen <gencmpH139 PW dir> --native <gencmpN139 PW dir> --out FILE
                          [--carbon-135 <dir with the 135 rebuild's nuwro_C12_ana_s*.npz>]

The rule is fd_gencmp.py's native_rule, unchanged: z per cell from the two predictions and their statistical errors, on Table IV's 16 cells;
"agree" needs sum z^2 < 32.0 and no |z| > 3.5. Both declared routes: the generator definitions (primary) and the analysis definitions.

NO MEASURED VALUE ENTERS. fd_gencmp's result(), chi2_pair() and its compare() are disabled while this runs, and it opens only the cell
definition, the predictions, their jobs' digest lists and the committed 135 records. It prints and writes z, sum z^2, the largest |z| and
agree, never an integrated prediction.

It first reproduces the committed 135 answer (fd/gencmp/readout/native.json); if a route is not reproduced, it stops before 139 (exit 3).
The analysis route at 135 needs five carbon arrays from the 135 rebuild. Without --carbon-135 the output says NOT REPRODUCED for it.
At 139 every array is checked against its own job's out.sha256, whose digest is pinned here.
MEASURES: arithmetic. CANNOT AUTHORIZE: a claim, paper text, or a choice of prediction: the paper uses the combination in every outcome.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parent
if str(ND) not in sys.path:
    sys.path.append(str(ND))
import fd_gencmp as G  # noqa: E402
import fd_gencmp139 as W  # noqa: E402
import fd_gencmp_kin as K  # noqa: E402

RO = G.FD / "fd/gencmp/readout"
RECORD, REBUILD_B = RO / "native.json", RO / "rebuild_b.json"
NUWRO_135_SHA = "63dbfa4096aa338da078fd74c1d6e477b17f8836764cbd08536b9f005c05fb04"      # the digest native.json records
LISTS = {"carbon": "b2d687993a4d52a9454fb3d9754b7ab23689a974c3f3001b6db1b553faadec8c",       # each job's out.sha256, from its fetch
         "hydrogen": "9b100ba38b4197e52d47816e58c9fb3d8df029b629fbb83044867fef6a9f7233",
         "native": "826959222a5f2f5aaa50eb32cac801e34ffda269bbfb7375b58b845aa37ea3b9"}
ANA = [f"ana_s{s}" for s in K.SEEDS]
TOL_Z = 1e-9
ROUTES = ("generator_definitions", "analysis_definitions")


class Failed(Exception):
    pass


def refused(*_a, **_k):
    raise Failed("this script reads no measured value")


class Files:
    """Every array file, read once and checked against its digest."""

    def __init__(self):
        self.record = {}

    def bytes(self, path, want):
        b = Path(path).read_bytes()
        got = hashlib.sha256(b).hexdigest()
        if got != want:
            raise Failed(f"{path} is not the file its record names")
        self.record[str(path)] = got
        return b

    def job(self, which, pw):
        rows = (ln.split("  ", 1) for ln in self.bytes(pw / "out.sha256", LISTS[which]).decode().splitlines())
        return {p.removeprefix("out/"): (pw / "out" / p.removeprefix("out/"), s) for s, p in rows}

    def arrays(self, path, want, x="xsec_flat", v="sumw2_flat"):
        with np.load(io.BytesIO(self.bytes(path, want)), allow_pickle=False) as z:
            return np.asarray(z[x], float), np.asarray(z[v], float)


def mean(pairs):
    """fd_gencmp.seed_mean on arrays already read."""
    return np.mean([x for x, _ in pairs], axis=0), np.mean([v for _, v in pairs], axis=0)


def rule(U, combination, native):
    a, b = (G.integrate(U, *p, G.ALL_CELLS) for p in (combination, native))
    return G.native_rule(*a, *b, G.ALL_CELLS)


def reproduced(got, want, route):
    if got["agree"] != want["agree"] or not np.allclose(got["z"], want["z"], rtol=0, atol=TOL_Z):
        raise Failed(f"135, {route}: the committed answer is not reproduced")
    return {"reproduced": True, **got}


def answers(a, files) -> dict:
    U = G.cell_matrix()
    lists = {k: files.job(k, getattr(a, k)) for k in LISTS}
    get = lambda job, name: files.arrays(*lists[job][name])  # noqa: E731
    want = json.loads(RECORD.read_text())
    out = {"135": {}, "139": {}}
    d, h, n = "135", "h135", "n135"
    out[d][ROUTES[0]] = reproduced(rule(U, files.arrays(G.NUWRO_NPZ, NUWRO_135_SHA, "xsec_CH", "sumw2_CH"), get("native", f"{n}/nuwro_CHnative_gen.npz")),
                                   want[ROUTES[0]]["rule"], ROUTES[0])
    pins = json.loads(REBUILD_B.read_text())["outputs"]
    need = [f"nuwro_C12_{v}" for v in ANA]
    gone = need if a.carbon_135 is None else [x for x in need if not (a.carbon_135 / f"{x}.npz").is_file()]
    if gone:
        out[d][ROUTES[1]] = {"reproduced": False, "why": "NOT REPRODUCED: the 135 carbon arrays are not available", "missing": gone}
    else:
        c = mean([files.arrays(a.carbon_135 / f"{x}.npz", pins[x]["sha256"]) for x in need])
        out[d][ROUTES[1]] = reproduced(rule(U, G.combine(*c, *mean([get("hydrogen", f"{h}/nuwro_H_{v}.npz") for v in ANA])),
                                            mean([get("native", f"{n}/nuwro_CHnative_{v}.npz") for v in ANA])), want[ROUTES[1]]["rule"], ROUTES[1])
    d, h, n = "139", "h139", "n139"
    out[d][ROUTES[0]] = rule(U, G.combine(*get("carbon", "nuwro_C12_gen.npz"), *get("hydrogen", f"{h}/nuwro_H_gen.npz")),
                             get("native", f"{n}/nuwro_CHnative_gen.npz"))
    out[d][ROUTES[1]] = rule(U, G.combine(*mean([get("carbon", f"nuwro_C12_{v}.npz") for v in ANA]), *mean([get("hydrogen", f"{h}/nuwro_H_{v}.npz") for v in ANA])),
                             mean([get("native", f"{n}/nuwro_CHnative_{v}.npz") for v in ANA]))
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    for k in (*LISTS, "out"):
        p.add_argument(f"--{k}", type=Path, required=True)
    p.add_argument("--carbon-135", type=Path)
    a = p.parse_args(argv)
    if a.out.exists():
        raise SystemExit(f"STOP {a.out} exists")
    files, keep = Files(), (G.result, G.chi2_pair, G.fg.compare)
    G.result = G.chi2_pair = G.fg.compare = refused
    try:
        ans = answers(a, files)
    except Failed as e:
        print(f"STOP {e}")
        return 3
    finally:
        G.result, G.chi2_pair, G.fg.compare = keep
    out = {"schema": "fd-gencmp139-agree/1", "label": "PRELIMINARY (not released); no measured value enters", "primary": ROUTES[0],
           "agree": ans["139"][ROUTES[0]]["agree"], "answers": ans, "at_139": W.AT_139_NATIVE,
           "cells": "Table IV's 16 cells, R00-R15, in order", "inputs": files.record, "script_sha256": W.sha(__file__), "numpy": np.__version__}
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    for d, routes in ans.items():
        for r, v in routes.items():
            if "z" not in v:
                print(f"{d} {r}: {v['why']}: {v['missing']}")
                continue
            print(f"{d} {r}{' (reproduced)' if d == '135' else ''}: agree {v['agree']}; sum z^2 {v['sum_z2']:.2f}, largest |z| {v['max_abs_z']:.2f}")
            print("   z " + " ".join(f"{x:+.2f}" for x in v["z"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
