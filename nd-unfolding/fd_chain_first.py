"""The readouts the C_PL and V_F chains reproduce, made for the first time under a new profile (fd_chain_profile.py).

Each chain starts by making its committed "old" readouts again and stops unless it gets them back. For version 1 other runs
had made those. This makes them for a new profile, with the chains' own tools, argument lists and time limits:

* ``without``  what fd_cpl_addition's chain reproduces: Stage G, G-DIAG, G-FOLLOWUP, G-SENS2, the flux bootstrap, the data
               product, the deposit candidate and the figures, with C_resp and without C_PL5D.
* ``ch``       what fd_vf_addition's chain reproduces besides the C_PL chain's own files: the five readouts on the CH
               prediction set, with C_PL5D and without it, and the figures with it. It needs the C_PL chain's block and data
               product committed.

Each step is pinned to the file the step before it wrote (C), and Stage G's error bars must be sqrt(diag) of the covariance
of its arm (S). Run only by fd_chain_profile.py, which sets every upstream value. No chain's control runs here: the chain
that reproduces these files, from the profile that names them by digest, is their check."""
from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
from pathlib import Path

import numpy as np

import fd_cpl_addition as A
import fd_vf_addition as V
import fd_gencmp_e as E


def readouts(c, arm: str, xb: list, base: dict) -> tuple[dict, dict]:
    """The five readouts of one arm, each on the ones before it; their paths and sha256."""
    W = c.p.BA / arm / "readout"
    W.mkdir(parents=True)
    out, H = {k: W / Path(A.COMMITTED[k][0]).name for k in V.E_STEPS}, {}
    block = xb[xb.index("--extra-block-sha256") + 1]
    for k in V.E_STEPS:
        c.run(k, arm, A.TOOLS[k], A.step_argv(c.p, k, xb, xb, out, out[k], "with"), [out[k]], A.TIMEOUT[k],
              pins=E.step_pins(k, H, base))
        H[k] = A.sha256(out[k])
        r = V.load_strict(out[k].read_bytes())
        ins, xbr = r.get("inputs_sha256", {}), r.get("extra_block") or {}
        have = {"block": [v for v in (xbr.get("sha256"), ins.get("extra_block")) if v is not None],
                "upstream": {f: ins.get(f) for f in A.UPSTREAM.get(k, {})}}
        c.check(f"C {arm} {k}: it names its block's sha256, and each upstream readout's as written",
                bool(have["block"]) and set(have["block"]) == {block}
                and have["upstream"] == {f: H[u] for f, u in A.UPSTREAM.get(k, {}).items()}, have)
    return out, H


def figures(c, arm: str, xb: list, out: dict, H: dict, omit: dict, extra=()) -> None:
    """The three figures and their check, without F0b, or nothing when the profile leaves the figures out."""
    if "figures" in omit:
        return
    fig = c.p.BA / arm / "figures"
    FG = importlib.import_module("fd_g_figures")
    c.run("figures", arm, "fd_g_figures", [*A.step_argv(c.p, "figures", xb, xb, out, fig, "without"), *extra],
          [fig / f"{n}{e}" for n in A.FIG_NAMES for e in (".pdf", ".json")], 75,
          pins={"definition": FG.PINS["definition"], **{f"{k}_readout": H[k] for k in V.E_STEPS if k != "flux_boot"}})
    c.run("figures_check", arm, V.CLI_ONLY, [*A.step_argv(c.p, "figures_check", xb, xb, out, fig, "with"),
                                             *[x for x in extra if x in ("--prediction-set", "gencmp-chdefs")]], [], 75, pins={})
    A.write_atomic(c.p.BA / arm / "figures.sha256",
                   "".join(f"{A.sha256(q)}  {q.name}\n" for q in sorted(fig.iterdir())).encode())


def without(a, BA: Path, omit: dict) -> list:
    p = A.Paths(V.DEPLOY, a.scratch.resolve(), BA)
    c, arm = V.Chain(p, BA / "chain.json", []), "without"
    xb = A.extra(p.cresp, A.PINS["cresp_npz"], "C_resp", "C_resp")
    out, H = readouts(c, arm, xb, {})
    DP = importlib.import_module("fd_data_product")
    dp, dep = BA / arm / "data-product" / "fd_data_product.json", BA / arm / "deposit-candidate"
    c.run("data_product", arm, "fd_data_product", A.step_argv(p, "data_product", xb, xb, out, dp.parent, "without"), [dp], 75,
          pins={**DP.PINS, "g_readout": H["g"]})
    d = V.load_strict(dp.read_bytes())
    V.check_s(c, arm, out["g"], None, {"f": np.array(d["f"]), V.WITHOUT_F: np.array(d["matrices"][A.WITHOUT])}, "nopl")
    pins, up = {"data_product": A.sha256(dp), "g_readout": H["g"]}, {**out, "data_product": dp}
    c.run("deposit_build", arm, "fd_deposit_candidate", A.step_argv(p, "deposit_build", xb, xb, up, dep, "without"),
          [dep / n for n in (*V.DC.FILES, V.DC.REFERENCE)], 75, pins=pins)
    c.run("deposit_check", arm, "fd_deposit_candidate", A.step_argv(p, "deposit_check", xb, xb, up, dep, "without"),
          [dep / "deposit.json"], 75, pins=pins)
    figures(c, arm, xb, out, H, omit)
    return c.steps


def ch(a, BA: Path, omit: dict) -> list:
    D, run_e, pf = V.DEPLOY, a.run_e.resolve(), BA / "pins" / "predictions-chdefs.json"
    p = E.Paths(D, BA, run_e, "chdefs")
    c = V.Chain(p, BA / "chain.json", [], pf)
    c.check("C chdefs: the predictions' manifest is the profile's", A.sha256(p.s5p_sums) == V.CHDEFS_SUMS, str(p.s5p_sums))
    A.write_atomic(pf, (json.dumps(E.load_chdefs(run_e / "pred"), indent=1) + "\n").encode())
    d = V.load_strict((D / V.SOURCES["data_product_cpl"]).read_bytes())      # the driver stops here unless it is the profile's bytes
    blk = {"f": np.array(d["f"]), V.REPORTED_F: np.array(d["matrices"][A.REPORTED]), V.WITHOUT_F: np.array(d["matrices"][A.WITHOUT])}
    for side in ("with", "nopl"):
        xb = V.arm_flags(p, f"old-{side}", {})
        out, H = readouts(c, side, xb, {"s5p_sums": V.CHDEFS_SUMS})
        V.check_s(c, f"chdefs {side}", out["g"], None, blk, side)
        if side == "with":
            figures(c, side, xb, out, H, omit, ("--reported-block-name", A.NAME, "--prediction-set", "gencmp-chdefs"))
    return c.steps


def main(argv, omit: dict) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, f in (("without", "--scratch"), ("ch", "--run-e")):
        s = sub.add_parser(name)
        s.add_argument("--run-dir", type=Path, required=True)
        s.add_argument(f, type=Path, required=True)
    a = ap.parse_args(argv)
    BA = a.run_dir.resolve()
    try:
        A.report("C", "the profile leaves F0b and F1 out: this run doesn't make them, and draws the figures without F0b", "f0b" in omit)
        A.report("C", f"{BA} is empty or not there (no overwrite)", not BA.exists() or not any(BA.iterdir()))
        for d in ("logs", "pins", "mpl", "tmp"):
            (BA / d).mkdir(parents=True)
        os.environ["MPLCONFIGDIR"], os.environ["TMPDIR"] = str(BA / "mpl"), str(BA / "tmp")   # before any figure import
        steps = {"without": without, "ch": ch}[a.cmd](a, BA, omit)
    except V.Stop as e:
        print(f"[STOP] {e}", file=sys.stderr, flush=True)
        return 1
    print(f"[first] done: {len(steps)} records in {BA / 'chain.json'}", flush=True)
    return 0
