#!/usr/bin/env python3
"""LL5D-139's reading D: bias, spread and coverage of the five hadronic spectra at 139.57 MeV, by the declaration's Amendments 1, 2 and 3.

    hadronic139.py --producer-repo M' [--pins F] --expect-pins-sha256 H --unfolds DIR --unions DIR --assembly F --data-files LIST.json --root DIR
        --class-verdict F --readout F --muon F (these four, LIST.json too, each with its --expect-NAME-sha256 H) --table F --ratio-g18 F --ratio-ar23 F --out NEW_DIR

It runs once, after the readout and the muon step, on their files. E_avail, q3 and W get a test per bin and a joint test; E_avail with q3 and E_avail with W a
test per bin. It has its own command because run139.py takes its steps from bind139.py, which the gate records name and which must not change. The constants are
those of the binding ``muon``: D needs the same pins, and for the missing share the two ratio files.

UNITS (Amendment 3): chi2, the rank condition, every target and every noise number are computed in units of each bin's sigma (sigma_units.in_sigma). Only the
sixteen cells of the control stay in cross-section units, because the readout's numbers are.

OUTPUT ONLY AT THE VERY END: nothing is written and no result is printed before every number exists and every loaded module was checked again. Then one new
folder gets ``bins.tsv`` (all 111 bins, both tunes), ``readout.json`` (the facts, and apart from them the rows of the amendments' tables that apply) and
``controls.json``. If the program ends itself, for any reason, it prints one STOP line without a result, exits 3 and leaves no folder.

Reused as they are: v2_covcmp.py (covariance, scoring steps, targets, counts), v2_hadronic_cov.py (sums, tested bins, limits), sigma_units.py,
replica_noise.py, and muon139.py's list and reader of the members. Controls, each a STOP: every file at its sha256; the muon step's controls on the same files,
the sixteen cells' counts included; each pair of observables summed gives the single spectra (1e-12); the data's values equal V2-PROJ's committed ones (1e-10).

MEASURES, when run: bias, spread and coverage of the five hadronic spectra at two tunes at 139.57 MeV. CANNOT AUTHORIZE: a change to an error bar or a central
value, or a sentence in the paper.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import traceback
from pathlib import Path
from types import SimpleNamespace

import numpy as np

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import bind139  # noqa: E402
import ens_ll5d_139 as e139  # noqa: E402
import muon139  # noqa: E402
import read139  # noqa: E402
from read139 import need  # noqa: E402

RC_STOP = 3
N_VECTORS = 2_000_000
_V2 = "docs/orchestration/state/v2-20261130/"
_5D = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
PINS = {
    "declaration": (_V2 + "ll5d-139-20261222/DECLARATION.md", bind139.DECLARATION_SHA256),
    "amendment 1": (_V2 + "ll5d-139-20261222/AMENDMENT-1.md", "d103fa07299a5a8d5ca8e1370d4ccce472ed1b60d457fffb395e8871e840ad94"),
    "amendment 2": (_V2 + "ll5d-139-20261222/AMENDMENT-2.md", "a4af1810544c625a0636ae88216ae3162075906020f4e8b756078ccb5283e909"),
    "amendment 3": (_V2 + "hadronic-cov135-20261224/AMENDMENT-1.md", "6c6726e9761c56aece2b55bec5129e2442fc783bea62798fe1e2696172ad01c4"),
    "empty": (_5D + "v2-projection-20261222/run-139/empty/empty.json", "c4654203b19ca84f7caaa30021a05c1d69e078b15cb45305a1245ea9a5e15934"),
    "projection": ("docs/orchestration/state/v2-5d-20261222/projection/projection/projection.npz", "70266061cb7c7eb26819b1ad74d95706da730f9aae2cd7903302869a6161c481"),
}
TABLE = "a207d63bdef5c4d5de79dbf8c890e88b7acedec081fa21f0c49b3562f30be78e"                 # V2-PROJ's kinematics table
#: Amendment 1 section 4 and Amendment 2 section 4, in the order E_avail, q3, W, E_avail with q3, E_avail with W
SEEDS = {"g18": (4_850_310, 4_850_320, 4_850_330, 4_850_340, 4_850_350), "ar23": (4_850_410, 4_850_420, 4_850_430, 4_850_440, 4_850_450)}
NOISE_SEEDS = {"g18": (4_850_910, 4_850_920, 4_850_930, 4_850_940, 4_850_950), "ar23": (4_851_010, 4_851_020, 4_851_030, 4_851_040, 4_851_050)}
JOINT_TESTS = 3
N_EMPTY = {"eavail": 0, "q3": 0, "w": 0, "eavail_q3": 15, "eavail_w": 0}
#: Amendment 1 section 4: the chance to find a true coverage of 60, 58 and 55%, at a target of 68.27%
SENSITIVITY = {"single bins": [0.47, 0.74, 0.95], "pair bins": [0.30, 0.57, 0.89], "joint": [0.70, 0.89, 0.99]}
AXES = (("E_avail", "GeV"), ("q3", "GeV/c"), ("W", "GeV"))
UNDEFINED = -9999                                              # a true q3 or W that does not exist
CM2 = 1.0e4                                                    # cm^2 per m^2, as in V2-PROJ
#: the first columns of Amendment 1 section 5 (A1) and Amendment 2 section 1 (A2), word for word (a test compares them)
A1 = ("one or more of the 20 bins low", "none of the 20 low", "one or more bins of the two joint views low", "none of them low", "the joint test of a view low",
      "the joint test of a view not low", "a test not evaluated", "always, for the two joint views", "always")
A2 = ("no bin low, joint low", "some bins low, joint not low", "some bins low, joint low", "no bin low, in one of the two pairs (reading D makes no joint test there)",
      "135 and 139.57 MeV differ")


def programs() -> SimpleNamespace:
    """The shared programs, on the producer's modules that are already loaded. s5e_deform comes first: it has to be the producer's own."""
    import s5e_deform
    v, run = muon139.covcmp()
    import replica_noise
    import sigma_units
    import v2_hadronic_cov
    import v2_hadronic_cov_run
    return SimpleNamespace(v=v, run=run, h=v2_hadronic_cov, had=v2_hadronic_cov_run, units=sigma_units, noise=replica_noise.replica_noise, deform=s5e_deform)


# ------------------------------------------------------------------------------------------------------------ the files

class Place:
    """Takes a member's histograms to the muon step's three sets of bins and to the five spectra, whose sums are checked on each (control 3)."""

    def __init__(self, cells, definition: Path, p):
        self.muon, self.hadronic = p.run.Place(cells, definition), p.had.Place(definition)
        self.U = self.muon.U

    def project(self, union, fine, scale=None) -> dict:
        return {**self.muon.project(union, fine, scale), **self.hadronic.project(union, fine, scale)}


def empty_lists(files, p) -> dict[str, list[int]]:
    """V2-PROJ's committed list, with the counts that Amendment 1 names."""
    path, want = PINS["empty"]
    got = json.loads(files.raw(p.v.REPO / path, want, path))["binnings"]
    out = {s: got[n]["empty"] for s, n in p.had.NAMES139.items()}
    need({s: len(set(x)) for s, x in out.items()} == N_EMPTY and all(set(x) <= set(range(p.h.N_BINS[s])) for s, x in out.items()),
         "the list of empty bins does not have 15 of E_avail with q3 and none elsewhere")
    return out


def committed_centrals(data: dict, files, p) -> float:
    """Control 4: the data's values in the five spectra against the ones that V2-PROJ committed. Returns the largest relative difference."""
    path, want = PINS["projection"]
    z, worst = files.npz(p.v.REPO / path, want, path), 0.0
    for s, name in p.had.NAMES139.items():
        f, cells = np.asarray(z[f"{name}/f"], float), np.asarray(z[f"{name}/cells"])
        rest = np.ones(p.h.N_BINS[s], bool)
        rest[cells] = False
        need(f.shape == cells.shape and np.isfinite(f).all() and (f != 0).all() and not data[s][rest].any(), f"control 4: {name} has other filled bins")
        worst = max(worst, float(np.max(np.abs(data[s][cells] / f - 1))))
    need(worst <= 1e-10, f"control 4: the data's values miss the committed ones by {worst:.2g}")
    return worst


def read(a, m: dict, p, files) -> dict:
    """Every member in every set of bins, after the controls of the muon step that need no covariance, in its order."""
    v, run, sa = p.v, p.run, m["sa"]
    ms = muon139.listed(a, m)
    A, M = (json.loads(read139.pinned(getattr(a, k), getattr(a, f"expect_{k}_sha256"))) for k in ("readout", "muon"))
    need((A.get("schema"), A.get("step"), A.get("verdict"), A.get("class_verdict_sha256")) == (read139.SCHEMA, "readout", "DONE", a.expect_class_verdict_sha256),
         "the readout is not the finished one of this class")
    need((M.get("schema"), M.get("definition"), M.get("class_verdict_sha256"), M.get("readout_sha256")) == (muon139.SCHEMA, "139", a.expect_class_verdict_sha256, a.expect_readout_sha256),
         "the muon step's record is not the one of this class and readout")
    cells = run.reported(files)
    files.repo("h2_definition")
    files.repo("flux_constraint")
    place, w_flux = Place(cells, v.REPO / run.PINS["h2_definition"][0], p), sa.flux_weights(v.REPO / run.PINS["flux_constraint"][0])
    scale, flux = run.minos_scales(files)
    scale = {k.removesuffix(".union.npz"): x for k, x in scale.items()}
    got = {n: muon139.read_member(n, e, files, place, v, scale.get(n)) for n, e in ms.items()}
    need(all(g["input"] == sa.INPUT_NPZ_SHA256 for n, g in got.items() if not n.startswith("lat_")), "a member was not made from the 139 input")
    need(len({g["input"] for n, g in got.items() if n.startswith("lat_")} | {sa.INPUT_NPZ_SHA256}) == 11, "two lateral endpoints share an input, or use the central's")
    need(all(got[n]["flux"] == flux for n in scale), "the MINOS factors were made for another flux")
    z = files.npz(a.assembly, m["fs"].S1_NPZ_SHA256, "assembly")
    need(np.array_equal(place.U.astype(np.float32), np.asarray(z["U"]).astype(np.float32)), "the assembly has other cells")
    need(isinstance(M.get("inputs_sha256"), dict) and M["inputs_sha256"] == files.seen_by_the_muon_step(), "the muon step read other files")
    ends = {b: got[f"lat_{b}_1_b-_j-"]["X"]["cells"] - got[f"lat_{b}_0_b-_j-"]["X"]["cells"] for b in sa.LATERAL_BANDS}
    signs = v.lateral_signs(v.s1_lateral_vectors({b: z[f"C_lat_{b}"] for b in sa.LATERAL_BANDS}), ends)
    return {"got": got, "members": ms, "cells": cells, "w_flux": w_flux, "signs": signs, "A": A["A"]}


def files_of(p):
    """The runner's reader. It also knows which files the muon step must have read: all but D's own."""
    class Files(p.run.Files):
        def seen_by_the_muon_step(self) -> dict:
            return {k: x for k, x in self.seen.items() if k not in {path for path, _ in PINS.values()}}
    return Files()


# ------------------------------------------------------------------------------------------------------ the measurement

def rebuilt(t: str, where: str, got: dict, w: dict, m: dict, v) -> dict:
    """The rebuilt covariance and the pseudo-experiments at one tune in one set of bins: muon139.one_tune, with the parts of the covariance kept."""
    b, sa = m["ll5d_b"], m["sa"]
    x = lambda n, k="X": got[n][k][where]  # noqa: E731
    lateral = {}
    for band in sa.LATERAL_BANDS:
        d = x(f"lat_{band}_1_b-_j-") - x(f"lat_{band}_0_b-_j-")
        lateral[band] = np.zeros_like(d) if w["signs"][band] is None else w["signs"][band] * d / 2
    fraction = v.model_fraction(x("L-5D-PV_e_tune_v1"), {k: x(f"L-5D-PV_e_{k}") for k in muon139.VERTICES})
    at = v.rebuild(x(f"ll5d_{t}_central_T"), x(f"ll5d_{t}_seed_T"), {k: np.array([x(f"ll5d_{t}_block_{k}_{i}") for i in range(n)]) for k, n in sa.EXPECT.items()},
                   w["w_flux"], np.array([x(f"ll5d_{t}_stat_{i}") for i in b.STAT_REPLICAS]), x("data_b-_j-"), lateral, fraction, len(b.STAT_REPLICAS))
    names = [f"ll5d_{t}_toy_all_{s}" for s in m["ll5d"].TOY_SEEDS[t]]
    raw, T, truth = np.array([x(n) for n in names]), np.array([x(n, "T") for n in names]), x(f"ll5d_{t}_central_T", "T")
    need((T.mean(axis=0) > 0).all() and (truth > 0).all(), f"{t}: a truth that is not positive in a tested bin")
    return {"at": at, "raw": raw, "T": T, "after": v.after_the_steps(raw, [got[n]["draw"] for n in names], at["shifts"]), "sigma": np.sqrt(np.diag(at["C"])),
            "noise_free": at["X_T"] / truth - 1}


def muon_controls(w: dict, m: dict, v) -> dict:
    """The muon step's two controls that need a covariance, in cross-section units: the bins that both edge sets share, and the sixteen cells against the readout."""
    out = {}
    for t in v.TUNES:
        sets = {k: rebuilt(t, k, w["got"], w, m, v) for k in (*v.EDGE_SETS, "cells")}
        out[f"{t}_same_edges"] = v.control4(*({"X": s["raw"], "T": s["T"], "sigma": s["sigma"]} for s in (sets["own"], sets["published"])), w["cells"])
        s, g = sets["cells"], w["A"][t]["grade"]
        n = v.counts(s["after"] - s["T"], s["at"]["C"], joint=True)
        need(n["bins"].tolist() == g["counts"] and n["joint"] == g["joint_count"], f"{t}: these functions don't give the readout's counts on the sixteen cells")
        out[f"{t}_sixteen_cells"] = "equal to the readout"
    return out


def rules(covered: dict, used: dict, use: dict, limits: dict, p) -> dict:
    """v2_hadronic_cov.verdicts. There a joint test has both tunes or none. Reading D leaves out only the tune at which a condition fails, so a joint test
    with one tune is added here: low if that tune is low, and never "not low" for the pair of tunes."""
    v, h = p.v, p.h
    one = {s: t for s in h.SPECTRA for t, o in (v.TUNES, v.TUNES[::-1]) if covered[t][s]["joint"] is not None and covered[o][s]["joint"] is None}
    cut = lambda x: {t: {s: {**y, "joint": None if s in one else y["joint"]} for s, y in x[t].items()} for t in v.TUNES}  # noqa: E731
    says = h.verdicts(cut(covered), cut(used), use, limits)
    for s, t in one.items():
        k = h.low_count(used[t][s]["joint"], limits["joint"])
        low = bool(covered[t][s]["joint"] <= k)
        says[s]["tunes"][t].update(low_joint=k, joint_low=low)
        says[s]["joint"] = "low" if low else f"not low at {t}, not evaluated at the other tune"
    return says


def measure(got: dict, w: dict, lists: dict, limits: dict, m: dict, p) -> dict:
    """Amendment 1 section 3 on the tested bins, section 4's rules, and Amendment 2's two noise numbers. The bins that are empty or not evaluated are taken
    out before a covariance is rebuilt."""
    v, h, st = p.v, p.h, p.v.shared_stats()
    bins, use, res = {}, {}, {t: {} for t in v.TUNES}
    for i, s in enumerate(h.SPECTRA):
        bins[s] = h.tested(s, lists[s], [got[n]["X"][s] for n in ("data_b-_j-", *(f"ll5d_{t}_central_T" for t in v.TUNES))])
        use[s] = bins[s]["use"]
        cut = {n: {**{k: {s: g[k][s][use[s]]} for k in ("X", "T") if k in g}, "draw": g["draw"]} for n, g in got.items()}
        for t in v.TUNES:
            r = rebuilt(t, s, cut, w, m, v)
            u, cond = p.units.in_sigma(r["at"]), p.units.conditioning(r["at"], r["at"]["n_stat"])      # Amendment 3: from here on in units of each bin's sigma
            joint = bool(s in h.SINGLE and bins[s]["joint_allowed"] and cond["holds"])
            T, (b, se) = r["T"].mean(axis=0), st.bias(r["raw"], r["T"])
            res[t][s] = {"at": u, "bias": b, "bias_se": se, "noise_free_bias": r["noise_free"], "spread": st.spread(r["after"], r["T"]), "sigma": r["sigma"] / T,
                         "conditioning": cond, "of": len(r["raw"]), "covered": v.counts((r["after"] - r["T"]) / u["sigma"], u["C"], joint),
                         "target": v.targets(u, SEEDS[t][i], joint, N_VECTORS)}
    says = rules({t: {s: r["covered"] for s, r in x.items()} for t, x in res.items()},
                 {t: {s: {"bins": r["target"]["bins_used"], "joint": r["target"]["joint_used"]} for s, r in x.items()} for t, x in res.items()}, use, limits, p)
    for t in v.TUNES:
        for i, s in enumerate(h.SPECTRA):
            k = says[s]["tunes"][t]
            res[t][s]["noise"] = p.noise(res[t][s].pop("at"), NOISE_SEEDS[t][i], k["low_counts"], k["low_joint"])
    out = {"bins": bins, "tunes": res, "rules": says}
    complete(out, p)
    return out


def complete(r: dict, p) -> None:
    """Every test has its count, target, largest low count and both noise numbers. Without them there is no record."""
    chance = lambda x: x is not None and np.isfinite(x) and 0 <= x <= 1  # noqa: E731
    for t in p.v.TUNES:
        for s in p.h.SPECTRA:
            x, k, n = r["tunes"][t][s], r["rules"][s]["tunes"][t], int(r["bins"][s]["use"].sum())
            for column in (x["covered"]["bins"], x["target"]["bins"], x["target"]["bins_used"], k["low_counts"], x["noise"]["bins_without"], x["noise"]["bins_with"]):
                need(len(column) == n, f"{t}: {s} lacks a number for a tested bin")
            need(all(map(chance, [*x["noise"]["bins_without"], *x["noise"]["bins_with"]])), f"{t}: {s} lacks a noise number of a bin")
            joint = [x["target"]["joint_used"], k["low_joint"], k["joint_low"], x["noise"]["joint_without"], x["noise"]["joint_with"]]
            if x["covered"]["joint"] is None:
                need(joint == [None] * 5, f"{t}: {s} has a part of a joint test")
            else:
                need(None not in joint and all(map(chance, joint[3:])), f"{t}: {s} lacks a number of its joint test")


# ---------------------------------------------------------------------------------------------------- the missing share

COLUMNS = ("truth_pt", "truth_pz", "truth_eavail", "truth_q3", "truth_W", "fine_index", "w_prior")


def table_columns(path: Path) -> dict[str, np.ndarray]:
    """V2-PROJ's kinematics table, from the same open file that was checked against its sha256."""
    with open(path, "rb") as fh:
        need(hashlib.file_digest(fh, "sha256").hexdigest() == TABLE, f"{path.name} is not at its sha256")
        fh.seek(0)
        with np.load(fh, allow_pickle=False) as z:
            return {k: z[k] for k in COLUMNS}


def missing_share(c: dict, ratio: dict, phi, p) -> dict:
    """The share of the cross section in the 224 muon bins that comes from events with no true q3 or W, at one tune, and the rest's sum.

    The weights are the pseudo-data's (s5e_deform.ratio_weight at amplitude 1). An event counts with its weight over the flux of its pT bin, as in V2-PROJ."""
    v = p.v
    need(ratio.get("schema") == "s5e-shape-ratio/1", "not a tune ratio file")
    r = p.deform.ratio_weight(np.column_stack([c[k] for k in COLUMNS[:5]]), v.FINE, c["w_prior"], ratio, 1.0)
    where = []
    for x, e in ((c["truth_pt"], v.FINE[0]), (c["truth_pz"], v.FINE[1])):
        i = np.searchsorted(e, np.asarray(x, float), side="right") - 1
        i[x == e[-1]] = e.size - 2
        where.append(np.where((i >= 0) & (i <= e.size - 2), i, -1))
    inside, on_grid = (where[0] >= 0) & (where[1] >= 0), c["fine_index"] >= 0
    undefined = (c["truth_q3"] == UNDEFINED) | (c["truth_W"] == UNDEFINED)
    need(not (inside & ~on_grid & ~undefined).any() and not (on_grid & undefined).any(), "an event is outside the grid although its q3 and W are defined, or inside without them")
    y = np.asarray(c["w_prior"], float)[inside] * r[inside] / np.asarray(phi, float)[where[0][inside]]
    left, rest = float(y[~on_grid[inside]].sum()), float(y[on_grid[inside]].sum())
    return {"share": left / (left + rest), "events": int((inside & ~on_grid).sum()), "rest": rest}


def shares(a, w: dict, pins: dict, files, p) -> dict:
    """The missing share per tune. ``histogram_over_table`` compares the same truth from two sides: the central member's union histogram over the table's sum.
    It should be 1 within the completeness (about 1e-3), and decides nothing."""
    path, want = p.run.PINS["minos"]
    phi = np.asarray(files.npz(p.v.REPO / path, want, path)["phi_cv"], float)                      # its sha256 is every member's flux_cv_sha256
    need(phi.shape == (p.v.MUON[0],) and (phi > 0).all(), "not one flux per pT bin")
    columns, out = table_columns(a.table), {}
    for t in p.v.TUNES:
        ratio = json.loads(files.raw(getattr(a, f"ratio_{t}"), pins[f"ratio_{t}"], f"ratio_{t}"))
        x, name = missing_share(columns, ratio, phi, p), f"ll5d_{t}_central_T"
        n = json.loads(str(files.npz(*w["members"][name]["union"], f"union/{name}")["meta"]))["normalization"]
        out[t] = {"share": x["share"], "events_without_q3_or_w": x["events"],
                  "histogram_over_table": float(w["got"][name]["T"]["eavail"].sum()) * n["n_nucleons"] * n["data_pot"] / (CM2 * x["rest"])}
    return out


# ---------------------------------------------------------------------------------------------------------- the output

def bin_name(s: str, i: int, p) -> str:
    axes, words = p.h.SPECTRA[s], []
    for a, k in zip(axes, np.unravel_index(i, [p.h.HADRONIC[x] for x in axes])):
        e = p.v.UNION[2 + a]
        words.append(f"{AXES[a][0]} {e[k]:g} to {e[k + 1]:g} {AXES[a][1]}")
    return ", ".join(words)


EACH = ("bias", "bias_se", "bias_in_sigma", "noise_free_bias", "spread", "sigma")
PER_TUNE = (*EACH, "covered", "of", "target", "target_used", "probability", "limit", "largest_low_count", "low", "chance_low_without_noise", "chance_low_with_noise")


def table(r: dict, limits: dict, p) -> str:
    """All 111 bins, whatever they show. Bias, spread and sigma are relative to the mean truth."""
    lines = ["\t".join(["spectrum", "bin", "name", "state", "coverage", *(f"{t}_{k}" for t in p.v.TUNES for k in PER_TUNE)])]
    for s in p.h.SPECTRA:
        b, at = r["bins"][s], 0
        for i in range(p.h.N_BINS[s]):
            row = [s, i, bin_name(s, i, p)]
            if not b["use"][i]:
                row += ["empty" if i in b["empty"] else "not evaluated", "-"] + ["-"] * (len(p.v.TUNES) * len(PER_TUNE))
            else:
                row += ["tested", "low" if i in r["rules"][s]["low_bins"] else "not low"]
                for t in p.v.TUNES:
                    x, k = r["tunes"][t][s], r["rules"][s]["tunes"][t]
                    n, q = int(x["covered"]["bins"][at]), float(x["target"]["bins_used"][at])
                    row += [repr(float((x["bias"] / x["sigma"] if c == "bias_in_sigma" else x[c])[at])) for c in EACH]
                    row += [n, x["of"], repr(float(x["target"]["bins"][at])), repr(q), repr(p.v.low_probability(n, q)), repr(limits["bins"][s]), k["low_counts"][at],
                            "yes" if i in k["low_bins"] else "no", repr(float(x["noise"]["bins_without"][at])), repr(float(x["noise"]["bins_with"][at]))]
                at += 1
            lines.append("\t".join(map(str, row)))
    return "\n".join(lines) + "\n"


def facts(r: dict, limits: dict, p) -> dict:
    """Per spectrum and tune: the joint test, the low bins, the lowest fraction and the largest bias."""
    v, h, out = p.v, p.h, {}
    for s in h.SPECTRA:
        b, says, tunes = r["bins"][s], r["rules"][s], {}
        where = np.flatnonzero(b["use"])
        name = lambda i, s=s: {"bin": int(i), "name": bin_name(s, int(i), p)}  # noqa: E731
        for t in v.TUNES:
            x, k = r["tunes"][t][s], says["tunes"][t]
            n, pull, q = x["covered"]["bins"], x["bias"] / x["sigma"], x["target"]
            test = lambda c, j, x=x, q=q, k=k: {"covered": int(c), "of": x["of"], "target": float(q["bins"][j]), "target_used": float(q["bins_used"][j]),  # noqa: E731
                                                "largest_low_count": k["low_counts"][j], "bias_in_sigma": float((x["bias"] / x["sigma"])[j])}
            lo, big, c = int(np.argmin(n)), int(np.argmax(np.abs(pull))), x["covered"]["joint"]
            tunes[t] = {
                "joint": None if c is None else {"covered": c, "of": x["of"], "target": q["joint"], "target_used": q["joint_used"], "probability": v.low_probability(c, q["joint_used"]),
                                                 "limit": limits["joint"], "largest_low_count": k["low_joint"], "low": k["joint_low"],
                                                 "chance_low_without_noise": x["noise"]["joint_without"], "chance_low_with_noise": x["noise"]["joint_with"]},
                "low_bins": [{**name(i), **test(n[j], j)} for j, i in enumerate(where) if i in k["low_bins"]], "lowest_fraction": {**name(where[lo]), **test(n[lo], lo)},
                "largest_bias": {**name(where[big]), "bias": float(x["bias"][big]), "bias_se": float(x["bias_se"][big]), "in_sigma": float(pull[big]),
                                 "se_in_sigma": float(x["bias_se"][big] / x["sigma"][big])},
                "conditioning": x["conditioning"], "seeds": {"target": q["seed"], "noise": x["noise"]["seed"]}}
        why = None
        if s in h.PAIRS:
            why = "no joint test: 50 statistical replicas can't support one"
        elif not b["joint_allowed"]:
            why = "a tested bin's central value is not positive at a tune or on data"
        elif None in [x["joint"] for x in tunes.values()]:
            why = "a condition on the matrix fails at " + " and ".join(t for t, x in tunes.items() if x["joint"] is None)
        out[s] = {"bins": h.N_BINS[s], "tested": int(where.size), "empty": [name(i) for i in b["empty"]], "not_evaluated": [name(i) for i in b["not_evaluated"]],
                  "listed_but_filled": [name(i) for i in b["listed_but_filled"]], "limit_bins": limits["bins"][s], "low_bins": [name(i) for i in says["low_bins"]],
                  "joint": says["joint"], "joint_not_evaluated_because": why, "tunes": tunes}
    return out


def rows_that_apply(f: dict, p) -> list[dict]:
    """Which rows of the two tables of permitted statements apply, by their first column. This writes no sentence and holds no number."""
    single, pairs = p.h.SINGLE, p.h.PAIRS
    low = [s for s in f if f[s]["low_bins"]]
    at = {s: [x["joint"]["low"] for x in f[s]["tunes"].values() if x["joint"]] for s in single}
    joint_low, joint_not = [s for s in single if any(at[s])], [s for s in single if at[s] and not any(at[s])]
    some = lambda x: [s for s in x if s in low]  # noqa: E731
    none = lambda x: [s for s in x if s not in low]  # noqa: E731
    gaps = [s for s in f if f[s]["not_evaluated"] or s in single and len(at[s]) < len(p.v.TUNES)]
    first = (some(single), [] if some(single) else list(single), some(pairs), [] if some(pairs) else list(pairs), joint_low, joint_not, gaps, list(pairs), list(f))
    second = (none(joint_low), some(joint_not), some(joint_low), none(pairs), None)
    rows = [("Amendment 1, section 5", x, s) for x, s in zip(A1, first)] + [("Amendment 2, section 1", x, s) for x, s in zip(A2, second)]
    return [{"table": t, "row": x, "spectra": s} if s is not None else {"table": t, "row": x, "spectra": None, "decided": "by hand, beside the committed output of the 135 MeV test"}
            for t, x, s in rows]


def compute(a, m: dict, pins: dict, p) -> tuple[dict, dict]:
    """The whole reading, inside the binding. Returns the readout and the controls. Nothing is written here."""
    v, h, files = p.v, p.h, files_of(p)
    limits = h.family_limits(joint_tests=JOINT_TESTS)
    controls = {"rules_on_made_up_numbers": h.control6(limits)}
    for k in ("declaration", "amendment 1", "amendment 2", "amendment 3"):
        files.raw(v.REPO / PINS[k][0], PINS[k][1], PINS[k][0])
    lists = empty_lists(files, p)
    w = read(a, m, p, files)
    got = w["got"]
    controls |= {"resum_max_rel": max(g["resum"] for g in got.values()), "sums_max_rel": max(g[k]["sums"] for g in got.values() for k in ("X", "T") if k in g),
                 **muon_controls(w, m, v), "projection_max_rel": committed_centrals(got["data_b-_j-"]["X"], files, p)}
    missing = shares(a, w, pins, files, p)
    r = measure(got, w, lists, limits, m, p)
    f = facts(r, limits, p)
    doc = {"schema": "ll5d139-hadronic/1", "definition": "139", "facts": f, "missing_share": missing, "rows_that_apply": rows_that_apply(f, p),
           "limits": limits, "vectors": N_VECTORS, "sensitivity_true_60_58_55": SENSITIVITY,
           "units": "chi2, the rank condition, all targets and all noise numbers in units of each bin's sigma; bias, spread and sigma relative to the mean truth",
           "tested_covariance": f"{len(m['ll5d_b'].STAT_REPLICAS)} statistical replicas, without the fluctuation, detector-response and run-period terms; not the printed one"}
    return {"bins.tsv": table(r, limits, p), "readout.json": p.run.plain(doc)}, {
        "controls": controls, "lateral_signs": w["signs"], "inputs_sha256": {**files.seen, "table": TABLE},
        "records_sha256": {k: getattr(a, f"expect_{k}_sha256") for k in ("class_verdict", "readout", "muon", "data_files")}}


# --------------------------------------------------------------------------------------------------------------- main

def parse(argv) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="hadronic139.py", allow_abbrev=False)
    for k in ("producer-repo", "unfolds", "unions", "assembly", "root", "table", "ratio-g18", "ratio-ar23", "out"):
        p.add_argument(f"--{k}", type=Path, required=True)
    p.add_argument("--pins", type=Path, default=bind139.PINS)
    p.add_argument("--expect-pins-sha256", required=True)
    for k in ("class-verdict", "readout", "muon", "data-files"):
        p.add_argument(f"--{k}", type=Path, required=True)
        p.add_argument(f"--expect-{k}-sha256", required=True)
    return p.parse_args(argv)


def run(a) -> dict[str, str]:
    """Everything, then the output. Returns the sha256 of each file."""
    need(not a.out.exists() and a.out.parent.is_dir(), f"{a.out.name} exists, or its folder does not")
    for x in (a.table, a.ratio_g18, a.ratio_ar23, a.assembly):    # the first two are read last
        need(x.is_file(), f"{x.name} is not there")
    pins = bind139.read_pins(a.pins)
    need(pins["sha256"] == a.expect_pins_sha256, f"{a.pins.name} is not the pins file given")
    ratios = bind139.require(pins, bind139.RATIO_PINS)
    bind139.require(pins, bind139.NEEDS["muon"])                # before any producer import
    proof = e139.class_proof(a.producer_repo)
    mods, before = e139.load(a.producer_repo)
    p = programs()
    code = p.run.code_record()                                  # from a clean checkout, and before a value is read
    with bind139.bound("muon", pins) as binding:
        texts, record = compute(a, bind139.modules(), ratios, p)
    after = e139.loaded(mods)
    need(before["pass"] and after["pass"], "a loaded module is not the producer checkout's own")
    dump = lambda d: json.dumps(p.run.plain(d), indent=1, sort_keys=True, allow_nan=False) + "\n"  # noqa: E731
    texts["readout.json"] = dump(texts["readout.json"])
    texts["controls.json"] = dump({"schema": "ll5d139-hadronic-controls/1", **record, "binding": binding, "proof": proof, "loaded_before": before, "loaded_after": after,
                                   **code, "numpy": np.__version__, "outputs_sha256": {k: p.run.sha(x.encode()) for k, x in texts.items()}})
    return p.had.write(a.out, texts)                            # the first and only write: all three files or none


def stop_line(x: BaseException) -> str:
    """A refusal's own words, which never hold a result; of any other error only its type and place."""
    if isinstance(x, (bind139.Refusal, e139.ec.Refused)) or (type(x).__module__, type(x).__name__) == ("v2_covcmp", "Stop"):
        return "STOP " + " ".join(str(x).split())
    at = traceback.extract_tb(x.__traceback__)[-1]
    return f"STOP {type(x).__name__} at {Path(at.filename).name}:{at.lineno}"


def main(argv=None) -> int:
    a = parse(argv)
    try:
        out = run(a)
    except (Exception, SystemExit) as x:                        # MemoryError is an Exception: every end that the program makes itself has its line
        print(stop_line(x), flush=True)
        return RC_STOP
    for k, x in out.items():
        print(f"{x}  {k}")
    print("LL5D139-HADRONIC written: the values are only in the files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
