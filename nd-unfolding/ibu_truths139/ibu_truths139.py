#!/usr/bin/env python3
"""Binned IBU on simulated data with a known truth, in the sixteen cells, at 139.57 MeV. Rules: docs/orchestration/state/ibu-truths139-20261225/RULES.md

    python3 -B ibu_truths139/ibu_truths139.py unfold   --npz of_inputs_5d_v2.npz --bkg bkg_dump.npz --out NEW.npz
    python3 -B ibu_truths139/ibu_truths139.py check135 --npz of_inputs_5d.npz    --bkg bkg_dump.npz --out NEW.json
    python3 -B ibu_truths139/ibu_truths139.py truths   --mine NEW.npz --half-dir DIR [--tilt FILE --tilt-sha256 H]
    python3 -B ibu_truths139/ibu_truths139.py read     --mine NEW.npz --half-dir DIR [--tilt FILE] --without F --with F --shifts F --bound BOUND.md --out NEW.json

unfold    makes each noise-free experiment as s5p_nullexp.build does (one half of the simulation as data, the other half for the unfolding) and unfolds it with
          ref_g1_139's IBU. It opens no file of OmniFold and prints no result.
check135  the same code on the 135 MeV files, for the prior and the q3 tilt at split 991000, against the committed readout of November (FD-PRR).
truths    compares each experiment with OmniFold's file: the true cross section, and the sums of the simulated data. Prints "equal bit by bit", "equal to 1e-12" or "not equal".
read      the readings of the rules. Only with the director's line in BOUND.md, which names the file that unfold wrote.

SIMULATION ONLY. The event file also holds the real data (``measured``, ``measured_weights``). Only ``ARRAYS`` and the bin edges are read, each by its name.

MEASURES: the bias of two methods on simulated data. CANNOT AUTHORIZE: a job, opening a file, or a sentence of the note.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import sys
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
ND, REPO = HERE.parent, HERE.parents[1]
for _p in (ND / "closure139", ND / "prior_retention", ND / "ref_g1_139", ND / "joint139", ND):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import noatime139  # noqa: E402
import prr_read  # noqa: E402
import ratios139  # noqa: E402
import read_grades as G  # noqa: E402
import ref_g1_139 as R  # noqa: E402
import s5p_nullexp as ne  # noqa: E402

STATE = REPO / "docs/orchestration/state"
RATIOS = STATE / "v2-20261130/joint139-20261223/inputs/ratios"
HALF_LIST = (STATE / "v2-20261130/closure139-20261222/half-80.sha256", "33a2954b61e6577b8d8aac441b2b13c185929783ccfb4b931947afe0f284122b")
PRIOR135 = (STATE / "s5p/ratios/nullsJ/null-mnvtune_v1-J.json", "ceea00e77dbf4b64df24141435f131b40fa769f8fb038e9d7bc99758f504bf76")
READOUT135 = (STATE / "measurement-paper/5d-community-20261024/fd/receipts-prr/read/cluster/readout.json", "9238f22bfe29685e33c1d5bb46da3938a3ebfdc93a54575a4fe99de3a7af9ead")
CODE = {  # beside the files that ref_g1_139's configuration pins, which Lib checks
    "nd-unfolding/ref_g1_139/ref_g1_139.py": "0ca2a665207a9b6f31bbe33b16b014068ad6d92ec4a984407ec245b41edbd30b",
    "nd-unfolding/s5p_nullexp.py": "789271bb76e0d589e8b3252ce72ef7e4fab40acdf1ab4744162bd64e339fd2ab",
    "nd-unfolding/s5p_truths.py": "40b6506d441d379e8915506d6d6cd4390b8d86bf704dfccb82fff2df86cf3913",
    "nd-unfolding/s5c_pseudo.py": "b2b6de988660a9d914ea6dc2aa5a8f042ffac7fb4ed70a24552dc779d7ec206c",
    "nd-unfolding/joint139/ratios139.py": "6122ad76aaadde92b0fe29746a3ab9e44b1475f10b10bc13da9f7988fb6da4c9",
    "nd-unfolding/closure139/read_grades.py": "bd3a8941ad97580d5b46afda8fce72b7056ae2ccfc1944deaf537201375af7fd",
    "nd-unfolding/prior_retention/prr_read.py": "d7c7c2c0d6cbe4a13d445a779335699de3d5275c4bcd3efc9f4e84a166868fbe",
}
EVENTS = {"v2": "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f", "135": "07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f"}
# The background file is the 135 MeV one in both steps. Its two arrays that this test uses are byte for byte those of version 2's file d1ea28f5
# (state/v2-20261130/bkg-same-events-20261223/receipts/home-20261224T002139Z/s.out.txt), and each is checked here.
BKG = "2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955"
BKG_ARRAYS = {"bkg_reco": "951bc82fc78447d14e1e2d35aeb5f7ef9fbb37b735c7cf368b670bfbdd77ceaf", "bkg_w": "632299d09cc0e7445c523e04f9392ba87c62cc3a732b6f3f1b90f79fae57f047"}
ARRAYS = ("MCgen", "MCreco", "pass_reco", "pass_truth", "w_truth", "w_reco", "denom_nd", "flux", "data_pot", "n_nucleons")

KS = (1, 2, 3, 4, 5, 10, 20, 50, 200)                                            # FD-PRR section 3.4
PRIMARY, LONG = prr_read.K_PRIMARY, prr_read.K_LONG                              # 5 and 200
PRIOR, TILT, TILTED = "mnvtune_v1", "tilt", ("q3_given_eavail_w", 0.3)
FLAGGED = ("gibuu_cv", TILT)
FIRST = {g: seed for g, (seed, _) in G.GENERATORS.items()} | {TILT: 2170400}
FLOOR = [2170400 + i for i in range(5)]                                          # GiBUU's five splits, for the size of a real difference
EXPERIMENTS = [(t, FIRST[t]) for t in (*G.GENERATORS, TILT)] + [("gibuu_cv", s) for s in FLOOR[1:]]
SEED135, TOLERANCE135 = 991000, 1e-9
SAME = 1e-12                                                                     # relative: FD-PRR's limit for equal truths
SUMS = ("n_half_a", "n_half_b", "n_bkg_source_c", "n_bkg_template_d", "pseudo_signal_events", "pseudo_background_events", "template_weight_in_window",
        "observed_events_outside_window")                                        # the simulated data, as build_pseudo describes them in every product
CELLS = 16
READ_LINE = r"IBU-TRUTHS139 READ [0-9]{4}-[0-9]{2}-[0-9]{2} mine ([0-9a-f]{64}) tilt ([0-9a-f]{64}|none)"


class Stop(RuntimeError):
    """A control failed or a file isn't the declared one."""


def file_sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 24):
            h.update(block)
    return h.hexdigest()


def pinned(path: Path, sha: str) -> Path:
    if (got := file_sha(path)) != sha:
        raise Stop(f"{path}: sha256 {got}, not {sha}")
    return path


def code() -> dict:
    for rel, sha in CODE.items():
        pinned(REPO / rel, sha)
    return CODE | {str(Path(__file__).resolve().relative_to(REPO)): file_sha(Path(__file__).resolve())}


# ---- the simulation

def sample(npz: Path, sha: str) -> dict:
    """The simulated events, the bin edges and the constants of the cross section. The real data stay closed."""
    with np.load(pinned(npz, sha), allow_pickle=False) as z:
        d = {k: z[k] for k in ARRAYS}
        d["edges"] = [np.asarray(z[f"edges_{i}"], float) for i in range(int(z["nedges"]))]
    return d


def background(path: Path) -> dict:
    with np.load(pinned(path, BKG), allow_pickle=False) as z:
        b = {k: z[k] for k in BKG_ARRAYS}
    for k, sha in BKG_ARRAYS.items():
        if hashlib.sha256(b[k].tobytes()).hexdigest() != sha:
            raise Stop(f"{path}: {k} isn't the array of version 2's background file")
    return b


def hypothesis(name: str) -> dict:
    """The truth file of one of the five generators at 139.57 MeV, at the sha256 that CLOSURE-139 names."""
    kind = "J" if name == PRIOR else "F"
    return ratios139.read_ratio(pinned(RATIOS / f"{kind}-{name}-139.json", G.GENERATORS[name][1]))


def weights(d: dict, ratio: dict, tilted: bool) -> np.ndarray:
    """The truth weight of every event, as s5p_nullexp.main makes it: the hypothesis, and for the tilt the alternative on top of it."""
    r = ne.s5p_truths.hypothesis_weight(d["MCgen"], d["edges"], d["w_truth"], ratio, 1.0)
    if tilted:
        base = dict(d, w_truth=np.asarray(d["w_truth"], float) * r)
        r = r * ne.s5n_pseudo.truth_weight(TILTED[0], base, TILTED[1], None)
    return r


class Bench:
    """The events, their bins and REF-G1's IBU, shared by all experiments of one run."""

    def __init__(self, cfg: dict, d: dict, b: dict):
        self.lib = R.Lib(cfg)
        contract = self.lib.ibu1_cfg["contract"]
        self.d, self.b = d, b
        self.world = R.worlds(self.lib, cfg, d, json.loads(pinned(REPO / contract["path"], contract["expect_sha256"]).read_text()))[1]
        if self.lib.s5n is not ne.s5n_pseudo or self.world.U.shape[0] != CELLS:
            raise Stop("not the modules or the cells of the sixteen-cell comparison")

    def is_b(self, seed: int) -> np.ndarray:
        return ne.s5c_pseudo.half_mask(len(self.d["w_truth"]), ne.s5c_pseudo.split_key_for(seed))

    def truth(self, r: np.ndarray, seed: int) -> np.ndarray:
        return np.asarray(ne.s5n_pseudo.true_xsec(self.d, self.is_b(seed), r)).ravel(order="C")

    def experiment(self, r: np.ndarray, seed: int) -> dict:
        """One noise-free experiment, unfolded: IBU's sixteen cells at each number of iterations, the truth, and the sums of the data."""
        with mock.patch.object(ne.s5n_pseudo, "truth_weight", lambda *_: r):
            exp, x_true, info = ne.build(dict(self.d), dict(self.b), ne.s5c_pseudo.split_key_for(seed), seed, True, "half")
        half = R.ibu1.half_from_experiment(self.world, exp, self.is_b(seed))
        arrays, _ = R.unfold_experiment(self.world, half, exp, list(KS))
        x_true = np.asarray(x_true).ravel(order="C")
        out = {"F_fold": arrays["F_fold"], "F_sub": arrays["F_sub"], "xtrue_flat": x_true, "X_true": self.world.functionals(x_true),
               "sums": np.array([info[k] for k in SUMS], float)}
        if not all(np.isfinite(x).all() for x in out.values()) or not (out["X_true"] > 0).all():
            raise Stop("a value is not finite, or a true cell is not positive")
        return out


def unfold(npz: Path, bkg: Path, experiments=None) -> dict:
    """{name: array}: per experiment the arrays of Bench.experiment, and the prior's sixteen cells ``P`` at the same split."""
    bench = Bench(R.load_config(R.CONFIGS["v2"]), sample(npz, EVENTS["v2"]), background(bkg))
    prior, priors, out, last = weights(bench.d, hypothesis(PRIOR), False), {}, {}, (None, None)
    for name, seed in experiments or EXPERIMENTS:
        if last[0] != name:
            last = (name, weights(bench.d, hypothesis(PRIOR if name == TILT else name), name == TILT))
        if seed not in priors:
            priors[seed] = bench.world.functionals(bench.truth(prior, seed))
        res = bench.experiment(last[1], seed) | {"P": priors[seed]}
        out |= {f"{name}_s{seed}__{k}": v for k, v in res.items()}
    return out


def write_npz(path: Path, arrays: dict, meta: dict) -> None:
    """All of the file or none of it, and never over an existing one."""
    buf, part = io.BytesIO(), path.with_name(path.name + ".partial")
    np.savez(buf, meta=json.dumps(meta), **arrays)
    with open(part, "xb") as f:
        f.write(buf.getvalue())
        f.flush()
        os.fsync(f.fileno())
    os.link(part, path)
    part.unlink()


def write_json(path: Path, rec: dict) -> None:
    text, part = json.dumps(rec, indent=1, allow_nan=False) + "\n", path.with_name(path.name + ".partial")
    with open(part, "x") as f:
        f.write(text)
    os.link(part, path)
    part.unlink()


# ---- the quantities (FD-PRR section 4)

def quantities(got: np.ndarray, true: np.ndarray, prior: np.ndarray) -> dict:
    """The missing fraction, the mean square bias over the prior, and the relative bias in each cell."""
    fraction, used = prr_read.rho(got, true, prior)
    return {"rho": fraction, "cells_in_rho": used, "rms_b": float(np.sqrt(np.mean(((got - true) / prior) ** 2))), "bias": (got / true - 1).tolist()}


def check135(npz: Path, bkg: Path) -> dict:
    """The prior and the tilt at 135 MeV against November's readout, for every number of iterations."""
    want = json.loads(pinned(*READOUT135).read_text())["ibu"]
    bench = Bench(R.load_config(R.CONFIGS["replay135"]), sample(npz, EVENTS["135"]), background(bkg))
    ratio = json.loads(pinned(*PRIOR135).read_text())
    prior, apart = None, {}
    for name, tilted in (("nominal", False), ("q3", True)):
        res = bench.experiment(weights(bench.d, ratio, tilted), SEED135)
        prior = res["X_true"] if prior is None else prior
        for i, k in enumerate(KS):
            q, w = quantities(res["F_fold"][i], res["X_true"], prior), want[f"K{k}/{name}/s{SEED135}"]
            if (q["rho"] is None) != (w["rho"] is None) or q["cells_in_rho"] != w["n_S"]:
                raise Stop(f"135 MeV, {name}, {k} iterations: the missing fraction isn't defined in the same way")
            pairs = [(q["rms_b"], w["rms_b"])] + ([] if q["rho"] is None else [(q["rho"], w["rho"])])
            apart[f"{name}, {k}"] = max(abs(a / b - 1) for a, b in pairs)
    return {"largest_relative_difference": max(apart.values()), "apart": apart, "tolerance": TOLERANCE135, "pass": max(apart.values()) <= TOLERANCE135}


# ---- OmniFold's files

def half_files() -> dict:
    lines = [x.split("  ", 1) for x in pinned(*HALF_LIST).read_text().splitlines()]
    return {path: sha for sha, path in lines}


def omnifold(name: str, seed: int, half_dir: Path, tilt: tuple | None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(result after five iterations, truth) of OmniFold's file for this experiment, both on the fine grid, and the sums of its data."""
    if name != TILT:
        path = f"run/pairs/{name}-half/pair_{name}_half_s{seed}.npz"
        got, true, _, meta = G.read_pair_product(half_dir, path, half_files()[path])
        right = meta.get("pseudo_seed") == seed and meta.get("iters") == PRIMARY and (meta.get("hypothesis") or {}).get("sha256") == G.GENERATORS[name][1]
    else:
        path, sha = tilt
        with np.load(pinned(path, sha), allow_pickle=False) as z:
            got, true, meta = z["xs_k5"], z["xtrue_flat"], json.loads(str(z["meta"]))
        block, alt = meta.get("tier3") or {}, meta.get("alternative") or {}
        right = (block.get("arm"), meta.get("pseudo_seed"), alt.get("truth"), alt.get("amplitude")) == ("B0", seed, *TILTED)
        right = right and (meta.get("hypothesis") or {}).get("sha256") == PRIOR135[1]     # both files of the prior give every event the weight 1
    if not right or meta.get("input_npz_sha256") != EVENTS["v2"]:
        raise Stop(f"{path}: isn't OmniFold's file for this experiment")
    return got, true, np.array([meta["experiment"][k] for k in SUMS], float)


def load_mine(path: Path, sha: str | None = None) -> tuple[dict, dict]:
    with np.load(path if sha is None else pinned(path, sha), allow_pickle=False) as z:
        meta, arrays = json.loads(str(z["meta"])), {k: z[k] for k in z.files if k != "meta"}
    if meta.get("what") != "unfold" or meta.get("code_sha256") != code() or meta.get("experiments") != [list(e) for e in EXPERIMENTS]:
        raise Stop(f"{path}: not made by this program for these experiments")
    return arrays, meta


def agree(a: np.ndarray, b: np.ndarray) -> str:
    if a.dtype != b.dtype or a.shape != b.shape:
        return "not equal"
    if a.tobytes() == b.tobytes():
        return "equal bit by bit"
    return "equal to 1e-12" if np.all(np.abs(a - b) <= SAME * np.abs(b)) else "not equal"


def truths(mine: dict, half_dir: Path, tilt: tuple | None) -> dict:
    out = {}
    for n, s in EXPERIMENTS:
        if n != TILT or tilt:
            _, true, sums = omnifold(n, s, half_dir, tilt)
            out |= {f"{n}_s{s}, truth": agree(mine[f"{n}_s{s}__xtrue_flat"], true), f"{n}_s{s}, data": agree(mine[f"{n}_s{s}__sums"], sums)}
    return out


# ---- the readings

def word(fraction: float | None) -> str:
    """How far a method moves from the prior towards the truth, with FD-PRR's floor of 0.05."""
    if fraction is None:
        return "undefined"
    return "too little" if fraction >= prr_read.BAR_FLOOR else "too far" if fraction <= -prr_read.BAR_FLOOR else "within 0.05"


def grades(fd, bias, cov: dict, name: str) -> list:
    return G.grade_truth(fd, np.asarray(bias, float), np.zeros((CELLS, CELLS)), cov, G.LEFT_OUT[name], name)


def readings(mine: dict, theirs: dict, cov: dict, fd) -> dict:
    """mine: unfold's arrays. theirs: {(name, seed): OmniFold's sixteen cells}. The tilt is left out if its file is."""
    table, names = {}, [n for n in FIRST if n != TILT or (TILT, FIRST[TILT]) in theirs]
    for name, seed in EXPERIMENTS:
        if name not in names:
            continue
        a = {k: mine[f"{name}_s{seed}__{k}"] for k in ("F_fold", "F_sub", "X_true", "P")}
        rows = {"OmniFold": quantities(theirs[name, seed], a["X_true"], a["P"])}
        rows |= {f"IBU, {k}": quantities(a["F_fold"][i], a["X_true"], a["P"]) for i, k in enumerate(KS)}
        rows["IBU, 5, background subtracted"] = quantities(a["F_sub"][KS.index(PRIMARY)], a["X_true"], a["P"])
        for row in rows.values():
            row["grades"] = grades(fd, row["bias"], cov, name)
        table[f"{name}_s{seed}"] = rows
    first = {n: table[f"{n}_s{FIRST[n]}"] for n in names}
    ibu, long = f"IBU, {PRIMARY}", f"IBU, {LONG}"
    five = [table[f"gibuu_cv_s{s}"] for s in FLOOR]
    spread = prr_read.floor_sd([None if t[ibu]["rho"] is None or t["OmniFold"]["rho"] is None else t[ibu]["rho"] - t["OmniFold"]["rho"] for t in five])
    bar, out = prr_read.bar(spread), {}
    for n in names:
        o, b = first[n]["OmniFold"], first[n][ibu]
        out[n] = {m: {"moves": word(x["rho"]), "flagged": x["grades"][0]["verdict"] == "exceeds", "flagged_with_the_added_term": x["grades"][1]["verdict"] == "exceeds"}
                  for m, x in (("OmniFold", o), ("IBU", b))}
        if n in FLAGGED:
            d = None if o["rho"] is None or b["rho"] is None else b["rho"] - o["rho"]
            out[n] |= {"IBU against OmniFold": prr_read.ibu_class(d, bar), "IBU with more iterations": prr_read.ibu_k_class(b["rho"], first[n][long]["rho"])}
    clears = {m: None if TILT not in names else not any(out[n][m]["flagged"] for n in FLAGGED) for m in ("OmniFold", "IBU")}
    return {"spread_of_the_difference": spread, "limit_of_the_difference": bar, "truths": out, "clears_at_these_truths": clears,
            "flagged_with_IBU_only": [n for n in names if out[n]["IBU"]["flagged"] and not out[n]["OmniFold"]["flagged"]],
            "flagged_with_OmniFold_only": [n for n in names if out[n]["OmniFold"]["flagged"] and not out[n]["IBU"]["flagged"]], "table": table}


def bound_line(path: Path) -> tuple[str, str | None]:
    """The director's line: (sha256 of unfold's file, sha256 of the tilt's file or None)."""
    lines = [x for x in path.read_text().splitlines() if x.startswith("IBU-TRUTHS139 READ")]
    found = re.fullmatch(READ_LINE, lines[0]) if len(lines) == 1 else None
    if not found:
        raise Stop(f"{path}: not exactly one line of the right form that allows the reading")
    return found[1], None if found[2] == "none" else found[2]


def read(a) -> dict:
    sha, tilt_sha = bound_line(a.bound)
    if (a.tilt is None) != (tilt_sha is None):
        raise Stop("--tilt and the director's line don't agree")
    tilt = (a.tilt, tilt_sha) if a.tilt else None
    mine, meta = load_mine(a.mine, sha)
    if "not equal" in (same := truths(mine, a.half_dir, tilt)).values():
        raise Stop(f"not OmniFold's simulated data: {'; '.join(k for k, v in same.items() if v == 'not equal')}")
    line, sums, _ = G.permission("generators")
    cov = G.covariance({k: (str(p), G.read_bound(p, k, sums[k])) for k, p in (("without", a.without), ("with", a.with_), ("shifts", a.shifts))})
    fd = G.load("fd_f0_regrade", ND / "fd_f0_regrade.py", G.FD_SHA)
    U = cell_matrix(R.load_config(R.CONFIGS["v2"]))
    theirs = {(n, s): U @ np.asarray(omnifold(n, s, a.half_dir, tilt)[0], float) for n, s in EXPERIMENTS if n != TILT or tilt}
    return {"same_simulated_data": same, "covariance_line": line, "tilt": tilt_sha, "unfold": sha, "unfold_code": meta["code_sha256"]} | readings(mine, theirs, cov, fd)


def cell_matrix(cfg: dict) -> np.ndarray:
    s1a = R.Lib(cfg).s1a
    return s1a.functional_matrix(s1a.fine_map(pinned(REPO / cfg["definition"]["path"], cfg["definition"]["sha256"])))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("what", choices=("unfold", "check135", "truths", "read"))
    for name in ("--npz", "--bkg", "--mine", "--half-dir", "--tilt", "--without", "--shifts", "--bound", "--out"):
        ap.add_argument(name, type=Path)
    ap.add_argument("--with", dest="with_", type=Path)
    ap.add_argument("--tilt-sha256")
    a = ap.parse_args(argv)
    need = {"unfold": ("npz", "bkg", "out"), "check135": ("npz", "bkg", "out"), "truths": ("mine", "half_dir"),
            "read": ("mine", "half_dir", "without", "with_", "shifts", "bound", "out")}[a.what]
    if missing := [n for n in need if getattr(a, n) is None]:
        ap.error(f"{a.what} needs --{missing[0].strip('_').replace('_', '-')}")
    try:
        if a.out is not None and a.out.exists():
            raise Stop(f"{a.out} exists; a run is never repeated over its own output")
        head = {"schema": "ibu-truths-139/1", "what": a.what, "code_sha256": code()}
        if a.what == "unfold":
            arrays = unfold(a.npz, a.bkg)
            write_npz(a.out, arrays, head | {"events": EVENTS["v2"], "background": BKG, "experiments": EXPERIMENTS, "iterations": KS})
            ok, said = True, f"{len(EXPERIMENTS)} experiments"                    # no result on the screen
        elif a.what == "check135":
            res = check135(a.npz, a.bkg)
            write_json(a.out, head | res)
            ok, said = res["pass"], f"largest relative difference from November {res['largest_relative_difference']:.1e}"
        elif a.what == "truths":
            if (a.tilt is None) != (a.tilt_sha256 is None):
                raise Stop("--tilt and --tilt-sha256 go together")
            same = truths(load_mine(a.mine)[0], a.half_dir, (a.tilt, a.tilt_sha256) if a.tilt else None)
            ok, said = "not equal" not in same.values(), "; ".join(f"{k}: {v}" for k, v in same.items())
        else:
            write_json(a.out, head | read(a))
            ok, said = True, f"written to {a.out}"
    except (Stop, R.GateFailure, G.Refusal, SystemExit, OSError, KeyError, ValueError, TypeError) as e:
        print(f"STOP {type(e).__name__}: {e}")
        return 3
    print(f"{a.what}: {'PASS' if ok else 'STOP'}, {said}")
    return 0 if ok else 3


if __name__ == "__main__":
    noatime139.install()                                                         # before any file is read
    raise SystemExit(main())
